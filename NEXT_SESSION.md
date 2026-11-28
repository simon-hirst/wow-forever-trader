# Forever Trader handoff · 28 November 2026, 19:00 UTC

Account and machine details are in the gitignored `HANDOFF.md`. Read its newest section first.

- Live this session: mail pickup and merchant sells work end to end. Forever never sends `MAIL_CLOSED`, so a mail visit now also ends on `PLAYER_INTERACTION_MANAGER_FRAME_HIDE`, on a merchant or AH opening, or when `MailFrame` hides. Merged purchase stacks sell whole, and gear is matched by item:enchant:suffix rather than the full link.
- Grouped AH rows ("6 available" of one unstackable item) buy one item each. The Bridge had recorded the row's quantity since 5 Nov. The ledger was corrected: realised profit is about 28.9g, not 58.7g, and pattern/plan/bag flips made only 0.6g. Don't trust per-item profit from before this fix.
- Forever names have two parts ("Wut Bank"): `UnitName` returns "Wut" and `GetRealmName()` is always blank. Characters are now keyed by name plus player GUID. Stock under the old shared "Wut-" key moves to the trader on its first AH visit, but only if that character holds some of those items.
- Deposit measured: 2.5% of vendor price per listed hour. quant uses 8h listings (`DEPOSIT_PERMILLE_PER_HOUR`).
- Bets are on at the 25% cap as a calibration run. The addon journals `AH_POST` and `AH_RETURN`, and the report has a Resale calibration section. No post has gone through live yet.
- Herbs and ore/stone/bars mailed from the main are taken from player mail as zero-cost `MAIL_IN` stock. The desktop publishes an exit for every gathered item with fresh demand. At the AH, untracked gathered goods in the trader's bags are adopted, and one Post press lists all of a lot's units, as auxForever does. `/ft post` says why a lot has no button.
- Not verified live: the Post button and posting, sale/return mail for our posts, and the GUID key. All need a `/reload` on the bank alt first.
- Next build after that: the Tailoring planner.

# Forever Trader handoff · 28 November 2026, evening

Account and machine details are in the gitignored `HANDOFF.md`. Read its newest section first.

- Sales estimate fixed (`trader/marketdata.py`): cut-short "full" listings are rejected and removed, flows need listings ≤30 min apart and of similar size, relists are matched by auction row, and one interval can't dominate the rate (`quant.burst_cap`). Snapshots still can't separate sales from cancel-and-repost, so the first real resale posts are the calibration.
- Forever auction durations are 2h/8h/24h. The Post button now uses 8h (`POST_DURATION` in Trading.lua). `quant.LISTING_HOURS` and the deposit rate still assume 12h, and the fix waits on a measured deposit.
- Live loop: buying and stock tracking work in game. Mail pickup and merchant sells are next.
- Decided: Tailoring now; the main's herbs are mailed to the bank alt; next builds are herb selling, then the Tailoring planner.

# Forever Trader handoff · 28 November 2026, later session

Account and machine details are in the gitignored `HANDOFF.md`. Read its newest section first.

- Added since the section below: a minimum profit for below-vendor flips (10c per press and 3% per unit; `/ft minprofit`), step-by-step trading logs in `Trading.lua`, and `/ft stock`. 197 tests pass on pinned and installed auxForever.
- The live trading loop (mail pickup, merchant sells, Post button) still hasn't run in the real game. It needs one full WoW restart.
- Top bug: the sales-volume estimate (`trader/marketdata.py` flows, used by `trader/quant.py`) is far too high, so resale-bet sizing can't be trusted until it's fixed.
- Profession direction: Tailoring on the trading alt (Mooncloth cooldown, rising prices), with the second profession decided from price trends after raids open on 9 Dec 2026. Avoid professions whose products are trending down.

# Forever Trader handoff · 28 November 2026

## Start here

