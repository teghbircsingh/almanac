"""Portfolio sums against worked examples and against a second method. All holdings are made up."""

import random
from datetime import date, timedelta
from fractions import Fraction as F

import pytest

from app.portfolio.ledger import Book, Entry, LedgerError, Split
from app.portfolio.returns import Point, ReturnError, growth, money_weighted, yearly


def entry(i, kind, day, amount, quantity=0, fees=0, security=1):
    needs = kind in ("buy", "sell", "dividend", "split")
    return Entry(i, kind, day, F(str(amount)), security if needs else None, F(str(quantity)),
                 F(str(fees)))  # fmt: skip


# --- shares, cost and gains ---


def test_a_worked_example_by_hand():
    """1000 in. Buy 10 at 20 with a 1 fee, then 10 at 30. Sell 15 at 40 with a 1 fee.

    First in, first out: the sale uses 10 shares that cost 201 and 5 that cost 150, so the gain is
    599 - 351 = 248. Left: 5 shares that cost 150, and 1000 - 201 - 300 + 599 = 1098 in cash.
    """
    book = Book([
        entry(1, "deposit", "2026-01-01", 1000),
        entry(2, "buy", "2026-01-02", -201, 10, 1),
        entry(3, "buy", "2026-02-02", -300, 10),
        entry(4, "sell", "2026-03-02", 599, 15, 1),
        entry(5, "dividend", "2026-03-03", "2.50"),
        entry(6, "interest", "2026-03-04", "0.10"),
        entry(7, "fee", "2026-03-05", -3),
    ]).advance()  # fmt: skip
    assert book.income[1].realized == 248
    assert (book.shares(1), book.cost(1)) == (5, 150)
    assert book.cash == F("1097.60")
    assert (book.income[1].dividends, book.interest, book.fees) == (F("2.5"), F("0.1"), 3)
    assert book.trade_fees == 2 and book.put_in() == 1000


def test_a_split_changes_shares_but_not_cost():
    buy = entry(1, "buy", "2020-01-02", -1000, 10)
    book = Book([buy, entry(2, "sell", "2020-09-01", 260, 10)],
                [Split(1, "2020-08-31", F(4))]).advance()  # fmt: skip
    assert (book.shares(1), book.cost(1), book.income[1].realized) == (30, 750, 10)
    # A purchase on the day of the split is already in new shares.
    late = Book([entry(1, "buy", "2020-08-31", -100, 1)], [Split(1, "2020-08-31", F(4))])
    assert late.advance().shares(1) == 1


def test_a_split_is_never_counted_twice():
    entries = [entry(1, "buy", "2020-01-02", -1000, 10), entry(2, "split", "2020-09-02", 0, 30)]
    assert Book(entries).advance().shares(1) == 40
    assert Book(entries, [Split(1, "2020-08-31", F(4))]).advance().shares(1) == 40
    reverse = [entry(1, "buy", "2020-01-02", -1000, 30), entry(2, "split", "2020-09-02", 0, -20)]
    assert Book(reverse).advance().shares(1) == 10


def test_selling_more_than_you_have_is_refused():
    buy = entry(1, "buy", "2026-01-02", -100, 10)
    with pytest.raises(LedgerError, match="only 10 were held"):
        Book([buy, entry(2, "sell", "2026-01-03", 200, 11)]).advance()
    with pytest.raises(LedgerError):  # sold before it was bought
        Book([buy, entry(2, "sell", "2026-01-01", 10, 1)]).advance()
    # Brokers round fractional shares; the last crumb is sold with the rest.
    book = Book([buy, entry(2, "sell", "2026-01-03", 200, "10.0004")]).advance()
    assert book.held() == [] and book.income[1].realized == 100


def test_cash_below_zero_is_noticed_at_the_end_of_a_day():
    buy = entry(1, "buy", "2026-01-02", -100, 10)
    assert Book([buy]).advance().lowest_cash == ("2026-01-02", -100)
    same_day = Book([buy, entry(2, "deposit", "2026-01-02", 100)]).advance()
    assert same_day.lowest_cash is None


def test_without_cash_tracking_purchases_are_money_put_in():
    book = Book([
        entry(1, "deposit", "2026-01-01", 5000),
        entry(2, "buy", "2026-01-02", -100, 10),
        entry(3, "dividend", "2026-02-02", 4),
        entry(4, "sell", "2026-03-02", 60, 5),
    ], tracks_cash=False).advance()  # fmt: skip
    assert book.cash == 0
    assert book.flows == [("2026-01-02", 100), ("2026-02-02", -4), ("2026-03-02", -60)]


# --- returns ---


def test_money_weighted_matches_the_xirr_example():
    """Microsoft's documented XIRR example, whose answer is 37.3362535%."""
    flows = [("2008-01-01", 10000), ("2008-03-01", -2750), ("2008-10-30", -4250),
             ("2009-02-15", -3250)]  # fmt: skip
    total = money_weighted(flows, "2009-04-01", 2750)
    assert yearly(total, 456) == pytest.approx(0.373362535, abs=1e-7)


