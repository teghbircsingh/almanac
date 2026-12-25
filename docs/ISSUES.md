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
| 11 | Older per-share figures are flagged, not adjusted, when a later split was never restated | Medium | `statements.py` | Open, M3 |
| 12 | Quarterly statements were checked for consistency, not against printed reports | Medium | `statements.py` | Open, M3 |
| 13 | A quarter's earnings per share are unavailable for the fourth quarter | Low | `statements.py` | Accepted |

## Fixed issues
**1. Restore path (2026-12-24).** The script changed folders before working out the file's full path. Now it does that first, and a missing file is reported as missing. Verified by restoring from another folder in the running app; a test repeats this.

**2. Damaged database (2026-12-24).** Startup now explains the problem, lists recent backups and shows the restore command. A test runs the real program against a damaged file.
