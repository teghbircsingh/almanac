---
title: Roadmap and tasks
note_type: roadmap
status: active
created: 2026-12-24
updated: 2026-12-27
tags:
  - development
---
# Roadmap and tasks

| # | Milestone | Done when | Model |
|---|---|---|---|
| M1 ✓ | Docs, shell, design system, database | One-command start; tests pass | Standard medium |
| M2 ✓ | SEC and price data | 12 varied companies match their filings | Larger medium |
| M3 ✓ | Search, company page, statements, valuation, summary, in-app metric help | A stock can be researched start to finish | Larger medium (math), Standard (screens) |
| M3A ✓ | Connections: relationship data, first interactive map, metric warnings | Checklist in [Connections](CONNECTIONS.md) passes | Larger medium (data), Standard high (map) |
| M3D ✓ | Outlook: a long-term and a short-term rating by fixed rules, tested on past data, with a permanent record | Every rating can be traced to its checks | Larger medium |
| M3B ✓ | Obsidian foundation: safe sync, company profiles with their connections, Learn and App Guide notes | Checklist in [Obsidian](OBSIDIAN.md) passes | Larger medium (sync), Standard (templates) |
| M3C ✓ | Visual learning: where each $100 of sales goes, profit to cash, driver tree, compare two companies, correlation | Every picture matches the stored figures | Larger medium (math), Standard (screens) |
| **M4** | Portfolio, imports, journal and its notes, thesis and assumption cards, paper watchlist, same-bet checker | Returns match worked examples | Standard high |
| M5 | Discovery, question-based screens, filing changes, alternative data, What Changed, Mark as reviewed | Each card shows evidence and gaps | Standard high |
| M6 | Options and options lessons | Prices match published references | Larger medium (math) |
| M7 | Macro, calendar, background service, briefs, news to metrics, What happens if, Follow the money, event replay | Every item has source and date; missed briefs recover after sleep | Standard high |
| M8 | AI memos, thesis notes, evaluations, longer reviews, knowledge checks | Mismatched numbers are flagged | Larger high |
| M9 | External drive, vault failure tests, security, performance, audit | Unplug, restart and restore tests pass | Larger high |

M4, M5 and M7 are now large. Split each into parts when it starts, as M3 was.

## Visual requirements, and where each one goes
Section numbers are from [VISUAL_SPEC](specs/VISUAL_SPEC.md).

| Section | Feature | Milestone | Needs |
|---|---|---|---|
| 2-6 | Relationship map | M3A | Filings, read one at a time |
| 7 | Other map views | M3C, M4, M7 | Same data |
| 8 | Correlation, not causation | M3C | Prices we already have |
| 9, 10 | What happens if, Follow the money | M7 | A well-filled map |
| 11 | Same-bet checker | M4 | Holdings; fund look-through is untested |
| 12 | Filing changes | M5 | Filing text, not only figures |
| 13 | News to metrics | M7 | Filings and official releases only |
| 14 | Metric warnings | M3A | Figures we already have |
| 15 | Thesis and assumption cards | M4 | Tables exist |
| 16 | Question-based screens | M5 | A saved summary of many companies |
| 17 | Paper watchlist and lessons | M4 | Prices we already have |
| 18, 19 | Money flow and driver tree | M3C | Statements and valuation we already have |
| 20 | Event replay | M7 | Prices and filing dates; no record of what was expected |
| 21 | Why these two companies? | M3C | Map and prices |
| 22 | Links in Obsidian | M3B on | Map |
| 23, 25 | Visual and testing standards | Every milestone | |

## Feature status
| Status | Features |
|---|---|
| Verified (tests, and used in the running app) | Start and stop, Home, Settings, backup and restore, phone layout, SEC company download, statement mapping, price download, adjusted prices, Keychain storage, company search, company page, price chart, figure sources, metric help, valuation, price against its own past, research summary, DCF calculator, connections map, saved maps, metric warnings, outlook ratings, Obsidian vault, money flow, driver tree, company comparison, correlation, other map views |
| Tested (automated only) | Market fund download, storage guard, log redaction, crash recovery, append-only history, web protections |
| Implemented, waiting for data | Tables for portfolios and theses |
| In progress | Nothing |
| Planned | Everything in M4 to M9 |
| Blocked | Nothing |
| Deferred | Desktop wrapper, local AI model, brokerage connection |
| Not possible free | Licensed transcripts, analyst estimates, real options quotes, full supplier and customer lists |

A feature moves up only when it works. No completion percentages.

## M2 checklist
- [x] Keychain storage for keys
- [x] HTTP client: per-source limits, retries, caching, storage check, timeouts
- [x] SEC tickers and company facts
- [x] Statement mapping with original values kept, derived values labelled
- [x] Daily prices, splits, dividends: code and tests
- [x] Daily prices tried with a real Alpaca account
- [x] Source health updates in Settings
- [x] Compare 12 companies with filings: Microsoft, NVIDIA, JPMorgan, Progressive, Costco, McDonald's, Caterpillar, Berkshire, Rivian, Figma, TSMC, Apple

## M3 checklist
Split into two sessions, because valuation depends on the part 1 figures being right.

**Part 1**
- [x] Search by ticker or name, with a download on demand
- [x] Company page: price chart, key figures, statements
- [x] Source, filing date, method, notes and earlier versions for each figure
- [x] New lines: debt, interest, stock pay, SG&A, depreciation, short-term investments
- [x] Older per-share figures restated for later splits
- [x] Latest 10-Q of 11 companies checked against the printed report
- [x] Plain-language help, stored ready for M3B

**Part 2**
- [x] Valuation by business type, with scenarios and sensitivities
- [x] Reverse DCF and historical multiples
- [x] Research summary made by code from stored facts
- [x] DCF calculator in Tools
- [x] Run over the S&P 500 in the preview database

Moved out: saving your assumptions (M4, with the journal), sum of the parts (issue 16).

## M3D checklist
Added because the original requirements (section 18) ask for a rating and the roadmap had missed it.
- [x] Long-term and short-term rules, with every check shown beside its source
- [x] Spread of ratings checked over the S&P 500
- [x] Rules tested on past data, using only what was known on each date
- [x] The result of that test shown in the app, whatever it says
- [x] Permanent record of each rating
- [ ] Rating record reviewed after a year (from December 2027)

## M3B checklist
In [Obsidian](OBSIDIAN.md).

## M3C checklist
- [x] Where each $100 of sales goes, by year, adding up exactly to the reported figures
- [x] Profit to cash and free cash flow
- [x] Each step opens its meaning, sum, filing and earlier years
- [x] Driver tree for profit and for the estimated value, with your own numbers
- [x] Compare two companies: path with evidence, shared partners, figures, possible explanations
- [x] Correlation over six time ranges, with its likely range, its history and its limits
- [x] Correlation without the market: math and tests
- [ ] The same with a real market fund. You start that download on the Compare page
- [x] Supply chain, ecosystem and dependency views
- [x] A section in each company note, and App Guide and Learn entries

## Extra ideas approved with the plan
Filing diff · growth base rates · kill criteria · time machine · pre-mortem · decision vs. outcome review
