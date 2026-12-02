# WoW Forever Trader

[![Download for Windows](https://img.shields.io/badge/Download_for_Windows-0078D4?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/simon-hirst/wow-forever-trader/releases/latest/download/ForeverTrader.exe)
[![Download Source & Addon](https://img.shields.io/badge/Download_Source_%26_Addon-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://github.com/simon-hirst/wow-forever-trader/releases/latest/download/ForeverTrader-source.zip)

[![Latest Release](https://img.shields.io/github/v/release/simon-hirst/wow-forever-trader)](https://github.com/simon-hirst/wow-forever-trader/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/simon-hirst/wow-forever-trader/total)](https://github.com/simon-hirst/wow-forever-trader/releases)
[![CI](https://github.com/simon-hirst/wow-forever-trader/actions/workflows/windows-release.yml/badge.svg)](https://github.com/simon-hirst/wow-forever-trader/actions/workflows/windows-release.yml)
[![License](https://img.shields.io/github/license/simon-hirst/wow-forever-trader)](LICENSE)
[![Stars](https://img.shields.io/github/stars/simon-hirst/wow-forever-trader)](https://github.com/simon-hirst/wow-forever-trader/stargazers)
[![Platform](https://img.shields.io/badge/Platform-Windows%2011-0078D4)](https://github.com/simon-hirst/wow-forever-trader/releases/latest)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Lua](https://img.shields.io/badge/Addon-Lua-2C2D72?logo=lua&logoColor=white)](https://www.lua.org/)
[![SQLite](https://img.shields.io/badge/Storage-SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

**Your desktop market terminal for the WoW Forever Auction House.**

Forever Trader is a free and open-source Windows desktop application for researching Auction House prices, identifying potential vendor flips, monitoring price movements and tracking your actual trading activity in WoW Forever.

It reads local Auctionator SavedVariables and, with the optional Forever Trader Bridge addon, captures detailed price tiers and trading receipts from searches and transactions you perform in-game.

All market analysis and journal data are stored locally on your computer.

Built with Python, Tkinter, Lua and SQLite, Forever Trader is designed to provide useful market insights without requiring an external server, subscription or account.

> **Powered by the WoW Forever addon community.**
>
> Forever Trader builds upon market data made available by Auctionator, optional item-name data from auxForever, and WoW Forever's in-game Auction House events.
>
> Please support the addon developers whose work makes this project possible.

## Features

- **Market dashboard** — Browse imported Auction House price observations and your last saved wallet balance.
- **Market movers** — Compare recorded prices and availability across distinct Auctionator snapshots.
- **Order book analysis** — Inspect captured price tiers, market depth, affordability and potential resale gaps.
- **Vendor flip detection** — Identify listings that may be cheaper than their NPC vendor value.
- **Price watchlists** — Set personal price targets and receive alerts when newly imported snapshots match them.
- **Trading journal** — Record purchases and sales with FIFO cost accounting, auction commission and manually entered fees.
- **Automatic activity tracking** — Import evidence-backed Auction House purchases and NPC sales using the companion addon.
- **Wallet history** — Track observed wallet changes, including activity that cannot be confidently matched to individual trades.
- **Risk controls** — Account for available cash, a configurable reserve and limits on speculative positions.
- **Optional quick-sniper overlay** — Manual-click shortcuts for potential vendor deals through auxForever.
- **Local exports** — Export CSV data and ZIP archives for independent or optional AI-assisted analysis.
- **Automatic update checks** — User-approved updates for both Windows executables and Python source installations.
- **Download verification** — Updates are checked against published SHA-256 checksums.
- **Portable** — The standalone Windows executable requires no Python installation.
- **Privacy-friendly** — No account required and no central market-data server.
- **Completely free** — No subscriptions, advertisements or paid features.

## Download

### Windows 11 (64-bit)

[![Download ForeverTrader.exe](https://img.shields.io/badge/Download_ForeverTrader.exe-0078D4?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/simon-hirst/wow-forever-trader/releases/latest/download/ForeverTrader.exe)

[![Download Companion Addon & Source](https://img.shields.io/badge/Download_Companion_Addon_%26_Source-3776AB?style=for-the-badge&logo=github&logoColor=white)](https://github.com/simon-hirst/wow-forever-trader/releases/latest/download/ForeverTrader-source.zip)

The standalone executable does not require Python.

Download the source ZIP as well if you want to install the companion addon or optional auxForever overlay.

Alternatively, browse [all releases](https://github.com/simon-hirst/wow-forever-trader/releases) for previous versions and checksum files.

> **Note:** Forever Trader is currently unsigned. Windows SmartScreen may display a warning when launching it for the first time. You can inspect the source code or build the application yourself if you prefer.

## Installation

### Quick start

1. Install and enable **Auctionator** in your WoW Forever client.
2. Perform an Auctionator scan.
3. Type `/reload` in-game or log out to save its market data.
4. Download and launch `ForeverTrader.exe`.
5. Open **Settings**.
6. Select your `Auctionator.lua` SavedVariables file if it was not detected automatically.
7. Configure your starting bankroll and reserve to match your character.
8. Click **Refresh file** to import your saved scan.

You can now use the market dashboard, watchlist and market movers features.

Install the optional companion addon to unlock detailed price-depth analysis and automatic trading receipts.

### Finding your SavedVariables

The typical location is:

```text
World of Warcraft\_forever_\WTF\Account\<account>\SavedVariables\
```

| File | Purpose |
| --- | --- |
| `Auctionator.lua` | Stored Auction House market observations |
| `auxForever.lua` | Optional additional item-name lookup |
| `ForeverTraderBridge.lua` | Captured price tiers, wallet changes and trading receipts |

Forever Trader can automatically look for the optional files beside `Auctionator.lua`.

> **Important:** WoW writes SavedVariables to disk when you use `/reload` or log out. Forever Trader checks saved files approximately every four seconds, but it cannot access unsaved changes inside the game client. Always verify live listings before making a purchase.

## Companion addon

Forever Trader includes an optional in-game addon called **ForeverTraderBridge**.

The Bridge is required for detailed price-depth capture and automatic transaction receipts. Basic Auctionator market analysis does not require it.

### Installation

1. Download `ForeverTrader-source.zip` from the [latest release](https://github.com/simon-hirst/wow-forever-trader/releases/latest).
2. Extract the archive.
3. Completely close WoW Forever.
4. Double-click `INSTALL_ADDON_WINDOWS.cmd`.
5. Supply your WoW AddOns directory if prompted.
6. Restart WoW Forever.
7. Enable **Forever Trader Bridge** in the character-selection addon list.
8. Open the Auction House and perform a detailed item search.
9. Type `/ftb` to check whether the addon has captured any order books.
10. Type `/reload` to save the captured data.
11. Refresh the files in the desktop application.

You can now use the **ORDER BOOK** and **AUTO ACTIVITY** tabs.

### Manual addon installation

Copy the following directory:

```text
wow_addon/ForeverTraderBridge
```

Into your WoW Forever AddOns directory:

```text
World of Warcraft\_forever_\Interface\AddOns\
```

The resulting structure should be:

```text
AddOns/
└── ForeverTraderBridge/
    ├── ForeverTraderBridge.toc
    └── ForeverTraderBridge.lua
```

### In-game commands

| Command | Description |
| --- | --- |
| `/ftb` | Display the number of captured item order books |
| `/ftmoney` | Display the last recorded wallet balance and transaction event count |
| `/reload` | Save addon data to disk and reload the game interface |
| `/ftquick` | Toggle the optional quick-sniper overlay, if installed |

The Bridge listens to game search-result and transaction events.

It captures only items you actually search for and does not issue its own Auction House queries, place bids, purchase items or transmit data over the internet.

### Upgrading the Bridge

If you are upgrading from a version before v0.3.0, reinstall the Bridge with WoW closed to enable the newer receipt and wallet-tracking format.

Old transactions cannot be retroactively reconstructed.

## How it works

Forever Trader combines locally saved market observations with optional detailed search results and transaction events.

The application:

1. Reads Auctionator's saved market database.
2. Imports new observations into a local SQLite database.
3. Compares prices across distinct market scans.
4. Identifies potential opportunities using configurable risk assumptions.
5. Imports captured order books and transaction receipts from the Bridge.
6. Updates your market dashboard, watchlist and trading journal.

All analysis is performed locally.

Forever Trader is a market-research and bookkeeping tool, not an autonomous trading bot.

## Market analysis

### Auctionator snapshots

Forever Trader decodes Auctionator's local dbversion 8 CBOR market database.

The available observations include:

- Last recorded minimum asking price.
- Daily high observed minimum.
- Daily low observed minimum.
- Peak observed daily availability.

Distinct scan timestamps are used for comparisons.

Repeated writes with the same scan timestamp update the existing observation instead of artificially increasing the number of independent scans.

### Market movers

The **MARKET MOVERS** tab displays price increases and decreases across market snapshots.

This feature becomes available after your second distinct scan.

You can inspect significant price movements, compare availability and identify items worth investigating manually.

The stronger `RECHECK` signal requires:

- At least two earlier independent observations.
- A price drop of at least 20% below their median.
- Positive recorded availability.
- Sufficient unreserved cash.

These signals indicate items worth investigating, not guaranteed profitable trades.

### Order book

The Bridge captures detailed price tiers from completed in-game searches.

The desktop application uses this data to examine:

- Current captured asking prices.
- Available quantities at different price tiers.
- Potential resale gaps.
- Affordability.
- Potential NPC vendor profit.
- Speculative position size.

Only items you actually search for are captured.

### Trading signals

| Signal | Description |
| --- | --- |
| `VENDOR` | Potential below-vendor opportunity |
| `INSPECT` | Possible commodity resale gap worth investigating |
| `RECHECK` | Historical asking-price change worth investigating |
| `CAUTION` | Opportunity requires additional checks |
| `REVIEW` | Insufficient certainty or manual review required |
| `PARTIAL` | Incomplete search results |
| `STALE` | Captured price depth is more than ten minutes old |
| `SKIP` | Candidate does not pass applicable checks |

Speculative depth analysis defaults to a maximum of 25% of unreserved cash and five units in a cheap price tier.

These advanced limits are configurable in the source.

Equipment auctions with varying stack sizes require additional manual review.

> **Important:** A low asking price is not proof of demand, fair value or a completed sale. Observed availability is not sales volume. Speculative resale estimates do not include listing deposits. Always check live listings, quantities, actual vendor prices and applicable fees before trading.

## Vendor flips

The **VENDOR FLIPS** tab identifies items that may be listed on the Auction House for less than their NPC vendor sale price.

Unlike speculative Auction House resale opportunities, vendor flips do not depend on another player buying the item afterwards.

The application calculates potential opportunities using available market information and known NPC prices.

Before buying:

1. Verify the live Auction House price.
2. Confirm the quantity being purchased.
3. Confirm the item's actual vendor sale value.
4. Ensure sufficient cash remains after the purchase.

Forever Trader does not automatically execute purchases or vendor sales.

## Trading journal

The trading journal records purchases, sales, inventory costs and realised profit.

It supports:

- Manual purchase records.
- Manual sale records.
- Automatic receipt imports.
- FIFO inventory cost accounting.
- Auction House commission.
- NPC vendor sales.
- Manually entered fees and deposits.
- Realised vendor trading profit.

The current accounting model applies a 5% commission to Auction House sales and no Auction House commission to NPC vendor sales.

The **Complete NPC flip** action records an already-completed Auction House purchase and NPC sale in one operation.

Do not use this action if either side of the transaction has already been recorded.

## Automatic activity tracking

The Bridge records selected transaction events from the game and attempts to match them against wallet and inventory changes.

Only sufficiently supported transactions are automatically imported into the trading journal.

| Receipt | Description |
| --- | --- |
| Confirmed AH buy | Successful purchase matched to one wallet debit and a known quantity |
| Confirmed NPC sell | Item decreases whose known vendor prices exactly explain the wallet gain |
| Review | Ambiguous activity, mixed transactions or missing evidence |
| Wallet change | Observed cash movement, not automatically a trade |

Confirmed receipts are imported once into the FIFO trading journal.

Ambiguous transactions are excluded from automatic realised-profit calculations.

Use **Verify selected receipt** only after checking the actual item, quantity and total copper involved.

### Wallet tracking

The application records your character's last saved wallet balance.

This is an observed game balance, not an extrapolation from your trading journal.

Wallet changes may lag until `/reload` or logout.

Some activities, including repairs, bids, auction mail payouts and mixed transactions, may require manual bookkeeping.

## Watchlist

The **WATCHLIST** tab allows you to configure personal buy-price thresholds for individual items.

When a newly imported market snapshot matches a configured threshold, the application can alert you.

These alerts are based on saved market observations and do not represent guaranteed live availability.

Always inspect the current listing before purchasing.

## Optional quick-sniper overlay

Forever Trader includes an experimental, separately installed patch for auxForever's Sniper interface.

The overlay provides a manual-click shortcut near your cursor when a potential vendor deal is detected.

It uses auxForever's existing selection, live price refresh and Buy/Confirm mechanism.

Each purchase and confirmation requires a separate user action.

### Safeguards

- Commodity orders are limited to a maximum of five units through the overlay.
- Spending is estimated against a 5s reserve.
- The overlay's confirmation shortcut is disabled if the actual server quote would breach that reserve.
- Switching to another item is prevented while an outstanding quote remains in the existing buy bar.
- No purchases or confirmations are performed automatically.

### Installing the overlay

Ensure auxForever is installed and WoW is completely closed.

Open PowerShell inside the extracted Forever Trader source directory:

```powershell
powershell -ExecutionPolicy Bypass -File .\INSTALL_QUICK_SNIPE_WINDOWS.ps1
```

Restart WoW afterwards.

Use `/ftquick` to toggle the overlay.

### Uninstalling the overlay

Close WoW and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\INSTALL_QUICK_SNIPE_WINDOWS.ps1 -Uninstall
```

The patch is optional. The desktop application and Bridge can be used without it.

> **Experimental feature:** The overlay and newer Bridge transaction-tracking features still require live-client validation. Review the installation script, back up your addon, check the applicable server rules and test with a single low-value vendor trade. No claim is made that these features have been approved by the server operator.

## Settings

Forever Trader includes a built-in settings interface.

| Setting | Description |
| --- | --- |
| Auctionator file | Select the saved market database |
| auxForever file | Optional additional item names |
| Bridge file | Select saved order-book and receipt data |
| Starting bankroll | Configure your own starting cash |
| Cash reserve | Set the minimum amount of cash to retain |
| Watchlist targets | Configure item-specific price thresholds |
| GitHub repository | Select a trusted application update source |
| Bridge sync | Optionally synchronise an existing Bridge installation with application updates |

Some advanced scoring and risk limits are configurable in the source rather than the graphical settings interface.

## Data exports

Forever Trader supports exporting market and transaction data for independent analysis.

Use **Export for ChatGPT** to create a ZIP archive containing relevant market observations and trading information.

An AI service is entirely optional and is not required to use Forever Trader.

Exported files include data such as:

| File | Description |
| --- | --- |
| `market_latest.csv` | Latest recorded market observations |
| `market_movers.csv` | Price and availability changes across scans |
| `order_books.csv` | Captured price tiers and market depth |
| `wallet_changes.csv` | Recorded wallet balance changes |
| Trading journal data | Recorded purchases, sales and profit |
| Market history data | Historical saved observations |

You can use these exports with spreadsheet software, your own analysis tools or an AI assistant.

Review all exports before sharing them, as they may contain your character name, wallet balance and trading history.

Never share your entire WoW WTF directory or account credentials.

## Privacy

Forever Trader is designed to keep market and trading data on your computer.

- No Forever Trader account required.
- No central market-data server.
- No automatic uploading of trading data.
- No automatic uploading of SavedVariables.
- No seller identities stored in captured order books.
- Local SQLite storage.

Application update checks contact your configured GitHub repository.

Market exports are only shared when you explicitly choose to share them.

### Local storage

Forever Trader stores its trading database at:

```text
%APPDATA%\ForeverTrader\market.sqlite3
```

Application settings and trading history are retained under:

```text
%APPDATA%\ForeverTrader\
```

Do not publicly share your local database or exported files without reviewing them for personal information.

## Updating

Forever Trader includes built-in application update checking.

The application checks GitHub Releases on startup and approximately every 20 minutes.

Both the standalone Windows executable and Python-source installations support updates.

When a newer version is available, Forever Trader:

1. Detects the published GitHub Release.
2. Asks for permission to install the update.
3. Downloads the appropriate release asset.
4. Verifies its published SHA-256 checksum.
5. Replaces the relevant application files.
6. Restarts the application.

Your local trading database and settings are preserved.

Always use a GitHub repository you trust. A checksum verifies download integrity but does not establish publisher identity.

### Manual updates

You can also update manually:

1. Completely close Forever Trader.
2. Download the latest executable or source ZIP from [GitHub Releases](https://github.com/simon-hirst/wow-forever-trader/releases/latest).
3. Replace the application files.
4. Restart Forever Trader.

If the release contains changes to the companion addon, reinstall the Bridge with WoW closed or use the optional Bridge synchronisation setting for an already installed addon.

## Troubleshooting

### The market dashboard is empty or outdated

- Confirm Auctionator is installed and enabled.
- Perform an Auction House scan.
- Type `/reload` or log out to save its data.
- Verify the `Auctionator.lua` path in Settings.
- Click **Refresh file**.
- Confirm that your Auctionator database uses the supported dbversion 8 CBOR format.

### The order book is empty

- Confirm Forever Trader Bridge is installed and enabled.
- Perform a detailed item search in-game.
- Run `/ftb` to check whether an order book was captured.
- Type `/reload`.
- Verify the Bridge SavedVariables path in Settings.

### My wallet balance or realised profit is incorrect

- Run `/ftmoney` in-game.
- Save the data using `/reload`.
- Refresh the desktop application.
- Review the **AUTO ACTIVITY** tab.
- Verify any ambiguous transaction receipts.

Ambiguous transactions are deliberately excluded from automatic realised-profit totals.

Avoid manually recording transactions that have already been imported automatically.

### The quick-sniper overlay is stuck

Ensure you are running at least v0.3.3.

Reinstall the optional patch with WoW closed and restart the client.

If it remains unreliable, uninstall the patch and use the original auxForever interface.

### The application will not update

- Confirm your computer is connected to the internet.
- Verify the configured GitHub repository.
- Check whether a newer release has actually been published.
- Check that the required release assets and checksum files are available.
- Try a manual update from GitHub Releases.

### Reporting a bug

If you encounter an issue, please [open a bug report](https://github.com/simon-hirst/wow-forever-trader/issues/new).

Include:

- Forever Trader version.
- Windows version.
- WoW Forever client version.
- Relevant addon versions.
- Steps to reproduce the issue.
- Relevant error messages.

Remove private account details and review any data exports before attaching them.

## Building from source

Forever Trader is written in Python using Tkinter for the desktop interface, Lua for the companion addon and SQLite for local storage.

### Requirements

- Windows 11
- Python 3 (the release workflow uses Python 3.12)
- Git
- Tkinter

The desktop application uses the Python standard library.

No additional pip packages are required to run the application from source.

### Clone the repository

```bash
git clone https://github.com/simon-hirst/wow-forever-trader.git
cd wow-forever-trader
```

### Run the application

```bash
python app.py
```

Alternatively, double-click:

```text
START_WINDOWS.cmd
```

### Run the tests

```bash
python -m unittest discover -s tests -v
```

### Build a standalone Windows executable

Double-click:

```text
BUILD_WINDOWS_EXE.cmd
```

Alternatively, run the following commands:

```powershell
python -m pip install --upgrade pyinstaller

python -m PyInstaller --clean --noconfirm --onefile --windowed --name ForeverTrader --paths . --add-data "wow_addon;wow_addon" app.py
```

The resulting executable will be available at:

```text
dist\ForeverTrader.exe
```

The compiled executable does not require Python to be installed on the target computer.

## Project structure

```text
wow-forever-trader/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   ├── bug_report.md
│   │   └── feature_request.md
│   ├── workflows/
│   │   └── windows-release.yml
│   └── pull_request_template.md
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
├── wow_addon/
│   └── ForeverTraderBridge/
│       ├── ForeverTraderBridge.toc
│       └── ForeverTraderBridge.lua
├── scripts/
├── tools/
├── tests/
├── app.py
├── START_WINDOWS.cmd
├── START_SILENT_WINDOWS.cmd
├── BUILD_WINDOWS_EXE.cmd
├── INSTALL_ADDON_WINDOWS.cmd
├── INSTALL_QUICK_SNIPE_WINDOWS.ps1
├── PUBLISH_RELEASE.ps1
├── SETUP_GITHUB_WINDOWS.ps1
├── CHANGELOG.md
├── CONTRIBUTING.md
├── SECURITY.md
├── LICENSE
└── README.md
```

| File or directory | Purpose |
| --- | --- |
| `app.py` | Application entry point |
| `trader/auctionator.py` | Auctionator database parsing |
| `trader/bridge.py` | Companion addon data parsing |
| `trader/market.py` | Market analysis and trading data |
| `trader/orderbook.py` | Price-depth and order-book analysis |
| `trader/ui.py` | Desktop graphical interface |
| `trader/updater.py` | Application update checking and download logic |
| `trader/addon_sync.py` | Companion addon synchronisation |
| `wow_addon/` | In-game Lua companion addon |
| `tools/` | Optional integration tools |
| `scripts/` | Packaging and supporting scripts |
| `tests/` | Automated tests |

## Automated releases

Forever Trader uses GitHub Actions to test, build and publish application releases.

The workflow runs on main-branch pushes and version tags, and supports manual dispatch.

The release version is determined by `trader/__init__.py`.

When an unpublished application version is detected, the release workflow:

1. Sets up Python on a Windows runner.
2. Runs the automated test suite.
3. Compiles the standalone Windows executable using PyInstaller.
4. Packages the Python source and companion addon.
5. Generates SHA-256 checksums.
6. Publishes the release assets to GitHub Releases.

### Release assets

| File | Description |
| --- | --- |
| `ForeverTrader.exe` | Standalone Windows application |
| `ForeverTrader.exe.sha256` | Executable checksum |
| `ForeverTrader-source.zip` | Python source, companion addon and scripts |
| `ForeverTrader-source.zip.sha256` | Source archive checksum |

### Publishing a release

Maintainers can use the included publishing script.

For example:

```powershell
powershell -ExecutionPolicy Bypass -File .\PUBLISH_RELEASE.ps1 -Version 0.3.4
```

The version above is an example for a future release.

Review all changes and verify the configured Git remote before publishing.

See the [release workflow](.github/workflows/windows-release.yml) for implementation details.

## Project status

Forever Trader is under active early development.

The application currently targets WoW Forever 1.60.1 and Auctionator's dbversion 8 CBOR database format.

Parsing and analytics are covered by automated tests.

The newer Bridge transaction-tracking features and optional quick-sniper overlay still require additional validation inside the live WoW Forever client.

Bug reports, suggestions and testing feedback are welcome.

## Roadmap

Potential future improvements include:

- [ ] Improved dashboard design
- [ ] Additional market visualisations
- [ ] Improved equipment-auction analysis
- [ ] Improved variable-stack auction analysis
- [ ] More accurate listing-deposit accounting
- [ ] Improved trading statistics
- [ ] Additional transaction validation
- [ ] Improved market-depth analysis
- [ ] Improved onboarding and diagnostics
- [ ] Better estimates of market demand, with explicit uncertainty
- [ ] Additional addon compatibility
- [ ] Live-client validation of Bridge events and the optional overlay

Have an idea? Feel free to [open a feature request](https://github.com/simon-hirst/wow-forever-trader/issues/new).

## Contributing

Contributions are welcome!

Whether you have found a bug, have an idea for a feature or want to improve the application, feel free to get involved.

1. Fork the repository.
2. Create a feature branch.
3. Make your changes.
4. Run the automated tests.
5. Submit a pull request.

Please include a clear description of your changes and any relevant testing results.

Do not commit real player exports, personal account data or private SavedVariables files.

Please read [CONTRIBUTING.md](CONTRIBUTING.md) before submitting changes.

For security-related issues, see [SECURITY.md](SECURITY.md).

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for a history of changes, improvements and bug fixes.

Recent releases include:

| Version | Highlights |
| --- | --- |
| v0.3.3 | Quick-sniper selection fix, quantity limits and additional purchase safeguards |
| v0.3.2 | Improved merchant receipts, purchase evidence, wallet exports and optional quick-sniper overlay |
| v0.3.1 | Windows SQLite connection and release build fixes |
| v0.3.0 | Automatic trading receipts, wallet tracking and improved application updates |
| v0.2.x | Order-book analysis, vendor flips and market scan deduplication |
| v0.1.x | Initial market dashboard, market movers, watchlists and trading journal |

See [GitHub Releases](https://github.com/simon-hirst/wow-forever-trader/releases) for downloadable versions.

## Acknowledgements

Forever Trader would not be possible without the projects, technologies and community developers that make its data and functionality available.

- **WoW Forever** — The game server and community.
- **Auctionator** — Saved Auction House market observations.
- **auxForever** — Optional item-name data and manual Sniper integration.
- [Python](https://www.python.org/) — Application development.
- [Tkinter](https://docs.python.org/3/library/tkinter.html) — Desktop graphical interface.
- [Lua](https://www.lua.org/) — Companion addon development.
- [SQLite](https://www.sqlite.org/) — Local database storage.
- [PyInstaller](https://pyinstaller.org/) — Standalone Windows executable packaging.
- [GitHub Actions](https://github.com/features/actions) — Automated builds and releases.

## Disclaimer

Forever Trader is an independent community project.

It is not affiliated with, endorsed by or sponsored by Blizzard Entertainment, the WoW Forever server operators or the maintainers of Auctionator or auxForever.

Forever Trader is a market-research and bookkeeping tool, not an autonomous trading bot.

The desktop application does not automatically buy items, place bids, sell items or perform gameplay actions.

The optional quick-sniper overlay requires explicit user interaction for every purchase and confirmation.

Market estimates are not guarantees of profit. Historical asking prices do not establish future demand, and users remain responsible for their own in-game transactions.

Always verify live listings and comply with applicable game and server rules before using the application or installing optional patches.

All third-party trademarks belong to their respective owners.

## Licence

Forever Trader is released under the [MIT Licence](LICENSE).

You are free to use, modify and redistribute the project's MIT-licensed code in accordance with the licence.

Third-party software, trademarks and data remain subject to their respective licences and terms.

Forever Trader is completely free and open source.

---

**If you find Forever Trader useful, consider giving the repository a star!**

[![Star on GitHub](https://img.shields.io/badge/Star_on_GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/simon-hirst/wow-forever-trader)
[![Report a Bug](https://img.shields.io/badge/Report_a_Bug-red?style=for-the-badge&logo=github&logoColor=white)](https://github.com/simon-hirst/wow-forever-trader/issues/new)
[![Download](https://img.shields.io/badge/Download_Forever_Trader-0078D4?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/simon-hirst/wow-forever-trader/releases/latest)