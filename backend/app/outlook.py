"""A long-term and a short-term rating for each company, set by fixed rules. No AI.

Long term asks two questions: is it a good business, and is the price reasonable? Short term
counts three signs. The cut-offs are judgment, listed here so they can be argued with. A figure we
do not have is "unknown": it never counts for or against, and too many of them means no rating.

Change RULES whenever a rule changes, so the saved record shows which rules gave each rating.
"""

import json
import sqlite3
from datetime import date
from statistics import mean, stdev

from .companies import main_security
from .fundamentals.metrics import is_financial
from .outlook_test_results import TESTED  # noqa: F401
from .research import PRICE_SOURCE, cash_conversion, money, percent, source
from .valuation.company import (
    FINANCIAL,
    Books,
    Changes,
    days_between,
    operating_profit,
    value_books,
    value_of,
)
from .valuation.multiples import EARNINGS, multiples

RULES = "1"
MIN_GROWTH, MIN_MARGIN, MARGIN_SLIP = 0.03, 0.10, 0.02
MIN_RETURN, RETURN_SLIP = 0.10, 0.03
MIN_CASH, MAX_DILUTION, MIN_COVER = 0.70, 0.02, 5
FEWEST_CHECKS, STRONG, WEAK = 4, 4, 2
OLDEST_REPORT_DAYS, OLDEST_QUARTER_DAYS, OLD_PRICE_DAYS = 500, 200, 14
YEAR_OF_DAYS, MONTH_OF_DAYS, LONG_AVERAGE, SWING_DAYS = 252, 21, 200, 60

BUY, HOLD, SELL = "buy", "hold", "sell"
NONE = "insufficient"
# (business, price) -> rating, which way it leans
RATINGS = {
    ("strong", "low"): ("long_term_investment", BUY),
    ("strong", "fair"): ("research_priority", HOLD),
    ("strong", "high"): ("watchlist", HOLD),
    ("mixed", "low"): ("research_priority", HOLD),
    ("mixed", "fair"): ("no_action", HOLD),
    ("mixed", "high"): ("avoid", SELL),
    ("weak", "low"): ("no_action", HOLD),
    ("weak", "fair"): ("avoid", SELL),
    ("weak", "high"): ("avoid", SELL),
}
LABELS = {
    "long_term_investment": "Potential long-term investment",
    "research_priority": "Research priority",
    "watchlist": "Watchlist: good business, high price",
    "no_action": "No action",
    "avoid": "Avoid for now",
    NONE: "Insufficient evidence",
    "favorable": "Favorable", "mixed": "Mixed", "unfavorable": "Unfavorable",
}  # fmt: skip


def _check(name: str, title: str, rule: str, passed: bool | None, found: str, sources=()) -> dict:
    return {"id": name, "title": title, "rule": rule, "passed": passed, "found": found,
            "sources": list(sources)}  # fmt: skip


def _growth(books: Books) -> dict:
    rule = f"Sales grew more than {percent(MIN_GROWTH)} a year over three years"
    grew = books.growth(3)
    if grew is None:
        return _check("growth", "Growth", rule, None, "Three years of sales are not in the data.")
    return _check("growth", "Growth", rule, grew > MIN_GROWTH,
                  f"Sales {'grew' if grew >= 0 else 'shrank'} {percent(abs(grew))} a year.",
                  source(books.annual[0], "revenue"))  # fmt: skip


def _dilution(books: Books) -> dict:
    rule = f"The share count grew less than {percent(MAX_DILUTION)} a year over three years"
    counts = [value_of(p, "shares_diluted") for p in books.annual[:4]]
    if len(counts) < 4 or not all(counts):
        return _check("dilution", "Share count", rule, None,
                      "Three years of share counts are not in the data.")  # fmt: skip
    yearly = (counts[0] / counts[3]) ** (1 / 3) - 1
    did = "did not change" if abs(yearly) < 0.0005 else (
        f"{'grew' if yearly > 0 else 'shrank'} {percent(abs(yearly))} a year")  # fmt: skip
    return _check("dilution", "Share count", rule, yearly < MAX_DILUTION,
                  f"It {did}.", source(books.annual[0], "shares_diluted"))  # fmt: skip


