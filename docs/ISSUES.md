---
title: Issues
note_type: issues
status: active
created: 2026-12-24
updated: 2026-12-28
tags:
  - development
---
# Issues

| # | Problem | Severity | Part | Status |
|---|---|---|---|---|
| 1 | Restore looked in the wrong folder and called the backup damaged | High | Start script, `db.py` | Fixed |
| 2 | A damaged database at startup showed a raw technical error | Medium | `__main__.py` | Fixed |
| 3 | Storage total leaves out Homebrew tools and shared Python | Low | `storage.py` | Open, accepted |
| 4 | Restore works only from Terminal | Low | Settings | Open, M9 |
| 5 | Unscheduled market closures are not known | Low | `market_hours.py` | Open, accepted |
| 6 | Sleep and wake, Safari and screen readers are untested | Medium | Whole app | Open, M9 |
| 7 | Test library warning: `httpx` to be replaced by `httpx2` | Low | Tests | Open |
| 8 | Price download has never been run against a real Alpaca account | Medium | `ingest/alpaca.py` | Fixed: NVIDIA checked over 2,760 days |
| 9 | The SEC's data service lacks TSMC's 2025 figures, though its report has them | Medium | SEC data | Open; the app warns |
| 10 | Figures split by share class are missing from SEC data, such as Berkshire's earnings per share | Medium | SEC data | Open; shown as unavailable |
| 11 | Older per-share figures were flagged, not adjusted, when a later split was never restated | Medium | `statements.py` | Fixed |
| 12 | Quarterly statements were checked for consistency, not against printed reports | Medium | `statements.py` | Fixed for the latest 10-Q; older quarters unchecked |
| 13 | A quarter's earnings per share are unavailable for the fourth quarter | Low | `statements.py` | Accepted |
| 14 | Total debt is unavailable when a part is missing: Berkshire, JPMorgan, and Caterpillar between annual reports | Medium | SEC data | Open; the page explains |
| 15 | No market value for foreign companies: the ordinary shares behind each US-traded share, and exchange rates, have no source yet | Medium | `companies.py` | Open; you can enter both in the Valuation tab |
| 16 | Figures by division are not in the SEC feed, so sum-of-the-parts valuation is not possible yet | Medium | SEC data | Open |
| 17 | Some lines stay unavailable because companies use private labels, such as Microsoft's depreciation and NVIDIA's marketable securities | Low | SEC data | Accepted |
| 18 | Splits paid as share dividends are not used to restate per-share figures until a report shows them | Low | `statements.py` | Open |
| 19 | Changed assumptions reset when you leave the page | Medium | Valuation | Fixed in M4C |
| 20 | Faster growth does not raise reinvestment by itself, so high-growth cases can look too good | Medium | `valuation/` | Accepted; the help text says so |
| 21 | Property companies need a cash measure that adds back depreciation. Ours values them too low, or not at all (BXP, Invitation Homes) | Medium | `valuation/` | Open; the page warns |
| 22 | Companies with a new SEC record lose their history: ExxonMobil shows no statements, and Sysco cannot be downloaded | Medium | SEC data | Open |
| 23 | Utilities and heavy borrowers often show a base case below zero, because debt exceeds the value of the forecast cash | Medium | `valuation/` | Open; the page warns |
| 24 | Some revenue labels hold only part of sales. Contradictions are now caught, but one that nothing contradicts would still slip through | Medium | `statements.py` | Partly fixed |
| 25 | Cash is missing for about one company in six, because they report it only together with restricted cash | Low | SEC data | Open; you can enter it |
| 26 | This Mac had 5.7 GB free on 2026-12-26. Downloads pause below 5 GB | Medium | Storage | Fixed: about 11 GB free later that day |
| 27 | The map covers 12 researched companies. A missing line does not mean there is no relationship | Medium | `connections/` | Accepted; the page says so |
| 28 | Connections do not update themselves. Each new annual report must be read by hand | Medium | `connections/starter.json` | Open; each line shows when it was checked |
| 29 | You cannot add your own connections in the app yet, though the database allows it | Low | Connections page | Open |
| 30 | With several companies open, lines cross and pass behind cards | Low | Connections page | Accepted; selecting a card fades the rest, and the table lists every line |
| 31 | Alpaca answered error 403 to price requests from a test database on 2026-12-26 | Low | `ingest/alpaca.py` | Gone the next day with the same keys; cause not known |
| 32 | The outlook's "leans buy" has not been shown to beat owning everything. It was ahead on average, but not reliably | High | `outlook.py` | Accepted; the Outlook tab shows the result |
| 37 | The short-term rating did not predict the next three months in our test. It only describes the recent past | High | `outlook.py` | Accepted; the tab says so beside the rating |
| 33 | About one large company in five gets no long-term rating, mostly because debt or cash is missing so there is no value per share | Medium | SEC data | Open; the tab says what is missing |
| 34 | When a company splits off a part of itself, the total return counts the value handed out as a loss. This affects the chart and "Return since" in the rating record | Medium | `prices.py` | Open; the chart mentions spin-offs. Corrected by hand in the outlook test |
| 35 | A ticker reused by another company can add that company's prices to a delisted one, as with ANSYS | Low | `ingest/alpaca.py` | Open; affects delisted companies only |
| 36 | A missing price split can create a false jump, as with Chesapeake in April 2020 | Low | Alpaca data | Open; seen once in about 700 companies |
| 38 | Backups cover the database, not the vault, so your own writing has no copy unless you make one | Medium | Vault | Open, M9; Setup explains |
| 39 | Almanac cannot tell whether Obsidian Sync is switched on for the vault | Low | Vault | Accepted; the preview says so |
| 40 | With hundreds of companies, each sync recalculates every note and could take minutes. It took about 4 seconds with 20 | Low | `vault/` | Open; it runs in the background |
| 41 | If you change one of the properties Almanac fills in, your value stays and it stops updating, without a message | Low | `vault/blocks.py` | Accepted |
| 42 | The market fund download has been tested only with stand-in answers, not with a real Alpaca account | Medium | `ingest/alpaca.py` | Open; press the button on the Compare page to try it |
| 43 | NVIDIA's price rose 31.5% on 2026-11-23 in Alpaca's data. Almanac shows it as received and has not checked it against a second source | Medium | Alpaca data | Open; Compare shows the correlation with and without the most unusual day |
| 44 | Some companies do not split out their costs, so a large part can land in one step such as "other operating items", as with McDonald's | Medium | SEC data | Accepted; the step says how it was worked out |
| 45 | Broadcom has no usable net income for its latest year, so it has no driver tree and no cash picture | Low | SEC data | Open; the page says what is missing |
| 46 | Compare cannot check interest rates, raw materials or investors' mood as explanations. It marks them unknown | Low | `compare/` | Rates and raw materials planned for M7 |
| 47 | The likely range of a correlation assumes calm, independent days, so the real uncertainty is larger | Low | `compare/statistics.py` | Accepted; the page says so |
| 49 | CSV import was tested on made-up files in three brokers' layouts, not on real exports | Medium | `portfolio/imports.py` | Open; the preview shows every row, and you can correct the columns |
| 50 | Portfolio price downloads, funds above all, have been tested only with stand-in answers | Medium | `portfolio/api.py` | Open; press Get latest prices to try it |
| 51 | Mergers, spin-offs, short sales, options, margin loans and shares moved between brokers are not supported | Medium | `portfolio/` | Open; the import skips them and says so. Options planned for M6 |
| 52 | Portfolios are in US dollars only, and prices start in 2016 | Low | `portfolio/` | Accepted; the daily return then starts later and says so |
| 53 | Dividends are not added for you. The page says how many seem to be missing and about how much | Low | `portfolio/view.py` | Open |
| 54 | An old ticker in a file, such as FB for Meta, becomes a separate holding without prices | Low | `portfolio/store.py` | Open; change the ticker in the entry |
| 55 | PDF statements cannot be read | Low | `portfolio/imports.py` | Accepted; brokers also offer CSV |
| 57 | Sectors come from one SEC code per company, so some look odd: Alphabet counts as technology, and Visa as business services | Low | `portfolio/sectors.py` | Accepted; the page says so |
| 58 | Sharpe and Sortino use one cash rate for the whole period, typed by you, because no permitted source may be stored yet | Low | `portfolio/risk_page.py` | Accepted; a rate per day may come with M7 |
| 59 | A spin-off looks like a fall in the largest fall, volatility and past stress tests (see 34) | Medium | `portfolio/` | Open |
| 60 | Dividends you did not enter make your side of the market comparison look worse, while the fund's are reinvested | Medium | `portfolio/risk_page.py` | Open; the page says so (see 53) |
| 61 | The holiday list marks a few past days as closed although the market was open, such as 2021-06-18 | Low | `market_hours.py` | Accepted; risk figures do not rely on it |
| 62 | An assumption can test company totals only, not a product or division, because those figures are not in the feed (see 16) | Medium | `journal/measures.py` | Open; you can judge such a claim yourself |
| 63 | A thesis or journal entry with a typing mistake, or something private, cannot be removed. You can only mark an entry as a mistake | Medium | `journal/` | Accepted; the forms say so before you save |
| 64 | Your own text goes into Obsidian as written, including any amount you type in it | Medium | `vault/reasoning.py` | Accepted; the forms and Settings say so |
| 65 | Assumptions are checked against downloaded reports only. Without Check for updates on the company page, a new report goes unnoticed | Medium | `journal/` | Open; the page shows the newest period used. Automatic updates planned for M7 |
| 66 | An unsaved thesis is lost if you leave the page while writing | Low | `research/ThesisForm.tsx` | Open |
| 67 | Get latest prices for decisions has been tested only with stand-in answers, not with a real Alpaca account | Medium | `journal/api.py` | Open; press it on the Paper watchlist to try it |
| 68 | After a spin-off, a share's later result looks worse than it was (see 34) | Medium | `journal/aftermath.py` | Open; the page says so when it happened |
| 69 | The market fund holds 500 large US companies, so it is a rough yardstick for small or foreign ones | Low | `journal/aftermath.py` | Accepted; the help text says so |
| 70 | Almanac does not remind you outside the Research page when a decision is ready for a look back | Low | `research/Watchlist.tsx` | Open; reminders fit with the briefs in M7 |
| 71 | Downloading was tried for real with one fund, SPY, which uses a company number. Funds found by their fund number, the usual kind, and the industry lookup have run only with stand-in answers | Low | `ingest/funds.py` | Open; press Look inside your funds to try it |
| 72 | Fund lists are 2 to 5 months old, because funds publish one month per quarter, about 60 days later | Low | SEC data | Accepted; each list shows its dates |
| 73 | Fund reports give names, not tickers. Names that fit no listed company, or two, are counted apart, so an overlap can be missed. Foreign companies are missed most | Medium | `portfolio/names.py` | Accepted; the page marks unmatched names |
| 74 | Funds inside funds are not opened, and swaps and futures are only named. A leveraged fund looks calmer than it is | Medium | `portfolio/overlap.py` | Open; the page says so |
| 75 | Shared suppliers and customers are known only for the small group of companies on the map | Medium | `connections/starter.json` | Open; the page says which part is not known |
| 76 | Some old funds that share one SEC number with others cannot be told apart, and money market funds use another form | Low | `ingest/funds.py` | Accepted; the page gives the reason |

