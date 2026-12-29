---
title: Financial methodology
note_type: design
status: active
created: 2026-12-24
updated: 2026-12-28
tags:
  - development
---
# Financial methodology

Statements, price adjustment and valuation are built. Of the statistics, correlation is built. **Options and track records are approved designs, not built.**

## How reported numbers become statements
- **Tag order:** each line has a list of accepted tags in `lines.py`; the first with a figure for the period wins. Partial tags are left out, so a gap shows as unavailable.
- **Which version:** the latest filing wins and earlier values are kept. A rounded repeat is not a restatement.
- **Left out:** proxy statements (forms ending in 14A or 14C). They repeat a few figures, sometimes without the millions.
- **Periods:** taken from the dates on each number. A year is 350 to 380 days. Quarters may be 12 or 16 weeks.
- **Fourth quarter:** the year minus nine months, both as first filed. Never done for per-share figures.
- **Calculated lines:** gross profit, free cash flow, and, only if missing, liabilities, equity, net income and pre-tax income. Each says how it was worked out.
- **Free cash flow** is cash from operations minus capital spending. It means little for banks and insurers.
- **Share counts** filed without "millions" are corrected, checked against net income divided by earnings per share. The original is kept.
- **Two-part lines:** SG&A, depreciation and long-term debt are added from two parts only when both are present.
- **Total debt** is debt due within a year plus long-term debt, without leases. If a part is missing, it is unavailable. If the company counts debt due soon as long-term, it is not added twice.
- **Splits:** a per-share figure last filed before a split is restated, marked as calculated, and keeps the figure as filed.
- **Currency:** the one the company reports in. Nothing is converted.

## Adjusted prices
Prices are stored as traded. Split-adjusted price divides by later split ratios. Total return also multiplies by (1 − dividend ÷ close before the ex-date). Spin-offs are stored but **not** adjusted for.

## Key figures
Formulas are in `metrics.py`, and each has a help entry. Return on equity uses the average of opening and closing equity, and is unavailable when equity is negative. Gross and operating margin, free cash flow margin, current ratio, debt minus cash and interest coverage are not shown for banks, insurers and investment firms (SEC industry codes 6000 to 6411).

**Market value** is the last close times the latest diluted average share count. It is not shown for companies that file a 20-F, or that report in another currency.

## Research path
What changed → second source → business quality → what the price implies → the opposing case → what would prove us wrong → classification. "Insufficient evidence" is a normal result. Label each claim as fact, estimate, interpretation or speculation.

## Valuation by business type
| Type | How it is spotted | Method |
|---|---|---|
| Steady | Default | Discounted cash flow; margin from the last 3 years |
| Cyclical | Industry code | Discounted cash flow; average margin of 10 years |
| Not yet profitable | Operating losses | Discounted cash flow with guessed margins, plus how long the cash lasts |
| Bank, insurer, investment firm | Industry code, except insurance brokers | Residual income; price to tangible book |

You can switch the type. Sum of the parts is not possible (issue 16).

**Cash flow forecast.** Ten years. Growth holds for five, then slows evenly to the final rate. The margin reaches its target in year five. Each year: sales × margin, minus tax on profits, minus reinvestment. Amounts are discounted from the end of each year. Value after year ten = next year's cash ÷ (discount rate − final growth). Take off debt, preferred stock and minority owners, add cash and investments, divide by diluted shares.

**Residual income.** Value = today's book value + the discounted profit above what owners require. Return on equity holds for five years, then moves to its final level by year ten.

**Starting assumptions.** Simple rules, not forecasts.
| Input | Rule |
|---|---|
| Discount rate | 8%, 10% and 12% for every company |
| Sales growth | The slower of 3 and 5-year growth, between −5% and 15% (25% if sales are under $10 billion). Bear and bull are at least 3 points either side |
| Final growth | 2.5%, always below the discount rate |
| Margin | Steady: base is a 3-year average, bear the lowest of 5 years, bull the highest. Unprofitable: 5%, 10% and 15%, which are guesses |
| Tax | Average of 3 years, between 10% and 35% |
| Reinvestment | 5-year average of after-tax operating profit that did not become free cash. Stock pay counts as a cost. From year ten: margin after tax × final growth ÷ discount rate, if lower |
| Return on equity | 5-year average, no year above 30%. Bear and bull are halfway to the worst and best year |

