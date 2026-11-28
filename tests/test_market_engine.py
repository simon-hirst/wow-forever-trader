"""The market data store and the engine that turns it into limit orders."""
import json
import re
import sqlite3
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

from trader import marketdata as md
from trader import quant, strategy
from trader.autopilot import write_export
from trader.bridge import parse_bridge
from trader.market import MarketStore

LINEN, BOLT, HATCHET = 2589, 2996, 2073
T0 = 1793870000


def new_db():
    db = sqlite3.connect(':memory:')
    db.execute('CREATE TABLE names(item_id TEXT PRIMARY KEY, name TEXT)')
    strategy.ensure_schema(db)
    md.ingest_items(db, {
        LINEN: dict(name='Linen Cloth', quality=1, level=5, **{'class': 'Trade Goods'}, subclass='Cloth', stack=20, vendor=13),
        BOLT: dict(name='Bolt', quality=1, level=5, **{'class': 'Trade Goods'}, subclass='Cloth', stack=20, vendor=40),
        HATCHET: dict(name='Hatchet', quality=2, level=5, **{'class': 'Weapon'}, subclass='Axe', stack=1, vendor=900),
    })
    return db


class FlowEstimate(unittest.TestCase):
    def test_stackables_sell_from_the_front_only(self):
        flow = md.estimate_flow({10: 5, 12: 5, 20: 5}, {12: 2, 20: 5}, {}, True)
        self.assertEqual((flow['sold_units'], flow['sold_value']), (8, 5 * 10 + 3 * 12))

    def test_units_behind_an_untouched_level_were_not_sales(self):
        flow = md.estimate_flow({10: 5, 12: 5, 20: 5}, {10: 5, 12: 5}, {}, True)
        self.assertEqual(flow['sold_units'], 0)
        self.assertEqual(flow['cancelled_units'], 5)

    def test_a_seller_moving_a_stack_is_not_a_sale(self):
        flow = md.estimate_flow({10: 20, 12: 5}, {9: 20, 12: 5}, {}, True)
        self.assertEqual(flow['sold_units'], 0)
        self.assertEqual(flow['relisted_units'], 20)
        self.assertEqual(flow['new_units'], 0)

    def test_about_to_expire_units_count_as_expired(self):
        flow = md.estimate_flow({10: 5, 12: 5}, {12: 5}, {10: 5}, True)
        self.assertEqual((flow['expired_units'], flow['sold_units']), (5, 0))

    def test_gear_can_sell_anywhere_near_the_low(self):
        flow = md.estimate_flow({100: 1, 140: 1, 900: 1}, {100: 1}, {}, False)
        self.assertEqual(flow['sold_units'], 1)
        self.assertEqual(flow['cancelled_units'], 1)

    def test_new_listings_are_counted(self):
        self.assertEqual(md.estimate_flow({10: 5}, {10: 5, 11: 7}, {}, True)['new_units'], 7)

    def test_a_seller_reposting_stacks_at_new_prices_is_not_a_sale(self):
        # 28 Nov: 114 Runecloth Shoulders vanished at 2g 76s and 20 reappeared at 2g 90s.
        flow = md.estimate_row_flow([(5, 50, 3), (7, 77, 3), (20, 240, 3)],
                                    [(5, 45, 4), (7, 70, 4), (20, 240, 3)], True)
        self.assertEqual((flow['sold_units'], flow['relisted_units'], flow['new_units']), (0, 12, 0))

    def test_what_a_partial_purchase_leaves_is_not_a_relist(self):
        # 20 of 20 @10 bought down to 14, and a 14-stack @12 bought outright.
        flow = md.estimate_row_flow([(20, 200, 3), (14, 168, 3)], [(14, 140, 3)], True)
        self.assertEqual((flow['sold_units'], flow['relisted_units']), (20, 0))

    def test_gear_put_up_again_at_a_new_price_is_not_a_sale(self):
        flow = md.estimate_row_flow([(1, 1250000, 2), (1, 1300000, 3)], [(1, 1200000, 3), (1, 1300000, 3)], False)
        self.assertEqual((flow['sold_units'], flow['relisted_units']), (0, 1))
        flow = md.estimate_row_flow([(1, 1250000, 2), (1, 1300000, 3)], [(1, 1300000, 3)], False)
        self.assertEqual(flow['sold_units'], 1)
        # An item missing from the item table is treated as gear but can still hold stacks.
        flow = md.estimate_row_flow([(5, 500, 3), (1, 120, 3)], [(1, 90, 3)], False)
        self.assertEqual((flow['relisted_units'], flow['sold_units']), (1, 5))

    def test_an_expiring_auction_is_not_matched_as_a_relist(self):
        flow = md.estimate_row_flow([(3, 30, 1), (20, 240, 3)], [(3, 27, 3), (20, 240, 3)], True)
        self.assertEqual((flow['expired_units'], flow['relisted_units'], flow['new_units'], flow['sold_units']), (3, 0, 3, 0))


