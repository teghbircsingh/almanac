---
title: Data sources
note_type: reference
status: active
created: 2026-12-24
updated: 2026-12-28
tags:
  - development
---
# Data sources

The live registry is the `sources` table, shown in Settings. **SEC EDGAR and Alpaca are connected.** Findings below are from 2026-12-24.

| Source | Use | Checked | Limits and notes |
|---|---|---|---|
| SEC EDGAR | Filings, financials | In use | 10 requests/s; we use 5. `data.sec.gov` answers without an email; `www.sec.gov` (ticker list, documents) returns 403 without one |
| SEC form N-PORT | What funds hold | Six funds read in a browser on 2026-12-28 | US government data, free. One month per quarter, about 60 days later. Names without tickers. From 28 KB to 19 MB each. Needs the contact email |
| Alpaca free | Prices since 2016, options | Docs read | 200 calls/min; latest 15 min excluded; options quotes modified, history from Feb 2024. In use with paper-account keys, at half the limit |
| Tiingo free | Longer price history | Pricing page read | 500 symbols/month, 50/hour, 1,000/day, 1 GB/month; personal use only |
| US Treasury | Yields | Tested | Daily |
| BLS | Inflation, jobs | Tested without a key | 25 queries/day, or 500 with free registration |
| New York Fed | Overnight rates | Tested | Terms to confirm |
| Cboe | VIX history | Tested | Terms to confirm |
| BEA | GDP, PCE | Not tested | Free key needed |
| USAspending, Federal Register, GitHub | Alternative data | Reachable | M5 |
| NYSE calendar | Market hours | 2026-2028 dates match our rules | Taken from a search summary of NYSE's page |

**Annual reports read for the map (2026-12-26):** 13 documents from www.sec.gov, sent with the user's permission to use their contact email. Each connection keeps the link, filing date and the words to search for. TSMC and ASML file a 20-F, the yearly report for foreign companies.

**How a fund is found:** the SEC's list `company_tickers_mf.json` gives each fund's number. Its feed of filings gives the newest report, and `primary_doc.xml` holds the list. Each is read only when you press a button. The feed lies under an address that the SEC asks search robots to skip; see [decision 55](DECISIONS.md). A few old funds, such as SPY, are found by company number instead.

## Rejected or limited
- **FRED:** legal terms forbid storing or caching through the API, and use in developing AI. https://fred.stlouisfed.org/legal/
- **GDELT:** returned 429 (too many requests) on our first call. Backup only.
- **No verified free source:** call transcripts, analyst estimates, real options quotes, web traffic, app rankings.

## What the SEC data leaves out
- The past of companies that now file under a new record, such as ExxonMobil.
- Figures split by share class or business segment.
- How precisely a number was rounded, so a later "57.0 billion" can look like a change from 57.048 billion.
- Some recent foreign reports. TSMC's 2025 report has about 3,350 tagged figures; the service returns 2.
- Tickers from the past. We record each ticker from the day we first see it.

## Sizes measured
The S&P 500 with daily prices since 2016 took about 655 MB and 17 minutes to download.

Twelve companies (295,000 facts) took 13 MB in the real database, about 1 MB each.

Apple's company facts: 3.9 MB raw, 0.28 MB on the wire. Apple plus JPMorgan (76,000 facts) took 3.1 MB in a compact SQLite test table; the real schema has not been measured.
