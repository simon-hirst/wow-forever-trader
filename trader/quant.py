"""The market engine: what each item is worth, how fast it really sells, and at what
price buying it pays once the auction house's cut and the time to resell are counted.

The output is a book of limit orders: for each worthwhile item, the highest price to
pay and how many units. Nothing here assumes a price will revert just because it did
once. Thin evidence earns a higher required margin and a smaller position, and past
calls are scored against what the market later did (see evaluate_calls).
"""
from __future__ import annotations
import math
import statistics
from dataclasses import dataclass, field

AH_CUT = 0.05
HOUR = 3600
DAY = 86400

# Required net margin and largest share of free cash per position, by evidence grade.
GRADES = {
    'A': {'margin': 0.12, 'share': 0.25},
    'B': {'margin': 0.18, 'share': 0.18},
    'C': {'margin': 0.25, 'share': 0.10},
}
GRADE_A_HOURS, GRADE_A_FLOWS, GRADE_A_CALLS, GRADE_A_HIT_RATE = 72, 50, 5, 0.5
GRADE_B_HOURS, GRADE_B_FLOWS = 24, 10

FLOW_HALF_LIFE_HOURS = 12
# Sweeps of the whole front and sellers pulling a batch look like one huge sale. An
# interval counts for no more than this quantile of the item's intervals (zeros included).
BURST_QUANTILE = 0.9
FAIR_HALF_LIFE_HOURS = 48
RECENT_PRICE_HOURS = 6
MAX_BOOK_AGE = 45 * 60
MAX_DEMAND_AGE = 6 * HOUR
MIN_FLOW_HOURS = 0.5
MIN_UNITS_PER_DAY = 24
MIN_NET_COPPER = 2
LIQUIDITY_HORIZON_HOURS = 6
FRONT_SHARE = 0.35
LISTING_HOURS = 8           # Forever lists for 2, 8 or 24 hours; the Post button uses 8 (POST_DURATION in Trading.lua)
HANDLING_HOURS = 2
MAX_QUEUE_HOURS = 2
DEPOSIT_PERMILLE_PER_HOUR = 25  # 2.5% of vendor price per listed hour, lost only if the listing expires unsold.
                                # Measured 28 Nov 2026: 20 Runecloth (vendor 4s) cost 400c, 1600c, 4800c for 2h, 8h, 24h.
FALLING_SUPPLY_RATIO = 2.0
MAX_PRICE_DROP = 0.12
MAX_PLAN_ROWS = 150
VENDOR_MIN_PROFIT = 10      # copper a below-vendor press must make; matches the addon's minProfit
VENDOR_MIN_MARGIN = 0.03    # each unit must make this share of its price; matches minMargin


def vendor_limit(vendor: int) -> int:
    """Highest unit price at which an NPC sale still clears the per-unit margin (and 1c)."""
    ok = lambda p: vendor - p >= max(1, math.ceil(p * VENDOR_MIN_MARGIN))
    price = min(vendor - 1, int(vendor / (1 + VENDOR_MIN_MARGIN)) + 2)
    while price > 0 and not ok(price):
        price -= 1
    return price


@dataclass
class ItemView:
    item_id: int
    name: str
    stack: int
    vendor: int
    quality: int
    levels: list[tuple[int, int]]          # (unit price, quantity), cheapest first
    times: list[int] = field(default_factory=list)
    robust: list[int] = field(default_factory=list)
    flows: list[tuple] = field(default_factory=list)  # (ts_from, ts_to, sold, sold_value, new, relisted)


@dataclass
class Metrics:
    ask: int
    units: int
    ref: int
    fair: int
    sigma_day: float
    trend_day: float
    sold_per_hour: float
    new_per_hour: float
    value_per_hour: float
    hours: float
    flow_count: int
    spread_pct: float
    recent_price: int
    recent_drop: float
    flow_hours: float
    latest_sale: int
    sales: list[tuple[float, float]]  # (estimated sale price, units per hour)


@dataclass
class Call:
    item_id: int
    name: str
    action: str
    ask: int
    limit: int
    target: int
    fair: int
    max_units: int
    now_units: int
    now_cost: int
    margin: float
    ev_day: float
    fill_hours: float
    fill_chance: float
    sold_per_hour: float
    units: int
    grade: str
    why: str
    expected_unit: float = 0.0
    deposit: int = 0
    book: list[tuple[int, int]] = field(default_factory=list, repr=False)


def weighted_median(values: list[float], weights: list[float]) -> float:
    pairs = sorted(zip(values, weights))
    half = sum(weights) / 2
    cumulative = 0.0
    for value, weight in pairs:
        cumulative += weight
        if cumulative >= half:
            return value
    return pairs[-1][0]


