# Financial methodology

Approved design. **None of this is implemented yet**; market hours are the only market logic in the app.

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
- Splits: Apple's fiscal 2018 diluted EPS is reported as 11.91 and later as 2.98.
- Companies change tags: Apple's revenue moved from `SalesRevenueNet` to `RevenueFromContractWithCustomerExcludingAssessedTax` in 2018.
- Fourth quarters are often not reported and must be derived and labelled.
- SEC `frames` data shows later-restated values, so use it for screening, never for backtests.

## Options
Black-Scholes for European exercise; binomial tree for American exercise and dividends. Free quotes are modified, so label them "indicative" and allow manual quotes. No uncovered short options. Delta is not a probability.

## Statistics
Show sample size and uncertainty with any track record. Telling a 55% hit rate from 50% needs about 780 independent predictions (5% two-sided, 80% power). A complex model must beat a simple baseline out of sample.
