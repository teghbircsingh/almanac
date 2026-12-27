---
title: Development command center
note_type: status
status: active
created: 2026-12-24
updated: 2026-12-27
tags:
  - development
---
# Development command center

**Now:** M3B is built. Almanac writes company, Learn, App Guide and Development notes into its own Obsidian vault.
**Next:** M3C, visual learning.

## At a glance
| Works | Placeholder only | Not started |
|---|---|---|
| Start, stop, crash recovery | Discover, Portfolio, Markets | Visual learning (M3C) |
| Database, backups, restore | Options, Research | Macro and alternative data |
| Storage guard, logs, web protections | | AI features |
| Home, Settings, Design system | | |
| Company search, price chart, key figures | | |
| Yearly and quarterly statements, with sources | | |
| Valuation by type of business, with your own assumptions | | |
| Research summary written by fixed rules | | |
| DCF and reverse DCF calculator in Tools | | |
| Plain-language help for every line, metric and idea | | |
| Connections map, with its evidence and a matching table | | |
| Warnings about figures that can look better than they are | | |
| Outlook ratings, their past test and a permanent record | | |
| Obsidian vault: safe sync, conflicts, and four kinds of notes | | |

- **Tests:** see [Test results](TEST_RESULTS.md)
- **Open problems:** see [Issues](ISSUES.md)
- **Blocked:** nothing.

## Next exact task
**M3C:** visual learning. Read [Connections](CONNECTIONS.md) for the rules, then the matching sections of the visual requirements listed in the [roadmap](TASKS.md). Start with "where each $100 of sales goes", because its figures already exist.

**When a feature changes,** also change its entry in `backend/app/vault/guide.py`, which becomes its App Guide note. New kinds of notes are added in `backend/app/vault/plan.py`.

**Traps:** only `backend/app/vault/sync.py` may write to the vault. Test on temporary vaults, never on the user's. Documents on www.sec.gov need the user's contact email, so ask first.

**Recommended:** new session, larger model at medium effort for the math, standard model for the screens.

## Find your way
- **Learn:** [How Almanac works](HOW_IT_WORKS.md) · [Setup and problems](SETUP.md)
- **Plan:** [Roadmap](TASKS.md) · [Obsidian second brain](OBSIDIAN.md) · [Connections](CONNECTIONS.md) · [Changelog](CHANGELOG.md)
- **Design:** [Architecture](ARCHITECTURE.md) · [Decisions](DECISIONS.md) · [Design system](DESIGN_SYSTEM.md)
- **Finance and AI:** [Methodology](FINANCIAL_METHODOLOGY.md) · [Data sources](DATA_SOURCES.md) · [AI evaluations](AI_EVALUATIONS.md)
- **Requirements:** [Original](specs/ORIGINAL_SPEC.md) · [Obsidian](specs/OBSIDIAN_SPEC.md) · [Visual](specs/VISUAL_SPEC.md)
