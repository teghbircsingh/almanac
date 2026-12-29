---
title: How Almanac works
note_type: explanation
status: active
created: 2026-12-24
updated: 2026-12-28
tags:
  - development
---
# How Almanac works

**In one sentence:** a small program on your Mac answers questions from a web page, and keeps everything it knows in one file.

```mermaid
flowchart LR
  You --> Browser["Interface<br/>React, in your browser"]
  Browser -->|asks| API["API<br/>Python, on your Mac"]
  API -->|answers| Browser
  API <--> DB[("Database<br/>one SQLite file")]
  DB --> Backups
  SEC["SEC filings"] --> API
  Prices["Prices from Alpaca"] --> API
  Sources["Macro<br/>planned"] -.-> API
  API --> Vault["Obsidian notes"]
```

Solid lines work today. Dotted lines are planned.

## What happens when you open Home
1. `start.command` starts a Python program.
2. Your browser loads the page from it.
3. The page asks `/api/market`, `/api/settings` and `/api/status`.
4. Python works out the market schedule, reads the database and replies.
5. The page turns the replies into words.

## The ideas behind it
**Frontend and backend.** The frontend is what you see (`frontend/src`). The backend does the work (`backend/app`). Like a restaurant: dining room and kitchen. Keeping financial math in the kitchen means every page gets the same answer.

**API.** The menu of requests the frontend may make. `GET /api/status` means "tell me how things are". You can see one yourself: open http://127.0.0.1:8765/api/market while Almanac runs.

**`127.0.0.1`.** An address that always means "this same computer". Other devices cannot reach it, which is what keeps Almanac private.

**Database and SQLite.** A database stores facts in tables with rules. SQLite keeps it all in one file, `data/almanac.db`. We chose it because it needs no setup and is easy to back up. The rules matter: ours refuses to edit an old prediction, even if the code asks.

**Migration.** A numbered set of instructions that upgrades the database, such as `0001_foundation.sql`. Once used, it is never edited, so every copy upgrades the same way.

**React and TypeScript.** React builds the page from reusable parts, such as `Card`. TypeScript is JavaScript that checks for mistakes, like using text where a number belongs, before the app runs.

**Tests.** Small programs that check the real one. For example:

```python
assert _easter(2027) - timedelta(days=2) == date(2027, 3, 26)  # Good Friday
```

Passing tests prove only what they check. The first restore bug passed every test and was found by using the app.

**Version control (Git).** Saved snapshots of the code. `m1` is the first. It does not include your `data/` folder; backups cover that.

**Data pipeline.** The steps from a source to something usable: download, check, store, then calculate. Each step refuses bad input, so a broken download changes nothing. Ours starts in `backend/app/ingest`.

**Rate limit.** How often a source lets you ask. The SEC allows 10 requests a second; we send at most 5. If a source says "too many requests", we wait as long as it asks, up to a minute.

**Cache.** Keeping an answer so you need not ask again. After a download, Almanac uses its saved copy for 6 hours.

**API key.** A password for programs. Alpaca's two keys prove a request is yours. They live in the macOS Keychain, the same place Safari keeps passwords.

**XBRL tag.** A label companies must attach to each number they file, such as `NetIncomeLoss`. Labels let a program read a report, but companies choose different ones, so we keep a list of which labels mean the same thing.

**Restatement.** When a company later changes a number it already reported. Almanac keeps both, because an investor at the time saw only the first. Apple's 2018 earnings per share were reported as $11.91, and later as $2.98 after a 4-for-1 split.

**Adjusted price.** After a 4-for-1 split a $500 share becomes four $125 shares. Nobody lost money, so older prices are divided by four to make a fair chart.

**Ratio or margin.** One figure divided by another, so companies of different sizes can be compared. If $100 of sales leaves $25 of operating profit, the operating margin is 25%. The formulas are in `backend/app/fundamentals/metrics.py`.

**Market value.** The share price times the number of shares: what the market says the whole company costs. We use the average share count from the latest report, so we say "about".

**Discounting.** $110 next year is worth $100 today if you ask for a 10% yearly return, because $100 could grow into it. The rate you ask for is the discount rate. A higher one makes future money worth less today.

**Discounted cash flow (DCF).** Forecast the cash a business will produce, discount each year to today, and add it up. Most of the answer often comes from the far future, which nobody can check. That is why Almanac shows a grid and not one number.

**Reverse DCF.** Start from the price and ask what must happen to justify it. "Sales must grow 23% a year" is easier to argue with than "the stock is worth $150". The computer finds it by trying a growth rate, seeing whether the value is too high or low, and halving the gap until they match.

**Residual income.** For banks: what the owners have put in, plus the profit above the return they require. A bank that earns exactly the required return is worth its book value.

**Sensitivity table.** The same sum with two assumptions changed at a time. If a small change flips your conclusion, the conclusion is weak.

**Rule-based rating.** The Outlook tab does not have an opinion. It asks fixed questions, counts the answers and looks up the result in a small table. You can check each step yourself. The weakness is that a rule cannot notice anything it was not told to look for.

**Backtest.** Running today's rules on past dates to see how they would have done. It is easy to fool yourself. You must use only what was known on each date, or the test cheats.

**Survivorship bias.** Testing only on companies that are still around. The failures are missing, so every method looks better than it was. Our test uses the companies that were in the index each year, including many that later left.

**Benchmark.** What you compare with. A rule that made 12% sounds good until you learn that owning everything made 13%.

**Momentum.** Shares that rose over the past year have, on average, kept rising a little longer. Studies found this across many shares, but it did not show up in our own short-term test.

