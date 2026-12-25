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

**Now:** M3 part 1 is built: search, company page, statements with sources, metric help.
**Next:** M3 part 2, valuation and the research summary.

## At a glance
| Works | Placeholder only | Not started |
|---|---|---|
| Start, stop, crash recovery | Discover, Portfolio, Markets | Valuation, research summary |
| Database, backups, restore | Options, Research, Tools | Macro and alternative data |
| Storage guard, logs, web protections | | Obsidian sync |
| Home, Settings, Design system | | AI features |
| Search by ticker or name | | |
| Company page: price chart, key figures | | |
| Yearly and quarterly statements, with sources | | |
| Plain-language help for every line and metric | | |

- **Tests:** see [Test results](TEST_RESULTS.md)
- **Open problems:** see [Issues](ISSUES.md)
- **Blocked:** nothing.

## Next exact task
**M3 part 2:** a new `backend/app/valuation/`, following [Methodology](FINANCIAL_METHODOLOGY.md).
1. Pick a method by business type. `metrics.is_financial` already spots banks and insurers.
2. Free-cash-flow DCF, reverse DCF, historical multiples, and residual income for banks and insurers. Bear, base and bull with sensitivities, never one value. Check each against an independent reference.
3. The discount rate is an assumption the user can change, shown as a labelled range.
4. A Valuation tab, a DCF calculator in Tools, and a research summary made by code from stored facts.
5. A help entry in `explain/entries.py` for each new idea.

**Traps:** debt can be unavailable (issue 14). TSMC needs a sourced share ratio and exchange rate (issue 15). Sum of the parts needs division figures the SEC feed lacks (issue 16).

**Recommended:** new session, larger model medium for the math, standard model for the screens.

## Find your way
- **Learn:** [How Almanac works](HOW_IT_WORKS.md) · [Setup and problems](SETUP.md)
- **Plan:** [Roadmap](TASKS.md) · [Obsidian second brain](OBSIDIAN.md) · [Changelog](CHANGELOG.md)
- **Design:** [Architecture](ARCHITECTURE.md) · [Decisions](DECISIONS.md) · [Design system](DESIGN_SYSTEM.md)
- **Finance and AI:** [Methodology](FINANCIAL_METHODOLOGY.md) · [Data sources](DATA_SOURCES.md) · [AI evaluations](AI_EVALUATIONS.md)
- **Requirements:** [Original](specs/ORIGINAL_SPEC.md) · [Obsidian](specs/OBSIDIAN_SPEC.md)
