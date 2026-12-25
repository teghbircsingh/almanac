---
title: Financial methodology
note_type: design
status: active
created: 2026-12-24
updated: 2026-12-24
tags:
  - development
---
# Financial methodology

Statement mapping and price adjustment are built (M2). **Valuation, options and statistics are approved designs, not built.**

## How reported numbers become statements
- **Tag order:** each line has a list of accepted tags in `lines.py`; the first with a figure for the period wins. Partial tags are left out, so a gap shows as unavailable.
- **Which version:** the latest filing wins and earlier values are kept. A rounded repeat is not a restatement.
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
| Type | Main method |
|---|---|
| Mature, profitable | Free-cash-flow DCF, historical multiples |
| Unprofitable growth | Reverse DCF, scenarios, dilution, cash runway |
| Banks, insurers | Residual income, price to tangible book; no standard DCF |
| Cyclical | Mid-cycle earnings |
| Conglomerate | Sum of the parts |

Always show bear, base and bull with sensitivities, never one "fair value". Discount cash flow to the firm at WACC to get enterprise value, then subtract net debt and divide by diluted shares. Terminal growth must stay below the discount rate.

## Traps to test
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