class Snapshots(unittest.TestCase):
    def test_flows_are_written_between_two_listings(self):
        db = new_db()
        md.ingest_snapshot(db, T0, {LINEN: [(20, 200, 3), (20, 240, 3)]}, True, 'test')
        md.ingest_snapshot(db, T0 + 900, {LINEN: [(20, 240, 3)]}, True, 'test')
        row = db.execute('SELECT sold_units, sold_value FROM flows WHERE item_id=?', (LINEN,)).fetchone()
        self.assertEqual(row, (20, 200))

    def test_the_same_listing_captured_twice_is_not_a_market_move(self):
        db = new_db()
        rows = {LINEN: [(20, 200, 3)]}
        self.assertTrue(md.ingest_snapshot(db, T0, rows, True, 'link'))
        self.assertFalse(md.ingest_snapshot(db, T0 + 30, rows, True, 'ahledger'))
        self.assertEqual(db.execute('SELECT COUNT(*) FROM snapshots').fetchone()[0], 1)

    def test_a_complete_copy_replaces_a_partial_one(self):
        db = new_db()
        md.ingest_snapshot(db, T0, {LINEN: [(20, 200, 3)]}, False, 'link')
        self.assertTrue(md.ingest_snapshot(db, T0 + 10, {LINEN: [(20, 200, 3)], BOLT: [(1, 50, 3)]}, True, 'bridge'))
        self.assertEqual(db.execute('SELECT COUNT(*), MAX(items) FROM snapshots').fetchone(), (1, 2))

    def test_items_missing_from_a_partial_listing_are_not_sold_out(self):
        db = new_db()
        md.ingest_snapshot(db, T0, {LINEN: [(20, 200, 3)], BOLT: [(20, 1000, 3)]}, True, 'test')
        md.ingest_snapshot(db, T0 + 900, {LINEN: [(20, 200, 3)]}, False, 'test')
        self.assertIsNone(db.execute('SELECT 1 FROM flows WHERE item_id=?', (BOLT,)).fetchone())

    def test_an_item_gone_from_a_complete_listing_did_leave(self):
        db = new_db()
        md.ingest_snapshot(db, T0, {LINEN: [(20, 200, 3)], BOLT: [(20, 1000, 3)]}, True, 'test')
        md.ingest_snapshot(db, T0 + 900, {LINEN: [(20, 200, 3)]}, True, 'test')
        self.assertEqual(db.execute('SELECT sold_units FROM flows WHERE item_id=?', (BOLT,)).fetchone()[0], 20)

    def test_listings_too_far_apart_give_no_flow_rate(self):
        db = new_db()
        md.ingest_snapshot(db, T0, {LINEN: [(20, 200, 3)]}, True, 'test')
        md.ingest_snapshot(db, T0 + 7 * 3600, {}, True, 'test')
        md.ingest_snapshot(db, T0 + 7 * 3600, {BOLT: [(1, 50, 3)]}, True, 'test')
        self.assertEqual(db.execute('SELECT COUNT(*) FROM flows').fetchone()[0], 0)

    def test_expiries_can_only_be_seen_within_30_minutes(self):
        db = new_db()
        md.ingest_snapshot(db, T0, {LINEN: [(20, 200, 3), (20, 240, 3)]}, True, 'test')
        md.ingest_snapshot(db, T0 + 31 * 60, {LINEN: [(20, 240, 3)]}, True, 'test')
        self.assertEqual(db.execute('SELECT COUNT(*) FROM flows').fetchone()[0], 0)

    def test_a_listing_cut_short_is_not_stored(self):
        # 28 Nov 14:26: the client flagged 7,000 of ~338,000 auctions as a full listing.
        db = new_db()
        self.assertTrue(md.ingest_snapshot(db, T0, {LINEN: [(1, 10, 3)] * 2000, BOLT: [(1, 50, 3)] * 2000}, True, 'test'))
        self.assertFalse(md.ingest_snapshot(db, T0 + 540, {LINEN: [(1, 10, 3)] * 100}, True, 'test'))
        self.assertEqual(db.execute('SELECT COUNT(*) FROM snapshots').fetchone()[0], 1)
        self.assertEqual(db.execute('SELECT COUNT(*) FROM flows').fetchone()[0], 0)
        self.assertEqual(md.latest_snapshot_rows(db)[0], T0)
        # A later listing is judged against the last good one, and a day later anything goes.
        self.assertTrue(md.ingest_snapshot(db, T0 + 960, {LINEN: [(1, 10, 3)] * 1990, BOLT: [(1, 50, 3)] * 2000}, True, 'test'))
        self.assertEqual(db.execute('SELECT sold_units FROM flows WHERE item_id=?', (LINEN,)).fetchone()[0], 10)
        self.assertTrue(md.ingest_snapshot(db, T0 + 2 * 86400, {LINEN: [(1, 10, 3)] * 100}, True, 'test'))

    def test_listings_of_very_different_size_give_no_flows(self):
        db = new_db()
        md.ingest_snapshot(db, T0, {LINEN: [(1, 10, 3)] * 2000}, True, 'test')
        self.assertTrue(md.ingest_snapshot(db, T0 + 900, {LINEN: [(1, 10, 3)] * 1700}, True, 'test'))
        self.assertEqual(db.execute('SELECT COUNT(*) FROM flows').fetchone()[0], 0)

    def test_cut_short_listings_already_stored_are_removed(self):
        db = new_db()
        md.ingest_snapshot(db, T0, {LINEN: [(1, 10, 3)] * 2000}, True, 'test')
        with db:
            db.execute("INSERT INTO snapshots VALUES(?, 'ahledger', 1, 7, 7, 1)", (T0 + 540,))
            db.execute('INSERT INTO snapshot_raw VALUES(?, ?)', (T0 + 540, md._pack_raw({LINEN: [(1, 10, 3)] * 7})))
            db.execute('INSERT INTO flows VALUES(?, ?, ?, 1993, 19930, 0, 0, 0, 0)', (T0, T0 + 540, LINEN))
        md.ingest_snapshot(db, T0 + 1500, {LINEN: [(1, 10, 3)] * 1990}, True, 'test')
        self.assertEqual(md.drop_truncated_snapshots(db), [T0 + 540])
        self.assertEqual([r[0] for r in db.execute('SELECT ts FROM snapshots ORDER BY ts')], [T0, T0 + 1500])
        self.assertEqual(db.execute('SELECT COUNT(*) FROM flows').fetchone()[0], 0)
        self.assertEqual(md.latest_snapshot_rows(db)[0], T0 + 1500)
        self.assertEqual(md.drop_truncated_snapshots(db), [])

    def test_robust_price_ignores_one_cheap_unit(self):
        self.assertEqual(md.robust_price({5: 1, 20: 1000}), 20)
        self.assertEqual(md.robust_price({5: 50, 20: 1000}), 5)
        self.assertEqual(md.robust_price({700: 1}), 700)


