---
title: Changelog
note_type: changelog
status: active
created: 2026-12-24
updated: 2026-12-28
tags:
  - development
---
# Changelog

## 0.13.0 (2026-12-28): the same-bet checker, M4E
- **What changed:** Portfolio has a new tab, Same bet?. It opens your funds and counts each company once, however you hold it. It shows how much two holdings have in common, your sectors with funds included, and suppliers or customers that several of your companies share. You can try adding a company or fund and see what would change. Connections has a new view, Your portfolio.
- **Why:** three holdings with different names can be one bet.
- **What you can do now:** open Portfolio, then Same bet?, and press Look inside your funds. It needs your contact email in Settings. Restart Almanac first.
- **Privacy:** the SEC learns which tickers you look up, and your contact email. Shares and amounts stay on this Mac.
- **Portfolio risk:** once a fund is opened, the health checks and the stress test for one sector count what is inside it.
- **Fixed:** the connections map could open without its lines.
- **Database:** migration `0009` adds fund lists, fund reports and industries.
- **Limits:** see [Issues](ISSUES.md) 71 to 76.

## 0.12.0 (2026-12-28): paper watchlist, look backs and lessons, M4D
- **What changed:** Research has two new tabs. Paper watchlist lists companies you decided not to buy, with your reasons and the price that day. Lessons keeps what you learned. Every decision in your journal has a page that shows what the share did after a week, 1, 3 and 6 months, a year and the time you planned, beside a market fund.
- **Why:** a missed gain is not always a bad decision, and a missed loss not always a good one. You judge the decision first, and only then see the result.
- **What you can do now:** open Research, then Paper watchlist, and add a company you passed on. Restart Almanac first.
- **Permanent:** look backs and lessons cannot be edited or deleted. A look back keeps the result as it stood that day. A lesson can be marked as no longer true.
- **Privacy:** Get latest prices sends the tickers of your decisions, and SPY, to Alpaca, only when you press it.
- **Obsidian:** one note of decision reviews per year and one note for lessons, linked to your journal.
- **Database:** migration `0008` adds the planned time, decision reviews and lessons.
- **Limits:** see [Issues](ISSUES.md) 67 to 70.

## 0.11.0 (2026-12-28): theses, assumptions and a journal, M4C
- **What changed:** the Research page works. A thesis holds your idea, the evidence for and against, and what would prove you wrong. You can tie each assumption to a reported figure, and Almanac checks it against every later report. The journal records why you bought, sold or passed. The Valuation tab can save your assumptions.
- **Why:** memory changes to fit the result. What you wrote beforehand does not.
- **What you can do now:** open Research and write a thesis about a company you have downloaded. Restart Almanac first.
- **Permanent:** theses, assumptions and entries cannot be edited or deleted. You add an update or a later thought beside them. Only saved valuations can be deleted.
- **Portfolio:** the health section says which holdings have no thesis, or one that weakened.
- **Obsidian:** one note per thesis and one journal note per year, in your own words. Dollar amounts stay out unless you switch them on in Settings.
- **Database:** migration `0007` adds assumptions, reviews, the journal and saved valuations.
- **Limits:** see [Issues](ISSUES.md) 62 to 66.

## 0.10.0 (2026-12-28): portfolio risk, M4B
- **What changed:** Portfolio has a new tab, Risk and market. It compares you with the same deposits put into a market fund, and shows the largest fall, volatility, beta, Sharpe and Sortino ratios. It also shows sectors, currencies, how holdings move together, and stress tests. Overview has a health section and Almanac's outlook beside each holding. Home has a portfolio card.
- **Why:** a good return means little until you know what risk it took, and whether a simple fund did better.
- **What you can do now:** open Portfolio, then Risk and market, and press Download the market fund. Restart Almanac first.
- **Privacy:** everything is worked out on this Mac. The fund download asks Alpaca for SPY and says nothing about you.
- **Database:** no change. The interest rate on safe cash is saved as a setting.
- **Limits:** Almanac cannot see inside funds, and its sectors are its own grouping. See [Issues](ISSUES.md) 56 to 61.

## 0.9.0 (2026-12-27): your portfolio, M4A
- **What changed:** the Portfolio page works. You can keep several portfolios, enter trades by hand or import a broker's CSV file. It shows value, cost, gains and two returns: one for the investments and one for your own dollars.
- **Why:** a growing account can hide poor investments when the growth is only deposits.
- **What you can do now:** open Portfolio and create one. A hypothetical one is good for practice. Restart Almanac first.
- **Privacy:** shares and amounts stay on this Mac and out of Obsidian. Get latest prices sends ticker names to Alpaca, only when you press it.
- **Planning:** M4 is split into five parts, M4A to M4E.
- **Database:** migration `0006` adds imports, your own prices and the cash choice.
- **Limits:** no file from a real broker has been tried yet. See [Issues](ISSUES.md) 49 to 55.

## 0.8.0 (2026-12-27): pictures that explain the numbers, M3C
- **What changed:** company pages have two new tabs. Money flow shows where each $100 of sales goes and how profit becomes cash. Drivers splits profit and the estimated value into parts you can change. A new Compare page shows how two companies are connected and how closely their prices move. Connections has three more views.
- **Why:** a picture shows at a glance what a table hides, and a driver you can change teaches what matters.
- **What you can do now:** open a company, then Money flow or Drivers. Open Compare and pick two companies. Restart Almanac first.
- **Fixed:** Arista's 2025 profit showed as almost zero. A later report on managers' pay repeated it without the millions, and Almanac took the newest figure. Those reports are now ignored.
- **Obsidian:** company notes have a new section, Where the Money Goes, and there are three new App Guide notes.
- **Database:** no change.
- **Limits:** correlation without the market needs one extra download, which you start yourself. See [Issues](ISSUES.md) 42 to 47.

