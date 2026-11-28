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
        self.sim.lua.execute('inbox=' + contents)
        self.sim.g['__fire']('MAIL_SHOW')
        self.sim.run(4)
        self.sim.g['__fire']('MAIL_CLOSED')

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

    def test_merchant_sells_only_a_covered_stack(self):
        self.purchase('vendor', 18)
        self.sim.lua.execute("bagqty=4; __fire('MERCHANT_SHOW')")
        self.sim.run(2)
        self.assertEqual(self.sim.g['vendorCalls'],0)
        self.sim.lua.execute('bagqty=3')
        self.sim.run(2)
        self.assertEqual((self.sim.g['vendorCalls'], self.sim.g['bagqty']), (1,0))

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
