"""Warnings about figures that can look better than they are.

Each rule needs the company's own stored figures to trigger it, says which figures did, and says
what to check next. A missing figure never triggers one. The cut-offs are simple and are listed
here, and in the help text, so they can be argued with.
"""

import sqlite3
from statistics import mean

from .companies import price_history
from .fundamentals.metrics import is_financial
from .research import money, percent, source
from .valuation.company import CYCLICAL_CODES, Books, days_between, operating_profit, value_of
from .valuation.multiples import BOOK, EARNINGS, multiples

HIGH_GROWTH, BOUGHT_GROWTH, GOODWILL_JUMP = 0.15, 0.10, 0.10
HIGH_YIELD, PRICE_FALL = 0.04, -0.20
HIGH_ROE, THIN_EQUITY = 0.20, 0.25
LOW_BOOK, WEAK_ROE = 1.0, 0.05
CASH_JUMP, CASH_AGAINST_PROFIT = 0.40, 3
LOW_DEBT, PROFIT_FALL = 0.10, -0.20
MUCH_CASH = 0.15
PEAK, PEAK_YEARS = 1.3, 4


def _is_cyclical(sic_code: str | None) -> bool:
    code = int(sic_code) if sic_code and sic_code.isdigit() else 0
    return any(low <= code <= high for low, high, _ in CYCLICAL_CODES)


def _growth(now: float | None, before: float | None) -> float | None:
    """Only between two positive figures; anything else has no meaningful percentage."""
    return None if now is None or before is None or before <= 0 else now / before - 1


def _price_change(days: list[list]) -> float | None:
    """Split-adjusted, over about a year."""
    if not days:
        return None
    then = [d for d in days if 350 <= days_between(days[-1][0], d[0]) <= 380]
    return days[-1][2] / then[-1][2] - 1 if then else None