class SavedFileParsers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_aux_items_use_position_as_id_and_survive_a_hash_in_the_name(self):
        path = self.dir / 'auxForever.lua'
        path.write_text('aux = {\n["items"] = {\nnil,\n"Worn Axe#|cnIQ1:|Hitem:2::::|h[Worn Axe]|h|r#1#2#1#Weapon#Axes#INVTYPE_WEAPON#1#135274#7",\n'
                        'nil,\n"Cog #5#|cnIQ1:|Hitem:4::::|h[Cog #5]|h|r#1#5#1#Misc#Junk##20#1#3",\n},\n}\n', encoding='utf-8')
        items = md.parse_aux_items(path)
        self.assertEqual(items[2]['vendor'], 7)
        self.assertEqual(items[2]['stack'], 1)
        self.assertEqual((items[4]['stack'], items[4]['vendor'], items[4]['quality']), (20, 3, 1))
        self.assertNotIn(1, items)

    def test_ahledger_scans(self):
        path = self.dir / 'AHledger.lua'
        path.write_text('AHledgerDB = {\n["scans"] = {\n{\n["ts"] = 100,\n["region"] = "eu",\n["full"] = true,\n'
                        '["data"] = "2589:20:380:0:2;2589:5:0:40:3;9:1:99999999999999:0:4",\n["realm"] = "R",\n},\n},\n}\n', encoding='utf-8')
        scans = md.parse_ahledger_scans(path)
        self.assertEqual(scans, [(100, {2589: [(20, 380, 2)], 9: [(1, 99999999999999, 4)]})])

    def test_bridge_file_with_megabyte_strings_parses_fast(self):
        rows = ';'.join(f'{i}|20.380.3,5.100.2' for i in range(1, 60000))
        bars = ';'.join(f'{i},1,2,1,2,5,1,1' for i in range(1, 20000))
        path = self.dir / 'ForeverTraderBridge.lua'
        path.write_text('ForeverTraderBridgeDB = {\n["version"] = 1,\n["market"] = "PvP",\n["books"] = {\n},\n'
                        f'["snapshots"] = {{\n{{\n["ts"] = 100,\n["rows"] = 5,\n["data"] = "{rows}",\n}},\n}},\n'
                        f'["bars"] = {{\n{{\n["t"] = 300,\n["d"] = "{bars}",\n}},\n}},\n'
                        '["log"] = {\n"a \\"quoted\\" line",\n},\n}\n', encoding='utf-8')
        start = time.time()
        payload = parse_bridge(path)
        self.assertLess(time.time() - start, 2.0)
        self.assertEqual(payload['snapshots'][0][0], 100)
        self.assertEqual(md.parse_bridge_snapshot(payload['snapshots'][0][1])[7], [(20, 380, 3), (5, 100, 2)])
        self.assertEqual(md.parse_bridge_bars(payload['bars'][0][1])[0], (1, 1, 2, 1, 2, 5, 1, 1))
        self.assertEqual(payload['log'], ['a "quoted" line'])


