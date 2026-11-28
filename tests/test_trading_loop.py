import tempfile
import unittest
from pathlib import Path

from tests.wow_sim import HAVE_LUA, WowSim
from trader.bridge import parse_live_receipt
from trader.market import MarketStore


class InvoiceAccounting(unittest.TestCase):
    def test_exact_invoice_net_survives_reimport_and_inventory_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp, MarketStore(Path(tmp)) as store:
            def receipt(seq, ts, kind, qty, total):
                line = f'FTREC1|{seq}|{ts}|Trader-Realm|{kind}|123|{qty}|{total}|confirmed'
                return parse_live_receipt(line)

            ts = 1795870000
            rows = [receipt(1, ts, 'AH_BUY', 20, 500),
                    receipt(2, ts+1, 'AH_BUY', 3, 60),
                    receipt(3, ts+2, 'AH_SELL', 3, 82)]
            store.set_pref('flat_inventory_at', str(ts))
            for _ in range(2):
                store.ingest_activity({'activity': rows})
            ledger = store.ledger()
            self.assertEqual((ledger['ah_realized'], ledger['holdings_qty'], ledger['sales_net']), (22, 0, 82))


class ResaleCalibration(unittest.TestCase):
    def test_posts_are_matched_to_later_sales_and_returns(self):
        from trader import marketdata as md, strategy
        with tempfile.TemporaryDirectory() as tmp, MarketStore(Path(tmp)) as store:
            strategy.ensure_schema(store.db)
            md.ingest_items(store.db, {123: dict(name='Cloth', quality=1, level=5, **{'class': 'Trade Goods'},
                                                 subclass='Cloth', stack=20, vendor=10)})
            ts = 1795870000
            rows = [parse_live_receipt(f'FTREC1|{i}|{ts+i}|Trader-Realm|{kind}|123|{qty}|{total}|confirmed')
                    for i, (kind, qty, total) in enumerate([('AH_SELL', 2, 190), ('AH_POST', 5, 500), ('AH_SELL', 2, 190),
                                                            ('AH_RETURN', 1, 100), ('AH_DEPOSIT_LOST', 1, 2)], 1)]
            store.ingest_activity({'activity': rows})
            [row] = strategy.resale_calibration(store.db)
            self.assertEqual((row['posted'], row['sold'], row['returned'], row['pending'], row['proceeds'], row['deposits_lost']),
                             (5, 2, 1, 2, 190, 2))
            self.assertEqual(store.ledger()['holdings_qty'], 0)

    def test_cash_is_the_trading_characters_even_after_another_logs_in(self):
        with tempfile.TemporaryDirectory() as tmp, MarketStore(Path(tmp)) as store:
            ts = 1795870000
            store.ingest_activity({'activity': [parse_live_receipt(f'FTREC1|1|{ts}|Wut-Bank|AH_BUY|123|1|50|confirmed'),
                                                parse_live_receipt(f'FTREC1|2|{ts+5}|Unknown|AH_BUY|123|1|50|confirmed')],
                                   'wallets': [dict(character='Wut-Bank', copper=626949, ts=ts),
                                               dict(character='Wut-The', copper=204030, ts=ts + 60)]})
            self.assertEqual(store.latest_wallet()[:2], ('Wut-Bank', 626949))

    def test_mailed_in_herbs_cost_nothing_so_their_sales_are_all_profit(self):
        from trader import strategy
        with tempfile.TemporaryDirectory() as tmp, MarketStore(Path(tmp)) as store:
            strategy.ensure_schema(store.db)
            ts = 1795870000
            store.ingest_activity({'activity': [parse_live_receipt(f'FTREC1|1|{ts}|Trader-Realm|MAIL_IN|456|40|0|confirmed'),
                                                parse_live_receipt(f'FTREC1|2|{ts+9}|Trader-Realm|AH_SELL|456|25|1188|confirmed')]})
            ledger = store.ledger()
            self.assertEqual((ledger['realized'], ledger['holdings_qty'], ledger['holding_cost']), (1188, 15, 0))
            self.assertEqual(strategy.resale_positions(store.db)[0], {})
            with self.assertRaises(ValueError):
                parse_live_receipt(f'FTREC1|3|{ts}|Trader-Realm|AH_BUY|456|1|0|confirmed')


