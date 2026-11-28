# Forever Trader v0.4.0: WoW Forever auction house terminal

A Windows desktop app and a WoW addon. Open the auction house and it estimates demand, ranks resale opportunities, and turns them into buy limits. Confirm an eligible live offer with one press. The app also tracks cost basis and gives you exit prices for open resale stock.

## Trading for auction-house profit

1. Keep the desktop app running and open the auction house. The Sniper scans automatically and prepares qualifying buys. Press Confirm to purchase.
2. Open your mailbox. The Bridge takes auction purchases, eligible returns and identifiable sale invoices one at a time. It records the actual invoice payout after removing the refunded deposit. Personal and COD mail stay in the inbox.
3. Open a merchant to sell newly collected vendor flips. The Bridge sells whole bag stacks covered by tracked purchases and checks the NPC payout. At the AH, a Post button prepares eligible resale stock with its planned quantity, price and 12-hour duration. Click to submit it. If WoW requests confirmation, click again. Fresh exit plans arrive through the existing plan slots.
4. Visit the mailbox after a sale or expiry. Receipts update realised AH profit. Tracked returns can qualify for another listing. Unconfirmed collections and uncertain posts pause for that visit. Open the mailbox or AH again to resume. A returned auction with a uniquely matched deposit debit records the lost deposit automatically.

The default plan allocates up to 25% of unreserved capital to resale inventory and new orders combined, including estimated deposits. Resale limits expire 45 minutes after their source listing. The replay in Strategy tracks historical asking prices. Completed sales in **RESALE POSITIONS** and **TRADES** show realised profit.

## Automatic recovery after auction-house timeouts

The Sniper pauses when the AH does not answer a browse request (rather than
continuously hammering the server). With **/ft autorecover on** (default), it
automatically restarts after **30 seconds**, then 60, 120 and a maximum of
300 seconds if subsequent complete browses still fail. A successful full
browse resets the delay to 30 seconds for the next outage.

- `/ft faultstats` shows the next retry countdown, retry attempts and resets.
- `/ft autorecover off` disables/cancels the automatic retry.
- **Manual Start/Stop**, `/ft auto off`, leaving the auction house, switching
  away from the Sniper tab, or hitting the 30s wallet floor prevents retries.
- No additional auction-house requests are sent while waiting; recovery only
  uses the original auxForever Sniper.
- A game disconnect may prevent timers from firing; recovery resumes only
  while the WoW client is running and the auction house is open.

## Hard Sniper wallet floor (development branch)

The default **30 silver** safety floor is independent of the configurable phone
alert threshold. The Sniper never offers purchases that would take the wallet
below 30s, even if a later desktop plan has a smaller reserve. At or below 30s
it stops auxForever's repeated scans, clears the unsubmitted Confirm offer and
stays stopped if NPC sales later increase the wallet. It never cancels an
already-submitted AH purchase; other WoW UI purchases are not controlled.

- `/ft stopat 30` sets a **30 silver** floor (default; input is silver).
- `/ft stopat` shows the floor, effective reserve and Sniper status.
- `/ft stopat off` disables the floor but leaves the regular reserve intact.
- After topping up, manually use `/ft auto on` to rearm and start if the
  auction house is already open, or press auxForever's Start button.

No new AH traffic or background polling is used to enforce the floor.

## Sniper speed tuning (development branch)

**Current focus: below-vendor arbitrage.** auxForever's Sniper requests a paginated
browse of the whole Auction House. A round over 4,000 results can take 20+ seconds;
the server throttle cannot be safely removed by this addon.

- The Forever Trader Sniper adapter now defaults to **fast**: 0.35 seconds between
  completed rounds instead of auxForever's original 2.5 seconds. The existing
  auction-house request throttle is still enforced by auxForever.
- `/ft speed fast|normal|safe` selects 0.35s, 2.5s or 6s pauses.
- **Vendor-only speed fix:** `/ft bets off` now also suppresses auxForever's
  speculative-price and unaffordable candidate verifications. Previously it only
  hid these deals from the confirmation button, wasting server requests in the
  verification phase. The 14.4s baseline needs to be remeasured in-game.
- New below-vendor candidates are ranked by potential immediate vendor profit
  *before* auxForever opens their individual auctions. They still undergo auxForever's
  original price and availability checks; a browse minimum might be bid-only.
- `/ft scanstats` shows the most recent round's **first-page wait, full browse
  time, verification time, vendor-priority count and received browse events**.
  Use `/ft diag` for the same information alongside the other diagnostics.
- The real limiting factor may be server pagination; reducing the between-round
  pause only removes about 2.15 seconds per round. We need live timing figures
  to justify a more invasive incremental-page or category-focused scanner.
- Run Fast mode for 5–10 rounds, then send `/ft scanstats`. Switch to
  `/ft speed normal` if requests slow down or the client reports throttling.

