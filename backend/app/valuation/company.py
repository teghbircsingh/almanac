"""Feeds the valuation math with stored facts, and says where every input came from.

The starting assumptions are rules applied to the company's own past. They are somewhere
to begin, not forecasts, and each one says in words how it was set.
"""

import sqlite3
from dataclasses import asdict
from datetime import date
from statistics import mean
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..companies import files_abroad, last_price, market_cap, newest_shares, price_history
from ..fundamentals.metrics import is_financial
from ..fundamentals.statements import statements
from .engine import (
    HIGHEST_GROWTH,
    LOWEST_GROWTH,
    AssumptionError,
    CashFlowCase,
    EquityCase,
    discounted_cash_flow,
    residual_income,
    solve,
)

SCENARIOS = ("bear", "base", "bull")
SPREAD = 0.02  # each side of the discount rate
RATE, TERMINAL_GROWTH, US_TAX_RATE = 0.10, 0.025, 0.21
UNPROVEN_MARGINS = {"bear": 0.05, "base": 0.10, "bull": 0.15}
GROWTH_CAP, SMALL_GROWTH_CAP, SMALL = 0.15, 0.25, 10e9
STEADY, CYCLICAL, UNPROFITABLE, FINANCIAL = "steady", "cyclical", "unprofitable", "financial"
TYPES = {
    STEADY: "Steady and profitable",
    CYCLICAL: "Cyclical",
    UNPROFITABLE: "Not yet profitable",
    FINANCIAL: "Bank, insurer or investment firm",
}
# SEC industry codes whose profits swing with commodity prices, building or big orders.
CYCLICAL_CODES = (
    (1000, 1499, "mining, oil and gas"), (1520, 1540, "home building"),
    (2400, 2499, "wood products"), (2600, 2650, "paper"), (2800, 2829, "chemicals"),
    (2860, 2899, "chemicals"), (2911, 2911, "oil refining"), (3310, 3399, "metals"),
    (3510, 3569, "heavy machinery"), (3674, 3674, "computer chips"),
    (3711, 3716, "vehicles"), (4412, 4412, "shipping"), (4512, 4512, "airlines"),
)  # fmt: skip
PROPERTY_CODES = (6500, 6799)
BROKER_CODE = "6411"  # earns fees and takes on no insurance risk, so cash flow describes it
ROE_CAP = 0.30

Growth = Annotated[float, Field(ge=-0.5, le=1)]
Share = Annotated[float, Field(ge=-1, le=1)]
Amount = Annotated[float, Field(ge=0, le=1e15)]


