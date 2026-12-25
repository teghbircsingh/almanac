---
title: Issues
note_type: issues
status: active
created: 2026-12-24
updated: 2026-12-24
tags:
  - development
---
# Issues

| # | Problem | Severity | Part | Status |
|---|---|---|---|---|
| 1 | Restore looked in the wrong folder and called the backup damaged | High | Start script, `db.py` | Fixed |
| 2 | A damaged database at startup showed a raw technical error | Medium | `__main__.py` | Fixed |
| 3 | Storage total leaves out Homebrew tools and shared Python | Low | `storage.py` | Open, accepted |
| 4 | Restore works only from Terminal | Low | Settings | Open, M9 |
| 5 | Unscheduled market closures are not known | Low | `market_hours.py` | Open, accepted |
| 6 | Sleep and wake, Safari and screen readers are untested | Medium | Whole app | Open, M9 |
| 7 | Test library warning: `httpx` to be replaced by `httpx2` | Low | Tests | Open |
| 8 | Price download has never been run against a real Alpaca account | Medium | `ingest/alpaca.py` | Fixed: NVIDIA checked over 2,760 days |
| 9 | The SEC's data service lacks TSMC's 2025 figures, though its report has them | Medium | SEC data | Open; the app warns |
| 10 | Figures split by share class are missing from SEC data, such as Berkshire's earnings per share | Medium | SEC data | Open; shown as unavailable |
| 11 | Older per-share figures were flagged, not adjusted, when a later split was never restated | Medium | `statements.py` | Fixed |
| 12 | Quarterly statements were checked for consistency, not against printed reports | Medium | `statements.py` | Fixed for the latest 10-Q; older quarters unchecked |
| 13 | A quarter's earnings per share are unavailable for the fourth quarter | Low | `statements.py` | Accepted |
| 14 | Total debt is unavailable when a part is missing: Berkshire, JPMorgan, and Caterpillar between annual reports | Medium | SEC data | Open; the page explains |
| 15 | No market value for foreign companies: the ordinary shares behind each US-traded share, and exchange rates, have no source yet | Medium | `companies.py` | Open, M3 part 2 |
| 16 | Figures by division are not in the SEC feed, so sum-of-the-parts valuation is not possible yet | Medium | SEC data | Open |
| 17 | Some lines stay unavailable because companies use private labels, such as Microsoft's depreciation and NVIDIA's marketable securities | Low | SEC data | Accepted |
| 18 | Splits paid as share dividends are not used to restate per-share figures until a report shows them | Low | `statements.py` | Open |

## Fixed issues
**1. Restore path (2026-12-24).** The script changed folders before working out the file's full path. Now it does that first, and a missing file is reported as missing. Verified by restoring from another folder in the running app; a test repeats this.

**2. Damaged database (2026-12-24).** Startup now explains the problem, lists recent backups and shows the restore command. A test runs the real program against a damaged file.

**11. Per-share figures before a split (2026-12-24).** They are now divided by the split ratio, marked as calculated, and keep the figure as filed. Splits come from the price source and from restated share counts, and one split is never applied twice. Apple's 2010 to 2017 figures now line up with later years across both of its splits.

**12. Quarters against printed reports (2026-12-24).** 192 printed figures from 11 companies' latest 10-Q match. Another 30 are the change between two running totals, the later of which is printed. Both are saved as tests.
