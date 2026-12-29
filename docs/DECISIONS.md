---
title: Decisions
note_type: decisions
status: active
created: 2026-12-24
updated: 2026-12-28
tags:
  - development
---
# Decisions

## Foundation (2026-12-24)

1. **SQLite alone for now.** One file, easy to back up. DuckDB waits for large archives.
2. **Official macro publishers, not FRED.** FRED's terms forbid caching.
3. **Seven pages, not ten.** Watchlist sits in Discover, calendar in Markets, journal in Research.
4. **Runs in the browser.** A desktop wrapper adds size without adding features yet.
5. **Darker text colors than the brief,** to meet contrast rules.
6. **History enforced by the database,** so no bug or later edit can polish old predictions.
7. **NYSE hours from rules, tested on published dates.** No network needed.
8. **"Almanac" is a working name.** Trademark not checked; change before sharing publicly.
9. **Data lives in `data/` inside the project,** ignored by Git. Override with `ALMANAC_DATA_DIR`.

## 10. Obsidian is a view of the data, not a second database (2026-12-24)
**Problem:** two places that can both change a number will eventually disagree.
**Chosen:** numbers flow one way, from database to notes. Personal writing belongs to Obsidian and is never changed.
**Alternatives:** full two-way sync (conflicts, and edited history); Obsidian as the only store (no safe calculations).
**Good:** simple, and history stays trustworthy. **Bad:** correcting a figure must be done in Almanac.
**Later:** Almanac could read personal notes for search, if the user asks.

## 11. A separate vault on this Mac (2026-12-24)
**Problem:** two of the user's existing vaults are in iCloud Drive, so notes there leave the Mac.
**Chosen:** recommend a new local vault; amounts are excluded until the user opts in.
**Alternatives:** a folder in an existing vault, still allowed with a warning.
**Good:** private, and no risk to existing notes. **Bad:** notes will not appear on a phone.

## 12. Status is a property, not a folder (2026-12-24)
**Problem:** moving a thesis from Active to Archived would move its file.
**Chosen:** ten folders, with stage stored in the note's `status`.
**Alternatives:** the requested tree of 17 folders and about 100 subfolders.
**Good:** steady links and easy searching. **Bad:** browsing by stage uses a list note rather than a folder.

## 13. Obsidian foundation as M3B (2026-12-24)
**Problem:** notes need real company data, but bolting sync on at the end would mean reworking each feature.
**Chosen:** build it right after the first useful version; each later milestone adds its own notes.
**Alternatives:** build now (nothing to write about); build last (heavy rework).
**Good:** milestone numbers stay the same. **Bad:** the portfolio milestone comes slightly later.

## 14. Project docs are the original; the vault gets a copy (2026-12-24)
**Problem:** Git and Obsidian both want to hold the docs.
**Chosen:** edit in `docs/`, which already opens in Obsidian; mirror to the vault from M3B.
**Good:** docs change together with code. **Bad:** edits made in the mirrored copy will be flagged, not merged.

## 15. Statements are calculated on request, not stored (2026-12-24)
**Problem:** mapping company tags to standard lines will need fixing as new companies appear.
**Chosen:** store only what was reported, and work out statements each time (a few hundredths of a second).
**Alternatives:** store finished statements (faster, but every fix needs a rebuild and old errors linger).
**Good:** one fix corrects all years. **Bad:** screening thousands of companies in M5 may need a saved summary.

## 16. Unavailable rather than nearly right (2026-12-24)
**Problem:** a tag can cover only part of a line, such as McDonald's quarterly "cost of revenue".
**Chosen:** leave the line empty unless the figure is the whole line.
**Good:** no quietly wrong margins. **Bad:** more gaps, which M3 must explain on the page.

## 17. The Mac's own Keychain tool for keys (2026-12-24)
**Problem:** price keys must not sit in the database, backups or logs.
**Chosen:** the built-in `security` command, with the key sent through standard input.
**Good:** nothing extra to install. **Bad:** other programs run by this user could also ask the Keychain for it.

## 18. Companies gets its own page in the menu (2026-12-24)
**Problem:** search needs a home, but Discover (M5) and Research (M8) are not built.
**Chosen:** an eighth menu item, Companies, holding search and what is already downloaded.
**Alternatives:** put search in Discover, whose job is finding ideas rather than looking one up.
**Good:** easy to find. **Bad:** one more than the seven pages in decision 3.

## 19. Market value is refused rather than guessed for foreign shares (2026-12-24)
**Problem:** a US-traded share of a foreign company can stand for several ordinary shares.
**Chosen:** no market value for companies filing a 20-F or reporting in another currency, with the reason shown.
**Good:** no figure that is wrong by a multiple. **Bad:** also hidden for foreign companies where the ratio is one to one.

