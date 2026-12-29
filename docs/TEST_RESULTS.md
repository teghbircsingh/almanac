---
title: Test results
note_type: report
status: active
created: 2026-12-24
updated: 2026-12-28
tags:
  - development
---
# Test results

## 2026-12-28, M4E same-bet checker: all passing
| Check | Result |
|---|---|
| Backend tests | 663 passed (35 new) |
| Interface tests | 121 passed (5 new) |
| Lint, format, type check, production build | Clean |

| Requirement | How it was checked |
|---|---|
| Every overlap can be traced to its source | Each company lists its holdings, each fund its report and dates, each shared partner its document |
| Look-through math | Against a separate calculation, and parts always add up to the whole |
| Names | Real spellings, legal forms, word order, and two companies that fit one name |
| Reading fund reports | Short positions, funds inside funds, missing sizes, damaged files, corrections filed later |
| Nothing invented | An unopened fund stays "not opened", and the verdict then says it cannot be judged |

**Real data:** the layouts of real reports from six funds were read in a browser. The newest one of the S&P 500 fund SPY has 504 rows that add up to 99.97%. With the user's permission to use their contact email, the app then downloaded it itself, in under a second: all 503 names and percentages are identical to the original. 494 of the names match a listed company. The 9 others, such as US Bancorp and Warner Bros, are 0.5% of the fund.

**Used in the running app (a throwaway database):** two made-up funds beside made-up holdings. The overlap of 28.2% and several company shares were checked by hand. Also trying a purchase, opening the document behind a shared supplier, and the portfolio map. At 1211 pixels and phone width. No browser errors, apart from two refused test entries of ours.

**Found by using it, then fixed:** the map opened without lines, the ordinary one too. One sentence sounded as if you owned 8.6% of TSMC itself.

**Also seen:** the first try was refused because this Mac had about 5 GB free, which is the app's limit for downloads. The guard worked as intended.

**Not tested:** downloading other funds, and looking up industries. Safari and screen readers.

## 2026-12-28, M4D paper watchlist and lessons: all passing
| Check | Result |
|---|---|
| Backend tests | 628 passed (29 new) |
| Interface tests | 116 passed (8 new) |
| Lint, format, type check, production build | Clean |

| Requirement | How it was checked |
|---|---|
| Later results include splits and dividends | By hand, and against an account followed day by day with exact fractions in 40 random histories |
| Beside a benchmark | The share and the fund use the same two days; a missing day gives no comparison |
| Dates | Month ends, leap years, weekends, prices that stop early, gaps |
| No hindsight blame | The words for a missed gain and a missed loss; the result stays folded until the decision is judged |
| Reviews and lessons are permanent | Direct attempts to change or delete them in the database are refused |
| Obsidian | Notes in temporary vaults, without amounts |

**Used in the running app (a throwaway database):** a made-up decision to pass on NVIDIA one week before its 10-for-1 split in June 2024. One week and one month later match a sum by hand from the raw prices (5.90% and 11.56%). Also a look back, a lesson, a sold share, an unknown ticker and a temporary vault. At 1211 pixels and phone width. No browser errors.

**Found by using it, then fixed:** on a phone the market columns were out of sight. The page also spoke of a planned time when there was none.

**Not tested:** Get latest prices with real keys, and the real market fund (the test database holds a made-up one). Safari and screen readers.

## 2026-12-28, M4C theses and journal: all passing
| Check | Result |
|---|---|
| Backend tests | 599 passed (67 new) |
| Interface tests | 108 passed (9 net new) |
| Lint, format, type check, production build | Clean |

| Requirement | How it was checked |
|---|---|
| An old thesis cannot be rewritten | Direct attempts to change or delete each kind of record in the database are refused |
| Each assumption shows its evidence | Each result lists period, value, filing and date |
| Status rules | By hand: at least, at most, rises, falls, missing figures, a restated figure, the same quarter a year before |
| Only later reports count | Periods already known when it was written are left out |
| Obsidian | Notes in temporary vaults, with and without amounts |
| Bad input | Empty reasons, future dates, invalid tickers, hidden characters |

**Used in the running app (a throwaway database):** made-up assumptions about Apple dated January 2024, checked against its three real annual reports since. Also an update, an answer, a late journal entry, a saved valuation, and a temporary vault. At 1211 pixels and phone width. No browser errors.

**Found by using it, then fixed:** the timeline dated a 2024 result to November 2026, because later reports repeat the same figure. It now uses the first report about that period, and a test covers it.

**Not tested:** a thesis waiting for a real new report, Safari, screen readers.

## 2026-12-28, M4B portfolio risk: all passing
| Check | Result |
|---|---|
| Backend tests | 532 passed (29 new) |
| Interface tests | 99 passed (4 new) |
| Lint, format, type check, production build | Clean |