def view(levels, stack=20, vendor=0, quality=1, sold_per_hour=60.0, hours=2.0, price=None, new_per_hour=0.0, item=LINEN):
    """An item with `hours` of tape at a steady sales rate and a steady price."""
    ref = price or levels[0][0]
    times = [T0 - int(3600 * hours) + i * 900 for i in range(int(hours * 4) + 1)]
    flows = [(times[i], times[i + 1], int(sold_per_hour / 4), int(sold_per_hour / 4) * ref, int(new_per_hour / 4), 0)
             for i in range(len(times) - 1)]
    return quant.ItemView(item, 'Item', stack, vendor, quality, sorted(levels), times, [ref] * len(times), flows)


class Engine(unittest.TestCase):
    def test_below_vendor_is_always_first_and_needs_no_history(self):
        v = quant.ItemView(LINEN, 'Linen', 20, 13, 1, [(10, 40), (12, 25), (15, 90)], [T0], [10], [])
        c = quant.evaluate_item(v, T0, 5000)
        self.assertEqual((c.action, c.now_units, c.now_cost, c.limit), ('VENDOR', 65, 700, 12))

    def test_below_vendor_flips_under_the_minimum_are_not_orders(self):
        # The 28 Nov plan offered a 1g 50s pattern for 3c profit.
        v = quant.ItemView(HATCHET, 'Pattern', 1, 15000, 2, [(14997, 1)], [T0], [14997], [])
        self.assertEqual(quant.evaluate_item(v, T0, 50000).action, 'WATCH')
        v = quant.ItemView(HATCHET, 'Pattern', 1, 15000, 2, [(14000, 1), (14997, 1)], [T0], [14000], [])
        c = quant.evaluate_item(v, T0, 50000)
        self.assertEqual((c.action, c.now_units, c.now_cost, c.limit), ('VENDOR', 1, 14000, 14563))
        self.assertEqual(quant.vendor_limit(13), 12)
        self.assertEqual(quant.vendor_limit(100), 97)

    def test_gray_items_are_left_alone(self):
        v = quant.ItemView(LINEN, 'Junk', 20, 13, 0, [(10, 40)], [T0], [10], [])
        self.assertIsNone(quant.evaluate_item(v, T0, 5000))

    def test_gear_is_vendor_only(self):
        self.assertIsNone(quant.evaluate_item(view([(1000, 1)], stack=1, vendor=100), T0, 5000))

    def test_a_thin_market_is_not_traded(self):
        c = quant.evaluate_item(view([(50, 100)], sold_per_hour=0.5), T0, 5000)
        self.assertEqual(c.action, 'WATCH')

    def test_one_sweep_does_not_set_the_sale_rate(self):
        # 28 Nov: one interval took 746 Devilsaur Leather; the median interval took 10.
        v = view([(50, 100)], sold_per_hour=40, hours=2.5)
        steady = quant.compute_metrics(v, T0).sold_per_hour
        a, b, _, _, new, rel = v.flows[3]
        v.flows[3] = (a, b, 746, 746 * 50, new, rel)
        self.assertAlmostEqual(quant.compute_metrics(v, T0).sold_per_hour, steady, places=6)

    def test_limit_leaves_margin_after_the_cut(self):
        c = quant.evaluate_item(view([(23, 5000)], sold_per_hour=200), T0, 5000)
        self.assertEqual(c.action, 'LIMIT')
        self.assertLess(c.limit, c.ask)
        net = c.target * 0.95 - c.limit
        self.assertGreater(net / c.limit, quant.GRADES['C']['margin'] - 0.05)

    def test_a_price_under_the_limit_is_buy_now_and_sized_to_cash(self):
        c = quant.evaluate_item(view([(10, 50), (23, 5000)], sold_per_hour=200, price=23), T0, 2000)
        self.assertEqual(c.action, 'BUY NOW')
        self.assertLessEqual(c.now_cost, 2000 * quant.GRADES['C']['share'])
        self.assertGreater(c.now_units, 0)
        self.assertEqual(c.grade, 'C')

    def test_supply_outrunning_sales_on_a_falling_price_is_avoided(self):
        v = view([(20, 5000)], sold_per_hour=30, new_per_hour=300, hours=8)
        v.robust = [60 - i for i in range(len(v.robust))]
        c = quant.evaluate_item(v, T0, 5000)
        self.assertEqual(c.action, 'AVOID')

    def test_a_persistent_drop_is_rejected_even_with_ordinary_supply(self):
        v = view([(35, 5), (80, 100)], sold_per_hour=60, hours=4, price=80)
        v.robust[:-2] = [100] * (len(v.robust) - 2)
        self.assertEqual(quant.evaluate_item(v, T0, 5000).action, 'AVOID')

    def test_unrealistic_asks_do_not_set_the_resale_target(self):
        v = view([(10, 4), (100, 1000)], sold_per_hour=120, price=25)
        v.robust = [100] * len(v.times)
        c = quant.evaluate_item(v, T0, 5000)
        self.assertEqual(c.action, 'BUY NOW')
        self.assertLessEqual(c.target, 25)

    def test_old_depth_cannot_fund_a_resale(self):
        v = view([(10, 4), (30, 1000)], sold_per_hour=120, price=30)
        plan = quant.build_plan([v], 5000, 500, T0 + quant.MAX_BOOK_AGE + 1)
        self.assertEqual(quant.plan_items_for_game(plan), {})

    def test_funds_limits_and_deposits_after_deducting_open_stock(self):
        views = [view([(100, 500)], price=100, sold_per_hour=200, item=i) for i in range(5)]
        plan = quant.build_plan(views, 5000, 500, T0, spec=.25, holdings={0: {'cost': 800}})
        orders = quant.plan_items_for_game(plan)
        self.assertTrue(orders)
        self.assertNotIn(0, orders)
        self.assertLessEqual(sum((o['l'] + o['d']) * o['q'] for o in orders.values()), 525)

    def test_deposit_matches_the_game_for_the_post_duration(self):
        # 20 Runecloth (vendor 400c) quoted in game on 28 Nov 2026 by CalculateCommodityDeposit.
        self.assertEqual([20 * quant.deposit_per_unit(400, h) for h in (2, 8, 24)], [400, 1600, 4800])
        lua = (Path(__file__).parents[1] / 'wow_addon/ForeverTraderBridge/Trading.lua').read_text(encoding='utf-8')
        duration = int(re.search(r'local POST_DURATION = (\d)', lua).group(1))
        self.assertEqual({1: 2, 2: 8, 3: 24}[duration], quant.LISTING_HOURS)
        self.assertEqual(quant.deposit_per_unit(400), 80)

    def test_evidence_grades(self):
        long_tape = view([(23, 5000)], sold_per_hour=200, hours=30)
        self.assertEqual(quant.evaluate_item(long_tape, T0, 5000).grade, 'B')
        longer = view([(23, 5000)], sold_per_hour=200, hours=80)
        self.assertEqual(quant.evaluate_item(longer, T0, 5000).grade, 'B')
        self.assertEqual(quant.evaluate_item(longer, T0, 5000, calls_scored=6, hit_rate=0.7).grade, 'A')
        self.assertEqual(quant.evaluate_item(longer, T0, 5000, calls_scored=6, hit_rate=0.3).grade, 'B')

    def test_more_evidence_allows_a_thinner_margin(self):
        short = quant.evaluate_item(view([(100, 5000)], sold_per_hour=200, hours=2), T0, 50000)
        long = quant.evaluate_item(view([(100, 5000)], sold_per_hour=200, hours=30), T0, 50000)
        self.assertGreater(long.limit, short.limit)

    def test_allocation_never_spends_more_than_free_cash(self):
        calls = []
        for item in range(5):
            c = quant.evaluate_item(view([(10, 500), (23, 5000)], sold_per_hour=2000, price=23, item=item), T0, 2000)
            calls.append(c)
        calls = quant.allocate(calls, 2000)
        self.assertLessEqual(sum(c.now_cost for c in calls if c.action == 'BUY NOW'), 2000)