def burst_cap(flows) -> float:
    """Units per hour above which one interval's sales are clipped."""
    rates = sorted(f[2] * HOUR / (f[1] - f[0]) for f in flows if f[1] > f[0])
    if not rates:
        return 0.0
    return rates[int(BURST_QUANTILE * (len(rates) - 1))]


def compute_metrics(view: ItemView, now: int) -> Metrics | None:
    if not view.levels or not view.robust:
        return None
    ask = view.levels[0][0]
    units = sum(q for _, q in view.levels)
    ref = view.robust[-1]
    decay = math.log(2) / (FAIR_HALF_LIFE_HOURS * HOUR)
    weights = [math.exp(-decay * max(0, now - t)) for t in view.times]
    fair = weighted_median([float(v) for v in view.robust], weights)

    sigma_day = trend_day = 0.0
    if len(view.robust) >= 3:
        rets = []
        for i in range(1, len(view.robust)):
            dt = view.times[i] - view.times[i - 1]
            if dt > 0 and view.robust[i] > 0 and view.robust[i - 1] > 0:
                rets.append(math.log(view.robust[i] / view.robust[i - 1]) / math.sqrt(dt / DAY))
        if rets:
            sigma_day = 1.4826 * statistics.median(abs(r) for r in rets)
        span = view.times[-1] - view.times[0]
        if span >= 6 * HOUR and view.robust[0] > 0:
            trend_day = math.log(view.robust[-1] / view.robust[0]) / (span / DAY)

    recent = [p for t, p in zip(view.times, view.robust) if t >= now - RECENT_PRICE_HOURS * HOUR]
    recent_price = int(statistics.median(recent)) if recent else ref
    recent_drop = 0.0
    if len(recent) >= 3:
        previous = statistics.median(recent[:-2])
        recent_drop = 1 - statistics.median(recent[-2:]) / previous

    new = value = weight_hours = hours = 0.0
    latest_sale = 0
    priced_sales = []
    flow_decay = math.log(2) / (FLOW_HALF_LIFE_HOURS * HOUR)
    cap = burst_cap(view.flows)
    for ts_from, ts_to, sold_units, sold_value, new_units, _relisted in view.flows:
        span_hours = (ts_to - ts_from) / HOUR
        if span_hours <= 0:
            continue
        if sold_units > cap * span_hours:
            sold_value = sold_value * cap * span_hours / sold_units
            sold_units = cap * span_hours
        w = math.exp(-flow_decay * max(0, now - ts_to))
        new += w * new_units
        weight_hours += w * span_hours
        hours += span_hours
        if sold_units and sold_value:
            price = sold_value / sold_units
            # A disappearing premium listing can be a cancel. Exclude outliers
            # from the demand model and turnover before they can set an exit price.
            if price <= min(fair, recent_price) * 1.5:
                priced_sales.append((price, w * sold_units))
                value += w * sold_value
                latest_sale = max(latest_sale, ts_to)
    rate = (lambda total: total / weight_hours) if weight_hours > 0 else (lambda _total: 0.0)
    # A few minutes of tape cannot show a rate, so short samples are pulled towards zero.
    confidence = hours / (hours + 1.0)
    sales = [(price, rate(weight) * confidence) for price, weight in priced_sales]
    spread = 0.0
    if len(view.levels) > 1 and ask > 0:
        spread = 100 * (view.levels[1][0] - ask) / ask
    return Metrics(ask=ask, units=units, ref=ref, fair=int(round(fair)), sigma_day=sigma_day, trend_day=trend_day,
                   sold_per_hour=sum(q for _, q in sales), new_per_hour=rate(new) * confidence,
                   value_per_hour=rate(value) * confidence, hours=(view.times[-1] - view.times[0]) / HOUR,
                   flow_count=len(sales), spread_pct=spread, recent_price=recent_price, recent_drop=recent_drop,
                   flow_hours=hours, latest_sale=latest_sale, sales=sales)


def grade_for(m: Metrics, calls_scored: int, hit_rate: float | None) -> str:
    if m.hours >= GRADE_A_HOURS and m.flow_count >= GRADE_A_FLOWS and calls_scored >= GRADE_A_CALLS \
            and hit_rate is not None and hit_rate >= GRADE_A_HIT_RATE:
        return 'A'
    if m.hours >= GRADE_B_HOURS and m.flow_count >= GRADE_B_FLOWS:
        return 'B'
    return 'C'