| Requirement | How it was checked |
|---|---|
| Beta and its range | A published data set (Anscombe: slope 0.500, standard error 0.118), and Python's statistics library over 50 random cases |
| Sortino | The published example by Red Rock Capital (4.417) |
| Sharpe, volatility | By hand, and a second calculation through the whole app |
| Largest fall | By hand, and against trying every pair of days in 60 random histories |
| Same money in a fund | By hand. Also a portfolio that holds only the fund: both sides agree every day |
| Stress tests | By hand, with a negative beta, a missing beta, cash, and a fall beyond 100% |
| Gaps | Too few days, weekly prices, missing price, missing deposit, no fund, a fund that starts late or runs dry |
| Privacy | The risk pages make no outside request |

**Used in the running app (a throwaway database):** six holdings over almost six years, at 1280 pixels and phone width. NVIDIA and Apple had real prices; the other holdings' and the fund's prices were made up. No browser errors.

**Found by using it, then fixed:** volatility was slightly off (17.785% instead of 17.779%), because our holiday list wrongly marks a past day as closed. A second calculation from the daily values now agrees.

**Not tested:** the market fund download with a real Alpaca account, a portfolio of real holdings, Safari, screen readers.

## 2026-12-27, M4A portfolio: all passing
| Check | Result |
|---|---|
| Backend tests | 503 passed (59 new) |
| Interface tests | 95 passed (7 more than before) |
| Lint, format, type check, production build | Clean |

| Requirement | How it was checked |
|---|---|
| Money-weighted return | The published XIRR example (37.336%), a textbook case solved with the quadratic formula, and 100 random cases |
| Time-weighted return | The same textbook case, and 50 random histories against a second method: the fund-unit accounting that funds use |
| Gains add up | 200 random histories, exactly, with and without cash tracking |
| Splits, sales of too many shares, cash below zero, missing prices | Worked examples |
| Broker files | Made-up files in three brokers' layouts, 11 kinds of bad rows, repeated files, undo |
| Privacy | No ticker or price in the log, no portfolio table read for Obsidian, prices requested only on demand |

**Used in the running app (a copy of the database, with made-up holdings):** entries over seven years with two splits, a file import, a missing price, and phone width. Figures checked by hand. No browser errors.

**Not tested:** a real broker's file, price downloads for a portfolio with a real Alpaca account, Safari, screen readers.

## 2026-12-27, M3C visual learning: all passing
| Check | Result |
|---|---|
| Backend tests | 444 passed (59 new) |
| Interface tests | 88 passed (13 new) |
| Lint, format, type check, production build | Clean |

| Requirement | How it was checked |
|---|---|
| Pictures match the reports | For 12 companies, every step that is a printed figure equals the annual report, and all steps add up. Nine sets of missing lines were tried too |
| 20 downloaded companies, up to 10 years each | Every step adds up in every year |
| Driver tree | Examples worked out by hand. Every branch adds up for 12 companies. The value equals the Valuation tab |
| Correlation | Against Python's own statistics library and a published data set (Anscombe). The part without the market equals the correlation of what a regression leaves over |
| Traps | Missing days, spin-offs, flat prices, too few days, two rising but unrelated prices, a market fund that stops early |
| Paths on the map | Loops, double links, ended links, no link, and companies not on the map |

**Used in the running app (a copy of the real database, vault disconnected):** both tabs, Compare and all four map views, at 1280 pixels and at phone width; the company page also at 1440. No errors from the app.

**Found by using it, then fixed:** the Drivers tab was wider than a phone screen, the chosen tab was out of sight on a phone, and "Last year: 0%" stood under numbers that are your own guess.

**Real example:** NVIDIA and AMD over one year: 0.51, likely range 0.41 to 0.59. Between 2021 and 2026 the 90-day figure moved from 0.34 to 0.92, so one number says little.

**Not tested:** the market fund download with a real account. On screen, that part was checked with made-up prices in a throwaway database.

## 2026-12-27, M3B Obsidian foundation: all passing
| Check | Result |
|---|---|
| Backend tests | 385 passed (41 new) |
| Interface tests | 75 passed (3 new) |
| Lint, format, type check, production build | Clean |

All tests use temporary vaults.

| Requirement | How it was checked |
|---|---|
| Personal text survives | 100 random rounds of adding text and syncing. Everything outside Almanac's sections was compared each time |
| Killed while writing | 12 real kills at random moments, and a stop at each step of a write. No broken or duplicate notes, no false conflicts |
| 12 company profiles | Revenue, profit and cash in the notes match the figures printed in the companies' reports |
| Things going wrong | Renamed, moved, deleted, copied and locked notes; missing or swapped vault; read-only folder; full disk; restored older database; a note edited during a sync |
| Privacy | Making the notes asks the database nothing about portfolios, transactions, the watchlist or settings |
| Links, properties, Markdown | Every link leads to a note and a heading that exist. Properties are read by a separate YAML reader |

