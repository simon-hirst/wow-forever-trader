# Contributing

Forever Trader uses Python, Tkinter, SQLite and a Lua companion addon. Keep the desktop application lightweight and avoid adding dependencies without a clear reason.

1. Fork the repository and create a branch from `main`.
2. Make focused changes and run `python -m unittest discover -s tests -v`.
3. Add synthetic fixtures or regression tests for changes to SavedVariables parsing, market analysis, receipt matching or the updater.
4. Test desktop changes on Windows. For addon changes, test manually in a compatible WoW Forever client and report the client/addon versions used.
5. Open a pull request describing the change, its limitations and test results.

The desktop entry point is `app.py`; application logic lives in `trader/`. The companion addon lives in `wow_addon/ForeverTraderBridge`, and the optional auxForever patch is in `tools/`.

## Development principles

- Keep trading user-controlled. Do not introduce automatic purchases, sales or unattended in-game actions.
- Treat saved auction data as observations, not live quotes or guaranteed profit. Preserve conservative handling of incomplete order books and ambiguous receipts.
- Preserve existing user databases and settings during upgrades.
- Respect applicable game rules and third-party addon licences. Do not submit proprietary game files or third-party code without permission.
- Never commit real SavedVariables, account identifiers, private character data or credentials. Use synthetic test data.

By submitting a contribution, you agree to license your original contribution under the project's MIT licence. Retain any required third-party notices.