def _ordinary_checks(books: Books) -> list[dict]:
    year, currency = books.annual[0], books.currency
    margins = books.margins(5)
    rule = (f"Operating margin averaged at least {percent(MIN_MARGIN)} over up to five years, and "
            f"the latest is not over {MARGIN_SLIP * 100:.0f} points lower")  # fmt: skip
    if len(margins) < 3:
        profit = _check(
            "profit", "Profit", rule, None, "Three years of profit are not in the data."
        )
    else:
        usual = mean(margins)
        profit = _check(
            "profit", "Profit", rule, usual >= MIN_MARGIN and margins[0] >= usual - MARGIN_SLIP,
            f"It averaged {percent(usual)}. The latest year was {percent(margins[0])}.",
            source(year, "operating_income", "revenue"),
        )  # fmt: skip

    rule = f"At least ${MIN_CASH:.2f} of free cash for each $1 of profit, over up to five years"
    ratio = cash_conversion(books)
    kept = [value_of(p, "net_income") for p in books.annual[:5]]
    kept = [x for x in kept if x is not None]
    if ratio:
        cash = _check("cash", "Real cash", rule, ratio[0] >= MIN_CASH,
                      f"{_dollars(ratio[0])} of free cash came with each $1 of profit.",
                      source(year, "free_cash_flow", "net_income"))  # fmt: skip
    elif len(kept) >= 3 and sum(kept) <= 0:
        cash = _check("cash", "Real cash", rule, False,
                      f"It lost money overall in the last {len(kept)} years.",
                      source(year, "net_income"))  # fmt: skip
    else:
        cash = _check("cash", "Real cash", rule, None, "The cash flow figures are not in the data.")

    rule = f"More cash than debt, or operating profit covers interest {MIN_COVER} times"
    debt, held = books.latest("total_debt"), books.held("cash")
    interest, earned = value_of(year, "interest_expense"), operating_profit(year)
    if debt and held and held["value"] >= debt["value"]:
        owed = _check("debt", "Debt", rule, True,
                      f"Cash of {money(held['value'], currency)} is more than debt of "
                      f"{money(debt['value'], currency)}.",
                      source(books.balance, "cash", "total_debt"))  # fmt: skip
    elif interest and interest > 0 and earned is not None:
        times = earned / interest
        owed = _check("debt", "Debt", rule, times >= MIN_COVER,
                      f"Operating profit was {times:,.1f} times interest.".replace("-", "−"),
                      source(year, "operating_income", "interest_expense"))  # fmt: skip
    else:
        owed = _check("debt", "Debt", rule, None,
                      "Debt or interest is missing, which does not mean none.")  # fmt: skip
    return [_growth(books), profit, cash, _dilution(books), owed]


def _bank_checks(books: Books) -> list[dict]:
    """Margins, free cash flow and debt say little about a bank, so three checks differ."""
    year, returns = books.annual[0], books.returns(5)
    rule = (f"Return on equity averaged at least {percent(MIN_RETURN)} over up to five years, and "
            f"the latest is not over {RETURN_SLIP * 100:.0f} points lower")  # fmt: skip
    if len(returns) < 3:
        profit = _check(
            "profit", "Profit", rule, None, "Three years of returns are not in the data."
        )
    else:
        usual = mean(returns)
        profit = _check(
            "profit", "Profit", rule, usual >= MIN_RETURN and returns[0] >= usual - RETURN_SLIP,
            f"It averaged {percent(usual)}. The latest year was {percent(returns[0])}.",
            source(year, "net_income", "equity"),
        )  # fmt: skip
    rule = "It made a profit in every one of the last five years"
    kept = [value_of(p, "net_income") for p in books.annual[:5]]
    if len(kept) < 5 or None in kept:
        steady = _check(
            "steady", "Steadiness", rule, None, "Five years of profit are not in the data."
        )
    else:
        losses = sum(x <= 0 for x in kept)
        steady = _check("steady", "Steadiness", rule, losses == 0,
                        f"It lost money in {losses} of the last five years." if losses
                        else "It did in each.", source(year, "net_income"))  # fmt: skip
    rule = "Equity per share is higher than three years ago"
    books_then = [(value_of(p, "equity"), value_of(p, "shares_diluted"))
                  for p in (books.annual[0], *books.annual[3:4])]  # fmt: skip
    if len(books_then) < 2 or not all(e and s for e, s in books_then):
        worth = _check(
            "book", "Equity per share", rule, None, "Equity or shares are not in the data."
        )
    else:
        now, then = (e / s for e, s in books_then)
        worth = _check("book", "Equity per share", rule, now > then,
                       f"It went from ${then:,.2f} to ${now:,.2f} a share.",
                       source(year, "equity", "shares_diluted"))  # fmt: skip
    return [_growth(books), profit, steady, _dilution(books), worth]


