"""The valuation math against independent references.

None of these repeat the engine's year-by-year loop: they use textbook closed-form
formulas, exact fractions, or a different valuation model that must give the same answer.
"""

from dataclasses import replace
from fractions import Fraction

import pytest

from app.valuation.engine import (
    AssumptionError,
    CashFlowCase,
    EquityCase,
    discounted_cash_flow,
    path,
    residual_income,
    solve,
)

CASE = CashFlowCase(1000, 0.08, 0.2, 0.2, 0.25, 0.05, 0.05, 0.10, 0.03)
BANK = EquityCase(500, 0.15, 0.12, 0.4, 0.10, 0.03)


def test_constant_growth_equals_the_gordon_formula():
    """With one growth rate throughout, value is next year's cash ÷ (rate − growth)."""
    case = replace(CASE, growth=0.03)
    next_cash = 1000 * 1.03 * (0.2 * 0.75 - 0.05)
    assert discounted_cash_flow(case).enterprise_value == pytest.approx(next_cash / (0.10 - 0.03))


def test_first_five_years_equal_the_growing_annuity_formula():
    first_cash = 1000 * 1.08 * 0.10
    annuity = first_cash / (0.10 - 0.08) * (1 - (1.08 / 1.10) ** 5)
    years = discounted_cash_flow(CASE).years[:5]
    assert sum(y.present_value for y in years) == pytest.approx(annuity)


def test_no_growth_equals_a_perpetuity():
    case = replace(CASE, growth=0, terminal_growth=0)
    assert discounted_cash_flow(case).enterprise_value == pytest.approx(100 / 0.10)


def test_whole_forecast_in_exact_fractions():
    """Worked separately, backwards from the end, with a changing margin and a loss."""
    f = Fraction
    case = CashFlowCase(1000, 0.20, 0.15, -0.10, 0.25, 0.04, 0.02, 0.12, 0.02)
    growth = [f(20, 100)] * 5 + [f(164, 1000), f(128, 1000), f(92, 1000), f(56, 1000), f(2, 100)]
    margin = [f(-5, 100), f(0), f(5, 100), f(10, 100)] + [f(15, 100)] * 6
    put_back = [f(40, 1000)] * 5 + [f(x, 1000) for x in (36, 32, 28, 24, 20)]
    revenue, cash = f(1000), []
    for g, m, r in zip(growth, margin, put_back, strict=True):
        revenue *= 1 + g
        cash.append(revenue * ((m if m < 0 else m * f(3, 4)) - r))
    value = cash[-1] * f(102, 100) / f(10, 100)
    for c in reversed(cash):
        value = (value + c) / f(112, 100)
    assert discounted_cash_flow(case).enterprise_value == pytest.approx(float(value), rel=1e-12)


def test_residual_income_equals_discounted_dividends():
    """Two different models of the same bank must agree (the clean-surplus identity)."""
    book, value = 500.0, 0.0
    for year, roe in enumerate(path(0.15, 0.12), 1):
        profit = roe * book
        value += 0.4 * profit / 1.10**year
        book += 0.6 * profit
    # From year eleven, equity grows 3% and everything else earned is paid out.
    value += (0.12 * book - 0.03 * book) / (0.10 - 0.03) / 1.10**10
    assert residual_income(BANK).equity_value == pytest.approx(value)


def test_a_bank_earning_exactly_what_owners_require_is_worth_its_equity():
    case = replace(BANK, roe=0.10, final_roe=0.10)
    assert residual_income(case).equity_value == pytest.approx(500)


def test_growth_must_stay_below_the_discount_rate():
    for growth in (0.10, 0.11):
        with pytest.raises(AssumptionError, match="lower than the discount rate"):
            discounted_cash_flow(replace(CASE, terminal_growth=growth))
        with pytest.raises(AssumptionError):
            residual_income(replace(BANK, terminal_growth=growth))


def test_value_moves_the_right_way():
    base = discounted_cash_flow(CASE).enterprise_value
    assert discounted_cash_flow(replace(CASE, discount_rate=0.12)).enterprise_value < base
    assert discounted_cash_flow(replace(CASE, growth=0.10)).enterprise_value > base
    assert discounted_cash_flow(replace(CASE, reinvestment=0.08)).enterprise_value < base


def test_reverse_finds_the_growth_that_was_put_in():
    target = discounted_cash_flow(CASE).enterprise_value

    def value(growth):
        return discounted_cash_flow(replace(CASE, growth=growth)).enterprise_value

    assert solve(value, target, -0.5, 1.0) == pytest.approx(0.08, abs=1e-9)
    assert solve(value, 1e12, -0.5, 1.0) is None  # no growth in the range is enough


def test_reverse_admits_when_growth_only_loses_money():
    def value(growth):
        losing = replace(CASE, margin=0.01, start_margin=0.01, growth=growth)
        return discounted_cash_flow(losing).enterprise_value

    assert solve(value, 500, -0.5, 1.0) is None


def test_final_reinvestment_at_the_discount_rate_makes_growth_worth_nothing():
    """The textbook value-driver result: if new money only earns the discount rate, a steady
    business is worth its after-tax profit ÷ rate, however fast it grows."""
    for growth in (0.0, 0.02, 0.04):
        put_back = 0.2 * 0.75 * growth / 0.10
        case = CashFlowCase(1000, growth, 0.2, 0.2, 0.25, put_back, put_back, 0.10, growth)
        profit = 1000 * (1 + growth) * 0.2 * 0.75
        assert discounted_cash_flow(case).enterprise_value == pytest.approx(profit / 0.10)