The user wants to maximise realised gold on WoW Forever and do as little as possible beyond visiting the auction house, mailbox and merchant. They have already sold their previous stock. The installed desktop app does the analysis and journal work. The addon prepares each eligible buy or post for one real press. A posting warning can require a second press. Repeating the old manual journal and pricing instructions would miss the request.

On the original machine, read the newest section of the gitignored `HANDOFF.md` for install paths and account state. The resale strategy and the automation changes are committed on `v0.4.0-live`. The project uses stdlib Python, Tk, SQLite, and a Lua addon on the modern Forever client.

## What is already working in the simulator

- The desktop uses listing depth, estimated recent sales, fees, deposits and a shared resale budget to publish buy limits and exit prices to 24 load-on-demand plan slots. Start with `trader/quant.py` and `trader/strategy.py`.
- `Snipe.lua` checks a live quote and registers the player's purchase intent. `ForeverTraderBridge.lua` matches actual purchases to wallet evidence. `Trading.lua` joins them and tracks newly acquired stock per character.
- Opening the mailbox collects eligible auction attachments and sale proceeds serially. A completed collection needs both an inventory or wallet change and a corresponding change in the inbox. Seller invoices record proceeds after removing the refunded deposit. The desktop consumes each receipt UID once across the optical link and SavedVariables.
- Opening a merchant sells eligible tracked vendor flips. At the AH, the Post button fills in quantity, target price and 12-hour duration for eligible managed commodities. It submits on click. Confirmed returns can become eligible for another listing. A uniquely matched expired deposit is an expense.
- Newer auxForever can auto-confirm before the Bridge sees a quote. The Bridge now temporarily enables aux's confirmation step while obtaining its own commodity quote and requires a fresh read at selection.
- `trader/market.py` handles net invoice proceeds, FIFO and the user's empty-inventory checkpoint. `trader/performance.py` consumes AH-sale quantities before matching subsequent vendor sales. Avoid adding a second 5% cut to an invoice.

## What the next agent should do first

1. Have the player restart WoW once to load the new TOC and `Trading.lua`. The desktop and installed plan files were already updated. Verify the Bridge loaded and the desktop sees the game with the AH open.
2. Observe one ordinary trader purchase initiated by the player. On opening the mailbox, verify that its attachment reaches the bags and disappears from the inbox. Inspect the character's managed lots if the item has no next action.
3. For a vendor flip, open the merchant and check the matched bag decrease, wallet increase and single confirmed receipt. For a resale, inspect the prepared quantity, duration, deposit and price, then let the player press Post. Check the listing actually appears among owned auctions.
4. Follow one real sale or expiry. For a sale, compare the server invoice with the recorded `AH_SELL` total, confirm the position falls by the quantity sold, and reimport the saved data to verify deduplication. For an expiry, check the returned stock and any uniquely matched `AH_DEPOSIT_LOST`. Until actual sales arrive, profitability remains unmeasured.
5. If progress stalls, inspect the latest `link.log`, `analysis/plan.json`, timestamps, plan expiry, mailbox invoice fields, bag state and AH events. Ambiguous collections and posts can pause or leave units reserved. A missing receipt, a personal item in bags or a disappeared listing alone cannot establish a sale. An exhausted 24-slot session requires a UI reload to read fresh plan files.

## Verification

On 28 November the full suite passed on both the workflow-pinned and installed auxForever releases, **194 tests each**. The new mail, merchant and post paths were exercised in simulation. Live deployment checks covered desktop startup, byte-for-byte addon files, all 24 plan files and zero open positions after reconciliation. Live game interaction and realised profit are the outstanding checks.

Run the suite with `python3 -m unittest discover -s tests -t .` after installing `lupa`. Set `FT_AUX_DIR` to the auxForever addon directory. Without both dependencies the integration tests can skip. Start with `tests/test_trading_loop.py`, `tests/test_addon_sim.py` and `tests/test_market_engine.py`. Historical implementation notes and older live results are in the dated local handoff.
