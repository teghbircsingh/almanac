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
        "Revenue", "RevenueFromContractsWithCustomers")),
    Line("cost_of_revenue", "Cost of revenue", "income", (
        "CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfSales")),
    Line("gross_profit", "Gross profit", "income", ("GrossProfit",)),
    Line("research", "Research and development", "income", ("ResearchAndDevelopmentExpense",)),
    Line("operating_income", "Operating income", "income", (
        "OperatingIncomeLoss", "ProfitLossFromOperatingActivities")),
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
    Line("current_assets", "Current assets", "balance", ("AssetsCurrent", "CurrentAssets")),
    Line("total_assets", "Total assets", "balance", ("Assets",)),
    Line("current_liabilities", "Current liabilities", "balance", (
        "LiabilitiesCurrent", "CurrentLiabilities")),
    Line("total_liabilities", "Total liabilities", "balance", ("Liabilities",)),
    Line("equity", "Shareholders' equity", "balance", (
        "StockholdersEquity", "EquityAttributableToOwnersOfParent")),
    Line("operating_cash_flow", "Cash from operations", "cash_flow", (
        "NetCashProvidedByUsedInOperatingActivities", "CashFlowsFromUsedInOperatingActivities")),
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
}  # fmt: skip
