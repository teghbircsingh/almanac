---
title: Roadmap and tasks
note_type: roadmap
status: active
created: 2026-12-24
updated: 2026-12-24
tags:
  - development
---
# Roadmap and tasks

| # | Milestone | Done when | Model |
|---|---|---|---|
| M1 ✓ | Docs, shell, design system, database | One-command start; tests pass | Standard medium |
| M2 ✓ | SEC and price data | 12 varied companies match their filings | Larger medium |
| **M3** | Search, company page, statements, valuation, summary, in-app metric help | A stock can be researched start to finish | Larger medium (math), Standard (screens) |
| **M3B** | Obsidian foundation: safe sync, company profiles, Learn and App Guide notes | Checklist in [Obsidian](OBSIDIAN.md) passes | Larger medium (sync), Standard (templates) |
| M4 | Portfolio, imports, journal and its notes | Returns match worked examples | Standard high |
| M5 | Discovery, alternative data, watchlist, What Changed, Mark as reviewed | Each card shows evidence and gaps | Standard high |
| M6 | Options and options lessons | Prices match published references | Larger medium (math) |
| M7 | Macro, calendar, relationship map, background service, daily and weekly briefs | Every item has source and date; missed briefs recover after sleep | Standard high |
| M8 | AI memos, thesis notes, evaluations, longer reviews, knowledge checks | Mismatched numbers are flagged | Larger high |
| M9 | External drive, vault failure tests, security, performance, audit | Unplug, restart and restore tests pass | Larger high |

## Feature status
| Status | Features |
|---|---|
| Verified (tests, and used in the running app) | Start and stop, Home, Settings, backup and restore, phone layout, SEC company download, statement mapping, price download, adjusted prices, Keychain storage |
| Tested (automated only) | Storage guard, log redaction, crash recovery, append-only history, web protections |
| Implemented, waiting for data | Tables for portfolios and theses |
| In progress | Nothing |
| Planned | Everything in M3 to M9 |
| Blocked | Nothing |
| Deferred | Desktop wrapper, local AI model, brokerage connection |
| Not possible free | Licensed transcripts, analyst estimates, real options quotes |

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

## Extra ideas approved with the plan
Filing diff · growth base rates · kill criteria · time machine · pre-mortem · decision vs. outcome review