**What the price implies.** The same forecast run backwards: the growth, or return on equity, that gives exactly today's price.

**Price against its own past.** For each past year, the price on the first trading day after that report came out, with only the figures known then. The usual range is the middle half of those years, and needs at least four.

**Missing figures.** Missing debt is never zero: the page then values the whole business but gives no value per share. Figures you enter are marked as yours.

## Metric warnings
Code: `backend/app/metric_warnings.py`. A missing figure never triggers one. Banks and insurers skip the rules that do not fit them.

| Warning | Shown when |
|---|---|
| Low price to earnings | Below its own usual range, and profit fell or margins are at a peak |
| Possible peak | Cyclical industry, and margin is the best of at least 4 years and over 1.3 times the average |
| Costly growth | Sales up over 15%, but operating income fell or free cash flow is negative |
| Bought growth | Sales up over 10%, and goodwill rose by over 10% of last year's sales |
| High dividend yield | Over 4%, and it costs more than free cash flow or the price fell over 20% in a year |
| High return on equity | Over 20%, with equity under 25% of assets |
| Below book value | Price under equity, and return on equity under 5% |
| Free cash flow jump | Up over 40% and over 3 times as fast as profit |
| Little debt | Debt under 10% of assets, but sales fell or operating income fell over 20% |
| Large cash pile | Cash over 15% of assets, but debt is larger or free cash flow is negative |

## Outlook
Code: `backend/app/outlook.py`. The cut-offs are judgment, set before the test on past data and not adjusted to improve it.

**Long term, five checks.** Four or more passed is strong, two or fewer is weak. Under four with data gives "Insufficient evidence".

| Check | Passes when | Banks and insurers instead |
|---|---|---|
| Growth | Sales grew over 3% a year for three years | Same |
| Profit | Operating margin averaged 10% or more, and the latest is not over 2 points lower | Return on equity averaged 10% or more, and the latest is not over 3 points lower |
| Real cash | $0.70 or more of free cash flow for each $1 of profit | A profit in each of the last five years |
| Share count | Grew less than 2% a year for three years | Same |
| Debt | More cash than debt, or operating profit at least 5 times interest | Equity per share higher than three years ago |

**Price.** Low is below our base case. High is above our bull case and above the usual middle price to earnings. Anything else is fair. Cases use the 10% discount rate.

| | Low | Fair | High |
|---|---|---|---|
| Strong | Potential long-term investment (buy) | Research priority (hold) | Watchlist (hold) |
| Mixed | Research priority (hold) | No action (hold) | Avoid for now (sell) |
| Weak | No action (hold) | Avoid for now (sell) | Avoid for now (sell) |

**Short term, three signs.** Price above its 200-day average; price up over the past year without the latest month; sales and operating profit (net income for banks) both up on the same quarter a year before. All yes is favorable, all no is unfavorable. One unknown means no rating. It never says buy or sell.

**Normal monthly swing.** Standard deviation of the last 60 daily moves × √21.

## Money flow
- **Per 100 of sales:** each figure ÷ revenue × 100. A cost is a minus, and each reported total is a level the steps must reach.
- **Everything else:** a total minus the known steps before it. It is never spread over other steps.
- **Profit to cash:** net income, plus costs that used no cash (depreciation, stock pay, deferred tax), minus the rise in unpaid customer bills and unsold goods, plus the rise in unpaid supplier bills. What is still missing to reach cash from operations is everything else. Then minus capital spending.
- **Banks and insurers:** one step for all costs, and no cash picture.

