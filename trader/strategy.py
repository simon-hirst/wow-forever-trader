"""Runs the market engine over stored history, keeps its calls, and hands the result to
the game (plan files), the app (result dict) and the analyst (report and exports)."""
from __future__ import annotations
import hashlib
import json
import os
import time
from pathlib import Path

from . import marketdata as md
from . import quant
from .market import MarketStore

PLAN_SLOTS = 24
HISTORY_DAYS = 14
DEMAND_HOURS = 72
MAX_DEMAND_INTERVAL = md.MAX_FLOW_GAP_SECONDS
INTERFACE_VERSION = '16001'

SCHEMA = """
CREATE TABLE IF NOT EXISTS plan_runs (rev INTEGER PRIMARY KEY, ts INTEGER NOT NULL, digest TEXT NOT NULL, summary TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS plan_calls (rev INTEGER NOT NULL, ts INTEGER NOT NULL, item_id INTEGER NOT NULL, action TEXT NOT NULL,
    ask INTEGER NOT NULL, limit_price INTEGER NOT NULL, target INTEGER NOT NULL, fair INTEGER NOT NULL, max_units INTEGER NOT NULL,
    margin REAL NOT NULL, ev_day REAL NOT NULL, fill_hours REAL NOT NULL, sold_per_hour REAL NOT NULL, grade TEXT NOT NULL, why TEXT NOT NULL,
    PRIMARY KEY (rev, item_id)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS idx_plan_calls_item ON plan_calls(item_id, ts);
"""


def ensure_schema(db):
    md.ensure_schema(db)
    db.executescript(SCHEMA)
    db.commit()
    md.drop_truncated_snapshots(db)


def load_views(db, now: int) -> list[quant.ItemView]:
    ts, rows = md.latest_snapshot_rows(db)
    if ts is None:
        return []
    since = now - HISTORY_DAYS * quant.DAY
    meta = {r[0]: r for r in db.execute('SELECT item_id, name, quality, stack, vendor FROM items')}
    known_names = dict(db.execute('SELECT item_id, name FROM names'))
    history: dict[int, list] = {}
    for item, t, robust in db.execute('SELECT item_id, ts, robust FROM snapshot_items WHERE ts >= ? ORDER BY ts', (since,)):
        if item in rows:
            history.setdefault(item, []).append((t, robust))
    flow_since = now - DEMAND_HOURS * quant.HOUR
    times = [t for t, in db.execute('SELECT ts FROM snapshots WHERE ts >= ? ORDER BY ts',
                                    (flow_since - MAX_DEMAND_INTERVAL,))]
    preceding = {b: a for a, b in zip(times, times[1:]) if b - a <= MAX_DEMAND_INTERVAL}
    flows: dict[int, list] = {}
    for row in db.execute('''SELECT item_id, ts_from, ts_to, sold_units, sold_value, new_units, relisted_units
                             FROM flows WHERE ts_to >= ? ORDER BY ts_to''', (flow_since,)):
        if row[0] in rows and preceding.get(row[2]) == row[1]:
            flows.setdefault(row[0], {})[row[2]] = row[1:]
    views = []
    for item, listing in rows.items():
        levels, _ = md.levels_of(listing)
        if not levels:
            continue
        info = meta.get(item)
        name = info[1] if info and info[1] else known_names.get(str(item), f'Item #{item}')
        points = history.get(item, [])
        item_flows = flows.get(item, {})
        # An omitted flow row normally means no market change. Count that time
        # only when both consecutive listings actually observed this item.
        for (a, _), (b, _) in zip(points, points[1:]):
            if b >= flow_since and preceding.get(b) == a:
                item_flows.setdefault(b, (a, b, 0, 0, 0, 0))
        views.append(quant.ItemView(
            item_id=item, name=name, stack=info[3] if info else 1, vendor=info[4] if info else 0,
            quality=info[2] if info else 1, levels=sorted(levels.items()),
            times=[p[0] for p in points], robust=[p[1] for p in points], flows=list(item_flows.values())))
    return views


def resale_positions(db) -> tuple[dict, int]:
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='trades' AND type='table'").fetchone():
        return {}, 0
    ledger = MarketStore.trade_ledger(db)
    vendors = dict(db.execute('SELECT item_id, vendor FROM items'))
    observed = dict(db.execute("""SELECT CAST(item_id AS INTEGER), unit FROM trades
                                 WHERE side='SELL' AND channel='VENDOR' AND event_uid IS NOT NULL
                                 ORDER BY time,id"""))
    names = dict(db.execute('SELECT item_id, name FROM names'))
    positions = {}
    for item, position in ledger['positions'].items():
        if not item.isdigit():
            continue
        item_id = int(item)
        vendor = vendors.get(item_id) or observed.get(item_id, 0)
        if position['cost'] > vendor * position['units']:
            positions[item_id] = {**position, 'name': names.get(item, f'Item #{item}')}
    return positions, ledger['ah_realized']


