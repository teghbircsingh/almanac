---
title: Development command center
note_type: status
status: active
created: 2026-12-24
updated: 2026-12-26
tags:
  - development
---
# Development command center

**Now:** M3 is built. You can research a company from search to valuation.
**Next:** M3A, the first version of the company relationship map. Obsidian (M3B) follows.

## At a glance
| Works | Placeholder only | Not started |
|---|---|---|
| Start, stop, crash recovery | Discover, Portfolio, Markets | Relationship map, visual learning |
| Database, backups, restore | Options, Research | Obsidian sync, macro and alternative data |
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
**M3A:** follow [Connections](CONNECTIONS.md) and its checklist.
1. Migration `0003`: `entities`, `connections`, `connection_evidence`, `saved_views`. Replace the empty `relationships` table.
2. API to read a company's surroundings, walking the map without loops or double counting.
3. A small, hand-checked first set from AI and semiconductors. Read each document before adding its line.
4. The map page with React Flow, its explanation panel, and a matching table.
5. Metric warnings from stored figures, shown on the company page and written in `explain/`.

**Traps:** documents on www.sec.gov need the user's contact email, so ask first. Never guess an unnamed customer. The Mac had 5.7 GB free on 2026-12-26, and downloads pause below 5 GB.

**Recommended:** new session, larger model at medium effort for the data, standard model at high effort for the map.

## Find your way
- **Learn:** [How Almanac works](HOW_IT_WORKS.md) · [Setup and problems](SETUP.md)
- **Plan:** [Roadmap](TASKS.md) · [Obsidian second brain](OBSIDIAN.md) · [Connections](CONNECTIONS.md) · [Changelog](CHANGELOG.md)
- **Design:** [Architecture](ARCHITECTURE.md) · [Decisions](DECISIONS.md) · [Design system](DESIGN_SYSTEM.md)
- **Finance and AI:** [Methodology](FINANCIAL_METHODOLOGY.md) · [Data sources](DATA_SOURCES.md) · [AI evaluations](AI_EVALUATIONS.md)
- **Requirements:** [Original](specs/ORIGINAL_SPEC.md) · [Obsidian](specs/OBSIDIAN_SPEC.md) · [Visual](specs/VISUAL_SPEC.md)
