# Security and privacy

Report security vulnerabilities privately to the maintainer through [GitHub private vulnerability reporting](https://github.com/simon-hirst/wow-forever-trader/security/advisories/new) if enabled. If unavailable, open an issue requesting a private contact channel without disclosing exploit details. Use public issues for ordinary bugs.

Forever Trader reads local WoW SavedVariables and stores market observations and trading history in `%APPDATA%\ForeverTrader`, including `market.sqlite3`. Saved data and manually generated exports may contain character names, wallet balances, trade records and user-selected paths. Review exports before sharing them; do not upload entire WTF folders or credentials.

The updater checks the configured GitHub repository for new releases. It asks before installing an update and checks the downloaded asset against the release's SHA-256 checksum. A checksum is not a signature or proof of publisher identity. Only configure a repository you trust. GitHub can observe normal connection metadata.

The Windows executable is unsigned. You may inspect and build the source yourself. The optional quick-snipe installer modifies a local auxForever file and makes a backup; it is experimental and should only be used with a compatible addon version and where permitted by the game rules.
