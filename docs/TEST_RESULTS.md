# Test results

## 2026-12-24, M1: all passing
| Check | Result |
|---|---|
| Backend tests | 63 passed |
| Interface tests | 35 passed |
| Lint, format, type check, production build | Clean |

**Covered:** migrations and rollback, backup and restore, damaged database, crash and restart, second launch, append-only history, restated values by date, NYSE calendar 2026-2028, storage limits, log redaction, cross-site and path attacks, no order code, text contrast, focus and keyboard menu, offline and error states.

**Checked by hand in the built-in browser:** every type of page at 1360x850, Home at 375x812, saving, a rejected email, backup, command-line restore, restart. Server memory was 57 MB; it listens on 127.0.0.1 only.

**Found this way:** the start script resolved a restore path against the wrong folder and reported it as damaged. Fixed, with a test.

**Not tested:** real sleep and wake, Safari, screen readers, external drive, any financial data or math (none exists yet).