**Used in the running app (test database, 20 companies):** preview, connect, an edited section, a deleted note, a renamed note, and phone width. No browser errors.

**Found by using it, then fixed:** after a rename, the `related` property kept the old link; and on a phone, the two versions of a conflict ran off the screen.

**Not tested:** how the notes look inside Obsidian itself, the "Open in Obsidian" link, and a disk that is really full. The full disk was simulated.

## 2026-12-27, M3D outlook: all passing
| Check | Result |
|---|---|
| Backend tests | 344 passed (26 new) |
| Interface tests | 72 passed (4 new) |
| Lint, format, type check, production build | Clean |

**Ratings today, 498 S&P 500 companies:** leans buy 19, leans hold 246, leans sell 127, insufficient evidence 106. The 106 mostly lack a value per share because debt or cash is missing.

**Method of the test on past data.** Members of the index each December from 2016 to 2025, from old versions of its Wikipedia page. Each company was rated with only what had been filed and traded by that day. Its total return, dividends included, was then compared with the average of all companies from the same day. Long-term ratings were given yearly and short-term ones every three months.

| Rating | Times given | Next year | Ahead | Next 3 years | Ahead |
|---|---|---|---|---|---|
| Leans buy | 211 | +4.1 points | 7 of 9 | +19.6 points | 4 of 7 |
| Leans hold | 2,048 | +0.1 | 5 of 9 | +2.4 | 4 of 7 |
| Leans sell | 1,374 | +0.2 | 3 of 9 | −4.6 | 2 of 7 |
| Insufficient evidence | 1,152 | −1.1 | 4 of 9 | −1.7 | 3 of 7 |

| Short-term rating | Times given | Next 3 months | Ahead |
|---|---|---|---|
| Favorable | 5,238 | +0.2 points | 21 of 38 |
| Mixed | 9,164 | −0.1 | 18 of 38 |
| Unfavorable | 2,715 | +0.3 | 17 of 38 |

**What it shows:**
- "Leans buy" is not proven. 49% of those picks beat the average after one year, and 45% after three. The last three 3-year groups all fell behind. Averaged by starting date the one-year gap is 3.2 points, about 1.3 times its standard error; 2 is the usual bar.
- "Leans sell" did no worse than average after a year, and somewhat worse after three. The 3-year periods overlap, so that is weak evidence too.
- The short-term rating predicted nothing.

**Limits:** 85 of the 505 members of 2016 have no usable data, and 6 to 13 a year since 2020. Many failed or were bought. A bought company's return stops at its last price. Costs and taxes are left out.

**Corrected in the test data:** 38 spin-off days, a special dividend (Keurig Dr Pepper), a missing split (Chesapeake) and a reused ticker (ANSYS). This changed 74 of 4,785 long-term rows and no conclusion.

**Used in the running app (test database):** the Outlook tab at 1280 pixels and phone width, with Cisco and JPMorgan. No browser errors.

**Not tested:** Safari, screen readers, a real phone, and how the rating record reads after months of use.

## 2026-12-26, M3A: all passing
| Check | Result |
|---|---|
| Backend tests | 318 passed (37 new) |
| Interface tests | 68 passed (13 new) |
| Lint, format, type check, production build | Clean |

**Connections against their documents:** all 69 pieces of evidence were found by searching the filed report for the saved words. Looser claims were read again by hand and a few were reworded.

**Tested automatically:** loops, duplicates, ended connections, unnamed customers, cards that never overlap, filters, saved maps, and lines with no disclosed amount.

**Warnings on 20 real companies (preview database):** 7 had one or two, 13 had none. Prices could not be downloaded there, so the three warnings that need a price (low price to earnings, dividend yield, below book value) were tested only with made-up figures.

**Used in the running app:** the map at 1280 and 1440 pixels wide and at phone width: opening companies, selecting a card and a line, dragging, arrow keys, Enter and Escape, full screen, saving, opening and deleting a map, the table, and Super Micro's warnings. No browser errors. Some key presses and clicks were sent by script.

**Found this way, now fixed:** buttons covering cards, text too small after opening a company, sideways scrolling on a phone, full screen leaving a gap, and the explanation opening in the middle of a drag.

**Not tested:** touch on a real phone, Safari, and screen readers.

## 2026-12-24, M3 part 2: all passing
| Check | Result |
|---|---|
| Backend tests | 276 passed (77 new) |
| Interface tests | 55 passed (8 new) |
| Lint, format, type check, production build | Clean |

**Valuation math against independent references:** the Gordon growth formula, a growing annuity, a perpetuity, a ten-year case worked in exact fractions, the textbook rule that growth adds nothing when new money earns only the discount rate, and residual income giving the same answer as discounted dividends. The reverse DCF's answer is put back in and returns the price.

