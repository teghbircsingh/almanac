"""Which accounting labels ("tags") count as which statement line.

Order matters: the first tag with a figure for the period wins. A tag that is only
part of a line (for example, sales of goods but not services) is left out on purpose:
"unavailable" is better than a number that is quietly too small.
"""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Line:
    id: str
    label: str
    statement: Literal["income", "balance", "cash_flow"]
    tags: tuple[str, ...]
    unit: Literal["money", "per_share", "shares"] = "money"

    @property
    def is_balance(self) -> bool:
        return self.statement == "balance"

    @property
    def adds_up(self) -> bool:
        """Can four quarters be added into a year? Not for per-share figures or averages."""
        return not self.is_balance and self.unit == "money"


LINES = (
    Line("revenue", "Revenue", "income", (
        "RevenuesNetOfInterestExpense", "Revenues",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet",
        "Revenue", "RevenueFromContractsWithCustomers",
        "RegulatedAndUnregulatedOperatingRevenue")),
    Line("cost_of_revenue", "Cost of revenue", "income", (
        "CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfSales")),
    Line("gross_profit", "Gross profit", "income", ("GrossProfit",)),
    Line("research", "Research and development", "income", ("ResearchAndDevelopmentExpense",)),
    Line("sga", "Selling, general and administrative", "income", (
        "SellingGeneralAndAdministrativeExpense",)),
    Line("operating_income", "Operating income", "income", (
        "OperatingIncomeLoss", "ProfitLossFromOperatingActivities")),
    Line("interest_expense", "Interest expense", "income", (
        "InterestExpense", "InterestExpenseNonoperating", "InterestExpenseOperating",
        "InterestExpenseDebt", "FinanceCosts")),
    Line("pretax_income", "Income before tax", "income", (
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
        "ProfitLossBeforeTax")),
    Line("income_tax", "Income tax", "income", (
        "IncomeTaxExpenseBenefit", "IncomeTaxExpenseContinuingOperations")),
    Line("net_income", "Net income", "income", (
        "NetIncomeLoss", "ProfitLossAttributableToOwnersOfParent")),
    Line("eps_diluted", "Diluted earnings per share", "income", (
        "EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted",
        "DilutedEarningsLossPerShare"), "per_share"),
    Line("shares_diluted", "Diluted shares (average)", "income", (
        "WeightedAverageNumberOfDilutedSharesOutstanding",
        "WeightedAverageNumberOfShareOutstandingBasicAndDiluted",
        "AdjustedWeightedAverageShares"), "shares"),
    Line("cash", "Cash and equivalents", "balance", (
        "CashAndCashEquivalentsAtCarryingValue", "CashAndCashEquivalents")),
    # NVIDIA's "debt securities" label leaves out the shares it holds, so it is not used.
    Line("short_term_investments", "Short-term investments", "balance", (
        "MarketableSecuritiesCurrent", "ShortTermInvestments",
        "AvailableForSaleSecuritiesCurrent")),
    Line("long_term_investments", "Long-term marketable investments", "balance", (
        "MarketableSecuritiesNoncurrent",)),
    Line("goodwill", "Goodwill", "balance", ("Goodwill",)),
    Line("intangibles", "Other intangible assets", "balance", (
        "IntangibleAssetsNetExcludingGoodwill",)),
    Line("current_assets", "Current assets", "balance", ("AssetsCurrent", "CurrentAssets")),
    Line("total_assets", "Total assets", "balance", ("Assets",)),
    Line("current_liabilities", "Current liabilities", "balance", (
        "LiabilitiesCurrent", "CurrentLiabilities")),
    Line("short_term_debt", "Debt due within a year", "balance", ("DebtCurrent",)),
    Line("long_term_debt", "Long-term debt", "balance", (
        "LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations")),
    Line("total_debt", "Total debt", "balance", ("DebtLongtermAndShorttermCombinedAmount",)),
    Line("total_liabilities", "Total liabilities", "balance", ("Liabilities",)),
    Line("equity", "Shareholders' equity", "balance", (
        "StockholdersEquity", "EquityAttributableToOwnersOfParent")),
    Line("minority_interest", "Share of minority owners", "balance", (
        "MinorityInterest", "NoncontrollingInterests")),
    Line("preferred_stock", "Preferred stock", "balance", (
        "PreferredStockValue", "PreferredStockValueOutstanding",
        "PreferredStockIncludingAdditionalPaidInCapitalNetOfDiscount")),
    Line("operating_cash_flow", "Cash from operations", "cash_flow", (
        "NetCashProvidedByUsedInOperatingActivities", "CashFlowsFromUsedInOperatingActivities")),
    # McDonald's also files a smaller "depletion" figure covering part of its business,
    # so the plain label comes first.
    Line("depreciation", "Depreciation and amortization", "cash_flow", (
        "DepreciationAndAmortization", "DepreciationDepletionAndAmortization",
        "DepreciationAmortizationAndAccretionNet")),
    Line("stock_pay", "Stock-based pay", "cash_flow", (
        "ShareBasedCompensation", "AllocatedShareBasedCompensationExpense",
        "AdjustmentsForSharebasedPayments")),
    Line("deferred_tax", "Tax charged but due later", "cash_flow", (
        "DeferredIncomeTaxExpenseBenefit", "DeferredIncomeTaxesAndTaxCredits")),
    # A rise in the first two uses cash; a rise in the third keeps it in the company for longer.
    Line("receivables_rise", "Rise in unpaid customer bills", "cash_flow", (
        "IncreaseDecreaseInAccountsReceivable", "IncreaseDecreaseInReceivables")),
    Line("inventory_rise", "Rise in unsold goods", "cash_flow", ("IncreaseDecreaseInInventories",)),
    Line("payables_rise", "Rise in unpaid supplier bills", "cash_flow", (
        "IncreaseDecreaseInAccountsPayable", "IncreaseDecreaseInAccountsPayableTrade")),
    Line("capital_spending", "Capital spending", "cash_flow", (
        "PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
        "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities")),
    Line("free_cash_flow", "Free cash flow", "cash_flow", ()),
    Line("dividends_paid", "Dividends paid", "cash_flow", (
        "PaymentsOfDividends", "PaymentsOfDividendsCommonStock",
        "DividendsPaidClassifiedAsFinancingActivities")),
    Line("buybacks", "Share buybacks", "cash_flow", (
        "PaymentsForRepurchaseOfCommonStock",)),
)  # fmt: skip