**This is a performance experiment on `v0.4.0-live`, not a confirmed 23-to-2
second improvement and not yet a stable release.**

## Incremental page sniping (experimental, development branch)

A normal full-market browse on EU Horde returned about 4,600 items in 18.3 seconds,
but **the first of ten browse result pages arrived after only 1.4 seconds**. The
new optional page interceptor offers immediate **below-vendor** opportunities
before auxForever waits for every remaining page.

- `/ft pages on` enables the experiment (default for this development branch).
- `/ft pages off` immediately disables it without reloading the game.
- `/ft pagestats` displays the effective early profit threshold, early checks,
  validated bargains, unverified candidates, cumulative search time and last
  first-check latency (retained when the next scan begins).
- `/ft scanstats` still reports full browse/verification timings and now includes
  early detections.
- `/ft bets off` keeps trading vendor-only; `/ft speed normal` is the
  recommended baseline while testing server compatibility.

After **each successful incomplete browse page**, the addon reads the results
already received and may call auxForever's existing `check_item` routine for
the highest-value candidate. This live item lookup is serialised inside the
**same aux.core.scan coroutine and server throttle** before the next browse-page
request. It NEVER buys automatically: the same live-price and cursor-confirm
checks apply. The full browse continues normally unless the user selects a
deal and auxForever intentionally interrupts the round.

Safeguards:
- At most **one early item lookup per page and four per round**.
- Early candidates now use **the same minimum vendor profit as auxForever's
  Sniper** (for example, 5c if its field says 5c). The former 25c floor missed
  many small but valid vendor flips. The one-check-per-page/four-per-round cap
  and 35s same-price cooldown still limit extra requests.
- Browse price is only a hint: bid-only rows do not authorise any purchase.
- If the client's browse cache shrinks, unexpectedly becomes "full" during an
  item search, or pagination fails after interleaving, the addon aborts the
  incomplete round and disables incremental mode for that session.
- If buying, selection, or paging behaves unexpectedly, enter `/ft pages off`
  immediately and restart WoW with the last known-good Bridge if necessary.

**Compatibility caveat:** GitHub CI tests a simulated paginated AH and auxForever's
real Lua routines. This is *not yet verified on the live Forever realm*. If the
server serialisation or cached browse API differs, the feature might disable
itself or interrupt a round. Record the `/ft pagestats` output and the first
couple of browse/Confirm events to assess actual latency.

## Competitive vendor Sniper: dead-lead backoff (experimental)

The 6 November 22:22 UTC export showed **22 consecutive failed Training Sword
confirmations** at the same 1s 00c apparent buyout (+2s 06c estimated vendor
margin), approximately one every 9–10 seconds. This cannot be interpreted
as 22 distinct auctions beaten by other players. The cursor was repeatedly
offered a stale or otherwise unbuyable listing.

The Sniper adapter now:
- Records a **confirmed disappearance** after a selected live-price check
  reports *Sold before you could buy it*.
- Quarantines only that **unchanged item-key, price and (when known) browse
  quantity** for 25 seconds, then 60 seconds, then up to 180 seconds after
  repeated disappearances. A changed minimum price or quantity immediately
  releases the quarantine. A timeout or throttle delay never triggers it.
- Excludes quarantined candidates **before** both incremental-page and
  full-browse live verification requests, preventing one fake high-profit
  listing from monopolising the Sniper. The Market recorder still receives
  the complete browse rows.
- Releases the post-BUY/LOST button state sooner (0.55s / 0.45s).
- Uses **Normal** as the default scan speed for new installs; the real Fast
  test had a slower browse from server contention (25s versus 16–18s).

Use `/ft pagestats` to inspect the counts labelled **dead**, **early skips**
and **full skips**. The new feature is enabled by default. If it hides a
genuine recently reposted bargain, run **`/ft deadcache off`** to remove
the quarantine and associated cursor skips immediately; `/ft deadcache on`
re-enables it. The early scan itself remains controlled by `/ft pages on|off`.

**Tradeoff:** An auction reposted at exactly the same price and aggregate
quantity while its original record is quarantined may not be detected until
the cooldown expires. The auction house's browse response does not expose
a distinct auction ID for that minimum, so there is no reliable way to
recognise such a repost without a separate item search. This feature avoids
repeated searches proven to be dead; it cannot bypass the realm's throttle,
guarantee a win against a faster player or remove normal server latency.

This is only shipped on the `v0.4.0-live` branch until its real-client
behavior has been measured. The stable auto-updater does not receive it.

## Live NPC sales and individual profit receipts (development)

The first real performance export contained **374 confirmed NPC sale receipts** but
the PERFORMANCE tab only listed Sniper *attempts*. This was a UI omission;
vendor receipts were already available under AUTO ACTIVITY and in the database.

