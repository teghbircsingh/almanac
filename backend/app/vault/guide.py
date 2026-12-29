"""The App Guide: one entry per feature that works today. Change it whenever the feature changes."""

FEATURES = (
    {
        "id": "companies", "title": "Company pages",
        "what": "Search for a US-listed company and see its price, key figures and statements.",
        "brief": ["Select any figure to see the filing and date it came from.",
                  "A question mark explains a term in plain language.",
                  "Missing figures say unavailable. They are never shown as zero."],
        "use": "Open Companies, type a name or ticker, and download it. Then open its page. "
               "Overview shows the price chart and key figures. Statements has years or quarters.",
        "data": "Reported figures from the SEC. Daily prices from Alpaca, if you added free keys.",
        "how": "Companies label each figure they file. Almanac matches those labels to standard "
               "statement lines, and keeps every version that was ever filed.",
        "updated": "When you download the company or check for updates. Data under 6 hours old is "
                   "not downloaded again.",
        "read": "Look at several years, not one. Rising margins and cash that keeps up with profit "
                "are good signs. A sudden jump deserves a look at the filing.",
        "limits": "Some lines are missing because companies use private labels. Figures by part "
                  "of the business are missing too. Foreign companies have no market value here.",
        "learn": ["revenue", "operating_margin", "restatement"],
        "code": "`backend/app/companies.py` and `backend/app/fundamentals/`",
    },
    {
        "id": "valuation", "title": "Valuation",
        "what": "Estimates what a company is worth in a poor, a middling and a good case.",
        "brief": ["The method depends on the type of business. Banks get a different one.",
                  "It also shows what must happen to justify today's price.",
                  "You can change every assumption."],
        "use": "Open a company, then Valuation. Read the three cases, then change one assumption "
               "at a time and see how far the answer moves.",
        "data": "The company's own reported figures, plus the latest share price.",
        "how": "It forecasts ten years of cash, makes later cash worth less, and adds it up. For "
               "banks it adds to book value the profit above what owners require.",
        "updated": "Calculated each time you open the page. Changed assumptions are not saved.",
        "read": "Look at the distance between the cases before the middle number. If the price is "
                "above even the good case, buyers expect more than this company's past suggests.",
        "limits": "The starting assumptions are simple rules, not forecasts. Most of the value "
                  "often comes from after year 10, which nobody can check. It fits property "
                  "companies and utilities badly.",
        "learn": ["dcf", "reverse_dcf", "scenarios", "discount_rate", "residual_income"],
        "code": "`backend/app/valuation/`",
    },
    {
        "id": "money-flow", "title": "Money flow",
        "what": "Shows where each $100 of sales goes, and how profit becomes cash.",
        "brief": ["The first picture goes from sales to profit, one cost at a time.",
                  "The second goes from profit to the cash that is left.",
                  "Both add up exactly to the reported figures."],
        "use": "Open a company, then Money flow. Pick a year and select any step to read what it "
               "is, how it was worked out and which filing it came from.",
        "data": "The company's yearly reports to the SEC.",
        "how": "Each cost is divided by sales and multiplied by 100. What the reports do not "
               "explain is shown as a step called everything else, never spread over other steps.",
        "updated": "Calculated each time you open the page.",
        "read": "Compare years in the table. A cost that takes a growing part of sales needs a "
                "reason. Profit that rarely becomes cash needs one too.",
        "limits": "Companies sort costs differently, so compare similar companies. Banks have no "
                  "cash picture, because deposits and loans would make it misleading.",
        "learn": ["hundred", "remainder", "profit_to_cash", "working_capital"],
        "code": "`backend/app/money_flow.py`",
    },
    {
        "id": "drivers", "title": "Driver tree",
        "what": "Splits profit per share into its causes, and lets you change each one.",
        "brief": ["Open a branch to see what it is made of, down to the filing.",
                  "Change sales, costs or tax and see last year's profit again.",
                  "A second part does the same for the estimated value."],
        "use": "Open a company, then Drivers. Change one number at a time. The list of effects "
               "shows which number matters most.",
        "data": "The latest yearly report, and the assumptions on the Valuation tab.",
        "how": "It repeats last year's sums with your number in place of the real one. All else "
               "stays the same.",
        "updated": "At once, as you change a number. Nothing you type is saved.",
        "read": "Spend your research time on the driver with the largest effect.",
        "limits": "It repeats last year and forecasts nothing. In real life drivers move "
                  "together: a price cut changes sales and margins at once.",
        "learn": ["driver_tree", "operating_leverage", "scenarios"],
        "code": "`backend/app/drivers.py`",
    },
    {
        "id": "compare", "title": "Compare two companies",
        "what": "Shows how two companies are connected and how closely their prices move.",
        "brief": ["It separates facts from filings from patterns in prices.",
                  "Possible reasons are marked found, not found or unknown.",
                  "It says so when no defensible connection exists."],
        "use": "Open Compare and pick two companies. Select a line to read the evidence for it.",
        "data": "The connections map, yearly SEC filings and daily prices from Alpaca.",
        "how": "Correlation compares daily returns, dividends included, on days both traded. If "
               "you download a market fund, Almanac also removes what the whole market did.",
        "updated": "Calculated each time you open the page. The market fund changes only when "
                   "you press its button.",
        "read": "Near 1 means that the prices usually moved together, near 0 that there was no "
                "pattern. Look at the likely range and at how much it changed over time.",
        "limits": "Moving together does not show that one causes the other. Past correlation can "
                  "change quickly, most of all in a crisis.",
        "learn": ["correlation", "correlation_range", "rolling_correlation", "market_adjusted"],
        "code": "`backend/app/compare/`",
    },
    {
        "id": "multiples", "title": "Price against its own past",
        "what": "Compares today's price ratios with the company's usual range.",
        "brief": ["It compares a company with itself, not with others.",
                  "The usual range is the middle half of past values.",
                  "It needs at least four years of data."],
        "use": "Open a company, then Valuation, and find the table of price ratios.",
        "data": "Yearly reports from the SEC and prices from Alpaca, which start in 2016.",
        "how": "For each past year it takes the price on the first trading day after the annual "
               "report came out, and divides by the figures known then.",
        "updated": "Calculated each time you open the page.",
        "read": "Below the usual range can mean a bargain, or that buyers expect worse. Find out "
                "which before you decide.",
        "limits": "The past range may have been wrong too, and a changed business deserves a new "
                  "one. A year with very low profit makes the ratio jump.",
        "learn": ["price_to_earnings", "usual_range"],
        "code": "`backend/app/valuation/multiples.py`",
    },
    {
        "id": "calculator", "title": "DCF calculator",
        "what": "A practice tool: type any numbers and see how a discounted cash flow reacts.",
        "brief": ["It starts with a made-up example company.",
                  "It solves for the growth that a price needs.",
                  "Nothing you type is saved."],
        "use": "Open Tools. Change the growth or the discount rate and watch the value.",
        "data": "Only what you type.",
        "how": "The same tested math as the Valuation tab, with fewer inputs.",
        "updated": "At once, as you change a number.",
        "read": "Notice how much a single point of growth or discount rate changes the value. That "
                "is how uncertain every estimate of this kind is.",
        "limits": "Good math on poor inputs gives a poor answer.",
        "learn": ["dcf", "sensitivity", "terminal_value"],
        "code": "`backend/app/valuation/engine.py`",
    },
    {
        "id": "summary", "title": "Research summary",
        "what": "Lists what the stored figures show, for and against a company.",
        "brief": ["Fixed rules write it. No AI is used.",
                  "Each sentence is marked as fact, calculated or estimate, with its filing.",
                  "It also lists what is missing."],
        "use": "Open a company, then Summary. Read the points against first.",
        "data": "SEC filings and daily prices already on this Mac.",
        "how": "Each rule has a simple cut-off. A figure past the cut-off becomes a sentence.",
        "updated": "Calculated each time you open the page.",
        "read": "Use it as a list of things to check. More points for than against does not mean "
                "that the company is a good buy.",
        "limits": "It knows nothing about products, rivals or managers, and every figure comes "
                  "from the company's own reports.",
        "learn": ["calculated", "free_cash_flow"],
        "code": "`backend/app/research.py`",
    },
    {
        "id": "outlook", "title": "Outlook ratings",
        "what": "A long-term rating that may lean buy, hold or sell, and a short-term one.",
        "brief": ["Fixed rules give both. You can see every check.",
                  "The test on past data did not prove that they work.",
                  "It is a place to start research, not advice."],
        "use": "Open a company, then Outlook. Read the checks that failed and what would change "
               "the rating.",
        "data": "SEC filings and daily prices.",
        "how": "Long term: five checks decide if the business is strong, mixed or weak, and the "
               "price is compared with our own cases. Short term: three signs are counted.",
        "updated": "Calculated each time you open the page. One rating is saved for good after "
                   "each download that brings a new price.",
        "read": "Read the reasons, not only the label. Insufficient evidence is a normal answer.",
        "limits": "On past data, leans buy was ahead on average but not reliably. The short-term "
                  "rating predicted nothing. About one large company in five gets no rating.",
        "learn": ["outlook_long", "outlook_short", "momentum", "monthly_swing"],
        "code": "`backend/app/outlook.py`",
    },
    {
        "id": "connections", "title": "Connections map",
        "what": "Shows who supplies, buys from, owns and competes with a company.",
        "brief": ["Every line links to the document that supports it.",
                  "Customers a company does not name stay unnamed.",
                  "It covers 12 AI and chip companies so far."],
        "use": "Open Connections and pick a company. Select a line to see why it exists. Switch to "
               "Supply chain, Ecosystem or Dependency for a simpler view of the same facts, or to "
               "Your portfolio for the companies you own.",
        "data": "Annual reports, read one at a time on 2026-12-26.",
        "how": "Each connection is stored with its document, date and the words to search for.",
        "updated": "Only when someone reads a newer report. Each line shows when it was checked.",
        "read": "Ask what happens to one company if the other has a bad year. A customer with a "
                "large share of sales is a risk.",
        "limits": "A missing line does not mean there is no relationship. Most companies do not "
                  "name their customers or suppliers.",
        "learn": [],
        "code": "`backend/app/connections/`",
    },
    {
        "id": "warnings", "title": "Metric warnings",
        "what": "Points out when a company's figure may look better than it is.",
        "brief": ["Ten fixed rules look at the company's own figures.",
                  "Each warning says what triggered it and what to check.",
                  "A missing figure never triggers one."],
        "use": "Open a company. Warnings, if any, are on its page.",
        "data": "SEC filings, and prices for three of the rules.",
        "how": "Each rule compares two or more figures, such as sales growth with goodwill.",
        "updated": "Calculated each time you open the page.",
        "read": "A warning is a question, not a verdict. Follow the check it suggests.",
        "limits": "No warning does not mean no problem. The cut-offs are simple.",
        "learn": ["warn_low_pe", "warn_roe", "warn_bought_growth"],
        "code": "`backend/app/metric_warnings.py`",
    },
    {
        "id": "portfolio", "title": "Portfolio",
        "what": "Shows what you own, what it cost, and how it did apart from your deposits.",
        "brief": ["Enter trades by hand or import a CSV file from your broker.",
                  "Real and hypothetical portfolios can never be mixed.",
                  "Your holdings and amounts are never written to this vault."],
        "use": "Open Portfolio and create one. Add a deposit and a purchase, or import a file and "
               "check the preview. Then choose Get latest prices.",
        "data": "Your own entries. Daily closing prices, splits and dividends from Alpaca, or a "
                "price you type.",
        "how": "It replays your entries day by day. Splits change your shares by themselves. The "
               "oldest shares count as sold first.",
        "updated": "Figures are worked out each time you open the page. Prices are downloaded only "
                   "when you press the button, which sends ticker names and nothing else.",
        "read": "Compare the two returns. If your own dollars did worse than the investments, you "
                "added money at unlucky moments.",
        "limits": "US dollars only. No options, short sales or mergers yet. Prices start in 2016. "
                  "Dividends must be entered. Not for taxes.",
        "learn": ["time_weighted", "money_weighted", "money_put_in", "cost_basis"],
        "code": "`backend/app/portfolio/`",
    },
    {
        "id": "portfolio-risk", "title": "Portfolio risk",
        "what": "Shows how rough the ride was, where your money sits, and what a fall could cost.",
        "brief": ["Compares you with the same deposits put into a market fund.",
                  "Health checks put what needs attention first.",
                  "Stress tests show their assumptions. They are not predictions."],
        "use": "Open Portfolio, then Risk and market. Download the market fund once. Type the "
               "interest rate on safe cash if you want the Sharpe and Sortino ratios. The health "
               "section is on Overview, and Home shows the main warnings.",
        "data": "Your entries, daily prices from Alpaca, and industry codes from the SEC. SPY "
                "stands for the US market. The cash rate is your own entry.",
        "how": "Deposits are taken out first, so they cannot hide a fall. Each health check has a "
               "fixed limit, shown beside it. Past falls use what your holdings really did then, "
               "or an estimate from beta when they had no price.",
        "updated": "Worked out each time you open it. The market fund is downloaded only when you "
                   "press the button.",
        "read": "Start with the largest fall and ask if you could sit through it twice. Then look "
                "at the largest company and sector.",
        "limits": "Needs 60 trading days for most figures and a year for the two ratios. Funds "
                  "count as unknown until you open them under Same bet?. Sectors are its own "
                  "grouping. No tests for oil or inflation yet.",
        "learn": ["same_deposits", "largest_fall", "volatility", "beta", "sharpe", "sortino",
                  "equal_holdings", "stress_test"],
        "code": "`backend/app/portfolio/`",
    },
    {
        "id": "same-bet", "title": "Same-bet checker",
        "what": "Shows when holdings that look different depend on the same companies.",
        "brief": ["Opens your funds and counts each company once, however you hold it.",
                  "Finds suppliers and customers that several of your companies share.",
                  "Try adding a company or fund and see what changes. Nothing is saved."],
        "use": "Open Portfolio, then Same bet?. Choose Look inside your funds once. Then look up "
               "the industries. For the picture, open Connections and choose Your portfolio.",
        "data": "Your holdings, the reports funds file with the SEC (form N-PORT), the SEC's "
                "industry codes, and the connections map.",
        "how": "Each fund's report lists its holdings by name. Almanac matches the names to the "
               "SEC's list of companies, multiplies each by your share in the fund, and adds what "
               "you hold directly.",
        "updated": "Only when you press the buttons. They tell the SEC which funds and companies "
                   "you look at, never your shares or amounts. Funds report once a quarter.",
        "read": "Start with your largest companies, then the table of overlaps. A high overlap is "
                "not wrong. It means the second fund adds less than you may think.",
        "limits": "Fund lists are at least two months old. A name that fits two companies, or "
                  "none, is counted apart. Funds inside funds and derivatives are not opened. The "
                  "map covers few companies.",
        "learn": ["look_through", "fund_overlap", "shared_dependency", "equal_holdings"],
        "code": "`backend/app/portfolio/overlap.py`, `overlap_page.py`, `names.py` and "
                "`backend/app/ingest/funds.py`",
    },
    {
        "id": "journal", "title": "Theses and journal",
        "what": "Keeps your reasons as you wrote them, and checks them against new reports.",
        "brief": ["A thesis is your idea, the case for and against it, and what would prove you "
                  "wrong.",
                  "An assumption can be tied to a reported figure. Almanac then checks each new "
                  "report.",
                  "A journal entry says why you bought, sold or passed."],
        "use": "Open Research. Write a thesis, then add assumptions to it. After you download new "
               "reports for that company, look at the status of each one. On a company's "
               "Valuation tab you can save your own assumptions and attach them to a thesis.",
        "data": "Your own words, plus the figures and prices already on this Mac.",
        "how": "The database refuses to change or delete what you wrote. An update becomes a new "
               "version beside the old one. Only periods reported after you wrote an assumption "
               "count. Rises and falls compare with the same period a year earlier.",
        "updated": "Each time you open the page. New reports arrive when you check a company for "
                   "updates.",
        "read": "Holding so far means nothing reported speaks against it. It does not mean you "
                "are right. Look at the price and the assumptions separately.",
        "limits": "Figures for divisions, customers and products are not in the data, so you "
                  "judge those yourself. A mistake cannot be erased, only marked.",
        "learn": ["thesis", "assumption", "wrong_if"],
        "code": "`backend/app/journal/`",
    },
    {
        "id": "decisions", "title": "Paper watchlist and lessons",
        "what": "Shows what followed your decisions, and helps you learn from them fairly.",
        "brief": ["Companies you passed on are listed with your reasons and the price that day.",
                  "Later results stand beside a fund that follows the whole market.",
                  "You judge the decision before you see the result."],
        "use": "Open Research, then Paper watchlist. Add a company you decided not to buy. After "
               "a year, or the time you planned, Almanac asks you to look back. Write what you "
               "learned under Lessons.",
        "data": "Your journal, and prices from Alpaca already on this Mac.",
        "how": "The return runs from the last close on or before your decision to the last close "
               "on or before each later date. Splits are taken out, and dividends are counted as "
               "reinvested. The fund, SPY, is measured over the same days.",
        "updated": "When you press Get latest prices, or download the company again.",
        "read": "Look at the difference from the market, not at the rise alone. Anything under a "
                "year is mostly chance.",
        "limits": "Taxes and trading costs are left out. When a company hands out part of itself "
                  "as a new share, that value is counted as a loss. Reviews and lessons cannot "
                  "be erased.",
        "learn": ["paper_watchlist", "decision_quality", "against_market"],
        "code": "`backend/app/journal/decisions.py`, `aftermath.py` and `lessons.py`",
    },
    {
        "id": "vault", "title": "Obsidian notes",
        "what": "Almanac writes its research into this vault, and leaves your writing alone.",
        "brief": ["Numbers go one way: from Almanac to the notes.",
                  "If you edit a section Almanac wrote, your version stays.",
                  "Almanac never deletes a note."],
        "use": "In Almanac, open Settings and find Obsidian vault. You can sync, pause, settle "
               "conflicts and bring back a deleted note there.",
        "data": "Almanac's own database.",
        "how": "Each generated section sits between hidden markers with a fingerprint of its text. "
               "If the text no longer matches the fingerprint, you edited it, and Almanac stops.",
        "updated": "When Almanac starts, after you download a company, and when you choose Sync "
                   "now. Never while Almanac is closed.",
        "read": "Check the dates at the top of a note. The figures are a dated copy, so Almanac "
                "itself may be newer.",
        "limits": "A figure changed in a note does not change in Almanac. Links back to Almanac "
                  "work only while it runs.",
        "learn": [],
        "code": "`backend/app/vault/`",
    },
    {
        "id": "safety", "title": "Settings, backups and storage",
        "what": "Keeps your data on this Mac, backed up, and within its space limit.",
        "brief": ["Only this Mac can open Almanac.",
                  "It keeps the seven latest backups.",
                  "Downloads stop before the disk gets too full."],
        "use": "Open Settings to see space used, data sources and the last backup.",
        "data": "Your own Mac.",
        "how": "One file holds the database. Each backup is checked before older ones are removed. "
               "Price keys are kept in the macOS Keychain.",
        "updated": "A backup is made at start if the last one is over a day old.",
        "read": "Under Data sources, Connected means the last download worked. A last problem says "
                "what went wrong.",
        "limits": "The backups are on the same disk as the original, so copy one elsewhere "
                  "sometimes. Backups do not include this vault.",
        "learn": [],
        "code": "`backend/app/db.py`, `storage.py` and `keychain.py`",
    },
)  # fmt: skip