# Only used to work out a missing line, never shown as one.
HELPERS = {
    # Read only to check that a revenue figure is the whole of it; never shown.
    "all_costs": Line("all_costs", "All running costs", "income", (
        "CostsAndExpenses", "OperatingExpenses")),
    "goods_costs": Line("goods_costs", "Cost of goods sold", "income", (
        "CostOfGoodsSold", "CostOfRevenue", "CostOfGoodsAndServicesSold")),
    "net_income_all": Line("net_income_all", "Net income including minority owners", "income", (
        "ProfitLoss",)),
    "net_income_minority": Line("net_income_minority", "Net income of minority owners", "income", (
        "NetIncomeLossAttributableToNoncontrollingInterest",
        "ProfitLossAttributableToNoncontrollingInterests")),
    "discontinued": Line("discontinued", "Discontinued businesses", "income", (
        "IncomeLossFromDiscontinuedOperationsNetOfTax",
        "ProfitLossFromDiscontinuedOperations")),
    "equity_all": Line("equity_all", "Equity including minority owners", "balance", (
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "Equity")),
    "equity_minority": Line("equity_minority", "Equity of minority owners", "balance", (
        "MinorityInterest", "NoncontrollingInterests")),
    "equity_temporary": Line("equity_temporary", "Redeemable equity", "balance", (
        "TemporaryEquityCarryingAmountAttributableToParent",
        "RedeemableNoncontrollingInterestEquityCarryingAmount")),
    "selling": Line("selling", "Selling and marketing", "income", (
        "SellingAndMarketingExpense", "SalesAndMarketingExpense")),
    "administration": Line("administration", "General and administrative", "income", (
        "GeneralAndAdministrativeExpense",)),
    "depreciation_only": Line("depreciation_only", "Depreciation", "cash_flow", (
        "DepreciationExpense",)),
    "amortization_only": Line("amortization_only", "Amortization", "cash_flow", (
        "AmortisationExpense",)),
    "intangibles_finite": Line("intangibles_finite", "Intangibles that wear out", "balance", (
        "FiniteLivedIntangibleAssetsNet",)),
    "intangibles_lasting": Line("intangibles_lasting", "Intangibles that last", "balance", (
        "IndefiniteLivedIntangibleAssetsExcludingGoodwill",)),
    "bonds": Line("bonds", "Long-term bonds", "balance", (
        "NoncurrentPortionOfNoncurrentBondsIssued",)),
    "loans": Line("loans", "Long-term loans", "balance", ("LongtermBorrowings",)),
    "borrowings": Line("borrowings", "Short-term borrowings", "balance", (
        "ShortTermBorrowings", "ShorttermBorrowings")),
    "commercial_paper": Line("commercial_paper", "Commercial paper", "balance", (
        "CommercialPaper",)),
    "maturing": Line("maturing", "Long-term debt due within a year", "balance", (
        "LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent",
        "CurrentPortionOfLongtermBorrowings")),
    "maturing_principal": Line("maturing_principal", "Principal due within a year", "balance", (
        "LongTermDebtMaturitiesRepaymentsOfPrincipalInNextTwelveMonths",)),
    "all_long_term_debt": Line("all_long_term_debt", "Long-term debt, all of it", "balance", (
        "LongTermDebt",)),
}  # fmt: skip

# Lines some companies only report in two pieces. Both pieces are needed.
SUMS = {
    "sga": ("selling", "administration", "Selling and marketing plus general and administrative"),
    "depreciation": ("depreciation_only", "amortization_only", "Depreciation plus amortization"),
    "intangibles": (
        "intangibles_finite",
        "intangibles_lasting",
        "Intangibles that wear out plus those that last",
    ),
    "long_term_debt": ("bonds", "loans", "Long-term bonds plus long-term loans"),
}