PERFORMANCE now includes an **NPC VENDOR SALES** table displaying receipt time,
item, number sold, exact vendor proceeds, matched purchase units, realised profit
for matched units and status. A sale without a documented AH buy shows
**NO BUY RECORD**, and ambiguous evidence shows **REVIEW**, with unknown profit
rather than invented cost or profit. Partially matched sales show **PARTIAL**.

The live-link vendor sale delay was caused or exacerbated by receipt events
sharing a FIFO queue with potentially thousands of full-market snapshot frames.
Confirmed `FTREC1` sales and `FTPM1` Sniper outcomes now use a high-priority
queue. The link still requires WoW's top-of-screen data strip to be visible.
When a confirmed sale is imported, the desktop signals the dashboard to
refresh immediately rather than waiting for the normal four-second poll.
`/ft diag` reports critical receipt queue depth, delivered and dropped counts.

If WoW is minimised, its top strip is obscured, the live link has gaps, or
the server provides incomplete merchant evidence, **SavedVariables may still
need /reload/logout**. Do not claim an unconfirmed vendor sale is verified.
All old receipt IDs remain stable; re-import never creates duplicate sales.

The complete export now includes `npc_vendor_sales.csv`, in addition to
`automatic_activity.csv` and `sniper_attempts.csv`. No new trading actions
or accelerated AH queries were added to the proven incremental Sniper.

## Sniper outcomes: data-quality correction (development)

The first live dashboard revealed a useful cross-check: auxForever had
marked **Shadow Wand** as bought while the newer attempt journal marked
its attempt as LOST. We have not inferred which event caused the mismatch.

- **LOST is legacy telemetry**, and includes timeouts that never proved a
  competitor bought the listing. Those historical rows remain unchanged.
- Future price-check/confirmation timeouts and ambiguous completions are
  recorded as **UNCERTAIN**, not competitive losses.
- Listings explicitly gone at the moment of verification are
  **UNAVAILABLE**; unavailable does not prove who bought or cancelled them.
- An unaffordable opportunity is **INELIGIBLE**, not a competitive miss.
- If a confirmed AH-buy receipt exists for the same character/item within
  90 seconds of an unsuccessful attempt, the desktop shows **CHECK RECEIPT**.
  This is only a reconciliation hint, not an automatic rewrite of history.
- The win rate uses only BOUGHT versus UNAVAILABLE + legacy LOST, and is
  not a measure of total AH market capture. Timeout/uncertain events are
  excluded from this rate.
- The **verified vendor P&L is cumulative** from matched confirmed
  AH buys and vendor sales, including pre-dashboard receipts. It is not
  just the proceeds from the latest Sniper session. Unmatched receipts and
  items pending manual review are excluded from that realised figure.
- A data link marked Waiting when WoW is not visible or is outside the
  AH/merchant is expected. SavedVariables sync after `/reload` is the
  fallback.

## Sniper Performance dashboard (v0.4.0-live development build)

The new **PERFORMANCE** tab audits the outcome of our below-vendor trading:

- **Confirmed NPC profit**: only exact, confirmed AH-buy and merchant-sale receipts
  matched FIFO by character and item. An AH purchase is not a profit, and a
  Sniper's estimated vendor margin is **not** realised profit until sold.
- **Bought versus lost**: attempts that reached the app-mediated Sniper workflow;
  this does **not** count all available listings, and LOST may mean seller
  cancellation, price movement, timeout or another buyer.
- **Win rate**: BOUGHT / (BOUGHT + LOST); skipped/expired offers are shown
  separately and not counted as competitive losses.
- **First page to successful purchase**: median of live monotonic timing for
  early-page buys. Full-browse-only offers have no fabricated page timing.
- **Estimated profit per active hour**: uses confirmed vendor profits *since
  Sniper telemetry started* and observed gaps between attempts. This is an
  approximation and stays blank until >=10 minutes of observed active time.
- Recent activity table, **last-hour bought/lost chart**, and CSV exports.

The in-game addon writes a completed Sniper attempt once, records it in
`ForeverTraderBridgeDB.snipe_metrics`, and streams an `FTPM1` event through
the existing optical data link. The Windows desktop merges the live and
SavedVariables copies by immutable UID (no double counting on `/reload`).

Confirmed purchase receipts (`FTREC1`) are streamed immediately too.
The link also opens during merchant interactions and transmits confirmed
vendor sales without a reload when both bag decreases and wallet increases
match. Uncertain merchant payments remain REVIEW and **never** count as
realised profit until explicitly verified. If WoW is minimised, the link is
not visible, or a message is missed, `/reload` or logout provides the
SavedVariables recovery path.

**Existing history is not reconstructed.** Data collection starts when this
new Bridge first runs; your manually reported 1g 82s 04c checkpoint is not
silently attributed to individual transactions. Older manually recorded
trades still appear under TRADE JOURNAL, but are not presented as
receipt-verified automatic vendor profit.

### First live verification (development branch)

1. Close WoW, pull `v0.4.0-live`, run `INSTALL_ADDON_WINDOWS.cmd`, and
   launch the matching `START_WINDOWS.cmd` desktop app.