class CallScoring(unittest.TestCase):
    CALL = {'item_id': LINEN, 'ts': T0, 'limit': 17, 'target': 23}

    def score(self, series, now=T0 + 5 * quant.DAY):
        return quant.evaluate_calls([self.CALL], {LINEN: series}, now)['total']

    def test_a_limit_never_touched_is_unfilled_not_lost(self):
        total = self.score([(T0 + 100, 20), (T0 + 200, 21)])
        self.assertEqual((total['filled'], total['won'], total['lost']), (0, 0, 0))
        self.assertIsNone(total['hit_rate'])

    def test_filled_then_recovered_is_a_win(self):
        total = self.score([(T0 + 100, 17), (T0 + 5000, 24)])
        self.assertEqual((total['filled'], total['won'], total['lost']), (1, 1, 0))
        self.assertEqual(total['net_per_unit'], 21 - 17)
        self.assertEqual(total['hit_rate'], 1.0)

    def test_filled_and_never_recovering_is_a_loss_at_the_last_price(self):
        total = self.score([(T0 + 100, 17), (T0 + 5000, 15)])
        self.assertEqual(total['lost'], 1)
        self.assertEqual(total['net_per_unit'], 14 - 17)

    def test_not_yet_decided_stays_open(self):
        total = self.score([(T0 + 100, 17), (T0 + 200, 18)], now=T0 + 3600)
        self.assertEqual((total['won'], total['lost'], total['open']), (0, 0, 1))