def metric_warnings(conn: sqlite3.Connection, company_id: int) -> list[dict] | None:
    company = conn.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
    if company is None:
        return None
    books = Books(conn, company)
    if not books.annual:
        return []
    now = books.annual[0]
    before = next((p for p in books.annual[1:2]
                   if 350 <= days_between(now["end"], p["end"]) <= 380), None)  # fmt: skip
    financial, currency = is_financial(company["sic_code"]), books.currency
    found: list[dict] = []

    def get(line: str, period: dict | None = now) -> float | None:
        return value_of(period, line) if period else None

    def warn(name: str, title: str, because: str, check: str, *lines: str) -> None:
        sources = source(now, *lines) + (source(before, *lines) if before else [])
        found.append({"id": name, "title": title, "because": because, "check": check,
                      "sources": sources})  # fmt: skip

    revenue, profit = get("revenue"), get("net_income")
    operating = operating_profit(now)
    was_operating = operating_profit(before) if before else None
    cash_flow, assets, equity = get("free_cash_flow"), get("total_assets"), get("equity")
    debt, cash = get("total_debt"), get("cash")
    sales_growth = _growth(revenue, get("revenue", before))
    operating_growth = _growth(operating, was_operating)
    profit_growth = _growth(profit, get("net_income", before))

    returns = None
    if profit is not None and equity and equity > 0:
        opening = get("equity", before)
        returns = profit / ((equity + opening) / 2 if opening and opening > 0 else equity)

    margins = []
    for period in books.annual[:5]:
        earned, sold = operating_profit(period), get("revenue", period)
        if earned is not None and sold and sold > 0:
            margins.append(earned / sold)
    at_peak = (
        not financial and len(margins) >= PEAK_YEARS and margins[0] == max(margins)
        and margins[0] > PEAK * mean(margins) > 0
    )  # fmt: skip

    ratios = {r["id"]: r for r in (multiples(conn, company_id, books) or {}).get("rows", [])}
    pe, book = ratios.get(EARNINGS), ratios.get(BOOK)
    if pe and pe["value"] and pe["usual"] and pe["value"] < pe["usual"]["low"]:
        falling = profit_growth is not None and profit_growth < 0
        if falling or at_peak:
            why = (f"net income fell {percent(-profit_growth)} in the latest year" if falling
                   else "the profit margin is far above its own average")  # fmt: skip
            warn("warn_low_pe", "The price looks low against earnings",
                 f"Price to earnings is {pe['value']:.1f}, below its usual range of "
                 f"{pe['usual']['low']:.1f} to {pe['usual']['high']:.1f}, while {why}.",
                 "Would the price still look low if profit went back to an average year?",
                 "net_income")  # fmt: skip

    if at_peak and _is_cyclical(company["sic_code"]):
        warn("warn_peak", "Profit may be near a peak",
             f"The operating margin was {percent(margins[0])}, the highest of the last "
             f"{len(margins)} years, against an average of {percent(mean(margins))}. This "
             "industry's profit swings with demand.",
             "Look at margins in the last weak year, and at the bear case under Valuation.",
             "operating_income", "revenue")  # fmt: skip

    if not financial and sales_growth is not None and sales_growth > HIGH_GROWTH:
        reasons = []
        if None not in (operating, was_operating) and operating < was_operating:
            reasons.append(f"operating income went from {money(was_operating, currency)} to "
                           f"{money(operating, currency)}")  # fmt: skip
        if cash_flow is not None and cash_flow < 0:
            reasons.append(f"free cash flow was {money(cash_flow, currency)}")
        if reasons:
            warn("warn_growth", "Growth is costing money",
                 f"Revenue grew {percent(sales_growth)}, but {' and '.join(reasons)}.",
                 "What is the extra spending for, and when does the company expect it to pay off?",
                 "revenue", "operating_income", "free_cash_flow")  # fmt: skip

    goodwill, was_goodwill = get("goodwill"), get("goodwill", before)
    if sales_growth is not None and sales_growth > BOUGHT_GROWTH and goodwill is not None \
            and was_goodwill is not None:  # fmt: skip
        added = goodwill - was_goodwill
        if added > GOODWILL_JUMP * get("revenue", before):
            warn("warn_bought_growth", "Some growth may have been bought",
                 f"Revenue grew {percent(sales_growth)} in a year when goodwill rose by "
                 f"{money(added, currency)}, which often means it bought another business.",
                 "Find “organic” growth or the acquisition note in the annual report.",
                 "revenue", "goodwill")  # fmt: skip

    paid, worth = get("dividends_paid"), books.market_cap["value"]
    if paid and worth and paid / worth > HIGH_YIELD:
        moved = _price_change(price_history(conn, company_id)["days"])
        reasons = []
        if cash_flow is not None and paid > cash_flow and not financial:
            reasons.append(f"the dividend cost {money(paid, currency)}, more than free cash flow "
                           f"of {money(cash_flow, currency)}")  # fmt: skip
        if moved is not None and moved < PRICE_FALL:
            reasons.append(f"the share price fell {percent(-moved)} in a year")
        if reasons:
            warn("warn_dividend", "The dividend yield is high for a reason",
                 f"Dividends were {percent(paid / worth)} of market value, and "
                 f"{' and '.join(reasons)}.",
                 "Can the company keep paying this from its own cash?",
                 "dividends_paid", "free_cash_flow")  # fmt: skip

    if (
        not financial
        and returns
        and returns > HIGH_ROE
        and assets
        and equity / assets < THIN_EQUITY
    ):
        warn("warn_roe", "Return on equity is lifted by thin equity",
             f"Return on equity was {percent(returns)}, but equity was only "
             f"{percent(equity / assets)} of assets.",
             "Compare debt, buybacks and operating margin with similar companies.",
             "net_income", "equity", "total_assets")  # fmt: skip

    if book and book["value"] and book["value"] < LOW_BOOK and returns is not None \
            and returns < WEAK_ROE:  # fmt: skip
        earned = ("the company made a loss" if profit < 0
                  else f"it earned only {percent(returns)} on that equity")  # fmt: skip
        warn("warn_book", "The price is below book value",
             f"The shares cost {book['value']:.2f} times equity, and {earned}.",
             "Could some assets be worth less than the accounts say?",
             "equity", "net_income")  # fmt: skip

    cash_growth = _growth(cash_flow, get("free_cash_flow", before))
    jumped = None not in (cash_growth, profit_growth) and (
        cash_growth > max(CASH_JUMP, CASH_AGAINST_PROFIT * profit_growth)
    )
    if not financial and jumped:
        did = (f"rose {percent(profit_growth)}" if profit_growth >= 0
               else f"fell {percent(-profit_growth)}")  # fmt: skip
        warn("warn_cash_flow", "Free cash flow jumped more than profit",
             f"Free cash flow went from {money(get('free_cash_flow', before), currency)} to "
             f"{money(cash_flow, currency)} while net income {did}.",
             "Check the cash flow statement for changes in receivables, payables and building "
             "projects.",
             "free_cash_flow", "net_income")  # fmt: skip

    if not financial and debt is not None and assets and debt / assets < LOW_DEBT:
        reasons = []
        if sales_growth is not None and sales_growth < 0:
            reasons.append(f"revenue fell {percent(-sales_growth)}")
        if operating_growth is not None and operating_growth < PROFIT_FALL:
            reasons.append(f"operating income went from {money(was_operating, currency)} to "
                           f"{money(operating, currency)}")  # fmt: skip
        if reasons:
            warn("warn_low_debt", "Little debt, but the business is weaker",
                 f"Debt is only {percent(debt / assets)} of assets, but {' and '.join(reasons)}.",
                 "What is shrinking, and does the company say why?",
                 "total_debt", "revenue", "operating_income")  # fmt: skip

    if not financial and cash is not None and assets and cash / assets > MUCH_CASH:
        reasons = []
        if debt is not None and debt > cash:
            reasons.append(f"it owes {money(debt, currency)}")
        if cash_flow is not None and cash_flow < 0:
            reasons.append(f"free cash flow was {money(cash_flow, currency)}")
        if reasons:
            warn("warn_cash", "The cash is not all spare",
                 f"The company holds {money(cash, currency)} of cash, but "
                 f"{' and '.join(reasons)}.",
                 "When is the debt due, and how many years of spending would the cash cover?",
                 "cash", "total_debt", "free_cash_flow")  # fmt: skip
    return found