def _business(checks: list[dict]) -> str | None:
    known = [c["passed"] for c in checks if c["passed"] is not None]
    if len(known) < FEWEST_CHECKS:
        return None
    passed = sum(known)
    return "strong" if passed >= STRONG else "weak" if passed <= WEAK else "mixed"


def _price(books: Books, value: dict, past: dict | None) -> dict:
    """Low, fair or high against our own cases and the company's usual price to earnings."""
    none = {"position": None, "price": books.price, "bear": None, "base": None, "bull": None,
            "lowest": None, "highest": None, "pe": None, "usual_pe": None}  # fmt: skip
    if not books.price:
        return none | {"found": "There is no share price. Add Alpaca keys, then check for updates."}
    if value.get("problem"):
        return none | {"found": value["problem"]}
    cases = {k: [cell and cell["share"] for cell in row] for k, row in value["results"].items()}
    middle = {k: row[1] for k, row in cases.items()}
    if None in middle.values():
        return none | {"found": "There is no value per share, because a figure is missing. "
                                "The Valuation tab says which one."}  # fmt: skip
    pe = next((r for r in (past or {}).get("rows", []) if r["id"] == EARNINGS), None)
    now, usual = (pe["value"], pe["usual"] and pe["usual"]["middle"]) if pe else (None, None)
    close = books.price["close"]
    above_usual = now is None or usual is None or now > usual
    position = "low" if close < middle["base"] else (
        "high" if close > middle["bull"] and above_usual else "fair")  # fmt: skip
    place = ("below our base case" if position == "low"
             else "above our bull case" if close > middle["bull"]
             else "between our base and bull cases")  # fmt: skip
    found = f"${close:,.2f} is {place}."
    if now and usual:
        found += (f" Price to earnings is {now:.1f}, {'above' if now > usual else 'not above'} "
                  f"its usual middle of {usual:.1f}.")  # fmt: skip
    every = [v for row in cases.values() for v in row if v is not None]
    return {"position": position, "price": books.price, **middle, "lowest": min(every),
            "highest": max(every), "pe": now, "usual_pe": usual, "found": found}  # fmt: skip


def _dollars(value: float) -> str:
    return f"{'−' if value < 0 else ''}${abs(value):,.2f}"


