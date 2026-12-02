# WoW Forever Trader

[![Download for Windows](https://img.shields.io/badge/Download_for_Windows-0078D4?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/simon-hirst/wow-forever-trader/releases/latest/download/ForeverTrader.exe)
[![Download Source & Addon](https://img.shields.io/badge/Download_Source_%26_Addon-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://github.com/simon-hirst/wow-forever-trader/releases/latest/download/ForeverTrader-source.zip)

[![Latest release](https://img.shields.io/github/v/release/simon-hirst/wow-forever-trader)](https://github.com/simon-hirst/wow-forever-trader/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/simon-hirst/wow-forever-trader/total)](https://github.com/simon-hirst/wow-forever-trader/releases)
[![Build](https://github.com/simon-hirst/wow-forever-trader/actions/workflows/windows-release.yml/badge.svg)](https://github.com/simon-hirst/wow-forever-trader/actions/workflows/windows-release.yml)
[![License](https://img.shields.io/github/license/simon-hirst/wow-forever-trader)](LICENSE)
[![Stars](https://img.shields.io/github/stars/simon-hirst/wow-forever-trader)](https://github.com/simon-hirst/wow-forever-trader/stargazers)
[![Platform](https://img.shields.io/badge/Platform-Windows%2011-0078D4)](https://github.com/simon-hirst/wow-forever-trader/releases/latest)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Lua](https://img.shields.io/badge/Addon-Lua-2C2D72?logo=lua&logoColor=white)](https://www.lua.org/)
[![SQLite](https://img.shields.io/badge/Storage-SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

**A desktop market terminal for the WoW Forever Auction House.**

Forever Trader is a free Windows desktop application for researching Auction House prices, identifying potential vendor flips, monitoring price movements and tracking your actual trading activity in WoW Forever.

It reads local Auctionator SavedVariables and, with the optional Forever Trader Bridge addon, captures detailed price tiers and trading receipts from searches and transactions you perform in-game. All market analysis and journal data are stored locally.

The project is designed for manual trading. The desktop app does not place auctions, buy items or automate gameplay. An optional, separately installed auxForever overlay provides user-clicked shortcuts with safeguards; it does not buy or confirm automatically.

## Features

- **Market dashboard** — Browse imported Auction House price observations and your last saved wallet balance.
- **Market movers** — Compare recorded prices and availability across distinct Auctionator snapshots.
- **Order book** — Inspect captured price tiers, depth, affordability and possible resale gaps.
- **Vendor flips** — Identify listings that may be cheaper than their NPC vendor value.
- **Watchlist** — Set personal price targets and receive alerts when newly imported snapshots match them.
- **Trading journal** — Record purchases and sales with FIFO cost accounting, auction commission and manually entered fees.
- **Automatic activity tracking** — Import evidence-backed Auction House purchases and NPC sales from the Bridge addon.
- **Wallet history** — Track observed wallet changes, including activity that cannot be confidently matched to individual trades.
- **Risk controls** — Account for available cash, a configurable reserve and limits on speculative positions.
- **Local exports** — Export CSV data and a ZIP for independent analysis or optional AI-assisted research.
- **Automatic update checks** — User-approved updates for both the Windows executable and Python source, verified against published SHA-256 checksums.
- **Local storage** — No Forever Trader account or central market-data server required.

## Download

### Windows 11 (64-bit)

[![Download ForeverTrader.exe](https://img.shields.io/badge/Download_ForeverTrader.exe-0078D4?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/simon-hirst/wow-forever-trader/releases/latest/download/ForeverTrader.exe)

[![Download Companion Addon & Source](https://img.shields.io/badge/Download_Companion_Addon_%26_Source-3776AB?style=for-the-badge&logo=github&logoColor=white)](https://github.com/simon-hirst/wow-forever-trader/releases/latest/download/ForeverTrader-source.zip)

The standalone executable does not require Python. Download the source ZIP as well if you want to install the companion addon or optional auxForever overlay.

See [all releases](https://github.com/simon-hirst/wow-forever-trader/releases) for version history and checksum files.

> Windows may display a warning for an unsigned executable. Review the source or build the application yourself if you prefer. Checksum verification detects corruption or a mismatch with the published asset; it is not proof of publisher identity.

## Quick start

1. Install and enable **Auctionator** in your WoW Forever client. auxForever is optional for basic market tracking.
2. Perform an Auctionator scan and type `/reload` in-game (or log out) to save its market data.
3. Download and launch `ForeverTrader.exe`.
4. Open **Settings** and select your `Auctionator.lua` SavedVariables file if it was not detected automatically.
5. Set your starting bankroll and reserve to match your own character. The included defaults originated from a small test bankroll, not a recommendation for every player.
6. Click **Refresh file** to import your saved scan.
7. Use **MARKET MOVERS** after another distinct scan, set up your **WATCHLIST**, or install the companion addon for detailed price tiers and receipts.

### Finding your SavedVariables

The typical location is:

```text
World of Warcraft\_forever_\WTF\Account\<account>\SavedVariables\
```

| File | Purpose |
| --- | --- |
| `Auctionator.lua` | Stored market observations (Auctionator dbversion 8 CBOR format) |
| `auxForever.lua` | Optional item-name lookup |
| `ForeverTraderBridge.lua` | Captured price tiers, wallet changes and trading receipts |

The desktop app can look for the optional files beside `Auctionator.lua`.

> **Important:** WoW writes SavedVariables on `/reload` or logout. Forever Trader watches saved files roughly every four seconds, but it cannot see unsaved changes in the game client. Always recheck live listings before trading.

## Companion addon

The optional **ForeverTraderBridge** addon is required for detailed price-depth capture and automatic transaction receipts. Basic Auctionator analysis does not require it.

### Install the Bridge

1. Download and extract `ForeverTrader-source.zip` from [the latest release](https://github.com/simon-hirst/wow-forever-trader/releases/latest).
2. Completely close WoW Forever.
3. Double-click `INSTALL_ADDON_WINDOWS.cmd` in the extracted folder, supplying your AddOns directory if prompted.
4. Restart WoW Forever and enable **Forever Trader Bridge** on the character-selection addon list.
5. Open the Auction House and perform a detailed item search using auxForever, Auctionator or the default interface.
6. Type `/ftb` to check captured order books, then `/reload` to save the data.
7. In the desktop app, refresh the files and open **ORDER BOOK** or **AUTO ACTIVITY**. Select the Bridge SavedVariables path in Settings if automatic discovery fails.

For manual installation, copy the `wow_addon/ForeverTraderBridge` folder into:

```text
World of Warcraft\_forever_\Interface\AddOns\ForeverTraderBridge\
```

`ForeverTraderBridge.toc` must be directly inside that folder.

### In-game commands

| Command | Purpose |
| --- | --- |
| `/ftb` | Display the number of captured item books |
| `/ftmoney` | Display the last recorded wallet balance and transaction event count |
| `/reload` | Save addon data to disk and reload the interface |

The Bridge listens to game search-result and transaction events. It captures only items you actually search for and does not issue its own Auction House queries or transmit data over the internet.

**Upgrading from a version before v0.3.0?** Reinstall the Bridge with WoW closed to enable the newer receipt and wallet-tracking format. Old transactions cannot be retroactively reconstructed.

## Market analysis

### Auctionator snapshots

Forever Trader decodes Auctionator's local dbversion 8 CBOR market database. It uses recorded minimum asking prices, daily low/high observations and peak observed availability.

Distinct scan timestamps are used for comparisons. Repeated writes with the same scan timestamp update that observation rather than artificially increasing the number of independent scans.

**MARKET MOVERS** displays price increases and decreases starting with your second distinct scan. The stronger `RECHECK` signal requires at least two earlier observations, a drop of at least 20% below their median, positive recorded availability and sufficient unreserved cash.

### Order book and vendor flips

The Bridge adds detailed price tiers from completed searches. The app separates potential vendor trades from speculative resale candidates.

| Signal | Meaning |
| --- | --- |
| `VENDOR` | Potential below-vendor opportunity; verify the live price and NPC payout |
| `INSPECT` | Possible commodity resale gap worth manually investigating |
| `CAUTION` / `REVIEW` | Insufficient certainty or a case requiring manual checks |
| `PARTIAL` | Incomplete search results |
| `STALE` | Captured depth is over ten minutes old |
| `SKIP` | Candidate does not pass the applicable checks |
| `RECHECK` | Historical asking-price change worth investigating |

Speculative depth analysis defaults to at most 25% of unreserved cash and five units in a cheap tier. These source-level limits are not a guarantee of profit. Equipment auctions with varying stack sizes require additional manual review.

**A low asking price is not a sale, fair value or proof of demand.** Observed availability is not sales volume. Speculative resale estimates do not include listing deposits. Check the live listing, item quantity, actual vendor price and applicable fees before buying.

## Trade journal and automatic receipts

Forever Trader supports manual entries as well as conservative imports from the Bridge.

| Receipt | How it is handled |
| --- | --- |
| Confirmed AH buy | A successful purchase matched to one wallet debit and a known quantity |
| Confirmed NPC sell | Item decreases whose known NPC prices exactly explain the wallet gain |
| Review | Ambiguous activity, mixed transactions or missing evidence; excluded from automatic profit totals |
| Wallet change | Observed cash movement, with character, time and context; not automatically a trade |

Confirmed receipts are imported once into the FIFO journal. The journal distinguishes Auction House sales (5% commission in its current model) from vendor sales (no AH commission). Manually entered fees and deposits can be included in the accounting.

Use **Verify selected receipt** only after checking the actual item, quantity and total copper. **Complete NPC flip** is for an already-executed buy and vendor sale that have not been separately logged.

The last saved wallet is a game observation, not an extrapolation from the journal. Wallet changes can lag until `/reload`, and unmatched auction mail, repairs, bids and other activity require manual bookkeeping.

## Optional quick-sniper overlay

The separate auxForever patch adds a manual-click, cursor-adjacent shortcut for potential vendor deals. It uses auxForever's existing selection, live price refresh and Buy/Confirm mechanism. Each buy and confirmation requires a separate user action.

### Installation

With WoW completely closed and auxForever already installed, run from the extracted source ZIP in PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\INSTALL_QUICK_SNIPE_WINDOWS.ps1
```

Restart the game afterwards. To uninstall the patch, close WoW and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\INSTALL_QUICK_SNIPE_WINDOWS.ps1 -Uninstall
```

Review the script before running it. The overlay limits commodity orders to five units, estimates spending against a 5s reserve and disables its Confirm shortcut if the actual server quote would breach that reserve. It also prevents switching items while the existing buy bar holds an outstanding quote.

> This optional patch is experimental and has not been validated in a live WoW Forever client. Check server rules before installing it, back up your addon, and test with one low-value vendor-only trade. The desktop app and Bridge can be used without the overlay. No claim is made that the overlay or addon has been approved by the server operator.

## Settings

| Setting | Purpose |
| --- | --- |
| Auctionator file | Select the saved market database |
| auxForever file | Optional additional item names |
| Bridge file | Select the saved order-book and receipt data |
| Bankroll and reserve | Configure your own cash and risk assumptions |
| Watchlist targets | Set item-specific price thresholds in the Watchlist tab |
| GitHub repository | Select a trusted source for application updates |
| Bridge sync | Optionally keep an existing Bridge installation synced with app updates |

Some advanced scoring limits are configurable in the source rather than the settings interface.

## Data exports and privacy

Forever Trader stores its trading data locally in:

```text
%APPDATA%\ForeverTrader\market.sqlite3
```

Use **Export for ChatGPT** to produce a ZIP of market and trading data for optional manual analysis. An AI service is not required to use the desktop application.

Exports include data such as:

- `market_latest.csv` — latest market observations
- `market_movers.csv` — changes across scans
- `order_books.csv` — captured price tiers
- `wallet_changes.csv` — recorded wallet deltas
- Trading journal and market history data

Review your exports before sharing: they may contain your character name, wallet balance and transaction history. Never share your entire WTF folder or account credentials.

Market data is not automatically uploaded by the desktop app or Bridge. Update checks contact your configured GitHub repository. The application stores no seller identities in its captured order books.

## Updating

Forever Trader checks GitHub Releases on startup and approximately every 20 minutes. It asks before installing a newer version and supports both the compiled executable and Python-source installation.

Updates verify the SHA-256 checksum published with the corresponding release asset, then replace application files and restart. Your data under `%APPDATA%\ForeverTrader` is preserved. Use a repository you trust; a checksum alone is not a cryptographic publisher signature.

You can also update manually:

1. Close the desktop app.
2. Download the latest executable or source ZIP from [GitHub Releases](https://github.com/simon-hirst/wow-forever-trader/releases/latest).
3. Replace the application files and restart.
4. Reinstall the Bridge with WoW closed if the release includes addon changes, or use the optional Bridge sync setting for an already installed addon.

## Troubleshooting

### The market dashboard is empty or outdated

- Confirm Auctionator is installed and has completed a scan.
- Type `/reload` or log out to save its data.
- Verify the path to `Auctionator.lua` in Settings.
- Click **Refresh file**.
- Check that your Auctionator database format is supported (dbversion 8 CBOR).

### The order book is empty

- Install and enable Forever Trader Bridge.
- Make a detailed item search in-game, not just a general browse.
- Run `/ftb` and then `/reload`.
- Verify the Bridge SavedVariables path in Settings.

### The wallet or profit is wrong

Check `/ftmoney`, save with `/reload`, and review **AUTO ACTIVITY**. Ambiguous receipts are deliberately excluded from realised-profit totals. Do not duplicate automatically imported trades with manual journal entries.

### The quick-sniper overlay is stuck

Use at least v0.3.3, reinstall the optional patch with WoW closed, and restart the client. If it remains unreliable, uninstall the patch and use the original auxForever interface.

### Reporting an issue

[Open an issue](https://github.com/simon-hirst/wow-forever-trader/issues/new) with your application version, WoW client version, addon versions, reproduction steps and any relevant error messages. Remove private account details and review data exports before attaching them.

## Run from source

### Requirements

- Windows 11
- Python 3 (the release workflow uses Python 3.12)
- Git, if cloning the repository

The desktop app uses the Python standard library; running from source does not require installing pip dependencies. A Windows Python installation should include Tkinter.

```powershell
git clone https://github.com/simon-hirst/wow-forever-trader.git
cd wow-forever-trader
python app.py
```

Alternatively, double-click `START_WINDOWS.cmd` after extracting the source archive.

### Run tests

```powershell
python -m unittest discover -s tests -v
```

### Build a standalone Windows executable

Double-click `BUILD_WINDOWS_EXE.cmd`, or run:

```powershell
python -m pip install --upgrade pyinstaller
python -m PyInstaller --clean --noconfirm --onefile --windowed --name ForeverTrader --paths . --add-data "wow_addon;wow_addon" app.py
```

The resulting executable is `dist\ForeverTrader.exe` and does not require Python on the target PC.

## Project structure

```text
wow-forever-trader/
├── .github/workflows/windows-release.yml
├── app.py
├── trader/
│   ├── __init__.py
│   ├── auctionator.py
│   ├── bridge.py
│   ├── market.py
│   ├── orderbook.py
│   ├── seed_names.py
│   ├── ui.py
│   ├── updater.py
│   ├── addon_sync.py
│   └── source_update_helper.py
├── wow_addon/ForeverTraderBridge/
├── scripts/
├── tools/
├── tests/
├── START_WINDOWS.cmd
├── BUILD_WINDOWS_EXE.cmd
├── INSTALL_ADDON_WINDOWS.cmd
├── INSTALL_QUICK_SNIPE_WINDOWS.ps1
├── PUBLISH_RELEASE.ps1
└── README.md
```

## Automated builds and releases

GitHub Actions runs the test suite on Windows, packages the app using PyInstaller and prepares source and checksum assets. The workflow runs on main-branch pushes and version tags (and supports manual dispatch). It publishes the version from `trader/__init__.py` when that release does not already exist.

Release assets:

| File | Description |
| --- | --- |
| `ForeverTrader.exe` | Standalone Windows app |
| `ForeverTrader.exe.sha256` | Executable checksum |
| `ForeverTrader-source.zip` | Source code, companion addon and scripts |
| `ForeverTrader-source.zip.sha256` | Source ZIP checksum |

Maintainers can use the included release script, after reviewing changes and verifying the configured remote:

```powershell
powershell -ExecutionPolicy Bypass -File .\PUBLISH_RELEASE.ps1 -Version 0.3.4
```

The version above is an example for a future release. See the [release workflow](.github/workflows/windows-release.yml) for the implementation.

## Project status

Forever Trader is an early-stage project targeting WoW Forever 1.60.1 and Auctionator's dbversion 8 format. Parsing and analytics are covered by automated tests, but the Bridge's newer transaction tracking and optional quick-sniper overlay still require live-client validation.

### Recent changes

- **v0.3.3:** Fixed quick-sniper selection handling and added quantity, reserve and outstanding-quote safeguards.
- **v0.3.2:** Improved purchase evidence and merchant receipt tracking; introduced wallet delta exports and the optional manual-click overlay.
- **v0.3.1:** Fixed Windows SQLite connection cleanup during tests and updates.
- **v0.3.0:** Added automatic trading receipts, saved-wallet tracking and updates for both source and executable installations.
- **v0.2.x:** Introduced detailed order books, vendor-flip tracking and independent scan deduplication.

See [CHANGELOG.md](CHANGELOG.md) and [GitHub Releases](https://github.com/simon-hirst/wow-forever-trader/releases) for version history.

## Roadmap

- [ ] Validate Bridge events and receipt accuracy in live WoW Forever sessions
- [ ] Improve equipment and variable-stack auction analysis
- [ ] Improve listing-deposit accounting
- [ ] Research depth and sell-through proxies without claiming observed asking prices are sales
- [ ] Improve onboarding and diagnostics for new users

## Contributing

Bug reports, feature suggestions and implementation feedback are welcome.

- [Report a bug](https://github.com/simon-hirst/wow-forever-trader/issues/new)
- [Browse existing issues](https://github.com/simon-hirst/wow-forever-trader/issues)
- [View the source](https://github.com/simon-hirst/wow-forever-trader)

When proposing a change, describe the behaviour, include reproduction steps or test cases, and run the test suite. Do not commit real player exports or account data.

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidelines and [SECURITY.md](SECURITY.md) for private security reporting.

## Acknowledgements

Forever Trader builds on the market data made available by Auctionator, the optional item-name data and manual Sniper interface of auxForever, and WoW Forever's in-game auction events.

Built with Python, Tkinter, Lua, SQLite and PyInstaller.

## Disclaimer

Forever Trader is an independent community project. It is not affiliated with or endorsed by Blizzard Entertainment, the WoW Forever server operators or the maintainers of Auctionator or auxForever.

The project is a market-research and bookkeeping tool, not a trading bot. Its estimates are not guarantees of profit, and users remain responsible for all in-game transactions. Always follow the applicable server rules and verify live data before trading or installing optional patches.

## Licence

Forever Trader is released under the [MIT Licence](LICENSE). You may use, modify and redistribute the project’s MIT-licensed code under those terms. Third-party software and data remain subject to their respective licences and terms.

---

**If you find Forever Trader useful, consider giving the repository a star!**

[![Star on GitHub](https://img.shields.io/badge/Star_on_GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/simon-hirst/wow-forever-trader)
[![Report a Bug](https://img.shields.io/badge/Report_a_Bug-red?style=for-the-badge&logo=github&logoColor=white)](https://github.com/simon-hirst/wow-forever-trader/issues/new)
[![Download](https://img.shields.io/badge/Download_Forever_Trader-0078D4?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/simon-hirst/wow-forever-trader/releases/latest)
