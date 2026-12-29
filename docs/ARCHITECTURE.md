---
title: Architecture
note_type: design
status: active
created: 2026-12-24
updated: 2026-12-28
tags:
  - development
---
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
| Downloads | `backend/app/ingest/client.py` | The only way out to the internet: allowed hosts, speed limits, retries |
| Sources | `ingest/sec.py`, `ingest/funds.py`, `ingest/alpaca.py` | Turn each source's answer into rows |
| Statements | `backend/app/fundamentals/` | Tags to statement lines, years and quarters |
| Company page | `backend/app/companies.py`, `fundamentals/metrics.py` | Search, market value, ratios |
| Valuation | `backend/app/valuation/` | `engine.py` is pure math; `company.py` picks a method and starting assumptions; `multiples.py` compares with the past |
| Research summary | `backend/app/research.py` | Fixed rules over stored facts; no AI |
| Outlook | `backend/app/outlook.py` | Two ratings from fixed rules, and the record of past ratings |
| Money flow | `backend/app/money_flow.py` | Sales to profit and profit to cash, as steps that add up |
| Drivers | `backend/app/drivers.py` | Replays last year with your numbers; tests each valuation input |
| Compare | `backend/app/compare/` | `statistics.py` is pure math; `movement.py` prices; `links.py` paths on the map; `pair.py` joins them |
| Portfolio | `backend/app/portfolio/` | `ledger.py` and `returns.py` are pure math; `imports.py` reads broker files; `store.py` saves; `view.py` builds the page |
| Portfolio risk | `backend/app/portfolio/` | `risk.py`, `stress.py`, `health.py` and `sectors.py` are pure rules and math; `risk_page.py` joins them with prices |
| Same-bet checker | `backend/app/portfolio/` | `overlap.py` is pure math; `names.py` matches names in fund reports to listed companies; `overlap_page.py` joins them with the map |
| Theses and journal | `backend/app/journal/` | `measures.py` holds the pure rules that judge an assumption; `thesis.py` saves versions and builds the page; `diary.py` keeps the journal |
| Look backs and lessons | `backend/app/journal/` | `aftermath.py` holds the pure rules for what followed; `decisions.py` joins them with prices and keeps reviews; `lessons.py` keeps lessons |
| Connections | `backend/app/connections/` | Checked relationships, walking the map, saved maps; `shapes.py` arranges them in other views |
| Metric warnings | `backend/app/metric_warnings.py` | Ten fixed rules over stored figures |
| Help text | `backend/app/explain/` | One entry per line, metric or idea |
| Obsidian vault | `backend/app/vault/` | `sync.py` is the only code that writes notes; `blocks.py` merges text; `company.py`, `library.py`, `reasoning.py` and `guide.py` make the notes; `plan.py` lists them |
| Prices | `backend/app/prices.py` | Adjusts for splits and dividends when asked |
| Keys | `backend/app/keychain.py` | Reads and writes the macOS Keychain |

**Planned modules:** `discovery/` (M5), `options/` (M6), `macro/`, `briefs/` and `scheduler/` (M7), AI memos and `evals/` (M8).

## Data rules
- Statements are worked out from `facts` on request, never stored, so a mapping fix corrects every year at once.
- Valuations are calculated on request. Changed assumptions travel with the request. Saving one keeps your changes and the result of that day in `saved_valuations`; a thesis keeps its own copy.
- Outlook ratings are calculated on request. One is saved in `outlook_log` after each download that brings a new price day; the database refuses to change it.
- `Books(..., as_of=day)` shows a company as it was known on that day, which the test on past data relies on.
- `fetches` records when each address was last read. Data under 6 hours old (24 for the ticker list) is not downloaded again.
- Searching reads the saved ticker list only. Downloading the list is a separate request.
- Starter connections load from `starter.json` at every start. Loading adds or corrects evidence and leaves connections you added alone.
- Company identity is an internal ID. Tickers are dated because they get reused.
- `facts` holds every reported version. Join `filings.filed_on` to ask what was known on a date.
- `prices_daily` holds prices as traded; adjusted prices are calculated from `corporate_actions`.
- Money the user enters is decimal text. Reported facts and prices are floating point.
- In `transactions`, `amount` is the change in cash with its sign, fees included. Holdings and returns are replayed from it on request and never stored.
- Every change to a portfolio is replayed before it is saved. An import preview does the real import and takes it back.
- Risk, stress tests and health are worked out on request and never stored. Ratings beside holdings are kept in memory until their data or the day changes.
- Each fund report is kept in `fund_reports` with its dates; a newer one is added beside it. Overlaps are worked out on request.
- Prices you type are in `own_prices`, apart from downloaded ones. Imported files are not kept.
- Theses, assumptions, reviews, journal entries, look backs, lessons, predictions and outcomes cannot be updated or deleted; the database refuses.
- The status of an assumption is worked out on request from the statements and never stored. `known_to` holds the newest period known when it was written; only later ones count.
- Results after a decision are worked out on request. A look back keeps a copy of the result of its day.
- Real and hypothetical portfolios cannot be converted into each other.

## Obsidian
```mermaid
flowchart LR
  DB[("Database")] --> Events["What changed?"]
  Events --> Filter["Worth keeping?"]
  Filter --> Template["Note template"]
  Template --> Writer["Safe writer"]
  Writer --> Vault["Obsidian vault"]
  Vault -->|"conflicts, moved notes"| Writer
```
"What changed?" and "Worth keeping?" are planned for M5. The rest works. Numbers flow only from the database to notes. Rules are in [Obsidian](OBSIDIAN.md). The writer is the only code allowed to touch the vault.

## Security
- Only local host names are accepted, which stops DNS-rebinding attacks.
- Changes need a matching `Origin`, so other websites cannot make them.
- Pages may load only Almanac's own scripts, styles and fonts.
- Data files are readable only by this macOS user. FileVault encrypts the disk.
- Redirects are refused, so the contact email reaches only sec.gov and keys reach only data.alpaca.markets.
- Keys are kept in the Keychain. No route returns them.
- There is no login: anyone using this unlocked Mac account can open the app.

## External drive (M9)
The live database stays on the internal SSD. Archives, old filings and backups move to a configurable folder in the background: copy, verify, then remove the original. If the drive is missing, archives show as unavailable and jobs wait. DuckDB reads Parquet archives when they are needed.
