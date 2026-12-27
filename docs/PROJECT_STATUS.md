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

**Now:** M3D is built. Each company page has an Outlook tab with a long-term and a short-term rating, made by fixed rules.
**Next:** M3B, the Obsidian foundation.

## At a glance
| Works | Placeholder only | Not started |
|---|---|---|
| Start, stop, crash recovery | Discover, Portfolio, Markets | Obsidian sync, visual learning (M3C) |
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

- **Tests:** see [Test results](TEST_RESULTS.md)
- **Open problems:** see [Issues](ISSUES.md)
- **Blocked:** nothing.

## Next exact task
**M3B:** follow [Obsidian](OBSIDIAN.md) and its checklist. Start with the safe writer and its tests, on a new empty vault only.

`connections.note(conn, key)` in `backend/app/connections/notes.py` already returns the text of a company's connections as Markdown. It writes no file.

`outlook.outlook(conn, company_id)` in `backend/app/outlook.py` returns both ratings with their reasons. Company notes should include them, together with how the rules did in the past.

**Traps:** never test on the user's own vaults. Documents on www.sec.gov need the user's contact email, so ask first. Starter connections are edited in `backend/app/connections/starter.json` and load at startup; read the document before adding one.

**Recommended:** new session, larger model at medium effort for the sync, standard model for the templates.

## Find your way
- **Learn:** [How Almanac works](HOW_IT_WORKS.md) · [Setup and problems](SETUP.md)
- **Plan:** [Roadmap](TASKS.md) · [Obsidian second brain](OBSIDIAN.md) · [Connections](CONNECTIONS.md) · [Changelog](CHANGELOG.md)
- **Design:** [Architecture](ARCHITECTURE.md) · [Decisions](DECISIONS.md) · [Design system](DESIGN_SYSTEM.md)
- **Finance and AI:** [Methodology](FINANCIAL_METHODOLOGY.md) · [Data sources](DATA_SOURCES.md) · [AI evaluations](AI_EVALUATIONS.md)
- **Requirements:** [Original](specs/ORIGINAL_SPEC.md) · [Obsidian](specs/OBSIDIAN_SPEC.md) · [Visual](specs/VISUAL_SPEC.md)
