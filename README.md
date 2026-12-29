# Almanac

A private stock research app that runs on your own Mac. It downloads what companies report to the SEC, shows where every number came from, and helps you test what a stock price assumes.


![The calculator, showing how an example company's value changes with sales growth and the discount rate](docs/images/calculator.jpg)
*The discounted cash flow calculator, with its built-in example company.*

## What it does
- **Company pages:** yearly and quarterly statements. Select any figure to see its filing, date and earlier versions.
- **Valuation:** bear, base and bull cases, with a method that fits the type of business. You can change every assumption and save your own.
- **What the price implies:** the sales growth, or return on equity for banks, needed to justify today's price.
- **Price against its own past:** today's price ratios next to the company's usual range.
- **Research summary:** what changed, points for and against, and what is missing. Fixed rules write it, not AI.
- **Outlook:** a long-term rating that leans buy, hold or sell, and a short-term one. Fixed rules make them, and the app shows every check and how the rules did in the past. That test did not prove they work.
- **Money flow:** where each $100 of sales goes, and how profit becomes cash.
- **Drivers:** what profit and the estimated value are made of. Change a number and see what moves.
- **Compare:** how two companies are connected, how closely their prices move, and what might explain it.
- **Connections map:** who supplies, buys from, owns and competes with 12 AI and chip companies. Every line links to the filing that proves it.
- **Metric warnings:** a note when a company's own figures suggest a number looks better than it is.
- **Portfolio:** trades by hand or from a broker's CSV file, with gains and returns kept apart from deposits.
- **Portfolio risk:** you against the same deposits in a market fund, the largest fall, swings, sectors, stress tests with their assumptions, and health checks.
- **Theses and journal:** why you own something or passed, locked as you wrote it. Each assumption is checked against later reports, with the filing beside it.
- **Paper watchlist and lessons:** companies you decided not to buy, and what followed beside a market fund. You judge the decision before you see the result.
- **Obsidian notes:** company profiles, your theses, journal and lessons, explanations and a guide to the app, written into a separate vault. Your own writing in those notes is never changed.
- **Plain-language help:** a short explanation beside every metric.

## Ideas behind it
- **Missing means "unavailable", never zero.** If a company's debt is not in the data, the app says so and gives no value per share.
- **The math is checked.** Valuation formulas are tested against independent results. Statement figures for 12 companies were compared with their annual reports.
- **Your data stays with you.** Everything is in one database file on your Mac. Keys are kept in the macOS Keychain.

## Run it
You need a Mac with [Homebrew](https://brew.sh).

```bash
brew install uv node
git clone https://github.com/teghbircsingh/almanac.git
cd almanac
./start.command
```

Your browser opens the app. In **Settings**, add a contact email, which the SEC asks for, then download a company. Daily prices are optional and need a free [Alpaca](https://alpaca.markets) account. More in [Setup](docs/SETUP.md).

## Built with
Python, FastAPI and SQLite for the data and math. React, TypeScript and Tailwind CSS for the interface.

Run the tests:

```bash
(cd backend && uv run pytest -q)
(cd frontend && npm ci && npm test)
```

## Where it stands
Company research works from search to valuation. A first map shows how 12 AI and chip companies depend on each other. Research is saved as Obsidian notes. Pictures show where a company's money goes and how two companies compare. A portfolio page tracks trades, shows returns apart from deposits, and measures risk. Theses and a journal keep your reasons, and later reports test them. A paper watchlist follows companies you passed on. Next is a check for holdings that are really the same bet, then stock discovery, options and economic data. See the [roadmap](docs/TASKS.md) and [known issues](docs/ISSUES.md).

**Learn more:** [How it works](docs/HOW_IT_WORKS.md) · [Financial methodology](docs/FINANCIAL_METHODOLOGY.md) · [Architecture](docs/ARCHITECTURE.md) · [Test results](docs/TEST_RESULTS.md)

## Not financial advice
This is a student project for learning and research. Its estimates rest on simple assumptions and can be wrong. SEC data has gaps, so check important figures against the original filing.
