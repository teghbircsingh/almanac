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

**Now:** M4A is built. The Portfolio page takes trades by hand or from a broker file, and shows gains and returns apart from deposits.
**Next:** M4B, portfolio risk and comparison with the market. M4 is split into five parts in the [roadmap](TASKS.md).

## At a glance
| Works | Placeholder only | Not started |
|---|---|---|
| Start, stop, crash recovery | Discover, Markets | Portfolio risk (M4B) |
| Database, backups, restore | Options, Research | Journal, theses, watchlist, same-bet checker (M4C to M4E) |
| Storage guard, logs, web protections | | Macro and alternative data; AI features |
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

- **Tests:** see [Test results](TEST_RESULTS.md)
- **Open problems:** see [Issues](ISSUES.md)
- **Blocked:** nothing.

## Next exact task
**M4B:** portfolio risk, using the checklist in the [roadmap](TASKS.md). Start with the comparison with a market fund: put the same deposits into the fund on the same days. `performance()` in `backend/app/portfolio/view.py` already gives the daily values and growth that risk figures need.

**You can help by** importing a real broker file. Read the preview before saving, and say which rows look wrong. Describe them in words; do not paste account details into a chat.

**When a feature changes,** also change its entry in `backend/app/vault/guide.py`, which becomes its App Guide note. New kinds of notes are added in `backend/app/vault/plan.py`.

**Traps:** Portfolio data may never go to an outside service. Test files must use made-up holdings. In `transactions`, `amount` is the change in cash with its sign, fees included. Also, only `backend/app/vault/sync.py` may write to the vault. Test on temporary vaults, never on the user's. Documents on www.sec.gov need the user's contact email, so ask first.

**Recommended:** new session, standard model at high effort; larger model for the risk calculations.

## Find your way
- **Learn:** [How Almanac works](HOW_IT_WORKS.md) · [Setup and problems](SETUP.md)
- **Plan:** [Roadmap](TASKS.md) · [Obsidian second brain](OBSIDIAN.md) · [Connections](CONNECTIONS.md) · [Changelog](CHANGELOG.md)
- **Design:** [Architecture](ARCHITECTURE.md) · [Decisions](DECISIONS.md) · [Design system](DESIGN_SYSTEM.md)
- **Finance and AI:** [Methodology](FINANCIAL_METHODOLOGY.md) · [Data sources](DATA_SOURCES.md) · [AI evaluations](AI_EVALUATIONS.md)
- **Requirements:** [Original](specs/ORIGINAL_SPEC.md) · [Obsidian](specs/OBSIDIAN_SPEC.md) · [Visual](specs/VISUAL_SPEC.md)