def resale_calibration(db) -> list[dict]:
    """Our own resale posts, per item: units listed, sold and returned since the item was first posted.
    Snapshots can't tell a sale from a cancel-and-repost, so these are the only proof of demand."""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='automatic_events'").fetchone():
        return []
    names = dict(db.execute('SELECT item_id, name FROM items'))
    items: dict[str, dict] = {}
    for item, kind, qty, total, ts in db.execute(
            "SELECT item_id, kind, qty, total, time FROM automatic_events WHERE status='confirmed' "
            "AND kind IN ('AH_POST','AH_SELL','AH_RETURN','AH_DEPOSIT_LOST') ORDER BY time, CAST(uid AS INTEGER)"):
        if kind == 'AH_POST':
            e = items.setdefault(item, dict(item_id=int(item), name=names.get(int(item), f'#{item}'), first=ts, posted=0,
                                            listed_value=0, sold=0, proceeds=0, returned=0, deposits_lost=0))
            e['posted'] += qty
            e['listed_value'] += total
        elif item in items:
            e = items[item]
            key = {'AH_SELL': 'sold', 'AH_RETURN': 'returned'}.get(kind)
            if key:
                e[key] += qty
            if kind == 'AH_SELL':
                e['proceeds'] += total
            elif kind == 'AH_DEPOSIT_LOST':
                e['deposits_lost'] += total
    for e in items.values():
        e['pending'] = max(0, e['posted'] - e['sold'] - e['returned'])
    return sorted(items.values(), key=lambda e: e['first'])


def position_exits(holdings, views, metrics, now):
    """Price paid stock against today's demand, including exits that free cash at a loss."""
    by_item = {v.item_id: v for v in views}
    result = []
    for item, holding in holdings.items():
        row = {**holding, 'item_id': item, 'action': 'CHECK AH', 'target': 0, 'post_units': 0,
               'net': None, 'hours_open': max(0, (now - holding['opened']) / quant.HOUR)}
        v, m = by_item.get(item), metrics.get(item)
        if v is not None:
            row['name'] = v.name
        if v and m and v.stack > 1 and now - v.times[-1] <= quant.MAX_BOOK_AGE and now - m.latest_sale <= quant.MAX_DEMAND_AGE:
            target, ahead, flow = quant.exit_plan(v, m)
            units = min(holding['units'], max(0, int(flow * quant.LIQUIDITY_HORIZON_HOURS - ahead)))
            if units and quant.auction_net(target) > v.vendor:
                net = quant.auction_net(target) * units - (holding['cost'] * units + holding['units'] - 1) // holding['units']
                row.update(target=target, net=net, post_units=units)
                if net > 0:
                    row['action'] = 'LIST'
                elif m.recent_drop >= quant.MAX_PRICE_DROP or row['hours_open'] >= 24:
                    row['action'] = 'EXIT AH'
                else:
                    row['action'] = 'HOLD'
            elif v.vendor and v.vendor >= quant.auction_net(max(target, v.levels[0][0])):
                row.update(action='VENDOR', target=v.vendor, post_units=holding['units'],
                           net=v.vendor * holding['units'] - holding['cost'])
        result.append(row)
    priority = {'LIST': 0, 'EXIT AH': 1, 'VENDOR': 2, 'HOLD': 3, 'CHECK AH': 4}
    return sorted(result, key=lambda r: (priority[r['action']], -r['cost'], r['item_id']))


MAILED_SUBCLASSES = ('Herb', 'Metal & Stone')


def mail_exits(db, views, metrics, now) -> list[dict]:
    """AH prices for what the main gathers and mails to the trading character (herbs; ore, stone
    and bars). It arrives without a purchase, so it gets an exit whenever demand is fresh, held or not."""
    herbs = {item for item, in db.execute(
        f"SELECT item_id FROM items WHERE subclass IN ({','.join('?' * len(MAILED_SUBCLASSES))})", MAILED_SUBCLASSES)}
    rows = []
    for v in views:
        m = metrics.get(v.item_id)
        if v.item_id not in herbs or not m or v.stack <= 1 or now - v.times[-1] > quant.MAX_BOOK_AGE \
                or now - m.latest_sale > quant.MAX_DEMAND_AGE:
            continue
        target, ahead, flow = quant.exit_plan(v, m)
        units = max(0, int(flow * quant.LIQUIDITY_HORIZON_HOURS - ahead))
        if target > 0 and units > 0 and quant.auction_net(target) > v.vendor:
            rows.append({'item_id': v.item_id, 'name': v.name, 'target': target, 'post_units': units,
                         'ahead': ahead, 'per_hour': round(flow, 1)})
    return sorted(rows, key=lambda r: -r['target'] * r['post_units'])