**The S&P 500 (preview database):** 502 companies went through valuation, price history and summary with no errors. Bear, base and bull were in order for all 408 with a value per share. 77 had no value per share because debt is missing, 10 because of share counts or share ratios, and 7 had too little data for any estimate. Sysco could not be downloaded.

**What that showed:** the middle company's base case at 10% was about 40% of its price. The starting rules are cautious, so "below price" is the usual result and not a signal to sell.

**Found this way, now fixed and tested:** partial revenue (General Mills, BlackRock, Procter & Gamble, Hershey), missing revenue (DTE), insurance brokers treated as insurers (Aon), one-off returns on equity carried forward (Coinbase), bank scenarios out of order, and utilities worth less than nothing because heavy building never eased.

**Used in the running app:** Apple, JPMorgan, Rivian, Berkshire, TSMC, ExxonMobil and BlackRock; changing an assumption; the calculator; phone width for the Valuation tab and Tools. No browser errors.

**Not tested:** S&P 500 figures against printed reports (only the earlier 12 companies were); the new balance sheet lines, such as goodwill, against printed reports; entering your own figures in the running app (automated tests only); Safari and screen readers.

## 2026-12-24, M3 part 1: all passing
| Check | Result |
|---|---|
| Backend tests | 199 passed (28 new) |
| Interface tests | 47 passed (10 new) |
| Lint, format, type check, production build | Clean |

**Yearly figures against printed reports:** 255 match, up from 200. The 55 new ones cover debt, interest, SG&A, depreciation, stock pay and short-term investments. Another 11 are sums of parts, tested separately.

**Quarterly figures against printed 10-Qs:** 192 match for 11 companies (TSMC files none). Another 30 are the change between two running totals; the later total is printed in each case.

**How:** the reports were downloaded from sec.gov, and each number was searched for in the text at the scale the report uses. Row names were read by eye for the yearly lines and for most quarterly ones.

**Used in the running app (preview database):** search with no email, downloading the SEC list, downloading NVIDIA, chart by mouse, split details, yearly and quarterly tables, phone width. No browser errors.

**Not tested:** Progressive's interest and stock pay (its report keeps them in a separate exhibit); NVIDIA's latest quarterly dividend, printed only in rounded form; quarters before the latest; years before the latest; the new pages in Safari or with a screen reader.

## 2026-12-24, M2: all passing
| Check | Result |
|---|---|
| Backend tests | 171 passed (74 new) |
| Interface tests | 37 passed (2 new) |
| Lint, format, type check, production build | Clean |

**12 companies against their annual reports:** 200 of 200 printed figures match the tables in the filed documents, for the latest year in SEC data (2024 for TSMC). Another 16 figures are not printed: 15 calculated by us and one zero. The set is saved in `backend/tests/fixtures` and runs with every test.

**Consistency:** gross profit, tax, earnings per share and balance sheets were cross-checked over 868 yearly and quarterly periods. Most agreed. The mismatches we looked into came from preferred dividends, redeemable shares, splits or restatements.

**Found this way, now fixed and tested:** a rounded figure replacing an exact one (JPMorgan), partial cost figures (McDonald's), partial gross profit (Costco, Caterpillar), share counts missing their millions (McDonald's).

**Used in the running app:** company download, missing email and missing keys messages, unknown company, phone layout. The live SEC ticker list loaded 10,314 tickers.

**Live prices (NVIDIA, 2016 to Dec 23, 2026):** our split-adjusted and total-return prices match Alpaca's own on all 2,760 days, to within half a cent of rounding. The period has two splits and 44 dividends.

**Not tested:** spin-offs and reverse splits with live prices; quarterly figures against printed reports; years before the latest against printed reports.

## 2026-12-24, documentation update: all passing
97 backend tests (34 new: properties, links and code blocks in every doc) and 35 interface tests. No app behavior changed. **Not tested:** how the docs look inside Obsidian itself.

## 2026-12-24, M1: all passing
| Check | Result |
|---|---|
| Backend tests | 63 passed |
| Interface tests | 35 passed |
| Lint, format, type check, production build | Clean |

**Covered:** migrations and rollback, backup and restore, damaged database, crash and restart, second launch, append-only history, restated values by date, NYSE calendar 2026-2028, storage limits, log redaction, cross-site and path attacks, no order code, text contrast, focus and keyboard menu, offline and error states.

**Checked by hand in the built-in browser:** every type of page at 1360x850, Home at 375x812, saving, a rejected email, backup, command-line restore, restart. Server memory was 57 MB; it listens on 127.0.0.1 only.

**Found this way:** the start script resolved a restore path against the wrong folder and reported it as damaged. Fixed, with a test.

**Not tested:** real sleep and wake, Safari, screen readers, external drive, any financial data or math (none exists yet).