## Fixed issues
**56. Funds were closed boxes (2026-12-28).** Same bet? reads what a fund reported to the SEC. Health checks and the sector stress test then count the companies inside. Until you open a fund, they still call it unknown.

**77. A map without lines (2026-12-28).** After a fresh page load, the connections map could show its cards and no lines. The library measured where lines attach, and a redraw could lose that. The positions are now given instead of measured, and a test covers the portfolio map.

**19. Lost assumptions (2026-12-28).** The Valuation tab now saves what you changed. The newest saved set loads by itself, with its date shown. If saved sets cannot be loaded, the page says so and shows the starting values.

**48. Profit almost zero (2026-12-27).** Arista's 2025 net income showed as 3,511 dollars instead of 3.5 billion. Its proxy statement, which covers managers' pay and votes, repeats the figure without the millions, and it was filed last. Proxy statements are now left out of the statements. A test repeats the case.

**24. Partial revenue (2026-12-24).** "Revenues" is now ignored for a year when it is under a quarter of sales to customers, below its own first months, below the cost of goods in a profitable year, or when costs plus profit add up to the larger figure. Mastercard and EQT, whose lower revenue is real, are unchanged. Tests cover each rule.

**1. Restore path (2026-12-24).** The script changed folders before working out the file's full path. Now it does that first, and a missing file is reported as missing. Verified by restoring from another folder in the running app; a test repeats this.

**2. Damaged database (2026-12-24).** Startup now explains the problem, lists recent backups and shows the restore command. A test runs the real program against a damaged file.

**11. Per-share figures before a split (2026-12-24).** They are now divided by the split ratio, marked as calculated, and keep the figure as filed. Splits come from the price source and from restated share counts, and one split is never applied twice. Apple's 2010 to 2017 figures now line up with later years across both of its splits.

**12. Quarters against printed reports (2026-12-24).** 192 printed figures from 11 companies' latest 10-Q match. Another 30 are the change between two running totals, the later of which is printed. Both are saved as tests.
