-- Auction invoices identify the transaction. Only purchases made through the
-- trader and collected into bags become managed stock on this character.
local _, NS = ...
local AH, Bags = C_AuctionHouse, C_Container
local offers, mailOpen, merchantOpen = {}, false, false
local pendingMail, post, button, merchantWait
local pauseMail, pausePost, pauseMerchant = false, false, false
local nextTick = 0
local lastReady
local mailShownAt, merchantShownAt, mailFullLogged = 0, 0, false
local merchantMissing = {}
local postExplained, ahShownAt = false, 0
-- Forever lists for 2, 8 or 24 hours (AUCTION_DURATION_ONE..THREE), not retail's 12/24/48.
-- 8 hours outlasts a round of undercuts without paying the 24-hour deposit.
local POST_DURATION = 2
local DURATION_LABELS = {'AUCTION_DURATION_ONE', 'AUCTION_DURATION_TWO', 'AUCTION_DURATION_THREE'}

local function durationLabel()
    return _G[DURATION_LABELS[POST_DURATION]] or '8 Hours'
end

-- Inbox and bag links for one item can differ in fields that don't change it (link level,
-- context, name text), seen live 28 Nov 2026. Compare item id, enchant and random suffix.
local function sameItem(a, b)
    if not a or not b then return a==b end
    local function key(link)
        local f={}
        for v in ((link:match('item:([%-%d:]+)') or link)..':'):gmatch('([^:]*):') do f[#f+1]=v end
        return (f[1] or '')..':'..(f[2] or '')..':'..(f[7] or '')
    end
    return key(a)==key(b)
end

local function label(id, n)
    return string.format('%s x%d', NS.GetItemInfo(id) or ('#'..tostring(id)), n or 0)
end

local fallback = {waiting={}, lots={}}

local function stock()
    local db = ForeverTraderBridgeDB
    -- The key is known from login on; this only guards against a client without UnitGUID,
    -- and keeps one table for the session rather than losing what is added to it.
    local key = NS.CharacterKey()
    if not key then return fallback end
    db.trading = db.trading or {}
    db.trading[key] = db.trading[key] or {waiting={}, lots={}}
    return db.trading[key]
end

function NS.RememberOffer(deal, quantity, cost)
    local now = GetTime()
    for i=#offers,1,-1 do
        if now-offers[i].at > 90 then table.remove(offers,i) end
    end
    local offer = {id=deal.item_id, n=quantity, cost=cost, at=now,
        route=deal.deal_reason=='vendor' and 'vendor' or 'resale', commodity=deal.commodity and true or false}
    offers[#offers+1]=offer
    return offer
end

function NS.ManagedReceipt(row)
    if row.kind ~= 'AH_BUY' or row.status ~= 'confirmed' then return end
    for i=#offers,1,-1 do
        local o = offers[i]
        if o.id==row.item_id and o.n==row.qty and o.cost==row.total and GetTime()-o.at<=90 then
            local waiting = stock().waiting
            o.ts,o.units = NS.Now(),o.n
            waiting[#waiting+1] = table.remove(offers,i)
            NS.Log('stock: tracking '..label(o.id,o.n)..' ('..o.route..') until mail pickup')
            return
        end
    end
end

local function bagCount(id)
    if not Bags or not Bags.GetContainerItemInfo then return 0 end
    local n = 0
    for bag=0,4 do
        for slot=1,Bags.GetContainerNumSlots(bag) do
            local info=Bags.GetContainerItemInfo(bag,slot)
            if info and info.itemID==id then n=n+info.stackCount end
        end
    end
    return n
end

-- Whether n units of id can land in the bags: a free general slot, or room on a partial stack.
local function fits(id, n)
    if not Bags or not Bags.GetContainerNumFreeSlots then return true end
    for bag=0,4 do
        local free,family=Bags.GetContainerNumFreeSlots(bag)
        if (free or 0)>0 and (family or 0)==0 then return true end
    end
    local stack=select(8,NS.GetItemInfo(id)) or 1
    local room=0
    for bag=0,4 do
        for slot=1,Bags.GetContainerNumSlots(bag) do
            local info=Bags.GetContainerItemInfo(bag,slot)
            if info and info.itemID==id then room=room+math.max(0,stack-info.stackCount) end
        end
    end
    return room>=n
end

local function returnSubject(subject, name)
    for _,template in ipairs({AUCTION_EXPIRED_MAIL_SUBJECT or 'Auction expired: %s',
                              AUCTION_REMOVED_MAIL_SUBJECT or 'Auction cancelled: %s'}) do
        local prefix=template:match('^(.-)%%s')
        if prefix and #prefix>0 and subject:sub(1,#prefix)==prefix and subject:find(name,#prefix+1,true) then return true end
    end
end

-- What the main gathers (herbs; ore, stone and bars) is mailed here and sold on the AH.
local MAILED_GOODS = {[9]='Herb', [7]='Metal & Stone'}
local function isMailedGoods(id)
    local info=(C_Item and C_Item.GetItemInfoInstant) or GetItemInfoInstant
    if not info then return false end
    local _,_,subType,_,_,classID,subclassID=info(id)
    if classID~=7 then return false end
    return MAILED_GOODS[subclassID]~=nil or subType=='Herb' or subType=='Metal & Stone'
end

local function readMail(index)
    local _,_,sender,subject,money,cod,_,attachments,_,_,_,canReply=GetInboxHeaderInfo(index)
    if not subject or (cod or 0)>0 then return end
    local kind,name,_,bid,buyout,deposit,cut,_,_,_,quantity=GetInboxInvoiceInfo(index)
    local gross=(bid and bid>0) and bid or buyout
    if kind=='seller' and money and money>0 and quantity and quantity>0 and name and deposit and cut
        and gross and gross-cut+deposit==money and gross>cut then
        local _,link=NS.GetItemInfo(name)
        local id=link and tonumber(link:match('item:(%d+)'))
        if not id and C_Item and C_Item.GetItemInfoInstant then id=C_Item.GetItemInfoInstant(name) end
        if not id then
            for _,lot in ipairs(stock().lots) do
                if lot.name==name then id=lot.id; break end
            end
        end
        if id then return {kind='sale',id=id,n=quantity,money=money,net=gross-cut,refund=deposit} end
    elseif attachments and attachments~=0 and GetInboxItem then
        local item,id,_,n=GetInboxItem(index,1)
        local returned=id and n and n>0 and not canReply and item and returnSubject(subject,item)
        if (not id or not n or n<1) and kind then return end
        if kind=='buyer' or returned then
            return {kind=returned and 'return' or 'buy',id=id,n=n,cost=gross,
                    link=GetInboxItemLink and GetInboxItemLink(index,1)}
        elseif not kind and canReply then
            -- A player's mail: take only gathered goods, one attachment at a time.
            for a=1,tonumber(ATTACHMENTS_MAX_RECEIVE) or 12 do
                local _,goods,_,count=GetInboxItem(index,a)
                if goods and count and count>0 and isMailedGoods(goods) then
                    return {kind='mailed',id=goods,n=count,attachment=a,sender=sender}
                end
            end
        end
    end
end

local function sameMail(a,b)
    return a and b and a.kind==b.kind and a.id==b.id and a.n==b.n and a.money==b.money and a.cost==b.cost
end

local function copies(mail)
    local n=0
    for i=1,GetInboxNumItems() do
        if sameMail(readMail(i),mail) then n=n+1 end
    end
    return n
end

local function pruneStock()
    local s=stock()
    for i=#s.lots,1,-1 do
        local lot=s.lots[i]
        if lot.n==0 and lot.listed==0 and (not post or post.lot~=lot) then table.remove(s.lots,i) end
    end
    for i=#s.waiting,1,-1 do
        if NS.Now()-s.waiting[i].ts>31*86400 then table.remove(s.waiting,i) end
    end
end

local function addMailed(s, id, n)
    for _,l in ipairs(s.lots) do
        if l.id==id and l.mailed then
            l.n,l.units=l.n+n,l.units+n
            return
        end
    end
    s.lots[#s.lots+1]={id=id,n=n,route='resale',cost=0,units=n,listed=0,mailed=true,name=NS.GetItemInfo(id)}
end

local function delivered(m)
    local s=stock()
    if m.kind=='sale' then
        NS.Log('mail: sold '..label(m.id,m.n)..', '..NS.Snipe.Coin(m.net)..' net of AH cut')
        NS.RecordTradeReceipt('AH_SELL',m.id,m.n,m.net,'confirmed','Collected auction invoice net of commission and returned deposit')
    elseif m.kind=='return' then
        NS.Log('mail: '..label(m.id,m.n)..' came back unsold')
    elseif m.kind=='mailed' then
        addMailed(s,m.id,m.n)
        -- No purchase: a zero-cost receipt, so every copper of the sale counts as realised.
        NS.RecordTradeReceipt('MAIL_IN',m.id,m.n,0,'confirmed','Mailed in for sale on the AH')
        NS.Log('mail: '..label(m.id,m.n)..' from '..tostring(m.sender)..' in bags, next step AH post')
    elseif m.kind=='buy' then
        local matched
        for i,o in ipairs(s.waiting) do
            if o.id==m.id and o.n>=m.n and (not m.cost or m.cost==0 or o.cost==m.cost or o.cost*m.n==m.cost*o.units) and (o.commodity or m.link) then
                s.lots[#s.lots+1]={id=m.id,n=m.n,route=o.route,link=not o.commodity and m.link or nil,
                                    cost=o.cost, units=o.units, listed=0, name=NS.GetItemInfo(m.id)}
                o.n=o.n-m.n
                if o.n==0 then table.remove(s.waiting,i) end
                matched=o.route
                break
            end
        end
        if matched then
            NS.Log('mail: '..label(m.id,m.n)..' in bags, next step '..(matched=='vendor' and 'merchant' or 'AH post'))
        else
            NS.Log('mail: '..label(m.id,m.n)..' collected; no tracked purchase matches, left alone')
        end
    end
    if m.kind=='sale' or m.kind=='return' then
        local listings=0
        for _,lot in ipairs(s.lots) do
            if lot.id==m.id and lot.listed>0 then listings=listings+1 end
        end
        local left,returned,value=m.n,0,0
        for _,lot in ipairs(s.lots) do
            if lot.id==m.id and lot.listed>0 then
                local qty=math.min(left,lot.listed)
                if listings~=1 then
                    lot.deposit=nil
                elseif m.kind=='return' and qty==lot.listed and qty==m.n and (lot.deposit or 0)>0 then
                    NS.RecordTradeReceipt('AH_DEPOSIT_LOST',lot.id,qty,lot.deposit,'confirmed','Matched returned auction to its deposit debit')
                    lot.deposit=nil
                elseif m.kind=='sale' and lot.deposit and qty==m.n and m.refund<=lot.deposit then
                    lot.deposit=lot.deposit-m.refund
                else
                    lot.deposit=nil
                end
                lot.listed=lot.listed-qty
                if m.kind=='return' then
                    lot.n=lot.n+qty
                    returned,value=returned+qty,value+qty*(lot.price or 1)
                end
                left=left-qty
                if left==0 then break end
            end
        end
        -- Our own posts coming back unsold are half of the resale calibration.
        if returned>0 then
            NS.RecordTradeReceipt('AH_RETURN',m.id,returned,value,'confirmed','Managed listing came back unsold')
        end
    end
end

local function mailTick()
    if not (GetInboxNumItems and GetInboxInvoiceInfo and GetInboxHeaderInfo) or pauseMail then return end
    if pendingMail then
        local m=pendingMail
        local changed=(m.kind=='sale' and GetMoney()-m.before==m.money)
            or (m.kind~='sale' and bagCount(m.id)-m.before==m.n)
        -- A player's mail can hold several identical stacks, so its own bag gain is the evidence.
        if changed and (m.kind=='mailed' or copies(m)<m.copies) then
            pendingMail=nil
            delivered(m)
            pruneStock()
        elseif GetTime()-m.at>12 then
            pauseMail=true
            NS.Log('auction mail paused: '..m.kind..' '..label(m.id,m.n)..' not confirmed in bags/wallet after 12s')
        end
        return
    end
    if C_Mail and C_Mail.IsCommandPending and C_Mail.IsCommandPending() then return end
    local full=0
    for i=GetInboxNumItems(),1,-1 do
        local m=readMail(i)
        if m and m.kind~='sale' and not fits(m.id,m.n) then
            -- Gold can still be collected when the bags are full.
            full=full+1
        elseif m then
            local take
            if m.kind=='sale' then take=TakeInboxMoney else take=TakeInboxItem end
            if not take then return end
            m.before=m.kind=='sale' and GetMoney() or bagCount(m.id)
            m.copies,m.at=m.kind~='mailed' and copies(m) or 0,GetTime()
            pendingMail=m
            NS.Log('mail: taking '..m.kind..' '..label(m.id,m.n))
            if m.kind=='sale' then take(i) else take(i,m.attachment or 1) end
            return
        end
    end
    if full>0 and not mailFullLogged then
        mailFullLogged=true
        NS.Log('mail: bags full, '..full..' auction mail(s) left; sell at a merchant, then reopen the mailbox')
    end
end

-- A bag slot holding this lot's item, of at most cap units when cap is given.
local function findSlot(lot,cap)
    if not Bags or not Bags.GetContainerItemInfo then return end
    for bag=0,4 do
        for slot=1,Bags.GetContainerNumSlots(bag) do
            local info=Bags.GetContainerItemInfo(bag,slot)
            if info and info.itemID==lot.id and not info.isLocked and (not lot.link or sameItem(lot.link,info.hyperlink))
                and (not cap or info.stackCount<=cap) then return bag,slot,info end
        end
    end
end

-- Selling at an NPC acts on a whole slot. Separate the bought quantity
-- into an empty compatible slot when personal items share the same stack.
local function splitForMerchant(lot)
    if not (GetCursorInfo and Bags.SplitContainerItem and Bags.PickupContainerItem) or GetCursorInfo() then return end
    local bag,slot,info=findSlot(lot)
    if not bag or info.stackCount<=lot.n then return end
    for dest=0,4 do
        local family
        if Bags.GetContainerNumFreeSlots then family=select(2,Bags.GetContainerNumFreeSlots(dest)) end
        if dest==bag or dest==0 or family==0 then
            for free=1,Bags.GetContainerNumSlots(dest) do
                if not Bags.GetContainerItemInfo(dest,free) then
                    Bags.SplitContainerItem(bag,slot,lot.n)
                    local kind,id=GetCursorInfo()
                    if kind=='item' and id==lot.id then
                        Bags.PickupContainerItem(dest,free)
                    end
                    -- Wait for the split to land before attempting a sale.
                    if GetCursorInfo() then pauseMerchant=true end
                    nextTick=GetTime()+1
                    return true
                end
            end
        end
    end
end

-- Vendor-route units of this item (same link for gear) across every managed lot that
-- still makes money at the merchant. Separate purchases merge into one bag stack.
local function vendorUnits(lot,unit,take)
    local n=0
    for _,o in ipairs(stock().lots) do
        if o.id==lot.id and o.route=='vendor' and sameItem(o.link,lot.link) and o.n>0 and unit*o.units>o.cost then
            if take then
                local k=math.min(take,o.n)
                o.n,take=o.n-k,take-k
            end
            n=n+o.n
        end
    end
    return n
end

local function merchantTick()
    if pauseMerchant or not Bags or not Bags.UseContainerItem then return end
    if merchantWait then
        local w=merchantWait
        if w.before-bagCount(w.lot.id)==w.n and GetMoney()-w.money==w.payout then
            merchantWait=nil
            NS.Log('vendor: sold '..label(w.lot.id,w.n)..' for '..NS.Snipe.Coin(w.payout))
            pruneStock()
        elseif GetTime()-w.at>8 then
            pauseMerchant=true
            NS.Log('vendor paused: '..label(w.lot.id,w.n)..' sale not confirmed in bags/wallet after 8s')
        end
        return
    end
    for _,lot in ipairs(stock().lots) do
        local unit=lot.n>0 and lot.route=='vendor' and select(11,NS.GetItemInfo(lot.id))
        if unit and unit*lot.units>lot.cost then
            -- A stack made only of our purchases is sold whole; a shared one is split first.
            local bag,slot,info=findSlot(lot,vendorUnits(lot,unit))
            if not bag and splitForMerchant(lot) then return end
            if not bag and not merchantMissing[lot] then
                merchantMissing[lot]=true
                NS.Log('vendor: '..label(lot.id,lot.n)..' not found whole in bags (moved, merged with your own, or no free slot to split); left alone')
            end
            if bag then
                local payout=(select(11,NS.GetItemInfo(info.hyperlink or lot.id)) or unit)*info.stackCount
                merchantWait={lot=lot,n=info.stackCount,before=bagCount(lot.id),money=GetMoney(),payout=payout,at=GetTime()}
                vendorUnits(lot,unit,info.stackCount)
                Bags.UseContainerItem(bag,slot)
                return
            end
        end
    end
end

local function candidate()
    if not NS.AuctionHouseOpen or not NS.Plan.expires or NS.Now()>NS.Plan.expires or not NS.Settings().auto
        or not ItemLocation or not AH.PostCommodity or not AH.CalculateCommodityDeposit then return end
    local s=stock()
    if s.exitExpiry~=NS.Plan.expires then s.exitExpiry,s.posted=NS.Plan.expires,{} end
    for _,lot in ipairs(s.lots) do
        local exit=NS.Plan.exits and NS.Plan.exits[lot.id]
        if not exit and lot.route=='resale' then
            local order=NS.Plan.For(lot.id)
            if order and order.e and order.t>0 then exit={p=order.t,q=order.q} end
        end
        if lot.n>0 and lot.route=='resale' and exit and exit.p>0 then
            local bag,slot=findSlot(lot)
            if bag then
                -- As auxForever does on Forever, one commodity post takes units from every stack.
                local n=math.min(lot.n,bagCount(lot.id),exit.q-(s.posted[lot.id] or 0))
                if n>0 then
                    local deposit=AH.CalculateCommodityDeposit(lot.id,POST_DURATION,n)
                    if deposit and GetMoney()-deposit>=NS.EffectiveReserve() then
                        return {lot=lot,n=n,p=exit.p,bag=bag,slot=slot,expiry=NS.Plan.expires,deposit=deposit}
                    end
                end
            end
        end
    end
end

-- Why each unposted resale lot has no Post button, for the log and /ft post.
function NS.PostStatus()
    local s,lines=stock(),{}
    if not NS.AuctionHouseOpen then lines[#lines+1]='auction house closed' end
    if not NS.Settings().auto then lines[#lines+1]='auto is off (/ft auto on)' end
    if not NS.Plan.expires or NS.Now()>NS.Plan.expires then
        lines[#lines+1]='plan rev '..tostring(NS.Plan.rev)..' expired; it renews after the next full listing'
    end
    if not ItemLocation or not AH.PostCommodity or not AH.CalculateCommodityDeposit then
        lines[#lines+1]='posting API missing: ItemLocation '..tostring(ItemLocation~=nil)..', PostCommodity '..
            tostring(AH.PostCommodity~=nil)..', CalculateCommodityDeposit '..tostring(AH.CalculateCommodityDeposit~=nil)
    end
    if pausePost then lines[#lines+1]='posting paused until the AH is reopened' end
    for _,lot in ipairs(s.lots) do
        if lot.n>0 and lot.route=='resale' then
            local exit=NS.Plan.exits and NS.Plan.exits[lot.id]
            local bag=findSlot(lot)
            local left=exit and exit.q-((s.posted or {})[lot.id] or 0)
            local why=not exit and ('no AH exit in plan rev '..tostring(NS.Plan.rev)..' (thin or stale demand)')
                or not bag and 'not found in bags'
                or left<=0 and 'this plan\'s quantity is already listed'
                or ('ready: '..math.min(lot.n,bagCount(lot.id),left)..' @ '..NS.Snipe.Coin(exit.p))
            lines[#lines+1]=label(lot.id,lot.n)..': '..why
        end
    end
    if #lines==0 then lines[1]='no resale stock to post' end
    return lines
end

local function postClick()
    if not NS.AuctionHouseOpen or pausePost or not NS.Settings().auto then return end
    if post and post.warning then
        local info=Bags.GetContainerItemInfo(post.bag,post.slot)
        if not AH.ConfirmPostCommodity or NS.Now()>post.expiry or NS.Plan.ts~=post.planTime
            or not info or info.itemID~=post.lot.id or bagCount(post.lot.id)<post.n then return end
        local deposit=AH.CalculateCommodityDeposit(post.lot.id,POST_DURATION,post.n)
        if not deposit or GetMoney()-deposit<NS.EffectiveReserve() then return end
        post.warning=false
        NS.Log('post: confirming '..label(post.lot.id,post.n)..' @ '..NS.Snipe.Coin(post.p))
        AH.ConfirmPostCommodity(post.loc,POST_DURATION,post.n,post.p)
    elseif not post then
        if NS.Snipe.state.phase~=NS.Snipe.PHASE.IDLE then return end
        local c=candidate()
        if not c or button.offerId~=c.lot.id or button.price~=c.p or button.qty~=c.n then return end
        if AH.IsThrottledMessageSystemReady and not AH.IsThrottledMessageSystemReady() then return end
        c.loc=ItemLocation:CreateFromBagAndSlot(c.bag,c.slot)
        c.before,c.at,c.money,c.planTime=bagCount(c.lot.id),GetTime(),GetMoney(),NS.Plan.ts
        -- Reserve before submission. A late response or reload cannot submit the same stock twice.
        c.lot.n=c.lot.n-c.n
        post=c
        NS.Log('post: submitting '..label(c.lot.id,c.n)..' @ '..NS.Snipe.Coin(c.p)..', deposit '..NS.Snipe.Coin(c.deposit))
        local warning=AH.PostCommodity(c.loc,POST_DURATION,c.n,c.p)
        if post==c and warning then c.warning=true end
    end
end

local function postTick()
    -- Forever skips some standard events (MAIL_CLOSED), so a post is also confirmed by its
    -- units leaving the bags while exactly the deposit leaves the wallet.
    if post and (post.created or post.money-GetMoney()==post.deposit) and post.before-bagCount(post.lot.id)>=post.n then
        local lot=post.lot
        if lot.listed==0 and post.money-GetMoney()==post.deposit then
            lot.deposit=post.deposit
        else
            lot.deposit=nil
        end
        lot.listed,lot.price=lot.listed+post.n,post.p
        NS.Log('post: listed '..label(lot.id,post.n)..' @ '..NS.Snipe.Coin(post.p)..' for '..durationLabel())
        NS.RecordTradeReceipt('AH_POST',lot.id,post.n,post.n*post.p,'confirmed','Listed for '..durationLabel())
        local s=stock()
        s.posted[lot.id]=(s.posted[lot.id] or 0)+post.n
        post=nil
    end
    if post and GetTime()-post.at>15 and not pausePost then
        pausePost=true
        NS.Log('post paused: '..label(post.lot.id,post.n)..' not confirmed listed after 15s')
    end
    local c
    if not pausePost and NS.Settings().auto then
        if post then c=post.warning and post or nil else c=candidate() end
    end
    if not c then
        lastReady=nil
        if button then button:Hide() end
        -- Once per visit, say why held resale stock has no Post button.
        if not postExplained and NS.AuctionHouseOpen and GetTime()-ahShownAt>5 then
            postExplained=true
            for _,lot in ipairs(stock().lots) do
                if lot.n>0 and lot.route=='resale' then
                    for _,line in ipairs(NS.PostStatus()) do NS.Log('post: '..line) end
                    break
                end
            end
        end
        return
    end
    local ready=table.concat({tostring(c.lot.id),tostring(c.n),tostring(c.p),tostring(post and true)},'|')
    if ready~=lastReady then
        lastReady=ready
        NS.Log((post and 'post: server warning, press again to confirm ' or 'post ready: ')..label(c.lot.id,c.n)..' @ '..NS.Snipe.Coin(c.p))
    end
    if not button then
        button=CreateFrame('Button','ForeverTraderPostButton',UIParent,'UIPanelButtonTemplate')
        button:SetSize(340,34)
        button:SetPoint('BOTTOM',UIParent,'BOTTOM',0,140)
        button:SetFrameStrata('DIALOG')
        button:SetScript('OnClick',postClick)
    end
    button.offerId,button.price,button.qty=c.lot.id,c.p,c.n
    button:SetText(string.format('%s %d x %s @ %s',post and 'Confirm post' or 'Post',c.n,
        NS.GetItemInfo(c.lot.id) or ('#'..c.lot.id),NS.Snipe.Coin(c.p)))
    button:Show()
end

-- One line per managed lot for /ft stock.
function NS.TradingStatus()
    local s=stock()
    local lines={}
    for _,o in ipairs(s.waiting) do
        lines[#lines+1]='awaiting mail: '..label(o.id,o.n)..' ('..o.route..', cost '..NS.Snipe.Coin(o.cost)..')'
    end
    for _,lot in ipairs(s.lots) do
        lines[#lines+1]=string.format('%s: %s in bags, %d listed (cost %s for %d)',lot.route,label(lot.id,lot.n),
            lot.listed or 0,NS.Snipe.Coin(lot.cost or 0),lot.units or 0)
    end
    if #lines==0 then lines[1]='no managed stock on this character' end
    if pauseMail then lines[#lines+1]='mail pickup paused until the mailbox is reopened' end
    if pauseMerchant then lines[#lines+1]='vendor selling paused until the merchant is reopened' end
    if pausePost then lines[#lines+1]='posting paused until the AH is reopened' end
    return lines
end

-- On the trader's AH visit: take over stock saved under the old shared "Wut-" key (the main
-- does not use the AH), and adopt gathered goods in the bags that no lot covers, such as
-- herbs collected while stock was not being saved.
local function claimStock()
    local db,key,legacy=ForeverTraderBridgeDB,NS.CharacterKey(),NS.LegacyCharacterKey()
    if not key then return end
    local s=stock()
    local function held(id)
        local n=0
        for _,lot in ipairs(s.lots) do
            if lot.id==id then n=n+lot.n end
        end
        return n
    end
    -- A purchase whose mail was already collected is in the bags: it becomes a lot now.
    local function place(o)
        if bagCount(o.id)>=held(o.id)+o.n then
            s.lots[#s.lots+1]={id=o.id,n=o.n,route=o.route,cost=o.cost,units=o.units,listed=0,name=NS.GetItemInfo(o.id)}
        else
            s.waiting[#s.waiting+1]=o
        end
    end
    -- Stock saved under the old shared key, and purchases made while stock was not saved
    -- (receipts without a character), belong to the trader. Only a character holding some of
    -- those items takes them, so the main opening the AH cannot.
    local old=legacy and legacy~=key and db.trading and db.trading[legacy]
    local orphans={}
    for _,r in ipairs(db.activity or {}) do
        if r.character=='Unknown' and r.kind=='AH_BUY' and r.status=='confirmed' and not r.restored
            and (r.qty or 0)>0 and (r.total or 0)>0 then orphans[#orphans+1]=r end
    end
    local evidence=false
    for _,lot in ipairs(old and old.lots or {}) do evidence=evidence or bagCount(lot.id)>0 end
    for _,o in ipairs(old and old.waiting or {}) do evidence=evidence or bagCount(o.id)>0 end
    for _,r in ipairs(orphans) do evidence=evidence or bagCount(r.item_id)>0 end
    if old and evidence then
        for _,lot in ipairs(old.lots or {}) do s.lots[#s.lots+1]=lot end
        for _,o in ipairs(old.waiting or {}) do place(o) end
        db.trading[legacy]=nil
        NS.Log('stock: took over '..#(old.lots or {})..' lot(s) and '..#(old.waiting or {})..' pending purchase(s) saved under '..legacy)
    end
    for _,r in ipairs(evidence and orphans or {}) do
        local _,_,_,_,_,_,_,stack,_,_,vendor=NS.GetItemInfo(r.item_id)
        if vendor then
            r.restored=true
            local route=vendor*r.qty>r.total and 'vendor' or 'resale'
            place({id=r.item_id,n=r.qty,cost=r.total,units=r.qty,route=route,commodity=(stack or 1)>1,ts=r.ts,at=0})
            NS.Log('stock: restored purchase '..label(r.item_id,r.qty)..' ('..route..')')
        elseif C_Item and C_Item.RequestLoadItemDataByID then
            -- Unknown vendor price: retry on the next visit rather than guess the route.
            C_Item.RequestLoadItemDataByID(r.item_id)
        end
    end
    if not Bags or not Bags.GetContainerItemInfo then return end
    local found={}
    for bag=0,4 do
        for slot=1,Bags.GetContainerNumSlots(bag) do
            local info=Bags.GetContainerItemInfo(bag,slot)
            if info and isMailedGoods(info.itemID) then found[info.itemID]=(found[info.itemID] or 0)+info.stackCount end
        end
    end
    for id,n in pairs(found) do
        local held=0
        for _,lot in ipairs(s.lots) do
            if lot.id==id then held=held+lot.n end
        end
        if n>held then
            addMailed(s,id,n-held)
            NS.RecordTradeReceipt('MAIL_IN',id,n-held,0,'confirmed','Gathered goods found in bags')
            NS.Log('stock: '..label(id,n-held)..' in bags, untracked, now offered for AH sale')
        end
    end
end

-- The Forever client never sends MAIL_CLOSED (seen live 28 Nov 2026), so a visit also ends
-- when the interaction manager hides it, when another window opens, or when the frame is gone.
local function closeMail(keepLink)
    if not mailOpen then return end
    mailOpen=false
    if pendingMail then mailTick() end
    pendingMail=nil
    if not keepLink and not NS.Settings().walletStream then NS.Link.Close() end
end

local function closeMerchant()
    if not merchantOpen then return end
    merchantOpen=false
    if merchantWait then merchantTick() end
    merchantWait=nil
end

local f=CreateFrame('Frame')
for _,event in ipairs({'MAIL_SHOW','MAIL_CLOSED','MAIL_FAILED','MERCHANT_SHOW','MERCHANT_CLOSED',
    'PLAYER_INTERACTION_MANAGER_FRAME_HIDE','AUCTION_HOUSE_SHOW','AUCTION_HOUSE_CLOSED',
    'AUCTION_HOUSE_POST_WARNING','AUCTION_HOUSE_AUCTION_CREATED','AUCTION_HOUSE_SHOW_ERROR'}) do
    NS.Listen(f,event)
end
f:SetScript('OnEvent',function(_,event,...)
    if event=='MAIL_SHOW' then
        closeMerchant()
        mailOpen,pauseMail,mailShownAt,mailFullLogged=true,false,GetTime(),false
        NS.Link.Open()
    elseif event=='MAIL_CLOSED' then closeMail()
    elseif event=='MAIL_FAILED' then
        -- Usually full bags. The mail stays in the inbox for the next visit.
        NS.Log('mail pickup paused: the game refused '..(pendingMail and label(pendingMail.id,pendingMail.n) or 'a take')..
            ' (bags full?); reopen the mailbox to retry')
        pendingMail,pauseMail=nil,true
    elseif event=='MERCHANT_SHOW' then
        closeMail(true)
        merchantOpen,pauseMerchant,merchantShownAt,merchantMissing=true,false,GetTime(),{}
    elseif event=='MERCHANT_CLOSED' then closeMerchant()
    elseif event=='PLAYER_INTERACTION_MANAGER_FRAME_HIDE' then
        local kind=...
        local types=Enum and Enum.PlayerInteractionType
        if types and kind==types.MailInfo then closeMail()
        elseif types and kind==types.Merchant then closeMerchant() end
    elseif event=='AUCTION_HOUSE_SHOW' then
        closeMail(true)
        closeMerchant()
        claimStock()
        pausePost,postExplained,ahShownAt=false,false,GetTime()
    elseif event=='AUCTION_HOUSE_CLOSED' then
        if post then postTick() end
        -- The server still required its second press when this visit ended.
        if post and post.warning and not post.created then post.lot.n=post.lot.n+post.n end
        post=nil
        if button then button:Hide() end
    elseif event=='AUCTION_HOUSE_POST_WARNING' and post then post.warning=true
    elseif event=='AUCTION_HOUSE_AUCTION_CREATED' and post then post.created=true
    elseif event=='AUCTION_HOUSE_SHOW_ERROR' and post then
        -- A generic AH error may belong to another request. Keep the reservation.
        pausePost=true
        NS.Log('post paused after an AH error while posting '..label(post.lot.id,post.n))
    end
end)
f:SetScript('OnUpdate',function()
    if not (mailOpen or merchantOpen or NS.AuctionHouseOpen) or GetTime()<nextTick then return end
    nextTick=GetTime()+0.5
    if mailOpen and MailFrame and not MailFrame:IsShown() and GetTime()-mailShownAt>2 then closeMail() end
    if merchantOpen and MerchantFrame and not MerchantFrame:IsShown() and GetTime()-merchantShownAt>2 then closeMerchant() end
    if not NS.Settings().auto then return end
    if mailOpen then mailTick() elseif merchantOpen then merchantTick() elseif NS.AuctionHouseOpen then postTick() end
end)