2. Restart WoW, visit the AH and keep `/ft bets off`, `/ft pages on` and
   `/ft speed normal` (the proven scanner settings).
3. Buy **one** small below-vendor item with the cursor Confirm button.
   Check PERFORMANCE for a new BOUGHT attempt and early-page latency.
4. Vendor that item. Check the PERFORMANCE **confirmed NPC P&L** counter.
   If the link missed the sale, type `/reload` after closing the vendor.
5. Check AUTO ACTIVITY for any REVIEW receipts, and verify those rather
   than assuming they represent profit.
6. If you have a live Sniper problem, `/ft pages off` disables incremental
   scanning immediately. This dashboard adds metrics only; it never
   automatically clicks or purchases.

**This is an experimental branch, not a published stable auto-update.**
Windows CI/Lua simulations have passed but live merchant telemetry and
the visual dashboard must be checked on your actual client before tagging
a stable v0.4.0 release.

## Setup

1. Install Python 3 from [python.org](https://www.python.org/downloads/windows/), or use the EXE from GitHub Releases. Nothing else is needed.
2. With WoW closed, run `INSTALL_ADDON_WINDOWS.cmd` once. auxForever must be installed too; AHledger and Auctionator are optional.
3. Double-click `START_WINDOWS.cmd`. Later updates to the addon install themselves when you start the app, if the sync box in Settings is ticked.
4. Restart WoW. It only finds new addon files on a fresh start.

## Using it

Start the app, then open the auction house. That's all:

- The addon opens auxForever's Sniper and starts it, and asks for a full listing of the house every 15 minutes.
- A thin line of coloured blocks appears at the top-left of the game window. That is how data reaches the app, so keep it visible. No `/reload` is needed.
- The **STRATEGY** tab updates as data arrives.

### The Confirm button

- **Stackable items:** one press buys every unit under the limit, cheapest first. The press starts the purchase and the addon confirms it when the server's price arrives. If the price has gone up, nothing is bought and it offers what is left, for another press.
- **Gear:** one press per auction, because the game requires it.
- A mouse-wheel notch over the button counts as a press. You can also bind a key under Key Bindings > AddOns.
- Right-click skips a deal. Ignored deals go away after 15 seconds so scanning can continue.
- If your cursor is outside WoW, a **Windows button** appears instead, and works even when WoW isn't focused. Each click sends one key press to WoW. There is no repeat or timer behind it.

**How much it spends:** below-vendor deals can use cash above the effective wallet reserve. Resale orders also have per-item unit limits and a shared budget that accounts for open stock. Every purchase starts with a press.

### The strategy

The engine estimates sales from changes in listing depth and includes unchanged intervals in the estimated sales rate. It looks for price levels with evidence of buyers and queues small enough for a resale. It ranks eligible opportunities by expected gold per day, using a 12-hour posting window and vendor recovery value if the stock fails to sell.

Each order has an evidence grade:

| Grade | Needs | Required margin | Max share of free cash |
| --- | --- | ---: | ---: |
| C | Fresh depth and at least two recent comparisons with estimated sales | 25% | 10% |
| B | At least 24 hours of history and 10 comparisons with estimated sales | 18% | 18% |

The historic price replay has no effect on position sizing. Buying power changes when you record completed sales in the journal.

### Reviews with Claude Code

The app writes a ZIP to `%APPDATA%\ForeverTrader\exports` every 15 minutes when there is new data. With a Claude Code chat open in this folder, type `/ft-review` to get a review, or ask it to watch the folder. Its advice goes in `analyst\notes.json`, which the app applies on its next pass. Notes can only tighten the plan, never raise a limit. Nothing is uploaded by the app itself.

### In-game commands

`/ft diag` shows what's working. `/ft auto on|off`, `/ft link on|off`, `/ft autoconfirm on|off`, `/ft reserve <copper>`, `/ft log`. `/ftmoney` and `/ftb` still work.

## Risks

This is third-party software used with a Blizzard game. Blizzard's EULA is broad: it covers software "that can be used in connection with the Platform" and processes that read game information, as well as bots. The scanning uses only what the addon API allows and nothing touches the game's memory, but none of this is authorised by Blizzard, and the Windows button sends input to the game. Use it knowing that. Prices move and none of this guarantees profit.

**If something misbehaves:** `/ft auto off`, or disable the addon at character select.

## Tests

```shell
pip install lupa   # optional: runs the addon's Lua in a simulated client
python -m unittest discover -s tests -t .
```

# Version history

## v0.4.0
- Automatic scanning whenever the auction house is open, with a live data link that needs no `/reload`.
- Market engine, limit-order plan, scoring of past calls, STRATEGY tab, automatic exports, Claude Code review command.
- Confirm button at the cursor, and a Windows button that relays one key press per click. These replace the never-installed `INSTALL_QUICK_SNIPE` patch: aux's files are no longer edited.
- Fixed vendor prices and item names always being missing: the addon called a function this client no longer has, so the VENDOR FLIPS tab could not have found anything.
- The installer and app now find WoW on any drive.

Everything below describes older versions and is kept for reference. Where it differs from the sections above, it is out of date.

## v0.3.3 — quick-sniper selection fix and safeguards

- Fixed a bug that could leave the optional quick-buy overlay stuck at CHECK because the Sniper's internal selection is private. The overlay now reads the actual selected row.
- All clicks still go through auxForever's live refresh and original Buy / Confirm mechanism.
- Limits overlay commodity orders to at most five units, estimates spending against a 5s reserve, and disables the overlay's Confirm when the actual server quote would violate that reserve.
- Prevents switching to another item while the existing buy bar has an outstanding server quote.
- Patch auxForever **separately**, with WoW closed: `powershell -ExecutionPolicy Bypass -File .\INSTALL_QUICK_SNIPE_WINDOWS.ps1`. Use `-Uninstall` to remove it.
- The in-game overlay has not been tested in the user's live client; begin with one low-value vendor-only flip.

## v0.3.2 — next-session trading improvements

- Merchant sale tracking waits for both bag changes and wallet changes before confirming a vendor payout. It caches item-link NPC prices while items are still in your bags. Mixed purchases/sales are **REVIEW**, not fictitious profit.
- AH commodity purchase detection listens to successful-purchase messages and captures your clicked quantity from the existing game API (without making purchases). Extra evidence may turn previous missing IDs into confirmed receipts.
- New `wallet_changes.csv` export tracks each observed wallet delta, character, time and context (AH, MERCHANT or WORLD). It helps distinguish an actual loss from a stale saved balance; `/reload` is still required.
- Optional `INSTALL_QUICK_SNIPE_WINDOWS.ps1` adds a **manual-click, cursor-adjacent vendor-deal button** to an installed auxForever Sniper. It selects a deal, waits for auxForever's existing live price check, then uses the original Buy/Confirm button logic on your separate clicks. Nothing buys itself; not tested in your live client. Restart WoW after patching. To remove it, use `-Uninstall`.
- No retroactive reconstruction of old trades. Use fresh deals after updating to validate receipts.

## v0.3.1 — Windows release build fix

- Explicit SQLite database lifetime management and guaranteed test cleanup on Windows.
- Close the app database connection on window close and before applying source updates.
- Fixes WinError 32 during GitHub Actions tests; no trading or SavedVariables data changes.


A **Windows 11 desktop trading-research app** for WoW Forever's Auction House, tested with Auctionator **dbversion 8 CBOR** `Auctionator.lua` market data and optional `auxForever.lua` item names. Designed for the early EU Horde PvP economy with a starting bankroll of **43s 38c** with a default aggressive 5s reserve; these settings are editable.

## NEW in v0.3.0 — automatic trading receipts and wallet tracking

**The Bridge addon has changed. You MUST reinstall `wow_addon/ForeverTraderBridge` by running `INSTALL_ADDON_WINDOWS.cmd` with WoW closed.** Then restart WoW. The Windows app still reads the same SavedVariables file.

1. When you use auxForever Sniper to buy an item, the Bridge listens to the official `COMMODITY_PURCHASED`, `ITEM_PURCHASED`, and `AUCTION_HOUSE_PURCHASE_COMPLETED` events. It watches the wallet debits. Only a purchase matched to **one** debit and a known quantity is a **CONFIRMED AH BUY**.
2. When you sell at an NPC merchant, the Bridge compares your before/after bag contents and wallet. Only item decreases whose known NPC prices exactly explain the wallet gain become **CONFIRMED NPC SELL** entries. Other changes are marked REVIEW, never automatically counted as profit.
3. Run `/ftmoney` in game to see the last wallet balance and transaction event count. Use `/reload` or logout to save data to disk. The Windows **AUTO ACTIVITY** tab then imports it and displays confirmed/reviewed events. Confirmed events are automatically written once into the existing FIFO Trade Journal (no manual duplicates).
4. Confirmed buy/sell matches generate measured *realised vendor trading profit* without AH selling fees. REVIEW events are excluded; use **Verify selected receipt** only when you have checked its actual item, quantity and total copper. Non-item-specific wallet changes require manual bookkeeping.
5. The **Last saved wallet** dashboard card shows the game's last saved balance, NOT the Python journal's extrapolated balance. This may lag until `/reload`. We do **not** reconstruct transactions from before the Bridge upgrade. The user-reported 54s 77c remains the prior reference point, not a proven profit baseline for new automatic receipts.

**Limitations:** The addon records in-game events only while it is enabled. NPC selling is inferred conservatively; ambiguous actions (bulk sales, repairs, missing item data, bids, auction mail payouts) are not treated as profit. It does not automatically buy, sell, click or send game data over the internet. Review event accuracy in the first live session; the new addon has passed file/parser tests but has not yet been tested inside your WoW client.

### GitHub Releases auto-update for BOTH Windows EXE and Python source

- `Check updates` and periodic checks now work for the *Python-source launcher* as well as the compiled EXE. Once a signed-in user publishes a newer GitHub Release, the app will ask permission, fetch and SHA-256 check the correct asset (`ForeverTrader-source.zip` or `ForeverTrader.exe`), exit, replace project files and restart. The data in `%APPDATA%\ForeverTrader` is unaffected. The ZIP installer allows only listed project files and rejects traversal paths. In **Settings**, check **Keep existing in-game Forever Trader Bridge synced to app updates** to have the app copy its bundled Bridge files into an already installed game addon when they change; an initial manual addon installation is still required.
- The GitHub Actions workflow builds and publishes `ForeverTrader.exe`, `ForeverTrader.exe.sha256`, `ForeverTrader-source.zip` and `ForeverTrader-source.zip.sha256` on `v*` tags.
- **Release publishing is NOT active until you create a GitHub repository.** For the initial setup, run `powershell -ExecutionPolicy Bypass -File .\SETUP_GITHUB_WINDOWS.ps1` from the extracted folder after installing Git and the `gh` CLI. It will ask you to authorise GitHub, create/push `simon-hirst/wow-forever-trader`, and publish tag `v0.3.0` (unless already present). No credentials are bundled. You can instead follow the manual instructions below.
- Later changes still require a new source release/commit; ChatGPT cannot edit or ship updates in the background.

## What's fixed in v0.2.1 — accurate scans and NPC flip tracking

- New **VENDOR FLIPS** tab isolates below-vendor candidates from captured auction depth. The item must still be checked in-game. Sniper alerts do not automatically reach the Windows app until the item is searched/captured and saved with `/reload`.
- **Complete NPC flip** button records an already-executed AH purchase and an NPC sale in one operation. Do not use it if you separately recorded either side.
- Trades explicitly distinguish **AH** sales (5% commission) and **VENDOR** sales (no auction-house commission). Existing journal entries are migrated and remain AH transactions. Realised NPC profit is shown separately.
- Buy-side miscellaneous fees are allocated to FIFO cost basis as inventory sells.

## What's fixed in v0.2.1 — reliable independent scans

- **Data-quality fix:** Auctionator can save changed prices without changing its `TimeOfLastBrowseScan`. The desktop app now updates that timestamp's existing observations instead of treating them as additional independent scans.
- **Automatic repair of v0.2.0 databases:** On launch, duplicate scan timestamps are collapsed, retaining the newest values. Your trade journal, watchlist and detailed order books are preserved.
- **Better names:** Order-book rows use previously learned item names from Auctionator/auxForever rather than `Item #954` when possible.
- The stronger `RECHECK` signals now require genuinely distinct scan timestamps. Thin-book manual inspections still work immediately.

## What's new in v0.2.0 — real auction price-depth research

- **ORDER BOOK** tab ranks freshly captured, **complete** detail-search results by affordability and market depth. It distinguishes **VENDOR** opportunities from speculative **INSPECT** candidates; others are SKIP, CAUTION, PARTIAL, STALE, or REVIEW.
- The bundled **ForeverTraderBridge** WoW addon passively records the price tiers of searches **you make in auxForever, Auctionator, or the default AH**, using official `C_AuctionHouse` search-result events. It never sends its own queries, places bids, buys, or uploads data.
- Analysis rejects cheap-tier inventory that would require too much of your 43s 38c bankroll to clear. The maximum speculative position defaults to **25% of unreserved cash**, with a hard cap of 5 units in a cheap tier. These are adjustable in source, not a guarantee of success.
- Only **commodities** get automated resale-gap scoring; individual equipment auctions can have varying stack sizes and are marked for manual review. If the game reports incomplete search results, the app marks them PARTIAL.
- `order_books.csv` is now included in ChatGPT exports, alongside existing Auctionator pricing history and journal data.
- The app treats depth older than **10 minutes as STALE**, even if the saved file remains unchanged. A hypothetical resale at the next asking price is **not evidence of demand, sales, or realizable profit**. Deposits are *not* included in the speculative net-profit estimate.
- Upgrade preserves the SQLite trading history under `%APPDATA%\ForeverTrader\market.sqlite3`.

### Install the companion addon (required for depth scanning)

1. Close WoW. Double-click **`INSTALL_ADDON_WINDOWS.cmd`** in this extracted project folder, or manually copy `wow_addon\ForeverTraderBridge` into `World of Warcraft\_forever_\Interface\AddOns\ForeverTraderBridge`. The `.toc` must be directly inside that last folder.
2. Restart WoW Forever and ensure **Forever Trader Bridge** is enabled on the character-selection addon list.
3. Search for any item in **auxForever → Search**, exactly as you did with Bronze Bars. The addon passively records full price tiers when the client finishes receiving its results. Type **`/ftb`** to see how many item books have been recorded.
4. Type **`/reload`**. This writes `ForeverTraderBridge.lua` to your existing account's `WTF\Account\<account>\SavedVariables` folder.
5. In Forever Trader **Settings**, point **ForeverTraderBridge.lua (depth)** to that file, or leave blank if your Auctionator file sits beside it: the desktop app will look there automatically.
6. Click **Refresh file**, open **ORDER BOOK**, then **Export for ChatGPT**. The app checks SavedVariables on disk every four seconds.

**Limitations:** Price depth is gathered only for items you actually open/search, not the entire auction house. Scans run inside WoW while you play, but **the desktop program does not see changes until `/reload` or logout**. No seller identities are saved. The companion has been checked against the documented 1.60.1 auction APIs and unit-tested through a sample SavedVariables file; it has **not yet been tested in a live WoW Forever client**. If the addon reports zero captured books after a detailed search, share any Lua/BugSack error and we'll adapt it.

## Run now on Windows 11

1. Extract the ZIP to a folder (for example `Desktop\ForeverTrader`).
2. **Double-click `START_WINDOWS.cmd`** if Python 3 is already installed. Uses only Python standard library; no `pip install` necessary to run.
3. Open **Settings**. Select your game's `Auctionator.lua` in `World of Warcraft\_forever_\WTF\Account\<account>\SavedVariables\` (or the app may find it automatically).
4. Optionally choose `auxForever.lua` to resolve some item IDs to names. The app will fall back to this sibling file automatically if present.
5. The app imports the stored scan and watches the file for changes every ~4 seconds. **A new WoW scan only reaches disk after `/reload` or logout**. The source data does not provide live listing updates between saves.
6. Use **ORDER BOOK** after saving a detailed search, and **MARKET MOVERS** after the second scan to view price drops and rises immediately. These are *observation-only*, not buy signals; availability is a daily peak and a previous min ask is not fair value.
7. Use the **WATCHLIST** tab to specify price targets. Alerts are triggered only by newly imported saved snapshots, with an optional Windows beep.
8. Click **Export for ChatGPT**, then upload the ZIP in the chat for manual trade-by-trade recommendations.

**No Python installed?** Install Python 3 from [python.org](https://www.python.org/downloads/windows/), or use the prebuilt EXE from your project's GitHub Releases after publishing a tagged build.

## Make your own single-file Windows EXE

Double-click `BUILD_WINDOWS_EXE.cmd`. This installs PyInstaller and builds `dist\ForeverTrader.exe` (no Python required for the *recipient* running the EXE). **A compiled EXE is not prebuilt in this source ZIP** because it must be compiled for Windows. Alternatively, the GitHub Actions workflow below builds it in a Windows runner.

## Enable super-fast GitHub releases and app auto-updates

The desktop app has **built-in auto-update checking**, checksum verification and user-confirmed install. Auto-update is *wired in* but does **not work until a repository publishes a valid release**.

1. Create an empty GitHub repo, e.g. `simon-hirst/wow-forever-trader` (or change repository under Settings).
2. Push this project, **including `.github/workflows/windows-release.yml`**:
   ```powershell
   git init
   git add .
   git commit -m "Initial Forever Trader dashboard"
   git branch -M main
   git remote add origin git@github.com:simon-hirst/wow-forever-trader.git
   git push -u origin main
   ```
3. For each release, increment `VERSION` in `trader/__init__.py`, commit your changes, and tag it:
   ```powershell
   git add .
   git commit -m "Improve trading signals"
   git push
   git tag v0.3.0
   git push origin v0.3.0
   ```
4. GitHub Actions builds the Windows EXE and publishes **`ForeverTrader.exe` plus `ForeverTrader.exe.sha256`** as release assets.
5. Both Python source and EXE check releases on startup and about every 20 minutes, then **ask before updating**. It downloads and verifies the SHA-256 checksum files over HTTPS from your configured GitHub repository. *SHA-256 protects download integrity, not the repo owner's trustworthiness; use a repo you control.*

For this first upgraded release use `v0.3.0`, which matches `trader/__init__.py`. The included setup script handles the initial commit, repository and tag. GitHub's default workflow token may need **read/write permissions** to create a Release.

> ChatGPT cannot change this program autonomously in the background. Auto-updates deliver releases **you or I have prepared and you have published**, not autonomous strategies or guaranteed profit. When you share new exports, I can revise the source and you can publish a new version; installed copies will then find that release automatically.

## How data works

- Auctionator uses a Lua SavedVariables string containing a **CBOR** database; this app decodes `m` (last observed minimum buyout), `a` (maximum observed daily availability), `h` (daily high observed minimum), and `l` (daily low observed minimum).
- The app stores each distinct saved-file version in a local SQLite database at `%APPDATA%\ForeverTrader\market.sqlite3` and compares recorded minima across snapshots. From v0.1.1, exports also include `market_movers.csv` with both prices, observed peak quantities and their changes.
- **Signals are not trade recommendations**: `RECHECK` requires 2 earlier snapshots, at least a 20% drop below their median, recorded availability >0, and sufficient cash after reserved funds. Every proposed buy must be verified in the in-game live AH listing.
- The Trade Journal tracks recorded manual purchases/sales and *estimated* realized profit after a 5% faction AH fee and manually added fees/deposits. Only completed trades you explicitly log are counted.
- The data does **not** contain a full order book, sale volumes, or confirmed sell-through. A low asking price does not imply a good flip. It does not perform auction-house transactions or inject into the game.
- Item names are resolved from auxForever when available, a small built-in common-item map, and user-editable local labels; unfamiliar IDs stay numeric rather than being guessed.
- Set personal buy-price alert thresholds and rename unfamiliar item IDs from the desktop app. Threshold hits still require manually checking the current listing.
- The app keeps data on your PC unless **you manually export** a ZIP to share. Automatic logs can include your character name and saved wallet balance; review exports before sharing. Exports include market observations, transaction records and your configured initial balance. Don't upload entire WTF folders or account secrets.

## Tests

```shell
python -m unittest discover -s tests -v
```

Initial tested baseline: uploaded 2026-11-05 Auctionator market with **472 price-bearing entries**, one internal version entry removed, with additional item names resolved by the bundled known-materials dictionary. This input is **not included in the public source ZIP**.

## Previous changes in v0.1.1

- Added **MARKET MOVERS** with Drops >20%, Rises >20%, and All changes; works from the second scan, while high-confidence OPPORTUNITIES still require two older snapshots.
- Added previous scan price and observed peak quantity to exported `market_latest.csv`, and new `market_movers.csv`.
- Only compare consecutive scans from the same market.
- No order book or automatic trading is implied; do not mistake price movement for realised profit.

## Roadmap

- Verify the passive Bridge addon on the live Forever client, and handle any differences in event timing.
- More complete equipment-auction/stack analysis and accurate listing deposits.
- Price-depth and sell-through proxies using multiple snapshots, with explicit uncertainty.
- Optional user-controlled near-live screen capture bridge (only if compliant with game rules and tested).

### One-command future releases

Once your GitHub repo exists, you can also publish a new version from PowerShell with:

```powershell
powershell -ExecutionPolicy Bypass -File .\PUBLISH_RELEASE.ps1 -Version 0.3.1
```

The script stages only project source files (never the live WoW `WTF` contents), bumps the version, commits, pushes, and tags. The GitHub Actions workflow builds and releases the new EXE automatically. **Review your Git diff and verify the configured remote before publishing.**

## Trading example from your first scan (5 November 2026)

Auctionator recorded these **asking-price minima**, NOT proven fair values or confirmed sales:

| Item | Item ID | Scanned min ask | Scan's peak observed qty |
| --- | ---: | ---: | ---: |
| Linen Cloth | 2589 | 22c | 5,348 |
| Copper Ore | 2770 | 18c | 6,063 |
| Copper Bar | 2840 | 18c | 5,055 |
| Light Leather | 2318 | 20c | 3,287 |
| Peacebloom | 2447 | 11c | 5,887 |
| Silverleaf | 765 | 10c | 5,815 |

No purchases can be justified solely from this single snapshot: none of these numbers tells you future demand or whether the lowest stack remains. Compare a later saved scan, inspect live listings and calculate fees before buying.


## Optional phone wallet alert (development branch)

Settings → PHONE ALERTS lets you send a notification to your Android phone via
[ntfy](https://ntfy.sh/) when your **live character money** crosses a configurable
silver threshold (default **30 silver / 3,000 copper**).

1. Install ntfy on the phone.
2. Open **PHONE ALERTS**, choose **Generate private topic + copy**, and subscribe
   to that exact topic in the phone's ntfy app.
3. Turn on the alert, set the target to 30, and select **Save phone alert settings**.
4. Use **Send test to phone** to verify delivery.

The Windows desktop app must be running and receiving **live addon state frames**
(the WoW data strip must be visible). Use **/ft walletstream on** in WoW to
keep live money updates flowing when the auction house is closed, including at
NPC vendors. It is optional and leaves the 768x3 pixel strip visible during
normal gameplay. **/ft walletstream off** restores AH-only operation.
SavedVariable balances, old scans and manually-entered starting cash **never trigger** the alert. Notifications fire
once when the balance moves from **below** the threshold to **at/above** it;
the trigger rearms if the balance falls below. Starting the app already over
the threshold only establishes a baseline, rather than spamming the phone.

This uses ntfy.sh's public push service and sends a message containing the wallet
balance. The randomly generated topic is the access secret and must not be
shared. Messages are sent asynchronously and use no additional auction-house
requests. Phone alerts are **off by default**.