class AnalystNotes(unittest.TestCase):
    def setUp(self):
        self.call = quant.Call(LINEN, 'Linen', 'BUY NOW', 15, 17, 23, 23, 40, 30, 450, .2, 1, 1, .9, 60, 5000, 'C', 'base')

    def test_avoid_removes_an_order(self):
        quant.apply_notes([self.call], {'items': {str(LINEN): {'action': 'avoid', 'reason': 'guild is dumping'}}})
        self.assertEqual(self.call.action, 'AVOID')
        self.assertIn('guild is dumping', self.call.why)

    def test_a_cap_tightens_the_limit(self):
        quant.apply_notes([self.call], {'items': {str(LINEN): {'max_limit': 12}}})
        self.assertEqual((self.call.limit, self.call.action), (12, 'LIMIT'))

    def test_notes_can_never_raise_a_limit_or_size(self):
        quant.apply_notes([self.call], {'items': {str(LINEN): {'max_limit': 99, 'max_units': 9999}}})
        self.assertEqual((self.call.limit, self.call.max_units), (17, 40))

    def test_nonsense_is_ignored(self):
        quant.apply_notes([self.call], {'items': {str(LINEN): 'buy everything'}})
        self.assertEqual(self.call.action, 'BUY NOW')


class FullPass(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.db = new_db()
        md.ingest_snapshot(self.db, T0, {LINEN: [(20, 460, 3)] * 300}, True, 'test')
        md.ingest_snapshot(self.db, T0 + 900, {LINEN: [(20, 460, 3)] * 250}, True, 'test')
        md.ingest_snapshot(self.db, T0 + 1800, {LINEN: [(20, 460, 3)] * 200}, True, 'test')

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def run_it(self, **kw):
        return strategy.run_analysis(self.db, self.dir, 5000, 500, 0.25, now=T0 + 1800, **kw)

    def test_no_listing_means_no_plan(self):
        db = new_db()
        self.addCleanup(db.close)
        self.assertIsNone(strategy.run_analysis(db, self.dir, 5000, 500, now=T0))

    def test_report_and_plan_are_written(self):
        result = self.run_it()
        self.assertEqual(result['rev'], 1)
        report = (self.dir / 'analysis' / 'strategy_report.md').read_text(encoding='utf-8')
        self.assertIn('Linen Cloth', report)
        plan = json.loads((self.dir / 'analysis' / 'plan.json').read_text(encoding='utf-8'))
        self.assertEqual(plan['calls'][0]['item_id'], LINEN)

    def test_report_tracks_our_resale_posts(self):
        self.assertIn('No resale posts yet', self.run_it()['report'])
        self.db.execute('CREATE TABLE automatic_events (uid TEXT PRIMARY KEY, character TEXT, time INTEGER, kind TEXT, '
                        'item_id TEXT, qty INTEGER, total INTEGER, status TEXT, note TEXT)')
        self.db.executemany("INSERT INTO automatic_events VALUES(?,'A-R',?,?,?,?,?,'confirmed','')",
                            [('1', T0, 'AH_POST', str(LINEN), 4, 100), ('2', T0 + 60, 'AH_SELL', str(LINEN), 3, 71)])
        report = self.run_it()['report']
        self.assertIn('4 units posted across 1 items: 3 sold, 0 came back, 1 still listed', report)
        self.assertIn('| Linen Cloth | 4 | 3 | 0 | 1 | 100c | 71c |', report)

    def test_herbs_get_an_exit_without_being_held(self):
        self.assertNotIn('[2589]={p=', strategy.render_plan_lua(self.run_it()['plan'], 1, 0.25))
        self.db.execute("UPDATE items SET subclass='Herb' WHERE item_id=?", (LINEN,))
        result = self.run_it()
        [herb] = result['plan']['mail_exits']
        self.assertEqual(herb['item_id'], LINEN)
        self.assertGreater(herb['post_units'], 0)
        self.assertIn(f'[2589]={{p={herb["target"]},q={herb["post_units"]}}}', strategy.render_plan_lua(result['plan'], 1, 0.25))
        self.assertIn('| Linen Cloth |', result['report'].split('## Exits for mailed herbs')[1])
        self.db.execute("UPDATE items SET subclass='Metal & Stone' WHERE item_id=?", (LINEN,))
        self.assertEqual([h['item_id'] for h in self.run_it()['plan']['mail_exits']], [LINEN])

    def test_an_unchanged_plan_keeps_its_revision(self):
        self.assertEqual(self.run_it()['rev'], 1)
        self.assertEqual(self.run_it()['rev'], 1)

    def test_plan_slots_are_written_for_the_game(self):
        addons = self.dir / 'AddOns'
        addons.mkdir()
        result = self.run_it(addons_root=addons)
        self.assertEqual(result['slots_written'], strategy.PLAN_SLOTS)
        toc = (addons / 'FTPlan24' / 'FTPlan24.toc').read_text(encoding='utf-8')
        self.assertIn('## LoadOnDemand: 1', toc)
        self.assertIn(f'## Interface: {strategy.INTERFACE_VERSION}', toc)
        self.assertTrue((addons / 'FTPlan01' / 'Plan.lua').read_text(encoding='utf-8').startswith('ForeverTrader_ReceivePlan({rev=1,'))

    def test_notes_apply_until_they_expire(self):
        folder = self.dir / 'analyst'
        folder.mkdir()
        path = strategy.notes_path(self.dir)
        path.write_text(json.dumps({'summary': 'hold linen', 'expires_at': T0 + 3600,
                                    'items': {str(LINEN): {'action': 'avoid', 'reason': 'test'}}}), encoding='utf-8')
        result = self.run_it()
        self.assertTrue(result['notes_active'])
        self.assertEqual(result['plan']['notes_summary'], 'hold linen')
        self.assertEqual([c.action for c in result['plan']['calls'] if c.item_id == LINEN], ['AVOID'])
        path.write_text(json.dumps({'expires_at': T0, 'items': {str(LINEN): {'action': 'avoid'}}}), encoding='utf-8')
        self.assertFalse(self.run_it()['notes_active'])

    def test_a_broken_notes_file_changes_nothing(self):
        folder = self.dir / 'analyst'
        folder.mkdir()
        strategy.notes_path(self.dir).write_text('{ not json', encoding='utf-8')
        self.assertFalse(self.run_it()['notes_active'])

    def test_quiet_listings_count_towards_time_observed(self):
        md.ingest_snapshot(self.db, T0 + 2700, {LINEN: [(20, 460, 3)] * 200}, True, 'test')
        v = strategy.load_views(self.db, T0 + 2700)[0]
        self.assertIn((T0 + 1800, T0 + 2700, 0, 0, 0, 0), v.flows)
        self.assertEqual(quant.compute_metrics(v, T0 + 2700).flow_hours, .75)

    def test_resale_exit_and_actual_profit_use_the_same_journal(self):
        with MarketStore(self.dir) as store:
            store.log_trade('BUY', LINEN, 3, 17)
            positions, pnl = strategy.resale_positions(store.db)
            self.assertEqual((positions[LINEN]['units'], positions[LINEN]['cost'], pnl), (3, 51, 0))
            v = view([(23, 1000)], vendor=13, sold_per_hour=60)
            metrics = {LINEN: quant.compute_metrics(v, T0)}
            exits = strategy.position_exits(positions, [v], metrics, T0)
            self.assertEqual((exits[0]['action'], exits[0]['target'], exits[0]['post_units']), ('LIST', 22, 3))
            store.log_trade('SELL', LINEN, 2, 23, fee=1)
            positions, pnl = strategy.resale_positions(store.db)
            self.assertEqual((positions[LINEN]['units'], positions[LINEN]['cost'], pnl), (1, 17, 9))


class Exports(unittest.TestCase):
    def test_export_holds_the_report_and_old_zips_are_pruned(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            with MarketStore(data) as store:
                strategy.ensure_schema(store.db)
                md.ingest_items(store.db, {LINEN: dict(name='Linen Cloth', quality=1, level=5, **{'class': 'T'}, subclass='C', stack=20, vendor=13)})
                md.ingest_snapshot(store.db, T0, {LINEN: [(20, 460, 3)] * 5}, True, 'test')
                md.ingest_snapshot(store.db, T0 + 900, {LINEN: [(20, 460, 3)] * 4}, True, 'test')
                strategy.run_analysis(store.db, data, 5000, 500, now=T0 + 900)
                path = write_export(store, data, {'frames': 5}, now=T0)
                with zipfile.ZipFile(path) as z:
                    names = set(z.namelist())
                    summary = json.loads(z.read('summary.json'))
                self.assertLessEqual({'strategy_report.md', 'plan.json', 'flows_recent.csv', 'latest_listing.csv', 'bars_24h.csv', 'summary.json'}, names)
                self.assertEqual(summary['link'], {'frames': 5})
                self.assertFalse(list((data / 'exports').glob('*.tmp')))
                self.assertEqual(json.loads((data / 'exports' / 'latest.json').read_text())['file'], path.name)
                for i in range(45):
                    write_export(store, data, now=T0 + i + 1)
                self.assertEqual(len(list((data / 'exports').glob('forever-market-*.zip'))), 40)


if __name__ == '__main__':
    unittest.main()