def deposit_per_unit(vendor: int, hours: int = LISTING_HOURS) -> int:
    return max(1, -(-vendor * hours * DEPOSIT_PERMILLE_PER_HOUR // 1000)) if vendor > 0 else 1


def auction_net(price: int) -> int:
    return price * 95 // 100


def exit_plan(view: ItemView, m: Metrics) -> tuple[int, int, float]:
    """Highest supported target, units ahead at that price, and our share of demand."""
    if not m.sales:
        return 0, 0, 0.0
    sale_price = weighted_median([p for p, _ in m.sales], [q for _, q in m.sales])
    ceiling = int(min(m.fair, m.recent_price, sale_price))
    candidates = {ceiling}
    ahead = 0
    for price, quantity in view.levels:
        if price > ceiling:
            break
        candidates.add(price - 1)
        ahead += quantity
        if ahead > m.sold_per_hour * FRONT_SHARE * MAX_QUEUE_HOURS:
            break
    for price in sorted(candidates, reverse=True):
        if price <= 0:
            break
        ahead, _ = units_at_or_under(view.levels, price)
        flow = FRONT_SHARE * sum(units for sale, units in m.sales if sale >= price)
        if flow > 0 and ahead <= flow * MAX_QUEUE_HOURS:
            return price, ahead, flow
    return 0, 0, 0.0


def revenue_per_unit(target: int, ahead: int, units: int, flow: float, vendor: int) -> tuple[float, float, float]:
    hours = (ahead + units) / flow
    chance = -math.expm1(-LISTING_HOURS / (hours + HANDLING_HOURS))
    revenue = chance * auction_net(target) + (1 - chance) * (vendor - deposit_per_unit(vendor))
    return revenue, chance, hours


def units_at_or_under(levels, limit: int, cap: int | None = None) -> tuple[int, int]:
    units = cost = 0
    for price, qty in levels:
        if price > limit:
            break
        if cap is not None:
            qty = min(qty, cap - units)
        units += qty
        cost += price * qty
        if units == cap:
            break
    return units, cost


def evaluate_item(view: ItemView, now: int, free_cash: int, calls_scored: int = 0, hit_rate: float | None = None,
                  metrics: Metrics | None = None) -> Call | None:
    m = metrics or compute_metrics(view, now)
    if m is None or view.quality == 0:
        return None
    grade = grade_for(m, calls_scored, hit_rate)
    rules = GRADES[grade]

    def call(action, limit=0, target=0, max_units=0, now_units=0, now_cost=0, margin=0.0, ev_day=0.0, fill_hours=0.0,
             fill_chance=0.0, why=''):
        return Call(view.item_id, view.name, action, m.ask, limit, target, m.fair, max_units, now_units, now_cost, margin,
                    ev_day, fill_hours, fill_chance, m.sold_per_hour, m.units, grade, why)

    if view.vendor > 0 and m.ask < view.vendor:
        limit = vendor_limit(view.vendor)
        units, cost = units_at_or_under(view.levels, limit)
        net = sum((view.vendor - p) * q for p, q in view.levels if p <= limit)
        if units and net >= VENDOR_MIN_PROFIT:
            return call('VENDOR', limit=limit, target=view.vendor, max_units=units, now_units=units, now_cost=cost,
                        margin=net / cost if cost else 0.0, ev_day=9e9,
                        why=f'NPC pays {view.vendor}c: {units} units, {net}c profit')
        return call('WATCH', why=f'Below vendor ({view.vendor}c) but under the {VENDOR_MIN_PROFIT}c / '
                                 f'{VENDOR_MIN_MARGIN:.0%} minimum per press')

    if view.stack <= 1:
        return None
    if now - view.times[-1] > MAX_BOOK_AGE:
        return call('WATCH', why='Waiting for a fresh listing')
    per_day = m.sold_per_hour * 24
    if (per_day < MIN_UNITS_PER_DAY or m.flow_hours < MIN_FLOW_HOURS or m.flow_count < 2
            or now - m.latest_sale > MAX_DEMAND_AGE):
        return call('WATCH', why='Insufficient recent evidence of buyers')
    if m.recent_drop >= MAX_PRICE_DROP:
        return call('AVOID', why=f'Recent prices fell {m.recent_drop:.0%}')
    if m.new_per_hour > FALLING_SUPPLY_RATIO * m.sold_per_hour and m.trend_day < 0:
        return call('AVOID', why=f'Supply arriving {m.new_per_hour / m.sold_per_hour:.1f}x faster than it sells while the price falls')

    target, ahead, flow = exit_plan(view, m)
    deposit = deposit_per_unit(view.vendor)
    budget = int(free_cash * rules['share'])
    size = min(int(flow * LIQUIDITY_HORIZON_HOURS - ahead), budget // max(target + deposit, 1))
    if size <= 0:
        return call('WATCH', why='Insufficient cash or demand to turn over a position')
    revenue, chance, hours = revenue_per_unit(target, ahead, size, flow, view.vendor)
    limit = min(math.floor(revenue / (1 + rules['margin'])), math.floor(revenue - MIN_NET_COPPER))
    if limit < max(view.vendor, 1):
        return call('WATCH', target=target, why=f'Insufficient expected profit at a {target}c exit')

    c = call('LIMIT', limit=limit, target=target, max_units=size, fill_hours=hours, fill_chance=chance,
             why=f'Est. demand {flow / FRONT_SHARE:.0f}/h at exit price or higher')
    c.expected_unit, c.deposit, c.book = revenue, deposit, view.levels
    update_order(c)
    return c


def update_order(c: Call):
    c.now_units, c.now_cost = units_at_or_under(c.book, c.limit, c.max_units)
    c.action = 'BUY NOW' if c.now_units else 'LIMIT'
    units = c.now_units or c.max_units
    cost = c.now_cost if c.now_units else units * c.limit
    profit = c.expected_unit * units - cost
    c.margin = profit / cost if cost else 0.0
    c.ev_day = profit * 24 / (c.fill_hours + HANDLING_HOURS)


def allocate(calls: list[Call], free_cash: int) -> list[Call]:
    """Fund the most profitable orders first, including worst-case fills and deposits."""
    order = {'VENDOR': 0, 'BUY NOW': 1, 'LIMIT': 2, 'WATCH': 3, 'AVOID': 4}
    def priority(c):
        return order[c.action], -c.ev_day, -c.sold_per_hour, c.item_id

    calls.sort(key=priority)
    left = free_cash
    funded = 0
    for c in calls:
        if c.action not in ('BUY NOW', 'LIMIT'):
            continue
        per_unit = c.limit + c.deposit
        c.max_units = min(c.max_units, left // per_unit) if c.limit > 0 else 0
        if c.max_units <= 0 or funded >= MAX_PLAN_ROWS:
            c.action, c.now_units, c.now_cost, c.max_units = 'WATCH', 0, 0, 0
            c.why = 'Resale budget allocated to higher-ranked orders or existing stock'
            continue
        update_order(c)
        left -= c.max_units * per_unit
        funded += 1
    return sorted(calls, key=priority)


def market_summary(views: list[ItemView], metrics: dict[int, Metrics]) -> dict:
    """Is the whole market moving? Worth knowing before reading any single item."""
    changes = []
    for view in views:
        m = metrics.get(view.item_id)
        if m and m.sold_per_hour * 24 >= MIN_UNITS_PER_DAY and len(view.robust) >= 2 and view.robust[0] > 0 and view.robust[-1] > 0:
            changes.append(math.log(view.robust[-1] / view.robust[0]))
    index = statistics.median(changes) if changes else 0.0
    up = sum(1 for c in changes if c > 0.005)
    down = sum(1 for c in changes if c < -0.005)
    hours = max((m.hours for m in metrics.values()), default=0.0)
    turnover = sum(m.value_per_hour for m in metrics.values())
    state = 'Too early to call'
    if hours >= 6 and changes:
        if index > 0.02 and up > 1.5 * down:
            state = 'Broad rise'
        elif index < -0.02 and down > 1.5 * up:
            state = 'Broad fall'
        else:
            state = 'Mixed'
    return {'state': state, 'index_change_pct': round(100 * (math.exp(index) - 1), 2), 'rising': up, 'falling': down,
            'liquid_items': len(changes), 'hours_observed': round(hours, 1), 'turnover_copper_per_hour': int(turnover)}


def evaluate_calls(history: list[dict], lows: dict[int, list[tuple[int, int]]], now: int,
                   fill_window: int = DAY, exit_window: int = 2 * DAY) -> dict:
    """Score earlier limit orders against what the market then did.

    history: {'item_id','ts','limit','target'}, one per item per day (the first call).
    lows: item -> [(ts, lowest ask)], oldest first.
    A call that never touched its limit is not a loss, only unfilled. One that filled
    wins if the ask later reached the target, the price we said we could resell at.
    """
    per_item: dict[int, dict] = {}
    total = {'calls': 0, 'filled': 0, 'won': 0, 'lost': 0, 'open': 0, 'net_per_unit': 0.0}
    for c in history:
        series = lows.get(c['item_id'], [])
        fill_at = next((t for t, price in series if c['ts'] <= t <= c['ts'] + fill_window and price <= c['limit']), None)
        total['calls'] += 1
        entry = per_item.setdefault(c['item_id'], {'calls': 0, 'filled': 0, 'won': 0, 'lost': 0})
        entry['calls'] += 1
        if fill_at is None:
            if now < c['ts'] + fill_window:
                total['open'] += 1
            continue
        total['filled'] += 1
        entry['filled'] += 1
        after = [price for t, price in series if fill_at < t <= fill_at + exit_window]
        if after and max(after) >= c['target']:
            total['won'] += 1
            entry['won'] += 1
            total['net_per_unit'] += math.floor(c['target'] * (1 - AH_CUT)) - c['limit']
        elif now >= fill_at + exit_window:
            total['lost'] += 1
            entry['lost'] += 1
            last = after[-1] if after else c['limit']
            total['net_per_unit'] += math.floor(last * (1 - AH_CUT)) - c['limit']
        else:
            total['open'] += 1
    scored = total['won'] + total['lost']
    total['hit_rate'] = total['won'] / scored if scored else None
    total['scored'] = scored
    return {'total': total, 'items': per_item}


def apply_notes(calls: list[Call], notes: dict | None) -> list[Call]:
    """Merge the analyst's per-item instructions. They can only tighten: notes may drop
    an item, cap its limit or cut its size, but never raise a limit the numbers set."""
    items = (notes or {}).get('items') or {}
    for c in calls:
        note = items.get(str(c.item_id))
        if not isinstance(note, dict):
            continue
        reason = str(note.get('reason', ''))[:160]
        if note.get('action') == 'avoid' and c.action in ('BUY NOW', 'LIMIT'):
            c.action = 'AVOID'
            c.why = f'Analyst: {reason}' if reason else 'Analyst says avoid'
            continue
        cap = note.get('max_limit')
        if isinstance(cap, (int, float)) and 0 < cap < c.limit and c.action in ('BUY NOW', 'LIMIT'):
            c.limit = int(cap)
            if c.ask > c.limit:
                c.action, c.now_units, c.now_cost = 'LIMIT', 0, 0
        units = note.get('max_units')
        if c.action in ('BUY NOW', 'LIMIT') and isinstance(units, (int, float)) and 0 < units < c.max_units:
            c.max_units = int(units)
            if c.now_units > c.max_units:
                c.now_cost = int(c.now_cost * c.max_units / c.now_units)
                c.now_units = c.max_units
        if reason:
            c.why = f'{c.why}. Analyst: {reason}'
    return calls


def build_plan(views: list[ItemView], cash: int, reserve: int, now: int, notes: dict | None = None,
               scoring: dict | None = None, spec: float = 0.25, holdings: dict | None = None) -> dict:
    free_cash = max(0, cash - reserve)
    holdings = holdings or {}
    exposure = sum(p['cost'] for p in holdings.values())
    budget = min(free_cash, max(0, int((free_cash + exposure) * spec) - exposure))
    scoring = scoring or {'total': {'scored': 0, 'hit_rate': None}, 'items': {}}
    metrics, calls = {}, []
    for view in views:
        m = compute_metrics(view, now)
        if m is None:
            continue
        metrics[view.item_id] = m
        call = evaluate_item(view, now, free_cash, metrics=m)
        if call and (call.action == 'VENDOR' or view.item_id not in holdings):
            calls.append(call)
    calls = allocate(apply_notes(calls, notes), budget)
    return {'now': now, 'cash': cash, 'reserve': reserve, 'free_cash': free_cash, 'calls': calls,
            'metrics': metrics, 'summary': market_summary(views, metrics), 'scoring': scoring['total'],
            'resale_budget': budget, 'resale_exposure': exposure,
            'resale_committed': sum(c.max_units * (c.limit + c.deposit) for c in calls if c.action in ('BUY NOW', 'LIMIT')),
            'notes_summary': str((notes or {}).get('summary', ''))[:600]}


def plan_items_for_game(plan: dict) -> dict[int, dict]:
    """The limits the in-game Sniper works from. Vendor deals need no entry: aux finds them."""
    entries = {}
    for c in plan['calls']:
        if c.action in ('BUY NOW', 'LIMIT') and c.limit > 0 and c.max_units > 0:
            entries[c.item_id] = {'l': c.limit, 'q': c.max_units, 't': c.target, 'f': c.fair, 'g': c.grade,
                                  'e': math.floor(c.expected_unit), 'd': c.deposit,
                                  'h': round(c.fill_hours + HANDLING_HOURS, 1)}
    return entries