**Volatility.** How much a price normally moves. If 14% in a month is normal, a 10% fall tells you very little.

**Graph (nodes and links).** Not a chart: a set of things (nodes) joined by lines (links). On the Connections page each company is a node and each relationship is a link. Direction matters, because "TSMC supplies NVIDIA" is not the same as the reverse.

**Walking a graph.** To find who is near a company, the program visits its neighbors, then theirs. It keeps a list of places already visited. Without that list, NVIDIA to TSMC to AMD and back to NVIDIA would go round forever.

**Customer concentration.** How much of a company's sales comes from a few customers. US companies must report any customer above 10% of sales, but they need not name it. If one customer is 22% of sales, losing it would hurt.

**Direct and indirect.** Direct means the two companies deal with each other. Competitors are indirect: they affect each other through customers, not through a contract.

**Waterfall chart.** Bars that start where the last one ended. It shows how you get from one number to another, such as from sales to profit, one cost at a time.

**Driver tree.** A number split into its causes, and those into theirs. Profit is sales minus costs, and sales is customers × what each spends. It shows which cause is worth your time.

**Operating leverage.** Some costs, such as an office, stay the same when sales rise. Then profit grows faster than sales. It works the other way too: when sales fall, profit falls faster.

**Correlation.** A number from −1 to 1 for how closely two shares move together. It never tells you why. Ice cream sales and sunburn move together, but neither causes the other: the sun does.

**Partial correlation.** The correlation left over after removing a shared cause. Most shares rise and fall with the whole market, so Almanac can take that out and see what is left between the two.

**Returns, not prices.** Two prices that both rose for ten years look alike even if they never moved on the same day. Comparing the daily percentage changes avoids that trap.

**Ledger.** A list of everything that happened, in order. Almanac stores only your entries and replays them to find what you hold. Correct one old entry and every later figure corrects itself.

**Time-weighted and money-weighted return.** You put in $100 and it doubles to $200. Then you add $1,000, and everything falls by half, to $600. The investment is back where it began: a time-weighted return of 0%. You put in $1,100 and have $600, so your own dollars lost a lot. Both are true. The first judges the investment, the second also judges your timing.

**The same money in a fund.** Suppose you added $1,000 in January and $1,000 in June. Almanac pretends both went into a market fund on those days, and shows what you would have now. That is the fair question: did picking your own beat the easy choice?

**Largest fall (drawdown).** The biggest drop from a high to a later low. Losses are harder than they look: after −50% you need +100% to get back.

**Volatility and beta.** Volatility is how much something swings by itself. Beta is how far it moves when the market moves 1%. A share can swing wildly and still have a low beta, if its swings have nothing to do with the market.

**Sharpe and Sortino.** Return above safe cash, divided by risk. Sharpe counts all swings, Sortino only bad ones. With a few years of data the likely range is wide, so 0.8 and 1.0 are not really different.

**Stress test.** A sum, not a forecast: if this fell by that much, what would I lose? Do it before a fall, while you are calm.

**Looking inside a fund.** If half your money is in a fund and the fund has 8% in Apple, then 4% of your money is in Apple. Add the Apple shares you own yourself, and you see what you really depend on.

**Fund overlap.** Take each company that two funds share, keep the smaller of its two shares, and add them up. At 80%, the second fund is mostly a copy of the first.

**Shared dependency.** Two companies can differ in everything and still need the same supplier. If that supplier stops, both suffer.

**First in, first out (FIFO).** When you sell some shares, the oldest are counted as sold. This decides how much of your gain is realized.

**Thesis.** Your reason to own a share, or not to, written before you know the result. A useful one says what would prove it wrong.

**Assumption.** One claim the thesis needs, such as "gross margin stays above 40%". Almanac compares it with each later report and never with figures you had already seen.

**Hindsight bias.** Once you know the result, it feels as if you had known all along. A locked note from before is the cure.

**Decision and result.** A sensible choice can end badly, and a careless one can end well, because chance plays a part. Almanac asks you to judge the choice first and shows the result afterwards.

**Benchmark.** Something simple to compare with. If a share rose 20% while the whole market rose 25%, passing on it cost you nothing. Almanac uses a fund of 500 large US companies.

**Append-only.** Records can be added but never changed or deleted. The database itself refuses, not only the buttons on the page.

**CSV file.** A table saved as plain text, with commas between the columns. Every broker names the columns differently, so Almanac guesses and shows you the guess.

**Query.** A question put to the database. Typing "apple" in search asks for every listing whose name or ticker matches, best match first.

**Markdown.** Plain text with a few signs, such as `##` for a heading. Obsidian shows it nicely, and any other program can still open it in 20 years.

**Fingerprint (hash).** A short code worked out from a text. Change one letter and the code changes completely. Almanac keeps the fingerprint of each section it wrote in the note. If the text no longer matches, you edited it, and Almanac leaves it alone.

**Atomic write.** All or nothing. Almanac writes the new note to a hidden file first, then swaps it with the old one in a single step. If the Mac loses power halfway, you have the old note or the new one, never half of each.

**Sync conflict.** Two sides changed the same text, so no program can know which is right. Almanac keeps both and asks you.

**Environment variable.** A setting passed to a program from outside. `ALMANAC_PORT=8766` runs Almanac at a different address without changing code.

## If something looks wrong
1. Is the Terminal window still open?
2. Does http://127.0.0.1:8765/api/health answer? If yes, the backend is fine.
3. Read the last lines of `data/logs/almanac.log`.

**Related:** [Architecture](ARCHITECTURE.md) · [Setup](SETUP.md) · [Decisions](DECISIONS.md)
