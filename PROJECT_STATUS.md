# Project status

**Updated:** 2026-12-24 · **Current milestone:** M1 built · **Next:** M2

## Works
- One-command start, clean stop, recovery after a crash
- Database with migrations, daily verified backups, and restore
- Storage guard, redacted rotating logs, protections against other websites
- Home (greeting, scheduled NYSE status, storage), Settings, Design system page

## Not built
Discover, Portfolio, Markets, Options, Research and Tools are honest placeholders. No outside data source is connected. The database tables for later milestones exist but are empty and untested with real data.

## Known issues
- Unscheduled market closures are not known; the status is the published schedule only.
- The storage figure covers this folder, not Homebrew's copies of Node and uv or shared Python.
- Restore works from Terminal only.
- Not tested: real macOS sleep and wake, Safari, screen readers.
- Test-only warning: Starlette now prefers `httpx2` over `httpx`.

## Next exact task (M2)
1. User adds an SEC contact email in Settings and creates a free Alpaca account.
2. Store keys in macOS Keychain; confirm practice-account keys work for market data.
3. Build one rate-limited, cached HTTP client that calls `storage.require_space()`.
4. Load SEC tickers and company facts, then map tags to standard statement lines.
5. Check 12 varied companies against their actual filings.

**Recommended:** new session, larger model, medium effort.