## 20. Help text is data, not page text (2026-12-24)
**Problem:** the same explanations are needed on screen now and as Obsidian notes in M3B.
**Chosen:** one list in `backend/app/explain/entries.py`, with stable names and related entries.
**Good:** written once, and a test fails if a line or metric has no help. **Bad:** wording changes need a restart.

## 21. Three stories, never one value (2026-12-24)
**Problem:** a single "fair value" looks exact, but small changes in assumptions move it a lot.
**Chosen:** bear, base and bull, each at three discount rates, plus what today's price implies.
**Good:** shows how unsure any value is. **Bad:** takes longer to read than one number.

## 22. The same discount rate for every company (2026-12-24)
**Problem:** the usual formula for a company's own rate needs inputs we would have to guess.
**Chosen:** start at 10%, shown with two points either side, labelled as an assumption you can change.
**Alternatives:** a calculated rate (WACC) per company, which looks exact but rests on guesses.
**Good:** honest and easy to compare. **Bad:** you must raise it yourself for riskier companies.

## 23. Stock pay is a real cost (2026-12-24)
**Problem:** many sites add stock pay back to cash flow, which raises values.
**Chosen:** treat it as a cost, because it takes part of the company from its owners.
**Good:** not flattering. **Bad:** values are often lower than on other sites.

## 24. Reinvestment eases as growth slows (2026-12-24)
**Problem:** a power company building heavily today would look worthless if it did so forever.
**Chosen:** from year ten, reinvest only what the final growth needs if new money earns the discount rate, and never more than in years one to five.
**Good:** follows a standard textbook result. **Bad:** too cautious for companies that earn more on new money.

## 25. The summary never says buy or sell (2026-12-24)
**Problem:** figures from one source cannot support a verdict.
**Chosen:** fixed rules list what changed, points for and against, gaps, and questions for you. The status is always "Insufficient evidence".
**Good:** every sentence traces to a stored figure. **Bad:** you still have to do the thinking.

**Replaced by decision 32 on 2026-12-27.** The Summary tab still lists both sides, but a separate Outlook tab now gives a rating.

## 26. The relationship map comes before Obsidian (2026-12-26)
**Problem:** company notes should link to related companies, but there are no stored relationships to link.
**Chosen:** M3A builds the relationship data and a first map, then M3B writes notes from it.
**Alternatives:** Obsidian first, then rework every company note.
**Good:** notes have real links from the start. **Bad:** Obsidian arrives one milestone later.

## 27. A small, checked map rather than a large, automatic one (2026-12-26)
**Problem:** filings describe relationships in sentences, and reading them automatically produces mistakes that look like facts.
**Chosen:** every connection is checked in its document, and the map grows with the companies you research.
**Alternatives:** buy a dataset (costs money); extract with AI at scale (errors, and heavy use).
**Good:** each line can be trusted. **Bad:** it starts small and will always have gaps.

## 28. React Flow for the map (2026-12-26)
**Problem:** the map must be interactive, readable and usable by keyboard.
**Chosen:** React Flow, because its nodes are ordinary page elements. Comparison in [Connections](CONNECTIONS.md).
**Good:** matches our design with little code. **Bad:** slow with many hundreds of nodes, which we do not show.

## 29. Our own placement for the map (2026-12-26)
**Problem:** the planned tool, `d3-force`, pushes cards apart like magnets, so a card's position means nothing and changes each time.
**Chosen:** fixed places worked out by our code: suppliers left, customers right, owners above, competitors below.
**Good:** position carries meaning, cards stay put, and a test proves none overlap. **Bad:** with many companies open, lines cross.

## 30. An unnamed customer is never matched to a name (2026-12-26)
**Problem:** Arista named Microsoft and Meta with shares for 2024, then gave similar shares for 2025 without names.
**Chosen:** the named lines keep the 2024 shares and say so. The 2025 shares are mentioned as a limit, not joined to a name.
**Good:** nothing on the map is a guess. **Bad:** the newest figure is not on the line.

## 31. Warnings use simple, fixed cut-offs (2026-12-26)
**Problem:** a warning shown on every company would be ignored.
**Chosen:** ten rules that need two facts to agree, such as a high return on equity and thin equity. Cut-offs are in [Methodology](FINANCIAL_METHODOLOGY.md).
**Good:** on 20 real companies, 7 had one or two warnings and 13 had none. **Bad:** the cut-offs are judgment, not science.

## 32. An outlook with fixed rules, and its own report card (2026-12-27)
**Problem:** the original requirements ask for a clear view on each company. Always saying "Insufficient evidence" avoided the question.
**Chosen:** two separate ratings, long term and short term, from a few visible yes-or-no checks. The long-term one may lean buy, hold or sell. The short-term one never does. The result on past data is shown in the same tab, and each rating is saved for good.
**Alternatives:** let AI decide (cannot be tested or repeated); one combined score (hides the reasons); tune the rules until the past looks good (fools only ourselves).
**Good:** every rating can be checked and argued with. **Bad:** the rules are blunt, and the past test does not prove they work.

