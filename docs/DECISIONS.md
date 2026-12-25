# Decisions

All dated 2026-12-24.

1. **SQLite alone for now.** One file, easy to back up. DuckDB waits for large archives.
2. **Official macro publishers, not FRED.** FRED's terms forbid caching.
3. **Seven pages, not ten.** Watchlist sits in Discover, calendar in Markets, journal in Research.
4. **Runs in the browser.** A desktop wrapper adds size without adding features yet.
5. **Darker text colors than the brief,** to meet contrast rules.
6. **History enforced by the database,** so no bug or later edit can polish old predictions.
7. **NYSE hours from rules, tested on published dates.** No network needed.
8. **"Almanac" is a working name.** Trademark not checked; change before sharing publicly.
9. **Data lives in `data/` inside the project,** ignored by Git. Override with `ALMANAC_DATA_DIR`.