def test_the_textbook_case_where_the_two_returns_differ():
    """One share at 200, a second at 225 a year later, both sold at 235. Each pays 5 a year.

    Year 1: (225 + 5) / 200 = 15%. Year 2: (470 + 10) / 450 = 6.67%. Time-weighted: 10.76% a year.
    Money-weighted solves 200(1+r)^2 + 220(1+r) = 480, so r = 9.39%.
    """
    levels = growth([Point("2021-01-04", 200, 200), Point("2022-01-04", 225, 0, 5),
                     Point("2022-01-05", 450, 225), Point("2023-01-04", 470, 0, 10)])  # fmt: skip
    assert levels[-1] == pytest.approx(1.15 * 480 / 450)
    assert yearly(levels[-1] - 1, 730) == pytest.approx(0.10755, abs=1e-5)
    total = money_weighted([("2021-01-04", 200), ("2022-01-04", 220)], "2023-01-04", 480)
    exact = (-220 + (220**2 + 4 * 200 * 480) ** 0.5) / 400 - 1  # the quadratic formula
    assert yearly(total, 730) == pytest.approx(exact, abs=1e-9)
    assert round(exact, 4) == 0.0939


def test_a_deposit_is_not_a_gain():
    """Up 10%, then ten times the money arrives and nothing moves. The return stays 10%."""
    points = [Point("2026-01-01", 100, 100), Point("2026-01-02", 110),
              Point("2026-01-05", 1210, 1100), Point("2026-01-06", 610, 0, 600)]  # fmt: skip
    assert growth(points) == pytest.approx([1, 1.1, 1.1, 1.1])


def test_buying_and_selling_from_nothing_in_one_day():
    assert growth([Point("2026-01-02", 0, 100, 110)]) == pytest.approx([1.1])
    assert growth([Point("2026-01-02", 0, 110, 100)]) == pytest.approx([100 / 110])
    # A quiet stretch with no money in it neither helps nor hurts.
    assert growth([Point("2026-01-02", 0, 100, 110), Point("2026-01-03", 0),
                   Point("2026-01-04", 50, 50)])[-1] == pytest.approx(1.1)  # fmt: skip


def test_growth_agrees_with_the_unit_method_funds_use():
    """A second method: money buys units at the last price and leaves at the new one."""
    rng = random.Random(4)
    for _ in range(50):
        units, price, value, points, day = 0.0, 1.0, 0.0, [], date(2026, 1, 1)
        for i in range(60):
            put = 1000.0 if i == 0 else rng.choice([0, 0, 0, rng.uniform(1, 5000)])
            move = rng.gauss(0, 0.03)
            units += put / price
            worth = (value + put) * (1 + move)
            price = worth / units
            out = 0.0 if put or rng.random() < 0.8 else worth * rng.random() * 0.9
            units -= out / price
            value = worth - out
            points.append(Point((day + timedelta(days=i)).isoformat(), value, put, out))
        assert growth(points)[-1] == pytest.approx(price, rel=1e-9)


def test_money_weighted_solves_its_own_equation():
    rng = random.Random(8)
    for _ in range(100):
        start = date(2020, 1, 1)
        days = sorted({0, *(rng.randrange(1, 900) for _ in range(6))})
        flows = [((start + timedelta(days=d)).isoformat(), rng.uniform(10, 5000)) for d in days]
        rate = rng.uniform(-0.6, 1.5)
        end = sum(
            a * (1 + rate) ** ((1000 - d) / 1000) for d, (_, a) in zip(days, flows, strict=True)
        )
        found = money_weighted(flows, (start + timedelta(days=1000)).isoformat(), end)
        assert found == pytest.approx(rate, abs=1e-6)


def test_returns_that_cannot_be_given():
    assert money_weighted([("2026-01-01", 100)], "2026-02-01", 0) == -1
    with pytest.raises(ReturnError, match="one day"):
        money_weighted([("2026-01-01", 100)], "2026-01-01", 100)
    with pytest.raises(ReturnError):
        money_weighted([], "2026-01-01", 100)
    with pytest.raises(ReturnError, match="no single"):  # in, out, in: two answers fit
        money_weighted([("2024-01-01", 100), ("2025-01-01", -230)], "2026-01-01", -132)
    assert yearly(0.05, 364) is None and yearly(0.05, 365) == pytest.approx(0.05)


def test_gains_always_add_up():
    """Value minus money put in equals every gain and cost, for random histories, exactly."""
    rng = random.Random(15)
    for trial in range(200):
        held = {1: F(0), 2: F(0)}
        entries, day = [], date(2024, 1, 1)
        for i in range(40):
            day += timedelta(days=rng.randrange(0, 9))
            s, price = rng.choice([1, 2]), F(rng.randrange(100, 9999), 100)
            kind = rng.choice(["buy", "buy", "sell", "deposit", "withdrawal", "dividend", "fee",
                               "interest"])  # fmt: skip
            amount, quantity = F(rng.randrange(1, 9999), 100), F(0)
            if kind == "buy":
                quantity = F(rng.randrange(1, 90000), 1000)
                held[s] += quantity
                amount = -quantity * price
            elif kind == "sell":
                if not held[s]:
                    continue
                quantity = held[s] * F(rng.randrange(1, 11), 10)
                held[s] -= quantity
                amount = quantity * price
            elif kind in ("withdrawal", "fee"):
                amount = -amount
            security = s if kind in ("buy", "sell", "dividend") else None
            entries.append(Entry(i, kind, day.isoformat(), amount, security, quantity))
        book = Book(entries, [], tracks_cash=trial % 2 == 0).advance()
        prices = {1: F(37), 2: F(12)}
        assert {s: book.shares(s) for s in (1, 2)} == held
        value = book.cash + sum(held[s] * prices[s] for s in held)
        unrealized = sum(held[s] * prices[s] - book.cost(s) for s in held)
        income = sum(i.realized + i.dividends for i in book.income.values())
        assert value - book.put_in() == unrealized + income + book.interest - book.fees