## 33. The cut-offs were not changed after the past test (2026-12-27)
**Problem:** changing rules after seeing the results makes them look better on the past and no better afterwards.
**Chosen:** keep the rules agreed before the test. Any later change gets a new rules version, which the rating record stores.
**Good:** the test stays fair. **Bad:** known weak spots stay until there is a reason, other than past returns, to fix them.

## 34. Each note carries the fingerprints of its own sections (2026-12-27)
**Problem:** Almanac must know whether you edited a section. A list kept only in the database would be wrong after a crash, or after restoring a backup, and every note would look edited.
**Chosen:** the hidden marker above each section holds the fingerprint of what Almanac wrote there.
**Alternatives:** fingerprints in the database, as first designed.
**Good:** crashes and restored backups cause no false alarms. **Bad:** the markers are a little longer when you view the raw text.

## 35. Only new, empty folders can become the vault (2026-12-27)
**Problem:** decision 11 allowed a folder inside an existing vault, with a warning.
**Chosen:** refuse it. The user asked that existing vaults are never opened or changed.
**Good:** a wrong click cannot harm old notes. **Bad:** research cannot live beside older notes in one vault.

## 36. Six Learn notes, not one per term (2026-12-27)
**Problem:** the help text has 89 entries. That many tiny notes would bury the rest.
**Chosen:** one note per subject, with a heading for each term that other notes link to.
**Good:** easy to browse, and every link still lands on the right term. **Bad:** the graph view shows subjects rather than terms.

## 37. A step for whatever is not explained (2026-12-27)
**Problem:** companies rarely report every cost, so the known parts do not add up to the total.
**Chosen:** the gap becomes a step of its own, marked as calculated.
**Alternatives:** leave the gap out, or spread it over the other costs.
**Good:** every picture ends exactly at the reported figure, and nothing is invented. **Bad:** the extra step can be large, and then explains little.

## 38. The profit tree replays a finished year (2026-12-27)
**Problem:** "What if sales grew 10%?" can look like a forecast.
**Chosen:** repeat last year's sums with one number changed, and call it that. Forecasts stay on the Valuation tab.
**Good:** every result can be checked by hand. **Bad:** it cannot show effects that take years.

## 39. The market fund is downloaded only when asked (2026-12-27)
**Problem:** to see whether two shares move together only because the whole market moves, Almanac needs a third price series.
**Chosen:** one fund, SPY, stored as a security that belongs to no company. A button on the Compare page starts the download.
**Alternatives:** download it for everyone at start.
**Good:** no surprise downloads, and the fund never appears among your companies. **Bad:** that part says unavailable until you press the button.

## 40. Two returns, side by side (2026-12-27)
**Problem:** one number cannot say both how good the investments were and what you earned.
**Chosen:** show the time-weighted and the money-weighted return together, each with a sentence on what it is for.
**Alternatives:** gain divided by deposits, which many apps show. It mixes up timing and skill.
**Good:** the gap between them teaches something. **Bad:** two numbers need explaining.

## 41. Prices for holdings are downloaded only when asked (2026-12-27)
**Problem:** asking a service for prices tells it which tickers interest you.
**Chosen:** a button, with a sentence beside it saying what is sent. Shares and amounts are never sent.
**Good:** you decide each time. **Bad:** prices can be old, so each shows its date.

## 42. An import guesses, then shows everything (2026-12-27)
**Problem:** each broker uses its own columns and words, and they change them.
**Chosen:** one flexible reader. It lists every row as new, already here or skipped with a reason, and saves nothing until you agree. An import can be undone.
**Alternatives:** a fixed reader per broker, which breaks without warning.
**Good:** works for brokers we never saw. **Bad:** you must read the preview.

## 43. Cash tracking is a choice (2026-12-27)
**Problem:** many people know their trades but not their deposits. Without deposits, cash goes below zero and returns make no sense.
**Chosen:** turn it off, and each purchase counts as money put in.
**Good:** honest returns from trades alone. **Bad:** idle cash is then left out.

## 44. Compare with a fund in dollars first (2026-12-28)
**Problem:** a percentage against an index hides when you added money.
**Chosen:** put the same deposits into the fund on the same days and show both in dollars. The percentage without timing stands below.
**Alternatives:** only a percentage, as most apps do.
**Good:** answers "would I have more?" directly. **Bad:** if you took out more than the fund would have held, there is no fair answer, so none is shown.

## 45. No cash rate until you type one (2026-12-28)
**Problem:** the Sharpe and Sortino ratios need the interest on safe cash, and no source is connected. FRED data may not be stored.
**Chosen:** leave both unavailable until you enter a rate.
**Alternatives:** assume zero, which makes every portfolio look better, or guess a rate.
**Good:** nothing invented. **Bad:** one more thing to type.

