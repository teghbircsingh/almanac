---
title: Development command center
note_type: status
status: active
created: 2026-12-24
updated: 2026-12-24
tags:
  - development
---
# Development command center

**Now:** M2 is finished and saved in Git as `m2`. SEC data matches 12 real annual reports, and adjusted prices match Alpaca's own.
**Next:** M3, the company page and valuation.

## At a glance
| Works | Placeholder only | Not started |
|---|---|---|
| Start, stop, crash recovery | Discover, Portfolio, Markets | Macro and alternative data |
| Database, backups, restore | Options, Research, Tools | Company pages, valuation |
| Storage guard, logs, web protections | | Obsidian sync |
| Home, Settings, Design system | | AI features |
| SEC financials for any US-listed filer | | |
| Yearly and quarterly statements (API only) | | |
| Daily prices since 2016 (no page yet) | | |

- **Tests:** see [Test results](TEST_RESULTS.md)
- **Open problems:** see [Issues](ISSUES.md)
- **Blocked:** nothing.

## Next exact task
**M3:**
1. Search page over `sec_listings`, and a company page reading `/api/companies/{id}/statements`.
2. Show source, filing date, notes and earlier versions beside each figure. The API already returns them.
3. Add lines M3 needs: debt, interest, stock pay, SG&A. Extend `lines.py` and the 12-company fixture together.
4. Valuation by business type, following [Methodology](FINANCIAL_METHODOLOGY.md).

**Recommended:** new session, larger model medium for the math, standard model for the screens.

## Find your way
- **Learn:** [How Almanac works](HOW_IT_WORKS.md) · [Setup and problems](SETUP.md)
- **Plan:** [Roadmap](TASKS.md) · [Obsidian second brain](OBSIDIAN.md) · [Changelog](CHANGELOG.md)
- **Design:** [Architecture](ARCHITECTURE.md) · [Decisions](DECISIONS.md) · [Design system](DESIGN_SYSTEM.md)
- **Finance and AI:** [Methodology](FINANCIAL_METHODOLOGY.md) · [Data sources](DATA_SOURCES.md) · [AI evaluations](AI_EVALUATIONS.md)
- **Requirements:** [Original](specs/ORIGINAL_SPEC.md) · [Obsidian](specs/OBSIDIAN_SPEC.md)
