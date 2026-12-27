---
title: Test results
note_type: report
status: active
created: 2026-12-24
updated: 2026-12-26
tags:
  - development
---
# Test results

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