## 46. Health is a list of checks, not a score (2026-12-28)
**Problem:** a single grade looks exact and hides what caused it.
**Chosen:** ten questions, each with its limit beside the answer: watch, unknown or fine. What needs attention comes first.
**Good:** you can disagree with one limit and still use the rest. **Bad:** the limits are rules of thumb, not proven.

## 47. Stress tests use what really happened (2026-12-28)
**Problem:** made-up shocks to rates or oil need numbers we cannot support.
**Chosen:** falls you set yourself, plus three real falls replayed with today's holdings. A holding with no price from then is estimated from its beta and marked.
**Good:** every number can be traced. **Bad:** the next crisis will not look like the last three.

## 48. What you wrote cannot be changed (2026-12-28)
**Problem:** after a share rises or falls, it is tempting to improve the old reasoning.
**Chosen:** the database refuses to change or delete a thesis, an assumption or a journal entry. An update is a new version and needs a reason.
**Alternatives:** editing with a history, which nobody reads.
**Good:** an honest record. **Bad:** typing mistakes stay too.

## 49. Only later reports count as evidence (2026-12-28)
**Problem:** an assumption that fits figures you already saw proves nothing.
**Chosen:** each assumption remembers the newest period known when it was written. Only later periods can support or contradict it.
**Good:** no false comfort. **Bad:** a new thesis says "Too early to say" for months.

## 50. Status comes from figures, not from you (2026-12-28)
**Problem:** people explain away bad news.
**Chosen:** where a figure can test a claim, the figure decides between supported, partly and contradicted. Your answer is shown beside it. It decides only when no figure can, or when a claim that held has just failed.
**Good:** hard to fool yourself. **Bad:** the rule is blunt, and one odd year counts fully.

## 51. Price and thesis are shown apart (2026-12-28)
**Problem:** a rising price feels like proof, and a falling one like failure.
**Chosen:** the verdict uses only the assumptions. The price change stands beside it, with a sentence when the two disagree.
**Good:** teaches the difference. **Bad:** two answers to read instead of one.

## 52. The paper watchlist is made of journal entries (2026-12-28)
**Problem:** a second list of companies you passed on could disagree with the journal.
**Chosen:** an entry of the kind "passed" is the watchlist item. It gained what drew you to it, coming events and a planned time.
**Alternatives:** the empty `watchlist` table from the start, which has no room for reasons and allows one entry per company. It waits for companies you follow in M5.
**Good:** written once, locked once. **Bad:** a bare "watch this" without a reason is not possible yet.

## 53. Judge the decision before seeing the result (2026-12-28)
**Problem:** once you know the result, the decision looks better or worse than it was.
**Chosen:** the list and the page keep results folded until you have judged the decision. You can open them anyway. The list goes by date, never by gain.
**Alternatives:** gains in the list, as most apps do, which feeds the fear of missing out.
**Good:** fairer lessons. **Bad:** one more click, and you may know the price already.

## 54. Later results are measured on equal days (2026-12-28)
**Problem:** a share and a fund with different last days cannot be compared.
**Chosen:** both run from the same close to the same close, with dividends reinvested. If the fund lacks one of the two days, the comparison is unavailable. A price more than a week old is never used.
**Good:** an honest difference. **Bad:** more gaps when prices are not up to date.

## 55. Fund holdings come from SEC reports (2026-12-28)
**Problem:** a fund's name does not say what it holds.
**Chosen:** form N-PORT, which funds must file. It is free, official and the same for every fund.
**Alternatives:** the fund companies' own websites, which are fresher, but each has its own layout and terms.
**Finding the newest report:** the SEC's own feed of a fund's filings, read once for each fund when you press the button. The feed's address is in a part of the site that the SEC asks search robots to stay out of. Almanac does not crawl it: it opens one address because you asked, at half the permitted speed.
**Good:** every share can be traced to a filing. **Bad:** the list is months old.

## 56. A doubtful name is never guessed (2026-12-28)
**Problem:** fund reports give names such as "Schwab (Charles) Corp", without a ticker.
**Chosen:** a name counts as a listed company only when exactly one fits. Otherwise it stands apart and is marked.
**Good:** no invented overlap. **Bad:** some real overlap is missed.

## 57. A verdict from two measures (2026-12-28)
**Problem:** "does this add diversification?" has no single answer.
**Chosen:** the spread over companies and the largest known sector. If they disagree, the page says "better in one way, worse in another". If something is unopened, it says that it cannot be judged.
**Alternatives:** one score from 0 to 100, which hides the disagreement.
**Good:** easy to check. **Bad:** it ignores how shares move together, which stands beside it instead.
