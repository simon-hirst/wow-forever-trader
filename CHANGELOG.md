# Changelog

Notable changes are documented here. See [GitHub Releases](https://github.com/simon-hirst/wow-forever-trader/releases) for downloadable builds.

## [0.3.3](https://github.com/simon-hirst/wow-forever-trader/releases/tag/v0.3.3)

- Fixed optional quick-sniper overlay selection so it reads the actual selected row.
- Added commodity quantity, spending reserve and outstanding-quote safeguards.
- Kept buying and confirmation manual. Live-client verification of the overlay remains outstanding.

## 0.3.2

- Improved merchant payout matching using bag and wallet changes.
- Improved commodity purchase receipt detection and added wallet-change CSV exports.
- Added an optional manual-click quick-snipe overlay for auxForever.

## 0.3.1

- Fixed SQLite connection cleanup and Windows test failures caused by locked database files.

## 0.3.0

- Added automatic trade receipt import, wallet tracking and conservative merchant sale matching.
- Added source-launcher updates alongside executable updates, with user confirmation and checksum checks.
- Added optional syncing of an already installed Bridge addon.
- Bridge reinstall required for new receipt tracking.

## 0.2.1

- Added vendor flip tracking and explicit AH/vendor sale accounting.
- Corrected scan deduplication and repaired duplicate scan timestamps in older databases.
- Improved item name resolution and independent-scan comparisons.

## 0.2.0

- Added order book analysis and the passive Forever Trader Bridge addon.
- Added price-depth and affordability checks, stale/partial data labels and order-book CSV exports.

## 0.1.1

- Added market movers and consecutive-snapshot comparisons.
- Expanded CSV exports with previous prices and observed quantities.
