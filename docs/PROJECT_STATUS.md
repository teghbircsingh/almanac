---
title: Development command center
note_type: status
status: active
created: 2026-12-24
updated: 2026-12-28
tags:
  - development
---
# Development command center

**Now:** M4D is built. Research has a paper watchlist of companies you passed on, look backs at your decisions, and lessons.
**Next:** M4E, the same-bet checker. M4 is split into five parts in the [roadmap](TASKS.md).

## At a glance
| Works | Placeholder only | Not started |
|---|---|---|
| Start, stop, crash recovery | Discover, Markets | Same-bet checker (M4E) |
| Database, backups, restore | Options | Macro and alternative data; AI features |
| Storage guard, logs, web protections | | |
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
| Money flow and driver tree on each company page | | |
| Compare two companies: links, correlation, figures | | |
| Supply chain, ecosystem and dependency views of the map | | |
| Portfolios: entries, CSV import, holdings, two kinds of return | | |
| Portfolio risk: market comparison, stress tests, health checks | | |
| Theses with assumptions checked against reports, journal | | |
| Saved valuation assumptions | | |
| Paper watchlist, look backs beside the market, lessons | | |

- **Tests:** see [Test results](TEST_RESULTS.md)
- **Open problems:** see [Issues](ISSUES.md)
- **Blocked:** nothing.

## Next exact task
**M4E:** same-bet checker, using the checklist in the [roadmap](TASKS.md). Holdings come from `backend/app/portfolio/view.py`, sectors from `portfolio/sectors.py`, and customers, suppliers and competitors from `backend/app/connections/`. The map covers 12 researched companies, so a missing link must read as "not known". Check first whether a free and permitted source shows what funds hold.

**You can help by** adding one company you really passed on, under Research, Paper watchlist. Also by writing one real thesis under Research and saying which questions feel useless. Then press Get latest prices there: it also downloads the market fund, which has never run with your real keys. Importing a real broker file helps too: say in words which rows look wrong, and do not paste account details into a chat.

**When a feature changes,** also change its entry in `backend/app/vault/guide.py`, which becomes its App Guide note. New kinds of notes are added in `backend/app/vault/plan.py`.

**Traps:** The preview folder `/tmp/almanac-preview` may hold an older test database: look before copying over it, and disconnect the vault in any copy of the real one. Portfolio data may never go to an outside service. Test files must use made-up holdings. In `transactions`, `amount` is the change in cash with its sign, fees included. Theses, assumptions, journal entries, look backs and lessons cannot be deleted, so never write test ones into the real database. Also, only `backend/app/vault/sync.py` may write to the vault. Test on temporary vaults, never on the user's. Documents on www.sec.gov need the user's contact email, so ask first.

**Recommended:** new session, larger model at medium effort.

## Find your way
- **Learn:** [How Almanac works](HOW_IT_WORKS.md) · [Setup and problems](SETUP.md)
- **Plan:** [Roadmap](TASKS.md) · [Obsidian second brain](OBSIDIAN.md) · [Connections](CONNECTIONS.md) · [Changelog](CHANGELOG.md)
- **Design:** [Architecture](ARCHITECTURE.md) · [Decisions](DECISIONS.md) · [Design system](DESIGN_SYSTEM.md)
- **Finance and AI:** [Methodology](FINANCIAL_METHODOLOGY.md) · [Data sources](DATA_SOURCES.md) · [AI evaluations](AI_EVALUATIONS.md)
- **Requirements:** [Original](specs/ORIGINAL_SPEC.md) · [Obsidian](specs/OBSIDIAN_SPEC.md) · [Visual](specs/VISUAL_SPEC.md)
