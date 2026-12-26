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

**Now:** M3 is built. You can research a company from search to valuation.
**Next:** M3B, the Obsidian foundation.

## At a glance
| Works | Placeholder only | Not started |
|---|---|---|
| Start, stop, crash recovery | Discover, Portfolio, Markets | Macro and alternative data |
| Database, backups, restore | Options, Research | Obsidian sync |
| Storage guard, logs, web protections | | AI features |
| Home, Settings, Design system | | |
| Company search, price chart, key figures | | |
| Yearly and quarterly statements, with sources | | |
| Valuation by type of business, with your own assumptions | | |
| Research summary written by fixed rules | | |
| DCF and reverse DCF calculator in Tools | | |
| Plain-language help for every line, metric and idea | | |

- **Tests:** see [Test results](TEST_RESULTS.md)
- **Open problems:** see [Issues](ISSUES.md)
- **Blocked:** nothing.

## Next exact task
**M3B:** safe sync to a new Obsidian vault, following [Obsidian](OBSIDIAN.md) and its checklist.
1. Safe writer first, tested on throwaway folders only, never on a real vault.
2. Company profile notes. `research.summary` and `value_company` already return plain data with sources and dates.
3. Learn notes from `explain/entries.py`, and App Guide notes.

**Traps:** never touch the user's existing vaults. Valuations are estimates that change with the price, so a note needs the date and the assumptions used. Assumption changes are not saved yet (issue 19).

**Recommended:** new session, larger model at medium effort for the sync, standard model for the templates.

## Find your way
- **Learn:** [How Almanac works](HOW_IT_WORKS.md) · [Setup and problems](SETUP.md)
- **Plan:** [Roadmap](TASKS.md) · [Obsidian second brain](OBSIDIAN.md) · [Changelog](CHANGELOG.md)
- **Design:** [Architecture](ARCHITECTURE.md) · [Decisions](DECISIONS.md) · [Design system](DESIGN_SYSTEM.md)
- **Finance and AI:** [Methodology](FINANCIAL_METHODOLOGY.md) · [Data sources](DATA_SOURCES.md) · [AI evaluations](AI_EVALUATIONS.md)
- **Requirements:** [Original](specs/ORIGINAL_SPEC.md) · [Obsidian](specs/OBSIDIAN_SPEC.md)