@unittest.skipUnless(HAVE_LUA, 'needs lupa')
class TradingLoop(unittest.TestCase):
    def setUp(self):
        self.sim = WowSim()
        self.sim.set_items({123: dict(name='Cloth', vendor=10, stack=20, quality=1)})
        self.sim.lua.execute("""
            inbox, bagqty, posts, vendorCalls = {}, 0, 0, 0
            AUCTION_EXPIRED_MAIL_SUBJECT='Auction expired: %s'
            local itemInfo=C_Item.GetItemInfo
            C_Item.GetItemInfo=function(key) return itemInfo(key=='Cloth' and 123 or key) end
            function GetInboxNumItems() return #inbox end
            function GetInboxHeaderInfo(i)
                local m=inbox[i]
                return nil,nil,nil,m.subject or 'Auction',m.money or 0,m.cod or 0,20,m.item and 1 or nil
            end
            function GetInboxInvoiceInfo(i)
                local m=inbox[i]
                return m.kind,'Cloth',nil,m.gross,nil,m.dep,m.cut,nil,nil,nil,m.n
            end
            function GetInboxItem(i) return 'Cloth',123,nil,inbox[i].n end
            function GetInboxItemLink() return 'item:123' end
            function TakeInboxItem(i) bagqty=bagqty+table.remove(inbox,i).n end
            function TakeInboxMoney(i) __money=__money+table.remove(inbox,i).money end
            C_Container.GetContainerNumSlots=function(bag) return bag==0 and 1 or 0 end
            C_Container.GetContainerItemInfo=function()
                if bagqty>0 then return {itemID=123,stackCount=bagqty,hyperlink='item:123'} end
            end
            C_Container.UseContainerItem=function()
                vendorCalls=vendorCalls+1
                __money=__money+10*bagqty
                bagqty=0
            end
            ItemLocation={CreateFromBagAndSlot=function() return {} end}
            C_AuctionHouse.CalculateCommodityDeposit=function() return 1 end
            C_AuctionHouse.PostCommodity=function(loc,duration,n,price)
                assert(__hardware and duration==2 and price==100 and n==3)
                posts=posts+1
                bagqty=bagqty-n
                __money=__money-1
                __fire('AUCTION_HOUSE_AUCTION_CREATED')
                return false
            end
        """)
        self.ns = self.sim.load_bridge()
        self.sim.login()

    def collect(self, contents):
        # The Forever client sends MAIL_SHOW but never MAIL_CLOSED (seen live, 28 Nov 2026).
        self.sim.lua.execute('inbox=' + contents)
        self.sim.g['__fire']('MAIL_SHOW')
        self.sim.run(4)

    def purchase(self, route, price):
        deal=self.sim.lua.table(item_id=123, deal_reason=route, commodity=True)
        self.ns.RememberOffer(deal, 3, price)
        self.ns.RecordTradeReceipt('AH_BUY',123,3,price,'confirmed','test purchase')
        self.collect("{{kind='buyer',item=true,n=3,gross=%d}}" % price)

    def test_purchase_post_and_two_identical_sale_mails(self):
        self.purchase('plan', 150)
        self.assertEqual(self.sim.g['bagqty'],3)
        self.sim.lua.execute("""
            ForeverTrader_ReceivePlan({rev=2,ts=GetServerTime(),expires=GetServerTime()+900,
                setup=1,items={},exits={[123]={p=100,q=3}}})
            __fire('AUCTION_HOUSE_SHOW')
        """)
        self.sim.run(1)
        self.assertEqual(self.sim.g['posts'],0)
        self.sim.lua.execute("__press(function() ForeverTraderPostButton:Click() end)")
        self.sim.run(2)
        self.assertEqual(self.sim.g['posts'],1)
        self.sim.g['__fire']('AUCTION_HOUSE_CLOSED')
        self.collect("{{kind='seller',n=1,gross=100,money=96,dep=1,cut=5},"
                     "{kind='seller',n=1,gross=100,money=96,dep=1,cut=5},"
                     "{kind='seller',n=1,gross=100,money=96,dep=1,cut=5,cod=99},"
                     "{kind='personal',money=96}}")
        activity=self.sim.g['ForeverTraderBridgeDB'].activity
        self.assertEqual([(r.qty,r.total) for r in activity.values() if r.kind=='AH_SELL'],[(1,95),(1,95)])
        self.assertEqual([(r.qty,r.total) for r in activity.values() if r.kind=='AH_POST'],[(3,300)])
        self.assertEqual(len(self.sim.g['inbox']),2)

    def test_post_warning_requires_another_click_and_rechecks_the_slot(self):
        self.purchase('plan',150)
        self.sim.lua.execute("""
            C_AuctionHouse.ConfirmPostCommodity=C_AuctionHouse.PostCommodity
            C_AuctionHouse.PostCommodity=function() assert(__hardware); return true end
            ForeverTrader_ReceivePlan({rev=2,ts=GetServerTime(),expires=GetServerTime()+900,
                items={},exits={[123]={p=100,q=3}}})
            __fire('AUCTION_HOUSE_SHOW')
        """)
        self.sim.run(1)
        click="__press(function() ForeverTraderPostButton:Click() end)"
        self.sim.lua.execute(click)
        self.sim.run(1)
        self.assertEqual(self.sim.g['posts'],0)
        self.sim.lua.execute("bagqty=0")
        self.sim.lua.execute(click)
        self.assertEqual(self.sim.g['posts'],0)
        self.sim.lua.execute("bagqty=3")
        self.sim.lua.execute(click)
        self.sim.run(1)
        self.assertEqual(self.sim.g['posts'],1)

    def test_expired_post_restores_stock_and_records_matched_deposit(self):
        self.purchase('plan', 150)
        self.sim.lua.execute("""
            ForeverTrader_ReceivePlan({rev=2,ts=GetServerTime(),expires=GetServerTime()+900,
                items={},exits={[123]={p=100,q=3}}})
            __fire('AUCTION_HOUSE_SHOW')
        """)
        self.sim.run(1)
        self.sim.lua.execute("__press(function() ForeverTraderPostButton:Click() end)")
        self.sim.run(1)
        self.sim.g['__fire']('AUCTION_HOUSE_CLOSED')
        self.collect("{{subject='Auction expired: Cloth',item=true,n=3}}")
        stock=self.sim.g['ForeverTraderBridgeDB'].trading['Tester-SimRealm']
        self.assertEqual((stock.lots[1].n, stock.lots[1].listed), (3,0))
        activity=self.sim.g['ForeverTraderBridgeDB'].activity
        self.assertEqual([r.total for r in activity.values() if r.kind=='AH_DEPOSIT_LOST'], [1])
        self.assertEqual([(r.qty,r.total) for r in activity.values() if r.kind=='AH_RETURN'], [(3,300)])

    def test_merchant_sells_only_a_covered_stack(self):
        self.purchase('vendor', 18)
        self.sim.lua.execute("bagqty=4; __fire('MERCHANT_SHOW')")
        self.sim.run(2)
        self.assertEqual(self.sim.g['vendorCalls'],0)
        self.sim.lua.execute('bagqty=3')
        self.sim.run(2)
        self.assertEqual((self.sim.g['vendorCalls'], self.sim.g['bagqty']), (1,0))

    def log(self):
        return '\n'.join(self.sim.g['ForeverTraderBridgeDB'].log.values())

    def test_merchant_sells_after_a_mailbox_visit_that_never_reported_closing(self):
        self.purchase('vendor', 18)
        self.sim.g['__fire']('MERCHANT_SHOW')
        self.sim.run(2)
        self.assertEqual((self.sim.g['vendorCalls'], self.sim.g['bagqty']), (1, 0))
        self.assertIn('vendor: sold Cloth x3 for 30c', self.log())

    def test_the_interaction_manager_or_a_hidden_mail_window_ends_the_visit(self):
        self.sim.g['__fire']('MAIL_SHOW')
        self.sim.g['__fire']('PLAYER_INTERACTION_MANAGER_FRAME_HIDE', 'MailInfo')
        self.sim.lua.execute("inbox={{kind='seller',n=1,gross=100,money=96,dep=1,cut=5}}")
        self.sim.run(2)
        self.assertEqual(len(self.sim.g['inbox']), 1)
        self.sim.lua.execute("MailFrame={IsShown=function() return false end}")
        self.sim.g['__fire']('MAIL_SHOW')
        self.sim.run(0.6)
        self.assertEqual(len(self.sim.g['inbox']), 0)
        self.sim.lua.execute("inbox={{kind='seller',n=1,gross=100,money=96,dep=1,cut=5}}")
        self.sim.run(4)
        self.assertEqual(len(self.sim.g['inbox']), 1)

    def test_full_bags_leave_item_mail_but_still_collect_gold(self):
        self.sim.lua.execute("C_Container.GetContainerNumFreeSlots=function() return 0, 0 end; bagqty=20")
        self.collect("{{kind='buyer',item=true,n=3,gross=18},{kind='seller',n=1,gross=100,money=96,dep=1,cut=5}}")
        self.assertEqual([m.kind for m in self.sim.g['inbox'].values()], ['buyer'])
        self.assertIn('mail: bags full, 1 auction mail(s) left', self.log())

    def test_a_refused_take_is_logged_and_pauses_pickup(self):
        self.sim.lua.execute("function TakeInboxItem() __fire('MAIL_FAILED') end")
        self.collect("{{kind='buyer',item=true,n=3,gross=18}}")
        self.assertIn('mail pickup paused: the game refused Cloth x3', self.log())
        self.assertEqual(len(self.sim.g['inbox']), 1)

    def test_purchases_merged_into_one_stack_sell_together(self):
        self.purchase('vendor', 18)
        self.purchase('vendor', 18)
        self.assertEqual(self.sim.g['bagqty'], 6)
        self.sim.g['__fire']('MERCHANT_SHOW')
        self.sim.run(2)
        self.assertEqual((self.sim.g['vendorCalls'], self.sim.g['bagqty']), (1, 0))
        self.assertIn('vendor: sold Cloth x6 for 60c', self.log())
        self.assertEqual(list(self.ns.TradingStatus().values()), ['no managed stock on this character'])

    def test_gear_sells_when_its_bag_link_differs_from_the_mail_link(self):
        # Live: mail and bag links for the same leggings were not equal strings.
        self.sim.lua.execute("""
            function GetInboxItemLink() return '|cff1eff00|Hitem:123::::::::1:::::|h[Cloth]|h|r' end
            local info=C_Container.GetContainerItemInfo
            C_Container.GetContainerItemInfo=function(...)
                local i=info(...)
                if i then i.hyperlink='|cff1eff00|Hitem:123::::::::1::::::::|h[]|h|r' end
                return i
            end
        """)
        deal=self.sim.lua.table(item_id=123, deal_reason='vendor', commodity=False)
        self.ns.RememberOffer(deal, 3, 18)
        self.ns.RecordTradeReceipt('AH_BUY',123,3,18,'confirmed','test purchase')
        self.collect("{{kind='buyer',item=true,n=3,gross=18}}")
        self.sim.g['__fire']('MERCHANT_SHOW')
        self.sim.run(2)
        self.assertEqual((self.sim.g['vendorCalls'], self.sim.g['bagqty']), (1, 0))

    def test_a_lot_the_merchant_cannot_find_is_logged_once(self):
        self.purchase('vendor', 18)
        self.sim.lua.execute("bagqty=5")
        self.sim.g['__fire']('MERCHANT_SHOW')
        self.sim.run(3)
        self.assertEqual(self.log().count('vendor: Cloth x3 not found whole in bags'), 1)

    def test_mailed_herbs_become_stock_for_the_post_button(self):
        self.sim.set_items({456: dict(name='Peacebloom', vendor=10, stack=20, quality=1, sub='Herb', classID=7, subclassID=9),
                            789: dict(name='Copper Ore', vendor=5, stack=20, quality=1, sub='Metal & Stone', classID=7, subclassID=7)})
        self.sim.lua.execute("""
            herbs, posted = 0, nil
            mail={{sender='Main', items={{id=123,n=2},{id=456,n=20},{id=456,n=20},{id=789,n=5}}}}
            function GetInboxNumItems() return #mail end
            function GetInboxHeaderInfo(i) return nil,nil,mail[i].sender,'herbs',0,0,30,1,false,false,false,true end
            function GetInboxInvoiceInfo() return nil end
            function GetInboxItem(i,a) local it=mail[i].items[a]; if it and it.n>0 then return 'x',it.id,nil,it.n end end
            ore=0
            function TakeInboxItem(i,a) local it=mail[i].items[a]; if it.id==456 then herbs=herbs+it.n elseif it.id==789 then ore=ore+it.n end; it.n=0 end
            C_Container.GetContainerNumSlots=function(bag) return bag==0 and 3 or 0 end
            C_Container.GetContainerItemInfo=function(bag,slot)
                if slot==1 and bagqty>0 then return {itemID=123,stackCount=bagqty,hyperlink='item:123'} end
                if slot==2 and herbs>0 then return {itemID=456,stackCount=herbs,hyperlink='item:456'} end
                if slot==3 and ore>0 then return {itemID=789,stackCount=ore,hyperlink='item:789'} end
            end
        """)
        self.sim.g['__fire']('MAIL_SHOW')
        self.sim.run(4)
        self.assertEqual((self.sim.g['herbs'], self.sim.lua.eval('mail[1].items[1].n')), (40, 2))
        lots = self.sim.g['ForeverTraderBridgeDB'].trading['Tester-SimRealm'].lots
        self.assertEqual([(l.id, l.n, l.route, l.cost) for l in lots.values()], [(456, 40, 'resale', 0), (789, 5, 'resale', 0)])
        activity = self.sim.g['ForeverTraderBridgeDB'].activity
        self.assertEqual([(r.item_id, r.qty, r.total) for r in activity.values() if r.kind == 'MAIL_IN'], [(456, 20, 0), (456, 20, 0), (789, 5, 0)])
        self.assertIn('mail: Peacebloom x20 from Main in bags, next step AH post', self.log())
        self.sim.lua.execute("""
            C_AuctionHouse.PostCommodity=function(loc,duration,n,price)
                assert(__hardware and duration==2)
                posted={n=n,price=price}; herbs=herbs-n
                __fire('AUCTION_HOUSE_AUCTION_CREATED')
                return false
            end
            ForeverTrader_ReceivePlan({rev=2,ts=GetServerTime(),expires=GetServerTime()+900,items={},exits={[456]={p=50,q=25}}})
            __fire('AUCTION_HOUSE_SHOW')
        """)
        self.sim.run(1)
        self.sim.lua.execute("__press(function() ForeverTraderPostButton:Click() end)")
        self.sim.run(2)
        self.assertEqual((self.sim.lua.eval('posted.n'), self.sim.lua.eval('posted.price')), (25, 50))
        self.assertEqual([(r.qty, r.total) for r in activity.values() if r.kind == 'AH_POST'], [(25, 1250)])
        # Ore has no exit in this plan: the AH visit says so instead of showing nothing.
        self.sim.g['__fire']('AUCTION_HOUSE_CLOSED')
        self.sim.g['__fire']('AUCTION_HOUSE_SHOW')
        self.sim.run(7)
        self.assertIn('post: Copper Ore x5: no AH exit in plan rev 2', self.log())
        self.assertIn("Peacebloom x15: this plan's quantity is already listed", list(self.ns.PostStatus().values()))

    def forever_character(self, guid):
        # Forever: "Wut Bank" and "Wut The" both report UnitName "Wut" and a blank realm, always
        # (seen live 28 Nov 2026). Only the GUID tells them apart.
        self.sim.lua.execute(f"""
            function UnitName() return 'Wut' end
            function GetRealmName() return '' end
            function UnitGUID() return 'Player-6938-{guid}' end
            __fire('PLAYER_LOGIN')
            __fire('PLAYER_ENTERING_WORLD')
        """)

    def test_two_characters_named_wut_keep_separate_wallets_and_stock(self):
        db = self.sim.g['ForeverTraderBridgeDB']
        self.sim.lua.execute("ForeverTraderBridgeDB.wallets, ForeverTraderBridgeDB.trading = {}, {}; __money=6000")
        self.forever_character('009FEDFF')
        self.purchase('vendor', 18)
        self.sim.lua.execute("__money=2000")
        self.forever_character('00AAAAAA')
        self.sim.g['__fire']('PLAYER_MONEY')
        self.assertEqual({k: w.copper for k, w in db.wallets.items()}, {'Wut-6938-009FEDFF': 6000, 'Wut-6938-00AAAAAA': 2000})
        self.assertEqual(sorted(db.trading.keys()), ['Wut-6938-009FEDFF'])
        self.assertEqual(list(self.ns.TradingStatus().values()), ['no managed stock on this character'])
        receipts = [r.character for r in db.activity.values()]
        self.assertEqual(set(receipts), {'Wut-6938-009FEDFF'})

    def test_the_trader_takes_over_old_shared_stock_and_untracked_gathered_goods(self):
        self.sim.set_items({456: dict(name='Peacebloom', vendor=10, stack=20, quality=1, sub='Herb', classID=7, subclassID=9)})
        self.sim.lua.execute("""
            ForeverTraderBridgeDB.trading={['Wut-']={waiting={},lots={{id=123,n=3,route='vendor',cost=18,units=3,listed=0}}}}
            herbs, bagqty = 13, 3
            C_Container.GetContainerNumSlots=function(bag) return bag==0 and 2 or 0 end
            C_Container.GetContainerItemInfo=function(bag,slot)
                if slot==1 and bagqty>0 then return {itemID=123,stackCount=bagqty,hyperlink='item:123'} end
                if slot==2 and herbs>0 then return {itemID=456,stackCount=herbs,hyperlink='item:456'} end
            end
        """)
        self.forever_character('009FEDFF')
        self.sim.g['__fire']('AUCTION_HOUSE_SHOW')
        trading = self.sim.g['ForeverTraderBridgeDB'].trading
        self.assertEqual(list(trading.keys()), ['Wut-6938-009FEDFF'])
        lots = trading['Wut-6938-009FEDFF'].lots
        self.assertEqual([(l.id, l.n, l.route) for l in lots.values()], [(123, 3, 'vendor'), (456, 13, 'resale')])
        self.sim.g['__fire']('AUCTION_HOUSE_CLOSED')
        self.sim.g['__fire']('AUCTION_HOUSE_SHOW')
        self.assertEqual(len(lots), 2)  # adopted once, not again on the next visit
        activity = self.sim.g['ForeverTraderBridgeDB'].activity
        self.assertEqual([(r.item_id, r.qty) for r in activity.values() if r.kind == 'MAIL_IN'], [(456, 13)])

    def test_purchases_from_while_stock_was_not_saved_are_restored(self):
        self.sim.set_items({777: dict(name='Pouch', vendor=300, stack=1, quality=1)})
        self.sim.lua.execute("""
            ForeverTraderBridgeDB.activity={
                {uid='1',character='Unknown',kind='AH_BUY',status='confirmed',item_id=123,qty=3,total=18,ts=GetServerTime()},
                {uid='2',character='Unknown',kind='AH_BUY',status='confirmed',item_id=777,qty=1,total=250,ts=GetServerTime()},
                {uid='3',character='Unknown',kind='AH_BUY',status='confirmed',item_id=123,qty=2,total=40,ts=GetServerTime()}}
            bagqty=3
        """)
        self.sim.lua.execute("bagqty=0")
        self.forever_character('00AAAAAA')  # the main holds none of it: takes nothing
        self.sim.g['__fire']('AUCTION_HOUSE_SHOW')
        main = self.sim.g['ForeverTraderBridgeDB'].trading['Wut-6938-00AAAAAA']
        self.assertEqual((len(main.lots), len(main.waiting)), (0, 0))
        self.sim.lua.execute("bagqty=3")
        self.forever_character('009FEDFF')
        self.sim.g['__fire']('AUCTION_HOUSE_SHOW')
        self.sim.g['__fire']('AUCTION_HOUSE_SHOW')
        s = self.sim.g['ForeverTraderBridgeDB'].trading['Wut-6938-009FEDFF']
        self.assertEqual([(l.id, l.n, l.route) for l in s.lots.values()], [(123, 3, 'vendor')])
        self.assertEqual([(o.id, o.n, o.route, o.commodity) for o in s.waiting.values()],
                         [(777, 1, 'vendor', False), (123, 2, 'resale', True)])
        self.collect("{{kind='buyer',item=true,n=2,gross=40}}")
        self.assertEqual([(l.id, l.n, l.route) for l in s.lots.values()], [(123, 3, 'vendor'), (123, 2, 'resale')])

    def test_a_post_counts_as_listed_without_the_created_event(self):
        self.purchase('plan', 150)
        self.sim.lua.execute("""
            local post=C_AuctionHouse.PostCommodity
            C_AuctionHouse.PostCommodity=function(...)
                local fire=__fire
                __fire=function(e, ...) if e~='AUCTION_HOUSE_AUCTION_CREATED' then return fire(e, ...) end end
                local r=post(...)
                __fire=fire
                return r
            end
            ForeverTrader_ReceivePlan({rev=2,ts=GetServerTime(),expires=GetServerTime()+900,items={},exits={[123]={p=100,q=3}}})
            __fire('AUCTION_HOUSE_SHOW')
        """)
        self.sim.run(1)
        self.sim.lua.execute("__press(function() ForeverTraderPostButton:Click() end)")
        self.sim.run(2)
        self.assertIn('post: listed Cloth x3', self.log())
        self.assertNotIn('post paused', self.log())

    def test_one_press_posts_every_stack_of_a_lot(self):
        self.sim.set_items({456: dict(name='Peacebloom', vendor=10, stack=20, quality=1, sub='Herb', classID=7, subclassID=9)})
        self.sim.lua.execute("""
            herbs, posted = 40, nil
            C_Container.GetContainerNumSlots=function(bag) return bag==0 and 3 or 0 end
            C_Container.GetContainerItemInfo=function(bag,slot)
                if slot==1 and bagqty>0 then return {itemID=123,stackCount=bagqty,hyperlink='item:123'} end
                if slot==2 and herbs>0 then return {itemID=456,stackCount=math.min(20,herbs),hyperlink='item:456'} end
                if slot==3 and herbs>20 then return {itemID=456,stackCount=herbs-20,hyperlink='item:456'} end
            end
            C_AuctionHouse.PostCommodity=function(loc,duration,n,price)
                assert(__hardware); posted={n=n,price=price}; herbs=herbs-n
                __money=__money-1
                return false
            end
            ForeverTrader_ReceivePlan({rev=2,ts=GetServerTime(),expires=GetServerTime()+900,items={},exits={[456]={p=50,q=100}}})
            __fire('AUCTION_HOUSE_SHOW')
        """)
        self.sim.run(1)
        self.sim.lua.execute("__press(function() ForeverTraderPostButton:Click() end)")
        self.sim.run(2)
        self.assertEqual(self.sim.lua.eval('posted.n'), 40)
        self.assertIn('post: listed Peacebloom x40', self.log())

    def test_stock_status_lists_managed_lots_and_log_explains_steps(self):
        self.assertEqual(list(self.ns.TradingStatus().values()), ['no managed stock on this character'])
        self.purchase('vendor', 18)
        lines=list(self.ns.TradingStatus().values())
        self.assertEqual(len(lines),1)
        self.assertIn('vendor: ',lines[0])
        self.assertIn('x3 in bags, 0 listed',lines[0])
        log='\n'.join(self.sim.g['ForeverTraderBridgeDB'].log.values())
        self.assertIn('stock: tracking',log)
        self.assertIn('mail: taking buy',log)
        self.assertIn('in bags, next step merchant',log)


if __name__ == '__main__':
    unittest.main()