def _arguments(business: str, price: dict, checks: list[dict]) -> dict:
    good = [f"{c['title']}: {c['found']}" for c in checks if c["passed"]]
    bad = [f"{c['title']}: {c['found']}" for c in checks if c["passed"] is False]
    if price["position"] == "low":
        good.insert(0, f"Price: {price['found']}")
    elif price["position"] == "high":
        bad.insert(0, f"Price: {price['found']}")
    changes, base, bull = [], _dollars(price["base"]), _dollars(price["bull"])

    def more(count: int) -> str:
        return "one more check" if count == 1 else f"{count} more checks"

    if price["position"] != "low" and price["base"] > 0:
        changes.append(f"A price below {base}, our base case, would count as low.")
    if price["position"] == "low":
        changes.append(f"A price above {base}, our base case, would no longer "
                       "count as low.")  # fmt: skip
    elif price["position"] == "fair" and price["price"]["close"] <= price["bull"]:
        changes.append(f"A price above {bull}, our bull case, could count as high.")
    passed = sum(bool(c["passed"]) for c in checks)
    if business == "strong":
        changes.append(f"Failing {more(passed - STRONG + 1)} would "
                       "mean the business no longer counts as strong.")  # fmt: skip
    else:
        changes.append(f"Passing {more(STRONG - passed)} would "
                       "make the business count as strong.")  # fmt: skip
    lowest, highest = _dollars(price["lowest"]), _dollars(price["highest"])
    wait = (f"Our own estimates run from {lowest} to {highest} a share, depending on the "
            "assumptions. That gap shows how uncertain they are.")  # fmt: skip
    return {"for": good, "against": bad, "changes": changes, "wait": wait}


def _long_term(conn: sqlite3.Connection, books: Books, today: str) -> dict:
    result = {"rating": NONE, "lean": None, "business": None, "checks": [], "price": None,
              "missing": None, "for": [], "against": [], "changes": [], "wait": None}  # fmt: skip
    if not books.annual:
        return result | {"missing": "The SEC's data has no usable yearly statements."}
    value = value_books(books, Changes())
    bank = value["type"] == FINANCIAL
    checks = _bank_checks(books) if bank else _ordinary_checks(books)
    price = _price(books, value, multiples(conn, books.company["id"], books))
    result |= {"checks": checks, "price": price, "business": _business(checks), "bank": bank}
    if days_between(today, books.annual[0]["end"]) > OLDEST_REPORT_DAYS:
        return result | {"missing": "The latest yearly report in the data is too old."}
    if result["business"] is None:
        known = sum(c["passed"] is not None for c in checks)
        return result | {"missing": f"Only {known} of the 5 checks have data, and the rules need "
                                    f"{FEWEST_CHECKS}."}  # fmt: skip
    if price["position"] is None:
        return result | {"missing": price["found"]}
    rating, lean = RATINGS[result["business"], price["position"]]
    return result | {"rating": rating, "lean": lean} | _arguments(result["business"], price, checks)


def _quarter(books: Books, today: str) -> dict:
    line = "net_income" if is_financial(books.company["sic_code"]) else "operating_income"
    name = "net income" if line == "net_income" else "operating profit"
    rule = f"Sales and {name} were both higher than in the same quarter a year before"
    title, quarters = "Latest quarter", books.quarters["periods"]
    if not quarters or days_between(today, quarters[0]["end"]) > OLDEST_QUARTER_DAYS:
        return _check("quarter", title, rule, None, "No recent quarter is in the data.")
    now = quarters[0]
    before = next((p for p in quarters[1:]
                   if 350 <= days_between(now["end"], p["end"]) <= 380), None)  # fmt: skip

    def read(p):
        return value_of(p, line) if line == "net_income" else operating_profit(p)

    pairs = before and [(value_of(now, "revenue"), value_of(before, "revenue")),
                        (read(now), read(before))]  # fmt: skip
    if not pairs or any(None in pair for pair in pairs):
        return _check("quarter", title, rule, None, "The two quarters cannot be compared.")
    (sales, sold), (profit, earned) = pairs
    did = [f"{what} {'rose' if a > b else 'did not rise'} ({money(b, books.currency)} to "
           f"{money(a, books.currency)})"
           for what, a, b in (("Sales", sales, sold), (name, profit, earned))]  # fmt: skip
    return _check("quarter", title, rule, sales > sold and profit > earned, " and ".join(did) + ".",
                  source(now, "revenue", line))  # fmt: skip


