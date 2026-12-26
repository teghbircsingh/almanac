"""Today's price against profit, sales, cash and equity, next to the company's own past.

Each past year uses only what was published by then: the figures as they stood on the day the
annual report came out, and the next trading day's close. Later corrections are left out.
"""

import sqlite3
from bisect import bisect_right
from statistics import median, quantiles

from ..companies import price_history
from ..fundamentals.metrics import is_financial
from ..fundamentals.statements import statements
from .company import Books, days_between, operating_profit, value_of

MOST_YEARS = 10
LATEST_REPORT_DAYS = 200
FEWEST_YEARS = 4  # below this, a "usual range" would mean little

EARNINGS, SALES, CASH = "price_to_earnings", "price_to_sales", "price_to_free_cash_flow"
BOOK, TANGIBLE = "price_to_book", "price_to_tangible_book"
EV_PROFIT = "enterprise_value_to_operating_income"
NAMES = {
    EARNINGS: "net income", SALES: "revenue", CASH: "free cash flow", BOOK: "equity",
    TANGIBLE: "tangible equity", EV_PROFIT: "operating income",
}  # fmt: skip
FOR_BANKS = (EARNINGS, BOOK, TANGIBLE)
FOR_OTHERS = (EARNINGS, SALES, CASH, EV_PROFIT, BOOK)


def common(equity: float | None, preferred: float | None) -> float | None:
    """Equity that belongs to ordinary shareholders."""
    return None if equity is None else equity - (preferred or 0)


def tangible(equity, goodwill, intangibles) -> float | None:
    return None if None in (equity, goodwill, intangibles) else equity - goodwill - intangibles


def _divide(price: float, by: float | None, name: str) -> tuple[float | None, str | None]:
    if by is None:
        return None, f"No usable figure for {NAMES[name]} in the SEC's data."
    if by <= 0:
        return None, f"The figure for {NAMES[name]} is zero or negative."
    return price / by, None


def _publication_days(conn: sqlite3.Connection, company_id: int) -> dict[str, str]:
    """Year end -> the day its figures first came out."""
    return dict(conn.execute(
        "SELECT facts.period_end, min(filed_on) FROM facts JOIN filings ON filings.id = filing_id "
        "WHERE facts.company_id = ? AND form LIKE '10-K%' AND period_start != '' "
        "GROUP BY facts.period_end", (company_id,),
    ).fetchall())  # fmt: skip


def _all(ids, cap, *, net_income, revenue, cash_flow, equity, intact, profit, debt, cash):
    by = {EARNINGS: net_income, SALES: revenue, CASH: cash_flow, BOOK: equity, TANGIBLE: intact}
    found = {}
    for name in ids:
        if name != EV_PROFIT:
            found[name] = _divide(cap, by[name], name)
        elif debt is None or cash is None:
            found[name] = None, "Total debt or cash is not in the SEC's data."
        else:
            found[name] = _divide(cap + debt - cash, profit, name)
    return found


def _past(conn, books: Books, ids, days) -> list[dict]:
    published, rows = _publication_days(conn, books.company["id"]), []
    next_shares = None  # the year after, since years run newest first
    calendar = [d[0] for d in days]
    for year in books.annual[:MOST_YEARS]:
        filed = published.get(year["end"])
        if not filed or (at := bisect_right(calendar, filed)) >= len(days):
            continue
        if days_between(filed, year["end"]) > LATEST_REPORT_DAYS:
            continue  # a first report also covers years before the shares were listed
        day, close = days[at][0], days[at][1]
        if days_between(day, filed) > 10:
            continue  # our prices start later than this report
        then = statements(conn, books.company["id"], as_of=day)["periods"]
        known = next((p for p in then if p["end"] == year["end"]), None)
        shares = known and value_of(known, "shares_diluted")
        if not shares:
            continue
        f = {x: value_of(known, x) for x in (
            "net_income", "revenue", "free_cash_flow", "equity", "goodwill", "intangibles",
            "total_debt", "cash", "preferred_stock")}  # fmt: skip
        f["equity"] = common(f["equity"], f["preferred_stock"])
        found = _all(
            ids, close * shares, net_income=f["net_income"], revenue=f["revenue"],
            cash_flow=f["free_cash_flow"], equity=f["equity"],
            intact=tangible(f["equity"], f["goodwill"], f["intangibles"]),
            profit=operating_profit(known), debt=f["total_debt"], cash=f["cash"],
        )  # fmt: skip
        restated = value_of(year, "shares_diluted")
        if next_shares and restated and next_shares > 1.5 * restated:
            why = "The share count jumped soon after, so that year's average is misleading."
            found = {name: (None, why) for name in ids}
        next_shares = restated
        rows.append({"end": year["end"], "filed_on": filed, "day": day, "close": close,
                     "multiples": found})  # fmt: skip
    return rows


def multiples(conn: sqlite3.Connection, company_id: int, books: Books | None = None) -> dict | None:
    company = conn.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
    if company is None:
        return None
    books = books or Books(conn, company)
    cap = books.market_cap
    if cap["value"] is None:
        return {"missing": cap["missing"], "rows": [], "price": books.price}
    ids = FOR_BANKS if is_financial(company["sic_code"]) else FOR_OTHERS

    def recent(line):
        return (found := books.recent(line)) and found["value"]

    def held(line):
        return (found := books.latest(line)) and found["value"]

    equity = common(held("equity"), held("preferred_stock"))
    now = _all(
        ids, cap["value"], net_income=recent("net_income"), revenue=recent("revenue"),
        cash_flow=recent("free_cash_flow"), equity=equity,
        intact=tangible(equity, held("goodwill"), held("intangibles")),
        profit=recent("operating_income"), debt=held("total_debt"), cash=held("cash"),
    )  # fmt: skip
    past = _past(conn, books, ids, price_history(conn, company_id)["days"])
    rows = []
    for name in ids:
        history = [{"end": y["end"], "day": y["day"], "close": y["close"],
                    "value": y["multiples"][name][0], "missing": y["multiples"][name][1]}
                   for y in past]  # fmt: skip
        usable = [h["value"] for h in history if h["value"] is not None]
        value, missing = now[name]
        usual = None
        if len(usable) >= FEWEST_YEARS:
            low, _, high = quantiles(usable, n=4, method="inclusive")
            usual = {"low": low, "middle": median(usable), "high": high, "years": len(usable)}
        # Price if the multiple went back to its usual range and the business stood still.
        prices = None
        if usual and value and name != EV_PROFIT:
            prices = {k: books.price["close"] * usual[k] / value for k in ("low", "middle", "high")}
        rows.append({"id": name, "value": value, "missing": missing, "usual": usual,
                     "prices": prices, "history": history})  # fmt: skip
    newest = books.recent("revenue") or books.recent("net_income")
    return {
        "missing": None, "rows": rows, "price": books.price,
        "period": newest and newest["period"], "filed_on": newest and newest["filed_on"],
        "url": newest and newest["url"],
    }  # fmt: skip