def score_past_calls(db, now: int) -> dict:
    """The first order per item per day, checked against what the ask then did."""
    since = now - HISTORY_DAYS * quant.DAY
    seen, history = set(), []
    for item, ts, limit_price, target in db.execute(
            """SELECT item_id, ts, limit_price, target FROM plan_calls
               WHERE ts >= ? AND action IN ('LIMIT', 'BUY NOW') ORDER BY ts""", (since,)):
        key = (item, ts // quant.DAY)
        if key not in seen:
            seen.add(key)
            history.append({'item_id': item, 'ts': ts, 'limit': limit_price, 'target': target})
    lows: dict[int, list] = {}
    for item, ts, low in db.execute('SELECT item_id, ts, l FROM bars WHERE ts >= ?', (since,)):
        lows.setdefault(item, []).append((ts, low))
    for item, ts, low in db.execute('SELECT item_id, ts, min_unit FROM snapshot_items WHERE ts >= ?', (since,)):
        lows.setdefault(item, []).append((ts, low))
    for series in lows.values():
        series.sort()
    return quant.evaluate_calls(history, lows, now)


def notes_path(data_dir: Path) -> Path:
    return Path(data_dir) / 'analyst' / 'notes.json'


def load_notes(data_dir: Path, now: int) -> dict | None:
    """The analyst's notes while they are valid; a broken or expired file is ignored."""
    path = notes_path(data_dir)
    try:
        notes = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    if not isinstance(notes, dict):
        return None
    expires = notes.get('expires_at')
    if isinstance(expires, (int, float)) and now > expires:
        return None
    return notes


def render_plan_lua(plan: dict, rev: int, spec: float) -> str:
    entries = quant.plan_items_for_game(plan)
    body = ','.join(f'[{item}]={{l={e["l"]},q={e["q"]},t={e["t"]},f={e["f"]},g="{e["g"]}",e={e["e"]},d={e["d"]},h={e["h"]}}}'
                    for item, e in sorted(entries.items()))
    held = {p['item_id']: p for p in plan.get('positions', []) if p['action'] in ('LIST', 'EXIT AH') and p['post_units'] > 0}
    # Bought positions keep their own exit; mailed goods use the market's.
    sell = {**{h['item_id']: h for h in plan.get('mail_exits', [])}, **held}
    exits = ','.join(f'[{item}]={{p={p["target"]},q={p["post_units"]}}}' for item, p in sorted(sell.items()))
    expires = plan.get('expires', plan['now'] + quant.MAX_BOOK_AGE)
    return (f'ForeverTrader_ReceivePlan({{rev={rev},ts={plan["now"]},expires={expires},'
            f'reserve={plan["reserve"]},spec={spec:g},setup={int(plan.get("trading_setup",0))},exits={{{exits}}},items={{{body}}}}})\n')


def plan_digest(plan: dict) -> str:
    return hashlib.sha256(json.dumps(quant.plan_items_for_game(plan), sort_keys=True).encode('ascii')).hexdigest()


def _write_atomic(path: Path, text: str):
    tmp = path.with_name(path.name + '.new')
    tmp.write_text(text, encoding='utf-8', newline='\n')
    for attempt in range(5):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            # The game may be reading it at this moment.
            if attempt == 4:
                raise
            time.sleep(0.2)


def write_plan_slots(addons_root: Path, plan_lua: str) -> int:
    """Puts the newest plan in every slot, since any of them may be the next one loaded."""
    count = 0
    for slot in range(1, PLAN_SLOTS + 1):
        name = f'FTPlan{slot:02d}'
        folder = Path(addons_root) / name
        folder.mkdir(parents=True, exist_ok=True)
        toc = folder / f'{name}.toc'
        if not toc.exists():
            toc.write_text(
                f'## Interface: {INTERFACE_VERSION}\n## Title: Forever Trader Plan {slot:02d}\n'
                '## Notes: Buy limits written by the Forever Trader app\n## LoadOnDemand: 1\n'
                '## Dependencies: ForeverTraderBridge\n## Group: ForeverTraderBridge\nPlan.lua\n', encoding='utf-8', newline='\n')
        _write_atomic(folder / 'Plan.lua', plan_lua)
        count += 1
    return count


def store_plan(db, plan: dict) -> int:
    """Keeps a plan as a new revision only if the orders the game would use changed."""
    digest = plan_digest(plan)
    row = db.execute('SELECT rev, digest FROM plan_runs ORDER BY rev DESC LIMIT 1').fetchone()
    if row and row[1] == digest:
        return row[0]
    rev = (row[0] if row else 0) + 1
    with db:
        db.execute('INSERT INTO plan_runs VALUES(?,?,?,?)', (rev, plan['now'], digest, json.dumps(plan['summary'])))
        db.executemany('INSERT INTO plan_calls VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', [
            (rev, plan['now'], c.item_id, c.action, c.ask, c.limit, c.target, c.fair, c.max_units, c.margin,
             min(c.ev_day, 1e6), c.fill_hours, c.sold_per_hour, c.grade, c.why) for c in plan['calls']])
        db.execute('DELETE FROM plan_calls WHERE ts < ?', (plan['now'] - 2 * HISTORY_DAYS * quant.DAY,))
    return rev


def format_copper(value) -> str:
    from .auctionator import fmt_copper
    return fmt_copper(int(value))


def render_report(plan: dict, rev: int, link: dict | None = None) -> str:
    summary, scoring = plan['summary'], plan['scoring']
    lines = [
        f'# Forever market report, plan rev {rev}',
        f'Generated {time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(plan["now"]))}. '
        f'Wallet {format_copper(plan["cash"])}, reserve {format_copper(plan["reserve"])}, free {format_copper(plan["free_cash"])}.',
        '',
        '## Market',
        f'{summary["state"]}: {summary["index_change_pct"]:+.2f}% across {summary["liquid_items"]} liquid items over '
        f'{summary["hours_observed"]}h ({summary["rising"]} up, {summary["falling"]} down). '
        f'Estimated sales {format_copper(summary["turnover_copper_per_hour"])} per hour.',
        '',
        '## Price-only replay of past calls',
    ]
    if scoring.get('scored'):
        lines.append(f'{scoring["filled"]} of {scoring["calls"]} entries touched. The exit ask reached target on '
                     f'{scoring["won"]} calls and fell short on {scoring["lost"]}. Virtual one-unit trades '
                     f'sum to {scoring["net_per_unit"]:+.0f}c. Actual AH resale P&L in the journal is {format_copper(plan["ah_realized"])}.')
    else:
        lines.append(f'{scoring.get("calls", 0)} historical orders so far. Actual AH resale P&L in the journal is '
                     f'{format_copper(plan["ah_realized"])}.')
    if plan.get('notes_summary'):
        lines += ['', '## Analyst notes in force', plan['notes_summary']]
    if link:
        lines += ['', '## Data link', json.dumps(link)]
    lines += ['', '## Resale capital',
              f'{format_copper(plan["resale_exposure"])} in open positions, {format_copper(plan["resale_committed"])} '
              f'allocated from {format_copper(plan["resale_budget"])} available for new entries (including estimated deposits).']
    if plan['positions']:
        lines += ['', '## Resale exits', '| Action | Item | Held | Cost | Units to sell | Unit price | Estimated P&L |',
                  '| --- | --- | ---: | ---: | ---: | ---: | ---: |']
        for p in plan['positions']:
            net = f'{p["net"]:+d}c' if p['net'] is not None else '—'
            lines.append(f'| {p["action"]} | {p["name"]} | {p["units"]} | {p["cost"]}c | {p["post_units"]} | {p["target"]}c | {net} |')
    lines += ['', '## Resale calibration']
    cal = plan.get('calibration') or []
    if cal:
        sold, returned = sum(e['sold'] for e in cal), sum(e['returned'] for e in cal)
        fill = f'{100 * sold / (sold + returned):.0f}% of decided units sold' if sold + returned else 'no outcome yet'
        lines += [f'{sum(e["posted"] for e in cal)} units posted across {len(cal)} items: {sold} sold, {returned} came back, '
                  f'{sum(e["pending"] for e in cal)} still listed or uncollected. {fill}. '
                  f'Proceeds {format_copper(sum(e["proceeds"] for e in cal))}, deposits lost '
                  f'{format_copper(sum(e["deposits_lost"] for e in cal))}.',
                  '', '| Item | Posted | Sold | Returned | Pending | Listed value | Proceeds |', '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
        lines += [f'| {e["name"]} | {e["posted"]} | {e["sold"]} | {e["returned"]} | {e["pending"]} | {e["listed_value"]}c | {e["proceeds"]}c |'
                  for e in cal]
    else:
        lines.append('No resale posts yet. With bets on, bought resale lots are offered on the Post button at the AH.')
    mailed = plan.get('mail_exits') or []
    lines += ['', '## Exits for mailed herbs, ore, stone and bars',
              'Prices the Post button uses for what the main mails to the trading character.']
    if mailed:
        lines += ['', '| Item | List at | Units the market takes in 6h | Units ahead | Sold per hour |', '| --- | ---: | ---: | ---: | ---: |']
        lines += [f'| {h["name"]} | {h["target"]}c | {h["post_units"]} | {h["ahead"]} | {h["per_hour"]} |' for h in mailed[:40]]
    else:
        lines.append('Nothing gathered has fresh enough demand for an exit right now.')
    lines += ['', '## Orders', '| Action | Item | Ask | Pay up to | List at | Max units | Now | Est. net | Est. copper/day | Grade |',
              '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |']
    for c in plan['calls']:
        if c.action in ('VENDOR', 'BUY NOW', 'LIMIT'):
            rate = f'{c.ev_day:.0f}' if c.action != 'VENDOR' else '—'
            lines.append(f'| {c.action} | {c.name} | {c.ask} | {c.limit} | {c.target} | {c.max_units} | {c.now_units} | '
                         f'{100 * c.margin:.0f}% | {rate} | {c.grade} |')
    avoid = [c for c in plan['calls'] if c.action == 'AVOID']
    if avoid:
        lines += ['', '## Avoid'] + [f'- {c.name}: {c.why}' for c in avoid[:30]]
    return '\n'.join(lines) + '\n'


def plan_to_json(plan: dict, rev: int) -> str:
    rows = [{k: getattr(c, k) for k in ('item_id', 'name', 'action', 'ask', 'limit', 'target', 'fair', 'max_units', 'now_units',
                                        'now_cost', 'margin', 'ev_day', 'fill_hours', 'fill_chance', 'sold_per_hour', 'units', 'grade', 'why')}
            for c in plan['calls']]
    keys = ('now', 'expires', 'cash', 'reserve', 'summary', 'scoring', 'positions', 'ah_realized',
            'resale_budget', 'resale_exposure', 'resale_committed', 'calibration', 'mail_exits')
    return json.dumps({'rev': rev, **{k: plan[k] for k in keys}, 'calls': rows}, indent=1)


def run_analysis(db, data_dir: Path, cash: int, reserve: int, spec: float = 0.25, addons_root: Path | None = None,
                 now: int | None = None, link: dict | None = None) -> dict | None:
    """One full pass. Returns None until there is a listing to work from."""
    now = int(time.time()) if now is None else now
    ensure_schema(db)
    views = load_views(db, now)
    if not views:
        return None
    notes = load_notes(data_dir, now)
    risk = (notes or {}).get('risk') or {}
    tightened = risk.get('spec_fraction')
    if isinstance(tightened, (int, float)) and 0 < tightened < spec:
        spec = float(tightened)
    holdings, ah_realized = resale_positions(db)
    plan = quant.build_plan(views, cash, reserve, now, notes=notes, scoring=score_past_calls(db, now),
                            spec=spec, holdings=holdings)
    plan['expires'] = max((v.times[-1] for v in views if v.times), default=0) + quant.MAX_BOOK_AGE
    plan['positions'] = position_exits(holdings, views, plan['metrics'], now)
    plan['ah_realized'] = ah_realized
    plan['calibration'] = resale_calibration(db)
    plan['mail_exits'] = mail_exits(db, views, plan['metrics'], now)
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='preferences'").fetchone():
        setup = db.execute("SELECT value FROM preferences WHERE key='trading_setup'").fetchone()
        plan['trading_setup'] = int(setup[0]) if setup and setup[0].isdigit() else 0
    rev = store_plan(db, plan)
    out = Path(data_dir) / 'analysis'
    out.mkdir(parents=True, exist_ok=True)
    report = render_report(plan, rev, link)
    _write_atomic(out / 'strategy_report.md', report)
    _write_atomic(out / 'plan.json', plan_to_json(plan, rev))
    slots = 0
    if addons_root is not None and Path(addons_root).is_dir():
        slots = write_plan_slots(addons_root, render_plan_lua(plan, rev, spec))
    md.prune(db, now)
    return {'plan': plan, 'rev': rev, 'report': report, 'slots_written': slots, 'notes_active': notes is not None}