def _short_term(books: Books, today: str) -> dict:
    closes = [d[2] for d in books.days]  # adjusted for splits
    seen = [{"label": PRICE_SOURCE, "filed_on": books.price["day"], "url": None}] if closes else []
    rule = f"The price is above its average of the last {LONG_AVERAGE} trading days"
    if len(closes) < LONG_AVERAGE:
        trend = _check("trend", "Trend", rule, None, "There are not enough days of prices.")
    else:
        gap = closes[-1] / mean(closes[-LONG_AVERAGE:]) - 1
        trend = _check("trend", "Trend", rule, gap > 0,
                       f"It is {percent(abs(gap))} {'above' if gap > 0 else 'below'}.",
                       seen)  # fmt: skip
    rule = "The price rose over the past year, leaving out the latest month"
    if len(closes) <= YEAR_OF_DAYS:
        momentum = _check("momentum", "Past year", rule, None, "There is not a year of prices.")
    else:
        moved = closes[-1 - MONTH_OF_DAYS] / closes[-1 - YEAR_OF_DAYS] - 1
        momentum = _check("momentum", "Past year", rule, moved > 0,
                          f"It {'rose' if moved > 0 else 'fell'} {percent(abs(moved))}.",
                          seen)  # fmt: skip
    checks = [trend, momentum, _quarter(books, today)]
    answers = [c["passed"] for c in checks]
    rating = (NONE if None in answers else "favorable" if all(answers)
              else "mixed" if any(answers) else "unfavorable")  # fmt: skip
    swing = None
    if len(closes) > SWING_DAYS:
        recent = closes[-SWING_DAYS - 1 :]
        moves = [b / a - 1 for a, b in zip(recent, recent[1:], strict=False)]
        swing = stdev(moves) * MONTH_OF_DAYS**0.5
    return {"rating": rating, "checks": checks, "swing": swing}


def outlook(conn: sqlite3.Connection, company_id: int, as_of: str | None = None) -> dict | None:
    """Both ratings and everything behind them. With `as_of`, as they would have been that day."""
    company = conn.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
    if company is None:
        return None
    books, today = Books(conn, company, as_of), as_of or date.today().isoformat()
    old = books.price and days_between(today, books.price["day"]) > OLD_PRICE_DAYS
    return {
        "rules": RULES, "labels": LABELS, "long": _long_term(conn, books, today),
        "short": _short_term(books, today), "price_on": books.price and books.price["day"],
        "figures_to": books.balance and books.balance["end"], "old_price": bool(old),
    }  # fmt: skip


# --- the record ---


def record(conn: sqlite3.Connection, company_id: int) -> bool:
    """Keep today's rating for good. One per price day and version of the rules."""
    found, security = outlook(conn, company_id), main_security(conn, company_id)
    if found is None or security is None or not found["price_on"]:
        return False
    long, short = found["long"], found["short"]
    kept = ("position", "bear", "base", "bull")
    body = {
        "business": long["business"],
        "price": long["price"] and {k: long["price"][k] for k in kept},
        "checks": {c["id"]: c["passed"] for c in [*long["checks"], *short["checks"]]},
        "figures_to": found["figures_to"],
    }  # fmt: skip
    close = conn.execute(
        "SELECT close FROM prices_daily WHERE security_id = ? AND day = ? AND source_id = 'alpaca'",
        (security, found["price_on"]),
    ).fetchone()[0]
    return bool(conn.execute(
        "INSERT OR IGNORE INTO outlook_log (security_id, price_day, price, rules, long_term, lean, "
        "short_term, body_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (security, found["price_on"], close, RULES, long["rating"], long["lean"], short["rating"],
         json.dumps(body)),
    ).rowcount)  # fmt: skip


def past_ratings(conn: sqlite3.Connection, company_id: int, days: list[list]) -> list[dict]:
    """The record, newest first, with what the shares returned since, dividends included."""
    worth = {d[0]: d[3] for d in days}
    rows = conn.execute(
        "SELECT price_day, price, rules, long_term, lean, short_term FROM outlook_log "
        "WHERE security_id = ? ORDER BY price_day DESC, id DESC",
        (main_security(conn, company_id),),
    ).fetchall()
    return [{**dict(r), "since": days[-1][3] / worth[r["price_day"]] - 1
             if worth.get(r["price_day"]) and r["price_day"] != days[-1][0] else None}
            for r in rows]  # fmt: skip