## 0.7.0 (2026-12-27): Obsidian notes, M3B
- **What changed:** Almanac writes notes into its own Obsidian vault: one per company, six Learn notes, ten App Guide notes, a copy of these development docs, and a start page.
- **Why:** research should stay readable for years, next to your own thoughts.
- **What you can do now:** read a company's figures, Outlook ratings and how the rules did in the past, all with dates and sources. Write anywhere outside Almanac's sections. Settings has sync, pause, conflicts and deleted notes.
- **Safety:** Almanac accepts only a new, empty folder. It never deletes a note, and keeps your version when you edit one of its sections.
- **Database:** migration `0005` adds four tables for the vault. They hold no figures.
- **Limits:** notes update only while Almanac is open. See [Issues](ISSUES.md) 38 to 41.

## 0.6.0 (2026-12-27): the outlook, M3D
- **What changed:** each company page has an Outlook tab with a long-term rating that may lean buy, hold or sell, and a short-term rating. It shows every check behind them, both sides of the case, and what would change the rating.
- **Why:** the original requirements ask for a clear view, and the app always answered "Insufficient evidence".
- **What you can do now:** open a company, then Outlook. Restart Almanac first.
- **How far to trust it:** on past data "leans buy" was ahead on average but not reliably, and the short-term rating predicted nothing. The tab shows both results. See [Test results](TEST_RESULTS.md).
- **Database:** migration `0004` adds a rating record that cannot be edited. One rating is saved each time you check for updates and there is a new price.

## 0.5.0 (2026-12-26): connections map and metric warnings, M3A
- **What changed:** a Connections page maps who supplies, buys from, owns and competes with 12 AI and chip companies. Company pages show warnings when a figure can look better than it is.
- **Why:** a company's results depend on others, and one good number can mislead.
- **What you can do now:** open Connections, select a line to see why it exists and its document, open more companies, filter, and save a map. Restart Almanac first.
- **Database:** migration `0003` replaces the empty `relationships` table with four new ones.
- **Limits:** the map is small and has gaps, because most companies do not name customers or suppliers. See [Issues](ISSUES.md) 27 to 30.

## 2026-12-26: visual learning and connections planned
- **What changed:** saved the new requirements, designed the relationship map, and gave every new feature a milestone. No app code changed.
- **Why:** so the map's data is ready before Obsidian notes link to it.
- **What you can do now:** read [Connections](CONNECTIONS.md) and the [roadmap](TASKS.md).

## 2026-12-26: project page
- **What changed:** added a README with a screenshot, and moved the assistant's working rules to `AGENTS.md`.
- **Why:** the project is now public on GitHub.

## 0.4.0 (2026-12-24): valuation and research summary, M3 part 2
- **What changed:** each company page has a Valuation tab and a Summary tab, and Tools has a DCF calculator.
- **Why:** a price means little until you know what it assumes.
- **What you can do now:** compare bear, base and bull cases, change any assumption, see what growth today's price needs, and compare the price with the company's own past. Restart Almanac first.
- **Fixed on the way:** for some years, General Mills, BlackRock, Procter & Gamble, Hershey and others showed only part of their revenue. DTE's revenue was missing.
- **Checked:** the math against independent formulas, and every S&P 500 company the SEC had data for.
- **Limits:** starting assumptions are simple rules, not forecasts, and your changes are not saved. See [Issues](ISSUES.md) 19 to 25.

## 0.3.0 (2026-12-24): company pages, M3 part 1
- **What changed:** search for a company, download it, and read its price history, key figures and statements. Select any figure to see its filing, date, method and earlier versions. Question marks open plain-language help.
- **Why:** numbers are only useful if you can see where they came from and what they mean.
- **What you can do now:** open Companies in the menu. Restart Almanac first, so the new server code runs.
- **New figures:** debt, interest, stock-based pay, SG&A, depreciation and short-term investments. Old per-share figures are restated for splits.
- **Checked:** 255 yearly and 192 quarterly figures match printed reports.
- **Limits:** no valuation or summary yet. See [Issues](ISSUES.md) 14 to 18.

## 0.2.0 (2026-12-24): real company data
- **What changed:** Almanac downloads any US-listed company's reported financials from the SEC and turns them into yearly and quarterly statements. It also downloads daily prices since 2016 with your Alpaca keys.
- **Why:** every later feature depends on numbers that can be trusted and traced to a filing.
- **What you can do now:** download companies in Settings. Pages that show the statements arrive in M3.
- **Checked:** 12 varied companies match their printed annual reports. NVIDIA's adjusted prices match Alpaca's.
- **Limits:** see [Issues](ISSUES.md) 9 to 13.

## 2026-12-24: Obsidian planned, docs reorganized
- **What changed:** Obsidian requirements are designed and scheduled. Added [How Almanac works](HOW_IT_WORKS.md), [Issues](ISSUES.md) and both original specs. `PROJECT_STATUS.md` moved into `docs/`.
- **Why:** so future sessions remember the whole goal, and you can read progress in Obsidian.
- **What you can do now:** open the `docs` folder as a vault in Obsidian.
- **Limits:** the app itself does not connect to Obsidian yet. That starts in M3B.

## 0.1.0 (2026-12-24)
Foundation: local server, database with backups and restore, storage guard, redacted logs, scheduled market hours, design system, page shell, settings, project docs.