## Driver tree
- **Profit:** last year's sums with your numbers. Costs keep their share of sales. The part of overhead you call fixed stays at last year's amount. Interest and other items do not change. Net income = income before tax × (1 − tax share) + minority and other items.
- **Value:** the base case at the middle discount rate, from the same code as the Valuation tab. Each effect is a full recalculation with one input moved by one step.

## Correlation
- **Data:** daily returns with dividends, from one shared trading day to the next. Never prices, because two prices that both rise look alike whatever they do. Spin-off days are left out.
- **Number:** Pearson's r over 30, 90 and 180 days, and 1, 3 and 5 years (252 trading days a year). A range with too few days shows nothing.
- **Likely range:** 95%, by Fisher's method: tanh(atanh r ± 1.96 ÷ √(n − 3)).
- **Without the market:** partial correlation, (r_ab − r_am × r_bm) ÷ √((1 − r_am²)(1 − r_bm²)), where m is the fund SPY. All three use exactly the same days.
- **Over time:** 90 days at a time, one point a week. A gap of 0.4 or more between the highest and lowest is called unstable.
- **Most unusual day:** the day furthest from normal for either share. The page also gives the correlation without it.

## Portfolio
- **Cost:** shares × price + fees. The oldest shares are sold first. Sums use exact fractions.
- **Check:** value − money put in = realized + unrealized gains + dividends + interest − account fees. This always holds exactly.
- **Splits:** taken from the price source on the day they take effect. A split you enter within 30 days of it is not counted again.
- **Time-weighted return:** daily value ÷ (value the day before + money put in) multiplied through time. Money put in counts from the start of its day, money taken out leaves at the end. Flows on one day are netted.
- **Money-weighted return:** the rate at which all flows grow into the end value, the same equation as XIRR. If more than one rate fits, none is shown.
- **Yearly rate:** (1 + return)^(365 ÷ days) − 1, only from 365 days on.
- **Prices:** closes as traded. A price up to 7 days old still counts. A longer gap means the daily return starts after it, or is unavailable.
- **Cash below zero:** no daily return, because a deposit is probably missing.
- **Without cash tracking:** each purchase is money put in; each sale and dividend is money taken out.

## Portfolio risk
- **Base:** daily growth with deposits taken out, the same series as the time-weighted return. Never the plain value.
- **Same money in the fund:** each deposit buys units of SPY at that day's close, or the next trading day's. Withdrawals sell units. Dividends are reinvested. Both sides end on the same day.
- **Largest fall:** the lowest value ÷ highest so far − 1. The start counts as a high.
- **Volatility:** sample standard deviation of daily returns × √252. **Beta:** least-squares slope against SPY on shared days, with a 95% range.
- **Sharpe:** (average daily return − cash) ÷ standard deviation × √252. Range: ±1.96 × √((1 + r² ÷ 2) ÷ days), where r is the daily ratio. **Sortino:** the same, divided by √(average of squared shortfalls below cash, over all days).
- **Enough data:** 60 daily returns; 252 for the two ratios. Every holding needs its own price on 95% of trading days. Otherwise the figure is unavailable, because old prices make swings look small.
- **Equal holdings:** 1 ÷ sum of squared shares, cash left out.
- **Correlation between holdings:** as above, over up to 252 shared days, at least 60, for the ten largest.
- **Stress tests:** value × fall, added up. Market fall: beta of each holding over the past year × the fall, never below −100%. Without 60 shared days, beta is taken as 1 and marked as a guess. Past falls run between the S&P 500's closing highs and lows: 2020-02-19 to 2020-03-23, 2022-01-03 to 2022-10-12, 2025-02-19 to 2025-04-08.
- **Health limits:** one company 20%, one sector 40%, unknown 25%, cash 25%, fewer than 5 equal holdings, average correlation 0.6, beta 1.3, 10% below the high, a daily move over 3 times the usual of the last 60 days.