class CaseChanges(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    growth: Growth | None = None
    margin: Share | None = None
    roe: Share | None = None
    final_roe: Share | None = None


class Changes(BaseModel):
    """What the user changed. Anything left out keeps its starting value."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    type: Literal["steady", "cyclical", "unprofitable", "financial"] | None = None
    discount_rate: float | None = Field(default=None, ge=0.03, le=0.40)
    terminal_growth: float | None = Field(default=None, ge=-0.05, le=0.10)
    tax_rate: float | None = Field(default=None, ge=0, le=0.6)
    reinvestment: Share | None = None
    final_reinvestment: Share | None = None
    payout: float | None = Field(default=None, ge=0, le=2)
    bear: CaseChanges = CaseChanges()
    base: CaseChanges = CaseChanges()
    bull: CaseChanges = CaseChanges()
    # Figures the user read in a filing because the feed lacks them.
    total_debt: Amount | None = None
    cash: Amount | None = None
    investments: Amount | None = None
    shares: float | None = Field(default=None, gt=0, le=1e13)
    share_ratio: float | None = Field(default=None, gt=0, le=1e5)
    exchange_rate: float | None = Field(default=None, gt=0, le=1e5)


# --- facts ---


def value_of(period: dict, line: str) -> float | None:
    figure = period["figures"].get(line)
    return figure and figure["value"]


def operating_profit(period: dict) -> float | None:
    """Operating income, or the nearest thing for companies that do not report it."""
    if (value := value_of(period, "operating_income")) is not None:
        return value
    pretax = value_of(period, "pretax_income")
    return None if pretax is None else pretax + (value_of(period, "interest_expense") or 0)


def days_between(a: str, b: str) -> int:
    return (date.fromisoformat(a) - date.fromisoformat(b)).days


class Books:
    """One company's statements, and the few figures worked out from them.

    With `as_of`, only what had been filed and traded by that day.
    """

    def __init__(self, conn: sqlite3.Connection, company: sqlite3.Row, as_of: str | None = None):
        self.company = company
        self.years = statements(conn, company["id"], as_of=as_of)
        self.quarters = statements(conn, company["id"], "quarterly", as_of)
        self.currency = self.years["currency"]
        self.annual: list[dict] = self.years["periods"]
        quarters = self.quarters["periods"]
        self.balance: dict | None = max(
            [*self.annual[:1], *quarters[:1]], key=lambda p: p["end"], default=None
        )
        self.last_four = self._last_four(quarters)
        days = price_history(conn, company["id"])["days"]
        self.days = days if as_of is None else [d for d in days if d[0] <= as_of]
        self.price = last_price(self.days)
        self.market_cap = market_cap(conn, company["id"], self.price, self.quarters, self.years)
        self.abroad = files_abroad(conn, company["id"])
        self.shares = newest_shares(self.quarters, self.years)

    def _last_four(self, quarters: list[dict]) -> list[dict] | None:
        """Four quarters in a row, when they are newer than the annual report."""
        four = quarters[:4]
        if len(four) < 4 or (self.annual and four[0]["end"] <= self.annual[0]["end"]):
            return None
        joined = all(0 < days_between(a["start"], b["end"]) <= 7
                     for a, b in zip(four, four[1:], strict=False))  # fmt: skip
        return four if joined else None

    def recent(self, line: str) -> dict | None:
        """The last twelve months: four quarters added up, or the latest year."""
        read = operating_profit if line == "operating_income" else lambda p: value_of(p, line)
        if self.last_four and "revenue" in self.last_four[0]["figures"]:
            parts = [read(p) for p in self.last_four]
            if None not in parts:
                return self._used(line, self.last_four[0], sum(parts),
                                  f"Four quarters to {self.last_four[0]['label'][14:]}",
                                  "Added up from four quarters")  # fmt: skip
        if self.annual and (value := read(self.annual[0])) is not None:
            return self._used(line, self.annual[0], value, self.annual[0]["label"], None)
        return None

    def _used(self, line: str, period: dict, value: float, when: str, how: str | None) -> dict:
        figure = period["figures"].get(line) or period["figures"].get("pretax_income")
        if line == "operating_income" and line not in period["figures"]:
            how = "Income before tax plus interest expense where reported, because the " \
                  "SEC's data has no operating income"  # fmt: skip
        return {
            "id": line, "value": value, "period": when, "end": period["end"], "yours": False,
            "method": how or (figure or {}).get("method"),
            "filed_on": figure and figure["filed_on"], "url": figure and figure["url"],
        }  # fmt: skip

    def held(self, line: str) -> dict | None:
        """A balance on the latest balance sheet date."""
        if self.balance is None or line not in self.balance["figures"]:
            return None
        when = self.balance["label"].split(" ended ")[-1]
        return self._used(line, self.balance, value_of(self.balance, line), when, None)

    def latest(self, line: str) -> dict | None:
        """The latest balance. Some companies only give certain ones once a year."""
        if (now := self.held(line)) or not self.annual or not self.balance:
            return now
        year = self.annual[0]
        if line not in year["figures"] or days_between(self.balance["end"], year["end"]) > 380:
            return None
        when = f"{year['label'].split(' ended ')[-1]} (not given since)"
        return self._used(line, year, value_of(year, line), when, None)

    def growth(self, years: int) -> float | None:
        """Average yearly sales growth over so many years."""
        if len(self.annual) <= years:
            return None
        new, old = self.annual[0], self.annual[years]
        a, b = value_of(new, "revenue"), value_of(old, "revenue")
        apart = days_between(new["end"], old["end"]) / 365.25
        if not (a and b and a > 0 and b > 0) or abs(apart - years) > 0.1:
            return None
        return (a / b) ** (1 / years) - 1

    def margins(self, years: int) -> list[float]:
        found = []
        for p in self.annual[:years]:
            profit, revenue = operating_profit(p), value_of(p, "revenue")
            if profit is not None and revenue and revenue > 0:
                found.append(profit / revenue)
        return found

    def returns(self, years: int) -> list[float]:
        """Net income on opening equity, as the residual income method defines it."""
        found = []
        for p, before in zip(self.annual[:years], self.annual[1:], strict=False):
            profit, book = value_of(p, "net_income"), value_of(before, "equity")
            if (
                profit is not None
                and book
                and book > 0
                and days_between(p["end"], before["end"]) < 400
            ):
                found.append(profit / book)
        return found


def choose_type(books: Books) -> tuple[str, str]:
    code = books.company["sic_code"] or ""
    industry = books.company["industry"] or "industry unknown"
    if is_financial(code) and code != BROKER_CODE:
        return FINANCIAL, (
            f"The SEC lists its industry as {industry}. Borrowing is raw material for these "
            "businesses, so ordinary cash flow says little."
        )
    margins = books.margins(3)
    profit = books.recent("operating_income")
    if profit and margins and profit["value"] <= 0 and mean(margins) <= 0:
        return UNPROFITABLE, (
            "It has an operating loss over the last twelve months and on average over the last "
            f"{len(margins)} years, so its past says little about its future margin."
        )
    number = int(code) if code.isdigit() else 0
    if kind := next((k for low, high, k in CYCLICAL_CODES if low <= number <= high), None):
        return CYCLICAL, (
            f"The SEC lists its industry as {industry}, and profits in {kind} tend to rise and "
            "fall in cycles. The base case uses its average margin, not the latest one."
        )
    return STEADY, "It makes an operating profit and its industry is not one we treat as cyclical."


# --- starting assumptions ---


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _percent(value: float) -> str:
    return f"{value * 100:.1f}%".replace("-", "−")


def _growth_cases(books: Books, revenue: float) -> tuple[dict[str, float], str]:
    past = {n: g for n in (3, 5) if (g := books.growth(n)) is not None}
    if not past:
        latest = books.growth(1)
        past = {} if latest is None else {1: latest}
    cap = GROWTH_CAP if revenue >= SMALL or books.currency != "USD" else SMALL_GROWTH_CAP
    if not past:
        base, how = 0.05, "There is not enough history, so 5% is a plain guess."
    else:
        years = min(past, key=past.get)
        base = _clamp(past[years], -0.05, cap)
        pace = f"({_percent(past[years])} a year)"
        how = f"The base case is the slower of its 3 and 5-year sales growth {pace}."
        if len(past) == 1:
            how = f"The base case is its {years}-year sales growth {pace}."
        if past[years] > cap:
            how += f" It is held to {_percent(cap)}, because few companies grow faster for long."
        elif past[years] < -0.05:
            how += " It is held to −5.0%."
    step = max(abs(base) / 2, 0.03)
    how += f" Bear and bull are {step * 100:.1f} points either side."
    return {"bear": base - step, "base": base, "bull": base + step}, how


def _margin_cases(books: Books, kind: str) -> tuple[dict[str, float], str]:
    if kind == UNPROFITABLE:
        return dict(UNPROVEN_MARGINS), (
            "It has no record of profit, so 5%, 10% and 15% are plain guesses, not evidence. "
            "The margin moves there from today's level over five years."
        )
    span = 10 if kind == CYCLICAL else 5
    past = books.margins(span)
    if not past:
        return dict(UNPROVEN_MARGINS), "There is no margin history, so these are plain guesses."
    if len(past) < 3:
        span = len(past)
    base = mean(past if kind == CYCLICAL else past[:3])
    if base <= 0:
        return dict(UNPROVEN_MARGINS), (
            "Its average margin is not positive, so 5%, 10% and 15% are plain guesses."
        )
    latest = books.recent("operating_income"), books.recent("revenue")
    now = (
        [latest[0]["value"] / latest[1]["value"]] if all(latest) and latest[1]["value"] > 0 else []
    )
    cases = {"bear": max(min([*past, *now]), base / 2), "base": base, "bull": max([*past, *now])}
    over = f"last {len(past)} years" if len(past) > 1 else "latest year"
    middle = over if kind == CYCLICAL else f"last {min(3, len(past))} years"
    return cases, (
        f"The base case is the average of the {middle}. Bear is the lowest of the {over}, but at "
        "least half the average. Bull is the highest, counting the last twelve months."
    )


def _tax(books: Books) -> tuple[float, str]:
    pairs = [(value_of(p, "income_tax"), value_of(p, "pretax_income")) for p in books.annual[:3]]
    pairs = [(t, i) for t, i in pairs if t is not None and i is not None and i > 0]
    if not pairs:
        return US_TAX_RATE, "It has paid no usual tax, so this is the US federal rate of 21%."
    rate = sum(t for t, _ in pairs) / sum(i for _, i in pairs)
    held = _clamp(rate, 0.10, 0.35)
    note = (
        f" Its own rate was {_percent(rate)}, held to a more normal level." if held != rate else ""
    )
    return (
        held,
        f"Income tax ÷ income before tax over its last {len(pairs)} profitable years.{note}",
    )


def _reinvestment(books: Books, tax_rate: float, kind: str) -> tuple[float, str, list[str]]:
    """Profit after tax that never became free cash, as a share of sales.

    Stock pay is taken out of free cash flow, because owners pay for it with new shares.
    Interest is added back, because this cash is for lenders and owners together.
    """
    if kind == UNPROFITABLE:
        return (
            0.03,
            (
                "A plain guess of 3% of sales. Its own figure comes from years of building the "
                "business, which would say nothing about a mature one."
            ),
            [
                "The forecast leaves out unusually heavy spending on building the business, so "
                "look at how long the cash lasts as well."
            ],
        )
    found, notes = [], set()
    for p in books.annual[:5]:
        profit, cash, revenue = (
            operating_profit(p),
            value_of(p, "free_cash_flow"),
            value_of(p, "revenue"),
        )
        if profit is None or cash is None or not revenue or revenue <= 0:
            continue
        stock, interest = value_of(p, "stock_pay"), value_of(p, "interest_expense")
        if stock is None:
            notes.add("Stock-based pay is not in the SEC's data for every year, so reinvestment "
                      "may be set too low and the value too high.")  # fmt: skip
        if interest is None:
            notes.add("Interest expense is not in the SEC's data for every year, so reinvestment "
                      "may be set too high and the value too low.")  # fmt: skip
        after_tax = profit - max(profit, 0) * tax_rate
        available = cash - (stock or 0) + (interest or 0) * (1 - tax_rate)
        found.append((after_tax - available) / revenue)
    if not found:
        return 0.05, "There is no cash flow history, so 5% is a plain guess.", []
    average = mean(found)
    held = _clamp(average, 0, 0.5)
    how = (f"Average over {len(found)} years of after-tax operating profit that did not become "
           "free cash, counting stock-based pay as a cost.")  # fmt: skip
    if held != average:
        how += f" Its own figure was {_percent(average)}, held to between 0% and 50%."
    return held, how, sorted(notes)


def _equity_cases(books: Books, rate: float) -> tuple[dict, dict, str]:
    past = books.returns(5)
    if not past:
        flat = {"bear": 0.07, "base": 0.10, "bull": 0.13}
        return flat, dict(flat), "There is no usable history, so these are plain guesses."
    past = [min(p, ROE_CAP) for p in past]
    base = mean(past)
    first = {"bear": (min(past) + base) / 2, "base": base, "bull": (max(past) + base) / 2}
    first = {k: _clamp(v, -0.5, 1) for k, v in first.items()}
    last = {"bear": min(base, rate), "base": (base + rate) / 2, "bull": max(base, rate)}
    last = {k: _clamp(v, -0.5, 1) for k, v in last.items()}
    return (
        first,
        last,
        (
            f"The base case is the average return on opening equity over {len(past)} years. Bear "
            "and bull are halfway from there to the worst and best year. By year ten, the base "
            "case moves halfway to the discount rate, the level competition tends to leave. Bear "
            "ends at the lower of the average and that rate, bull at the higher. Any year above "
            "30% counts as 30%."
        ),
    )


def _payout(books: Books) -> tuple[float, str]:
    paid = earned = count = 0
    for p in books.annual[:5]:
        profit, dividends = value_of(p, "net_income"), value_of(p, "dividends_paid")
        buybacks = value_of(p, "buybacks")
        if profit is None or (dividends is None and buybacks is None):
            continue
        paid, earned, count = paid + (dividends or 0) + (buybacks or 0), earned + profit, count + 1
    if not count or earned <= 0:
        return 0.5, "Dividends and buybacks are not in the SEC's data, so 50% is a plain guess."
    return _clamp(paid / earned, 0, 1), (
        f"Dividends and buybacks found ÷ net income over {count} years, at most 100%."
    )


# --- the valuation ---


class _Scale:
    """From the value of the business to one share in dollars, or the reason we cannot."""

    def __init__(self, books: Books, changes: Changes, equity_only: bool):
        self.currency = books.currency
        self.rows: list[dict] = []
        self.missing: list[str] = []  # stops a value for the owners
        self.share_missing: list[str] = []  # stops a value for one share
        self.notes: list[str] = []
        self.net = 0.0  # added to the value of the business
        if not equity_only:
            self._bridge(books, changes)
        self.per_share = self._share(books, changes)

    def _yours(self, line: str, value: float) -> dict:
        return {"id": line, "value": value, "period": None, "end": None, "yours": True,
                "method": "Entered by you", "filed_on": None, "url": None}  # fmt: skip

    def _bridge(self, books: Books, changes: Changes) -> None:
        if changes.total_debt is not None:
            debt = self._yours("total_debt", changes.total_debt)
        else:
            debt = books.latest("total_debt")
        if debt:
            self._add(debt, -1)
        else:
            self.missing.append(
                "Total debt is not in the SEC's data, and missing does not mean none. Look in the "
                "latest report and enter it to get a value for the owners."
            )
        cash = books.held("cash")
        if changes.cash is not None:
            cash = self._yours("cash", changes.cash)
        if cash:
            self._add(cash, 1)
        else:
            self.notes.append("Cash is not in the SEC's data, so the value is too low by it. "
                              "You can enter it from the latest balance sheet.")  # fmt: skip
        if changes.investments is not None:
            self._add(self._yours("short_term_investments", changes.investments), 1)
        else:
            short = books.held("short_term_investments")
            for row in filter(None, (short, books.held("long_term_investments"))):
                self._add(row, 1)
            if not short and any("short_term_investments" in p["figures"]
                                 for p in books.annual[:3]):  # fmt: skip
                self.notes.append(
                    "Short-term investments were in earlier reports but not in the latest data. "
                    "If the company still has some, the value here is too low. You can enter them."
                )
        for line in ("minority_interest", "preferred_stock"):
            if (row := books.held(line)) and row["value"]:
                self._add(row, -1)

    def _add(self, row: dict, sign: int) -> None:
        self.rows.append({**row, "sign": sign})
        self.net += sign * row["value"]

    def _share(self, books: Books, changes: Changes) -> float | None:
        """Dollars per US-traded share for each unit of equity value."""
        count = None
        if changes.shares is not None:
            count = self._yours("shares_diluted", changes.shares)
        elif books.shares:
            period, figure = books.shares
            count = {"id": "shares_diluted", "value": figure["value"], "period": period["label"],
                     "end": period["end"], "yours": False, "method": figure["method"],
                     "filed_on": figure["filed_on"], "url": figure["url"]}  # fmt: skip
        if count is None or count["value"] <= 0:
            self.share_missing.append(
                "The SEC's data has no share count for the whole company. You can enter one."
            )
        self.count = count
        ratio = exchange = 1.0
        if books.abroad:
            if changes.share_ratio is None:
                self.share_missing.append(
                    "One US-traded share may stand for several ordinary shares, and we have no "
                    "source for that ratio. You can enter it from the annual report."
                )
            else:
                ratio = changes.share_ratio
        if books.currency != "USD":
            if changes.exchange_rate is None:
                self.share_missing.append(
                    f"The company reports in {books.currency} and we have no source for exchange "
                    f"rates. You can enter how many {books.currency} one US dollar buys."
                )
            else:
                exchange = 1 / changes.exchange_rate
        if self.share_missing or count is None:
            return None
        return ratio * exchange / count["value"]


def _table(title, row, row_values, columns, value_at) -> dict:
    def cell(r, c):
        try:
            return value_at(r, c)
        except AssumptionError:
            return None

    return {"title": title, "row": row, "rows": row_values, "columns": columns,
            "cells": [[cell(r, c) for c in columns] for r in row_values]}  # fmt: skip


def value_company(
    conn: sqlite3.Connection, company_id: int, changes: Changes | None = None
) -> dict | None:
    company = conn.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
    if company is None:
        return None
    return value_books(Books(conn, company), changes or Changes())


def value_books(books: Books, changes: Changes) -> dict:
    suggested, reason = choose_type(books)
    kind = changes.type or suggested
    result = {
        "type": kind, "type_reason": reason, "suggested_type": suggested,
        "types": [{"id": k, "label": v} for k, v in TYPES.items()],
        "currency": books.currency, "price": books.price, "market_cap": books.market_cap,
        "problem": None, "warnings": list(books.years["warnings"]),
    }  # fmt: skip
    equity_only = kind == FINANCIAL
    if equity_only:
        basis = [books.held("equity"), books.recent("net_income")]
        needed, what = basis[0], "shareholders' equity"
    else:
        basis = [books.recent(x) for x in ("revenue", "operating_income", "free_cash_flow")]
        needed, what = basis[0] and basis[1], "revenue and profit"
    if not needed or (needed and basis[0]["value"] <= 0):
        return {**result, "problem": f"Valuing this company needs {what} above zero, and the "
                                     "SEC's data does not give that."}  # fmt: skip

    scale = _Scale(books, changes, equity_only)
    rate = RATE if changes.discount_rate is None else changes.discount_rate
    final = TERMINAL_GROWTH if changes.terminal_growth is None else changes.terminal_growth
    if final >= rate:
        raise AssumptionError("Growth after year 10 must be lower than the discount rate.")
    build = _equity_model if equity_only else _cash_model
    model = build(books, changes, kind, basis, rate, final)

    def view(whole: float, terminal_share: float | None) -> dict:
        """One result, taken as far towards a value per share as the data allows."""
        equity = None if scale.missing else whole + scale.net
        share = None if equity is None or scale.per_share is None else equity * scale.per_share
        above = share > books.price["close"] if share is not None and books.price else None
        return {"business": None if equity_only else whole, "equity": equity, "share": share,
                "above_price": above, "terminal_share": terminal_share}  # fmt: skip

    def best(whole: float) -> float:
        """The most useful single number for a sensitivity table."""
        shown = view(whole, None)
        return next(v for v in (shown["share"], shown["equity"], shown["business"], whole)
                    if v is not None)  # fmt: skip

    unit = "business" if scale.missing else "equity" if scale.per_share is None else "share"
    rates = [round(rate + s, 6) for s in (-SPREAD, 0, SPREAD)]
    cells = {}
    for name in SCENARIOS:
        row = []
        for r in rates:
            try:
                row.append(view(*model["run"](name, r, final)[:2]))
            except AssumptionError:
                row.append(None)
        cells[name] = row
    shown = model["run"]("base", rate, final)
    steps = [round(rate + s, 6) for s in (-0.02, -0.01, 0, 0.01, 0.02)]
    tables = [
        _table(f"{title} against the discount rate", key, values, steps,
               lambda v, r, key=key: best(model["run"]("base", r, final, **{key: v})[0]))
        for title, key, values in model["vary"]
    ] + [
        _table("Growth after year 10 against the discount rate", "terminal_growth",
               [round(final + s, 6) for s in (-0.01, -0.005, 0, 0.005, 0.01)], steps,
               lambda g, r: best(model["run"]("base", r, g)[0]))
    ]  # fmt: skip
    warnings = [*result["warnings"], *scale.missing, *scale.share_missing, *scale.notes,
                *model["notes"]]  # fmt: skip
    if not equity_only and not scale.missing and shown[0] > 0 > shown[0] + scale.net:
        warnings.append(
            "In the base case the debt is larger than the value of the business. With this much "
            "borrowing, small changes swing the owners' part a lot."
        )
    if shown[1] is not None and shown[1] > 1:
        warnings.append("All of the base case comes from after year 10, because the first ten "
                        "years together use up cash. Nobody can check that part.")  # fmt: skip
    elif shown[1] is not None and shown[1] > 0.75:
        warnings.append(f"About {shown[1] * 100:.0f}% of the base case comes from after year 10, "
                        "the part nobody can check.")  # fmt: skip
    code = books.company["sic_code"] or ""
    if code.isdigit() and PROPERTY_CODES[0] <= int(code) <= PROPERTY_CODES[1] and not equity_only:
        warnings.append(
            "Property companies are usually judged on a cash measure that adds back depreciation "
            "of buildings. Almanac does not calculate it, so treat this result as weak."
        )
    return {
        **result,
        "method": "residual_income" if equity_only else "dcf",
        "basis": [b for b in basis if b], "bridge": scale.rows, "shares": scale.count,
        "unit": unit, "rates": rates, "scenarios": model["scenarios"],
        "shared": {"discount_rate": rate, "terminal_growth": final, **model["shared"]},
        "how": {
            "discount_rate": "An assumption, the same for every company: the yearly return you "
                             "ask for. We show two points either side. Riskier companies "
                             "deserve a higher rate.",
            "terminal_growth": "An assumption, the same for every company. No business can "
                               "outgrow the whole economy forever.",
            **model["how"],
        },
        "yours": sorted(changes.model_dump(exclude_unset=True, exclude_none=True)),
        "results": cells, "years": [asdict(y) for y in shown[2]], "sensitivities": tables,
        "reverse": _reverse(books, model, scale, rate, final, kind),
        "runway": _runway(books, scale) if kind == UNPROFITABLE else None,
        "warnings": list(dict.fromkeys(warnings)),
    }  # fmt: skip


def _pick(changes: Changes, name: str, key: str, start: float) -> float:
    chosen = getattr(getattr(changes, name), key)
    return start if chosen is None else chosen


def _cash_model(books: Books, changes: Changes, kind: str, basis, rate, final) -> dict:
    revenue = basis[0]["value"]
    start_margin = basis[1]["value"] / revenue
    growth, growth_how = _growth_cases(books, revenue)
    margin, margin_how = _margin_cases(books, kind)
    tax, tax_how = _tax(books)
    if changes.tax_rate is not None:
        tax = changes.tax_rate
    reinvest, reinvest_how, notes = _reinvestment(books, tax, kind)
    if changes.reinvestment is not None:
        reinvest = changes.reinvestment
    final_reinvest = max(0.0, min(
        reinvest, _pick(changes, "base", "margin", margin["base"]) * (1 - tax) * final / rate
    ))  # fmt: skip
    if changes.final_reinvestment is not None:
        final_reinvest = changes.final_reinvestment
    if reinvest < 0.01:
        notes.append("Growth is assumed to need almost no new money. Few businesses manage that "
                     "for long, so the value may be too high.")  # fmt: skip
    scenarios = {
        n: {"growth": _pick(changes, n, "growth", growth[n]),
            "margin": _pick(changes, n, "margin", margin[n])}
        for n in SCENARIOS
    }  # fmt: skip

    def run(name, r, g, **swap):
        a = {**scenarios[name], **swap}
        case = CashFlowCase(revenue, a["growth"], a["margin"], start_margin, tax,
                            reinvest, final_reinvest, r, g)  # fmt: skip
        value = discounted_cash_flow(case)
        return value.enterprise_value, value.terminal_share, value.years

    base = scenarios["base"]
    step = max(0.01, round(abs(base["margin"]) / 8, 2))
    if basis[1]["method"] and "no operating income" in basis[1]["method"]:
        notes.append("Operating income is not in the SEC's data, so income before tax plus any "
                     "reported interest stands in for it.")  # fmt: skip
    return {
        "run": run, "scenarios": scenarios, "notes": notes,
        "shared": {"tax_rate": tax, "reinvestment": reinvest,
                   "final_reinvestment": final_reinvest, "start_margin": start_margin},
        "how": {"growth": growth_how, "margin": margin_how, "tax_rate": tax_how,
                "reinvestment": reinvest_how,
                "final_reinvestment": "What the final growth needs if new money earns just the "
                                      "discount rate, or the figure for years 1 to 5 if that is "
                                      "lower."},
        "vary": [
            ("Sales growth", "growth", [round(base["growth"] + s, 6)
                                        for s in (-0.05, -0.025, 0, 0.025, 0.05)]),
            ("Operating margin", "margin", [round(base["margin"] + step * s, 6)
                                            for s in (-2, -1, 0, 1, 2)]),
        ],
    }  # fmt: skip


def _equity_model(books: Books, changes: Changes, kind: str, basis, rate, final) -> dict:
    book, notes = basis[0]["value"], []
    preferred = books.held("preferred_stock")
    if preferred and preferred["value"]:
        book -= preferred["value"]
        notes.append("Preferred stock is taken out of equity, because it does not belong to "
                     "ordinary shareholders.")  # fmt: skip
    first, last, how = _equity_cases(books, rate)
    payout, payout_how = _payout(books)
    if changes.payout is not None:
        payout = changes.payout
    scenarios = {
        n: {"roe": _pick(changes, n, "roe", first[n]),
            "final_roe": _pick(changes, n, "final_roe", last[n])}
        for n in SCENARIOS
    }  # fmt: skip

    def run(name, r, g, **swap):
        a = {**scenarios[name], **swap}
        value = residual_income(EquityCase(book, a["roe"], a["final_roe"], payout, r, g))
        return value.equity_value, value.terminal_share, value.years

    base, steps = scenarios["base"], (-0.04, -0.02, 0, 0.02, 0.04)
    return {
        "run": run, "scenarios": scenarios, "notes": notes,
        "shared": {"payout": payout, "book": book},
        "how": {"roe": how, "final_roe": how, "payout": payout_how},
        "vary": [
            ("Return on equity, years 1 to 5", "roe", [round(base["roe"] + s, 6) for s in steps]),
            ("Return on equity from year 10", "final_roe",
             [round(base["final_roe"] + s, 6) for s in steps]),
        ],
    }  # fmt: skip


def _reverse(books: Books, model: dict, scale: _Scale, rate: float, final: float, kind: str):
    """What the company would have to achieve to justify the last closing price."""
    if not books.price:
        return {"missing": "Prices have not been downloaded."}
    if scale.missing or scale.per_share is None:
        return {"missing": " ".join([*scale.missing, *scale.share_missing])}
    target = books.price["close"] / scale.per_share - scale.net
    run = model["run"]
    if kind == FINANCIAL:

        def implied(r, _):
            return solve(lambda x: run("base", r, final, roe=x, final_roe=x)[0], target, 0.0, 1.0)

        key, levels = "roe", [None]
        past = [{"label": f"Average over {len(books.returns(n))} years",
                 "value": mean(books.returns(n))}
                for n in (3, 5, 10) if len(books.returns(n)) == n]  # fmt: skip
    else:

        def implied(r, margin):
            return solve(lambda x: run("base", r, final, growth=x, margin=margin)[0],
                         target, LOWEST_GROWTH, HIGHEST_GROWTH)  # fmt: skip

        key = "growth"
        levels = [model["scenarios"][n]["margin"] for n in SCENARIOS]
        past = [{"label": f"Last {n} years" if n > 1 else "Latest year", "value": g}
                for n in (1, 3, 5, 10) if (g := books.growth(n)) is not None]  # fmt: skip
    rates = [round(rate + s, 6) for s in (-SPREAD, 0, SPREAD)]

    def safe(r, level):
        return implied(r, level) if r > final else None

    middle = levels[len(levels) // 2]
    value = safe(rate, middle)
    revenue = None
    if value is not None and kind != FINANCIAL:
        revenue = run("base", rate, final, growth=value, margin=middle)[2][-1].revenue

    def return_at_price(name):
        """The discount rate at which this case is worth exactly today's price."""
        found = solve(lambda x: run(name, -x, final)[0], target, -0.40, -(final + 0.005))
        return None if found is None else -found

    return {
        "returns": {n: return_at_price(n) for n in SCENARIOS},
        "missing": None, "solved_for": key, "value": value, "revenue_in_ten_years": revenue,
        "past": past, "margins": None if kind == FINANCIAL else levels, "rates": rates,
        "cells": [[safe(r, level) for r in rates] for level in levels],
    }  # fmt: skip


def _runway(books: Books, scale: _Scale) -> dict:
    """Years until the cash runs out if it keeps being spent at the same pace."""
    flow = books.recent("free_cash_flow")
    money = sum(r["value"] for r in scale.rows if r["sign"] > 0)
    if not flow or not money:
        return {"years": None, "reason": "Cash or free cash flow is not in the SEC's data."}
    if flow["value"] >= 0:
        return {"years": None, "reason": "It is not using up cash at the moment."}
    return {"years": money / -flow["value"], "reason": None, "cash": money, "burn": -flow["value"],
            "period": flow["period"]}  # fmt: skip


# --- the calculator on the Tools page ---


class CalculatorInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    revenue: float = Field(gt=0, le=1e15)
    growth: Growth
    start_margin: Share
    margin: Share
    tax_rate: float = Field(ge=0, le=0.6)
    reinvestment: Share
    final_reinvestment: Share
    discount_rate: float = Field(ge=0.03, le=0.40)
    terminal_growth: float = Field(ge=-0.05, le=0.10)
    debt: Amount
    cash: Amount
    shares: float = Field(gt=0, le=1e13)
    price: float | None = Field(default=None, gt=0, le=1e7)


def calculate(given: CalculatorInput) -> dict:
    """The same math as the Valuation tab, on numbers the user typed."""

    def run(growth: float, rate: float):
        return discounted_cash_flow(CashFlowCase(
            given.revenue, growth, given.margin, given.start_margin, given.tax_rate,
            given.reinvestment, given.final_reinvestment, rate, given.terminal_growth,
        ))  # fmt: skip

    def share(growth: float, rate: float) -> float:
        return (run(growth, rate).enterprise_value - given.debt + given.cash) / given.shares

    value = run(given.growth, given.discount_rate)
    implied = None
    if given.price is not None:
        implied = solve(lambda g: share(g, given.discount_rate), given.price,
                        LOWEST_GROWTH, HIGHEST_GROWTH)  # fmt: skip
    return {
        "business": value.enterprise_value,
        "equity": value.enterprise_value - given.debt + given.cash,
        "share": share(given.growth, given.discount_rate),
        "terminal_share": value.terminal_share, "years": [asdict(y) for y in value.years],
        "implied_growth": implied,
        "sensitivity": _table(
            "Sales growth against the discount rate", "growth",
            [round(given.growth + s, 6) for s in (-0.05, -0.025, 0, 0.025, 0.05)],
            [round(given.discount_rate + s, 6) for s in (-0.02, -0.01, 0, 0.01, 0.02)], share),
    }  # fmt: skip
