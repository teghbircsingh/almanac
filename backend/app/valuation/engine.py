"""The valuation math, with no database and no company knowledge.

Two methods:
- Discounted cash flow: ten years of cash for lenders and owners together, then a steady
  state. Gives the value of the whole business; debt is subtracted afterwards.
- Residual income: for banks and insurers. Equity today, plus the profit earned above what
  owners require. Gives the value of the equity directly.

Growth, reinvestment and return on equity hold for five years, then move in equal steps to its final
level in year ten. Cash is counted at the end of each year. Rates are fractions: 0.1 is 10%.
"""

from collections.abc import Callable
from dataclasses import dataclass

YEARS = 10
STEADY_YEARS = 5
LOWEST_GROWTH, HIGHEST_GROWTH = -0.5, 1.0


class AssumptionError(ValueError):
    """The assumptions cannot be valued; the message is safe to show to the user."""


def _check(discount_rate: float, terminal_growth: float) -> None:
    if terminal_growth >= discount_rate:
        raise AssumptionError(
            "Growth after year 10 must be lower than the discount rate. Otherwise the business "
            "would be worth an infinite amount."
        )
    if discount_rate <= 0:
        raise AssumptionError("The discount rate must be above zero.")


def path(first: float, last: float) -> list[float]:
    """`first` for five years, then equal steps to `last` in year ten."""
    steps = YEARS - STEADY_YEARS
    return [first + (last - first) * max(0, year - STEADY_YEARS) / steps
            for year in range(1, YEARS + 1)]  # fmt: skip


@dataclass(frozen=True)
class CashFlowCase:
    revenue: float  # the last twelve months
    growth: float  # a year, for the first five years
    margin: float  # operating margin reached in year five
    start_margin: float  # today's operating margin
    tax_rate: float
    reinvestment: float  # share of revenue put back in to grow, beyond wear and tear
    final_reinvestment: float  # the same from year ten: slower growth needs less
    discount_rate: float
    terminal_growth: float


@dataclass(frozen=True)
class Year:
    year: int
    growth: float
    revenue: float
    operating_income: float
    tax: float
    reinvested: float
    cash_flow: float
    present_value: float


@dataclass(frozen=True)
class CashFlowValue:
    enterprise_value: float
    terminal_value: float  # as it stands in year ten
    terminal_share: float | None  # how much of the value comes from after year ten
    years: tuple[Year, ...]


def discounted_cash_flow(case: CashFlowCase) -> CashFlowValue:
    _check(case.discount_rate, case.terminal_growth)
    years, revenue = [], case.revenue
    reinvesting = path(case.reinvestment, case.final_reinvestment)
    for number, growth in enumerate(path(case.growth, case.terminal_growth), 1):
        revenue *= 1 + growth
        reached = min(number / STEADY_YEARS, 1)
        profit = revenue * (case.start_margin + (case.margin - case.start_margin) * reached)
        tax = max(profit, 0) * case.tax_rate  # a loss earns no refund
        reinvested = revenue * reinvesting[number - 1]
        cash = profit - tax - reinvested
        discounted = cash / (1 + case.discount_rate) ** number
        years.append(Year(number, growth, revenue, profit, tax, reinvested, cash, discounted))
    last = years[-1]
    terminal = (
        last.cash_flow * (1 + case.terminal_growth) / (case.discount_rate - case.terminal_growth)
    )
    terminal_now = terminal / (1 + case.discount_rate) ** YEARS
    total = sum(y.present_value for y in years) + terminal_now
    return CashFlowValue(total, terminal, terminal_now / total if total > 0 else None, tuple(years))


@dataclass(frozen=True)
class EquityCase:
    book: float  # equity belonging to ordinary shareholders
    roe: float  # return on opening equity, for the first five years
    final_roe: float  # reached in year ten, and kept
    payout: float  # share of profit paid out as dividends and buybacks
    discount_rate: float  # the return owners require
    terminal_growth: float


@dataclass(frozen=True)
class EquityYear:
    year: int
    roe: float
    opening_book: float
    profit: float
    required: float
    residual: float
    paid_out: float
    present_value: float


@dataclass(frozen=True)
class EquityValue:
    equity_value: float
    terminal_value: float
    terminal_share: float | None
    years: tuple[EquityYear, ...]


def residual_income(case: EquityCase) -> EquityValue:
    _check(case.discount_rate, case.terminal_growth)
    years, book = [], case.book
    for number, roe in enumerate(path(case.roe, case.final_roe), 1):
        profit, required = roe * book, case.discount_rate * book
        extra = profit - required
        paid = max(profit, 0) * case.payout
        discounted = extra / (1 + case.discount_rate) ** number
        years.append(EquityYear(number, roe, book, profit, required, extra, paid, discounted))
        book += profit - paid
    terminal = (
        (case.final_roe - case.discount_rate) * book / (case.discount_rate - case.terminal_growth)
    )
    terminal_now = terminal / (1 + case.discount_rate) ** YEARS
    total = case.book + sum(y.present_value for y in years) + terminal_now
    return EquityValue(total, terminal, terminal_now / total if total > 0 else None, tuple(years))


def solve(value_at: Callable[[float], float], target: float, low: float, high: float):
    """The input that gives `target`, or None if it lies outside the range.

    Halves the range until it is tiny. Works only where value rises with the input, so
    that is checked first on a grid.
    """
    grid = [low + (high - low) * i / 30 for i in range(31)]
    values = [value_at(x) for x in grid]
    if any(b <= a for a, b in zip(values, values[1:], strict=False)):
        # Growing at a loss destroys value. Search only the part where more is worth more.
        turn = max(i for i in range(30) if values[i + 1] <= values[i]) + 1
        grid, values = grid[turn:], values[turn:]
        if len(grid) < 2:
            return None
    if not values[0] <= target <= values[-1]:
        return None
    low, high = grid[0], grid[-1]
    for _ in range(80):
        middle = (low + high) / 2
        if value_at(middle) < target:
            low = middle
        else:
            high = middle
    return (low + high) / 2