## Same-bet checker
- **Company share:** what you hold directly, plus for each fund your share in it × the company's percent of the fund. Percentages come from form N-PORT; what is missing to 100% counts as cash inside the fund. Short positions count as negative.
- **Overlap of two holdings:** for each company in both, the smaller of the two shares, added up. A single share counts as 100% of its own company.
- **Equal companies:** 1 ÷ sum of squared shares, with your own cash left out. Unavailable while a holding is unopened, or when over 1% of a fund is in other funds.
- **Held twice:** companies that reach you through more than one holding. The health check watches above 10%.
- **Sectors:** as under Portfolio risk, for companies inside funds too. What is unknown is shown as unknown.
- **Theme:** companies on the connections map, which is one group: AI chips and data centers.
- **Shared partner:** a supplier or customer of at least two of your companies, from connections with a document. Ended ones do not count.
- **Trying a purchase:** all shares are scaled to the new total, or cash pays for it. More concentrated: fewer equal companies by over 1%, or the largest known sector up by over 1 point, while the other does not improve. Less: the reverse. If they disagree, the verdict is mixed.
- **Stress test for one sector:** a fund falls by its known part in that sector × the fall.

## Testing an assumption
- **What counts:** periods that ended after the newest period known when the assumption was written.
- **At least, at most:** the reported value against your level. Equal counts as held.
- **Rises, falls:** against the same period a year earlier (350 to 380 days), because quarters have seasons.
- **Status:** supported if all known periods held, contradicted if none did, partly if some failed but the newest held. If it held before and the newest failed, it needs your review. Unknown periods do not count either way.
- **Restated figures:** the newest version is used, and the page says so. The timeline uses the date of the first report about the period.
- **Price since:** total return with splits and dividends, from the last close when you wrote the thesis. It never affects the status. A note appears when the price moved 10% or more.

## After a decision
- **Start:** the last close on or before the day of the decision, at most 7 days older.
- **Ends:** the last close on or before 1 week, 1, 3 and 6 months, 1 year and the planned time after that day. A month later means the same day of the month, or its last day.
- **Return:** total return with splits and dividends, as under Adjusted prices. Taxes and trading costs are left out.
- **Against the market:** the share's return minus SPY's between the same two closes, in percentage points. Unavailable if SPY lacks either day.
- **Words beside a look back:** under 5 points of difference, the result says little. Under a year, chance decides most of it. For a share you passed on or sold, falling behind the market counts as going your way. These limits are rules of thumb.
- **When to look back:** after the planned time, or a year without one.

## Traps to test
- Arista's proxy statement gives net income as 3511, without the millions, and is filed after the annual report.
- General Mills, BlackRock and Hershey have put part of their sales under the plain "Revenues" label. Mastercard's lower figure is real: it is after rebates.
- McDonald's lists debt due soon as long-term, because it can refinance it. Adding the parts counts it twice.
- Caterpillar's debt due within a year is missing from the SEC feed. The repayment schedule fills the gap in annual reports only.
- NVIDIA's label for debt securities leaves out the shares it holds.
- Splits: Apple's fiscal 2018 diluted EPS is reported as 11.91 and later as 2.98.
- Companies change tags: Apple's revenue moved from `SalesRevenueNet` to `RevenueFromContractWithCustomerExcludingAssessedTax` in 2018.
- Costco and Caterpillar have used a "gross profit" tag that leaves out part of revenue.
- Microsoft's 2016 equity was restated later, but its assets were not, so the two no longer agree.
- Fourth quarters are often not reported and must be derived and labelled.
- SEC `frames` data shows later-restated values, so use it for screening, never for backtests.

## Options
Black-Scholes for European exercise; binomial tree for American exercise and dividends. Free quotes are modified, so label them "indicative" and allow manual quotes. No uncovered short options. Delta is not a probability.

## Statistics
Show sample size and uncertainty with any track record. Telling a 55% hit rate from 50% needs about 780 independent predictions (5% two-sided, 80% power). A complex model must beat a simple baseline out of sample.
