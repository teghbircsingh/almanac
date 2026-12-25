# Architecture

One Python process on this Mac serves the interface and a JSON API at `127.0.0.1:8765`. Nothing is reachable from the network.

| Part | Where | Job |
|---|---|---|
| Interface | `frontend/src` | React pages; no financial math |
| API | `backend/app/main.py` | Routes, input checks, security headers |
| Database | `backend/app/db.py`, `migrations/` | SQLite, migrations, backup, restore |
| Storage guard | `backend/app/storage.py` | Blocks downloads that would fill the disk |
| Logs | `backend/app/logs.py` | JSON, redacted, about 8 MB at most |
| Market hours | `backend/app/market_hours.py` | Scheduled NYSE sessions |

**Planned modules:** `ingest/` (M2), `fundamentals/` and `valuation/` (M3), `portfolio/` (M4), `discovery/` (M5), `options/` (M6), `macro/` (M7), `research/` and `evals/` (M8).

## Data rules
- Company identity is an internal ID. Tickers are dated because they get reused.
- `facts` holds every reported version. Join `filings.filed_on` to ask what was known on a date.
- `prices_daily` holds prices as traded; adjusted prices are calculated from `corporate_actions`.
- Money the user enters is decimal text. Reported facts and prices are floating point.
- Theses, predictions and outcomes cannot be updated or deleted; the database refuses.
- Real and hypothetical portfolios cannot be converted into each other.

## Security
- Only local host names are accepted, which stops DNS-rebinding attacks.
- Changes need a matching `Origin`, so other websites cannot make them.
- Pages may load only Almanac's own scripts, styles and fonts.
- Data files are readable only by this macOS user. FileVault encrypts the disk.
- There is no login: anyone using this unlocked Mac account can open the app.

## External drive (M9)
The live database stays on the internal SSD. Archives, old filings and backups move to a configurable folder in the background: copy, verify, then remove the original. If the drive is missing, archives show as unavailable and jobs wait. DuckDB reads Parquet archives when they are needed.
