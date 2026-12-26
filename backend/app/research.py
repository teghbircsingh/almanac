"""A research summary written by code from stored facts. No AI, and no opinion on buying.

Every sentence says what kind of claim it is and which filing it rests on:
- fact: copied from a filing or a price
- calculated: worked out from facts
- estimate: depends on assumptions
The rules that raise a concern are simple cut-offs, listed here so they can be argued with.
"""

import sqlite3
from statistics import mean

from .fundamentals.metrics import is_financial
from .valuation.company import (
    FINANCIAL,
    UNPROFITABLE,
    Books,
    Changes,
    days_between,
    operating_profit,
    value_books,
    value_of,
)
from .valuation.multiples import multiples

PRICE_SOURCE = "Alpaca, end of day price"
FACT, CALCULATED, ESTIMATE = "fact", "calculated", "estimate"

NOT_COVERED = (
    "Competitors, products and management: these need reading, not figures.",
    "Analyst estimates and company guidance: Almanac has no free source for them.",
    "Sales by product or region: they are not in the SEC feed Almanac uses.",
    "A second, independent source: everything here comes from the company's own reports and "
    "market prices.",
)
QUESTIONS = (
    "What does the market seem to expect, and where do you disagree?",
    "Why might the market be wrong, and why might you be?",
    "What would have to happen for others to notice, and how long could that take?",
    "What single fact, if it appeared in the next report, would change your mind?",
    "What could permanently destroy the value of this business?",
)


def money(value: float, currency: str | None) -> str:
    size = abs(value)
    steps = ((1e12, " trillion"), (1e9, " billion"), (1e6, " million"), (1, ""))
    step, word = next(s for s in steps if size >= s[0] * 0.99995 or s[0] == 1)
    number = f"{size / step:,.1f}".removesuffix(".0") if word else f"{size:,.0f}"
    sign = "−" if value < 0 else ""
    return f"{sign}{'$' if currency == 'USD' else f'{currency} '}{number}{word}"


def percent(value: float) -> str:
    text = f"{abs(value) * 100:.1f}%"
    return f"−{text}" if value < 0 and text != "0.0%" else text


def _moved(now: float, before: float) -> str:
    change = now / before - 1
    if abs(change) < 0.0005:
        return "did not change"
    return f"{'rose' if change > 0 else 'fell'} {percent(abs(change))}"


def _source(period: dict, *lines: str) -> list[dict]:
    """The newest filing behind the figures used."""
    used = [period["figures"][x] for x in lines if x in period["figures"]]
    if not used:
        return []
    newest = max(used, key=lambda f: f["filed_on"])
    return [{"label": f"{newest['form']}, {period['label'][0].lower()}{period['label'][1:]}",
             "filed_on": newest["filed_on"], "url": newest["url"]}]  # fmt: skip


def _say(kind: str, text: str, sources: list[dict], about: str | None = None) -> dict:
    return {"kind": kind, "text": text, "sources": sources, "about": about}


def _changes(books: Books) -> list[dict]:
    """The latest quarter against the same quarter a year before, or the latest year."""
    quarters = books.quarters["periods"]
    pairs = [(quarters, "quarter", "the same quarter a year before"),
             (books.annual, "year", "the year before")]  # fmt: skip
    said = []
    for periods, _, compared in pairs:
        if not periods or (books.annual and periods[0]["end"] < books.annual[0]["end"]):
            continue
        now = periods[0]
        before = next((p for p in periods[1:]
                       if 350 <= days_between(now["end"], p["end"]) <= 380), None)  # fmt: skip
        if not before:
            continue
        for line, name in (("revenue", "Revenue"), ("operating_income", "Operating income"),
                           ("net_income", "Net income")):  # fmt: skip
            a, b = value_of(now, line), value_of(before, line)
            if a is None or b is None:
                continue
            sources = _source(now, line) + _source(before, line)
            what = f"{now['label']}: {name.lower()} was {money(a, books.currency)}"
            if b > 0 and a > 0:
                text = f"{what}. It {_moved(a, b)} from {money(b, books.currency)} in {compared}."
            else:
                text = f"{what}, against {money(b, books.currency)} in {compared}."
            said.append(_say(CALCULATED, text, sources, line))
        if said:
            break
    if len(books.annual) > 1:
        now, before = books.annual[:2]
        a, b = value_of(now, "shares_diluted"), value_of(before, "shares_diluted")
        if a and b and 350 <= days_between(now["end"], before["end"]) <= 380:
            text = f"The average diluted share count {_moved(a, b)} in the {_lower(now['label'])}."
            said.append(_say(CALCULATED, text, _source(now, "shares_diluted"), "shares_diluted"))
    return said


def _lower(text: str) -> str:
    return text[0].lower() + text[1:]


def _quality(books: Books, financial: bool) -> list[dict]:
    said, years = [], books.annual[:5]
    if not years:
        return said
    margins = books.margins(5)
    if not financial and len(margins) >= 3:
        said.append(_say(
            CALCULATED,
            f"Operating margin averaged {percent(mean(margins))} over the last {len(margins)} "
            f"years, between {percent(min(margins))} and {percent(max(margins))}. It was "
            f"{percent(margins[0])} in the latest year.",
            _source(years[0], "operating_income", "revenue"), "operating_margin",
        ))  # fmt: skip
    returns = books.returns(5)
    if len(returns) >= 3 and mean(returns) < 1:  # tiny equity after buybacks says nothing
        said.append(_say(
            CALCULATED,
            f"Net income was {percent(mean(returns))} of opening equity on average over the last "
            f"{len(returns)} years, and {percent(returns[0])} in the latest.",
            _source(years[0], "net_income", "equity"), "return_on_equity",
        ))  # fmt: skip
    if not financial and (ratio := _cash_conversion(books)):
        said.append(_say(
            CALCULATED,
            f"Over the last {ratio[1]} years, each dollar of net income came with "
            f"${ratio[0]:.2f} of free cash flow.",
            _source(years[0], "free_cash_flow", "net_income"), "free_cash_flow",
        ))  # fmt: skip
    growth = [(n, g) for n in (3, 5, 10) if (g := books.growth(n)) is not None]
    if growth:
        parts = ", ".join(f"{percent(g)} a year over {n} years" for n, g in growth)
        said.append(_say(CALCULATED, f"Sales growth has averaged {parts}.",
                         _source(books.annual[0], "revenue"), "revenue_growth"))  # fmt: skip
    return said


def _cash_conversion(books: Books) -> tuple[float, int] | None:
    pairs = [(value_of(p, "free_cash_flow"), value_of(p, "net_income")) for p in books.annual[:5]]
    pairs = [(c, n) for c, n in pairs if c is not None and n is not None]
    earned = sum(n for _, n in pairs)
    if len(pairs) < 3 or earned <= 0:
        return None
    return sum(c for c, _ in pairs) / earned, len(pairs)


def _strength(books: Books, financial: bool) -> list[dict]:
    said, balance = [], books.balance
    if balance is None:
        return said
    sources, when = _source(balance, "equity", "cash", "total_assets"), balance["label"]
    day = when.split(" ended ")[-1]
    equity = value_of(balance, "equity")
    if financial:
        assets = value_of(balance, "total_assets")
        if equity and assets:
            said.append(_say(
                CALCULATED,
                f"On {day}, equity was {percent(equity / assets)} of total assets. For a bank or "
                "insurer this thin cushion is normal, and regulators watch it.",
                _source(balance, "equity", "total_assets"), "equity",
            ))  # fmt: skip
        return said
    debt, cash = books.latest("total_debt"), books.held("cash")
    if debt and cash:
        spare = [r["value"] for x in ("short_term_investments", "long_term_investments")
                 if (r := books.held(x))]  # fmt: skip
        extra = f", plus {money(sum(spare), books.currency)} of investments" if spare else ""
        said.append(_say(
            FACT if debt["method"] is None else CALCULATED,
            f"Debt was {money(debt['value'], books.currency)} on {debt['period']}. Cash was "
            f"{money(cash['value'], books.currency)}{extra} on {cash['period']}.",
            [{"label": "Balance sheet", "filed_on": x["filed_on"], "url": x["url"]}
             for x in ([debt] if debt["url"] == cash["url"] else [debt, cash])], "total_debt",
        ))  # fmt: skip
    current, due = value_of(balance, "current_assets"), value_of(balance, "current_liabilities")
    if current and due:
        said.append(_say(
            CALCULATED,
            f"On {day}, current assets were {current / due:.1f} times the bills due within a year.",
            _source(balance, "current_assets", "current_liabilities"), "current_ratio",
        ))  # fmt: skip
    if equity is not None and equity <= 0:
        said.append(_say(FACT, f"Shareholders' equity was {money(equity, books.currency)} on "
                               f"{day}. Large buybacks or past losses can cause this.",
                         sources, "equity"))  # fmt: skip
    return said


def _price(books: Books, value: dict, past: dict) -> list[dict]:
    if not books.price:
        return []
    said = []
    seen = [{"label": PRICE_SOURCE, "filed_on": books.price["day"], "url": None}]
    reverse = value.get("reverse") or {"missing": "none"}
    if not reverse["missing"] and reverse["value"] is not None:
        rate = percent(value["shared"]["discount_rate"])
        final = percent(value["shared"]["terminal_growth"])
        history = next((p for p in reverse["past"] if "5 years" in p["label"]),
                       reverse["past"][0] if reverse["past"] else None)  # fmt: skip
        if reverse["solved_for"] == "growth":
            margin = percent(value["scenarios"]["base"]["margin"])
            text = (f"At ${books.price['close']:,.2f}, the price fits sales growing "
                    f"{percent(reverse['value'])} a year for five years, then slowing to {final}, "
                    f"with a {margin} operating margin and a {rate} discount rate.")  # fmt: skip
            if history:
                text += f" Past growth: {percent(history['value'])} ({_lower(history['label'])})."
            about = "reverse_dcf"
        else:
            text = (
                f"At ${books.price['close']:,.2f}, the price fits a return on equity of "
                f"{percent(reverse['value'])} kept up for good, with a {rate} discount rate."
            )
            if history:
                text += f" Past return: {percent(history['value'])} ({_lower(history['label'])})."
            about = "residual_income"
        said.append(_say(ESTIMATE, text, seen, about))
    elif not reverse["missing"]:
        text = "No growth up to 100% a year explains today's price with the starting assumptions."
        said.append(_say(ESTIMATE, text, seen, "reverse_dcf"))
    first = next((r for r in past["rows"] if r["value"] and r["usual"]), None)
    if first:
        name = first["id"].replace("_", " ").capitalize()
        u = first["usual"]
        said.append(_say(
            CALCULATED,
            f"{name} is {first['value']:.1f}, against a usual {u['low']:.1f} to {u['high']:.1f} "
            f"when its last {u['years']} usable annual reports came out.",
            [*seen, {"label": past["period"], "filed_on": past["filed_on"], "url": past["url"]}],
            first["id"],
        ))  # fmt: skip
    return said


def _signs(books: Books, value: dict, financial: bool) -> tuple[list[dict], list[dict]]:
    """Simple cut-offs that raise a point for or against. They are prompts, not verdicts."""
    good, bad, years = [], [], books.annual
    if not years:
        return good, bad

    def add(where, text, *lines, about):
        where.append(_say(CALCULATED, text, _source(years[0], *lines), about))

    if (g := books.growth(1)) is not None:
        if g < 0:
            add(bad, f"Sales fell {percent(-g)} in the latest year.", "revenue",
                about="revenue_growth")  # fmt: skip
        elif g > 0.10:
            add(good, f"Sales grew {percent(g)} in the latest year.", "revenue",
                about="revenue_growth")  # fmt: skip
    margins = books.margins(5)
    if not financial and len(margins) >= 4:
        gap = margins[0] - mean(margins[1:])
        if abs(gap) > 0.02:
            add(good if gap > 0 else bad,
                f"The latest yearly operating margin, {percent(margins[0])}, is "
                f"{abs(gap) * 100:.1f} points {'above' if gap > 0 else 'below'} the average of the "
                f"{len(margins) - 1} years before.", "operating_income", "revenue",
                about="operating_margin")  # fmt: skip
    if not financial and (ratio := _cash_conversion(books)):
        if ratio[0] < 0.7:
            add(bad, f"Only ${ratio[0]:.2f} of free cash came with each dollar of profit over "
                f"{ratio[1]} years.", "free_cash_flow", "net_income",
                about="free_cash_flow")  # fmt: skip
        elif ratio[0] > 1:
            add(good, f"Free cash flow has been larger than net income over {ratio[1]} years.",
                "free_cash_flow", "net_income", about="free_cash_flow")  # fmt: skip
    shares = [value_of(p, "shares_diluted") for p in years[:4]]
    if len(shares) == 4 and all(shares):
        yearly = (shares[0] / shares[3]) ** (1 / 3) - 1
        if yearly > 0.02:
            add(bad, f"The share count grew {percent(yearly)} a year over three years, which "
                "shrinks each owner's part.", "shares_diluted", about="shares_diluted")  # fmt: skip
        elif yearly < -0.01:
            add(good, f"The share count shrank {percent(-yearly)} a year over three years.",
                "shares_diluted", about="buybacks")  # fmt: skip
    stock, revenue = value_of(years[0], "stock_pay"), value_of(years[0], "revenue")
    if stock and revenue and stock / revenue > 0.10:
        add(bad, f"Stock-based pay was {percent(stock / revenue)} of sales, a cost that free "
            "cash flow leaves out.", "stock_pay", "revenue", about="stock_pay_share")  # fmt: skip
    interest, profit = value_of(years[0], "interest_expense"), operating_profit(years[0])
    if not financial and interest and interest > 0 and profit is not None and profit / interest < 3:
        times = f"{profit / interest:.1f}".replace("-", "−")
        add(bad, f"Operating income covered interest only {times} times.", "operating_income",
            "interest_expense", about="interest_coverage")  # fmt: skip
    debt, cash = books.held("total_debt"), books.held("cash")
    if not financial and debt and cash and cash["value"] > debt["value"]:
        sources = _source(books.balance, "cash", "total_debt")
        good.append(_say(CALCULATED, "It holds more cash than debt.", sources, "debt_minus_cash"))
    if value.get("runway") and value["runway"]["years"] is not None:
        r = value["runway"]
        bad.append(_say(
            CALCULATED, f"At the last twelve months' pace, its cash and investments last about "
            f"{r['years']:.1f} years.", _source(books.balance, "cash"), "cash_runway",
        ))  # fmt: skip
    reverse = value.get("reverse") or {"missing": "none"}
    if not reverse["missing"] and reverse["value"] is not None and reverse["past"]:
        seen = [{"label": PRICE_SOURCE, "filed_on": books.price["day"], "url": None}]
        best = max(p["value"] for p in reverse["past"])
        lowest = min(p["value"] for p in reverse["past"])
        what = "sales growth" if reverse["solved_for"] == "growth" else "a return on equity"
        text = f"The price needs {what} of {percent(reverse['value'])}"
        if reverse["value"] > best:
            text += ", more than any past period we compared."
            bad.append(_say(ESTIMATE, text, seen, "reverse_dcf"))
        elif reverse["value"] < lowest:
            text += ", less than any past period we compared."
            good.append(_say(ESTIMATE, text, seen, "reverse_dcf"))
    return good, bad


def _gaps(books: Books, value: dict) -> list[str]:
    found = [*books.years["warnings"]]
    if value.get("problem"):
        found.append(value["problem"])
    if books.market_cap["missing"]:
        found.append(f"Market value is unavailable. {books.market_cap['missing']}")
    names = {"revenue": "revenue", "operating_income": "operating income",
             "total_debt": "total debt", "interest_expense": "interest expense",
             "stock_pay": "stock-based pay", "free_cash_flow": "free cash flow"}  # fmt: skip
    if value["type"] == FINANCIAL:
        names = {"revenue": "revenue", "goodwill": "goodwill", "preferred_stock": "preferred stock"}
    if books.annual:
        absent = [v for k, v in names.items() if k not in books.annual[0]["figures"]]
        if absent:
            found.append(f"Not in the SEC's data for the latest year: {', '.join(absent)}. "
                         "Missing does not mean zero.")  # fmt: skip
    return list(dict.fromkeys(found))


def summary(conn: sqlite3.Connection, company_id: int) -> dict | None:
    company = conn.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
    if company is None:
        return None
    books = Books(conn, company)
    value, past = value_books(books, Changes()), multiples(conn, company_id, books)
    financial = is_financial(company["sic_code"])
    good, bad = _signs(books, value, financial)
    sections = [
        ("changed", "What changed", _changes(books)),
        ("quality", "Business quality", _quality(books, financial)),
        ("strength", "Financial strength", _strength(books, financial)),
        ("price", "What the price implies", _price(books, value, past)),
        ("for", "Points in its favor", good),
        ("against", "Points to worry about", bad),
    ]
    ends = [p["end"] for p in (books.balance,) if p]
    return {
        "type": value["type"],
        "type_label": next(t["label"] for t in value["types"] if t["id"] == value["type"]),
        "unproven": value["type"] == UNPROFITABLE,
        "figures_to": ends[0] if ends else None,
        "price_on": books.price and books.price["day"],
        "sections": [{"id": i, "title": t, "items": x} for i, t, x in sections],
        "gaps": _gaps(books, value), "not_covered": NOT_COVERED, "questions": QUESTIONS,
        "status": "Insufficient evidence",
        "status_reason": "Figures alone cannot tell a good investment from a bad one. A view needs "
                         "a second source and your own answers to the questions below.",
    }  # fmt: skip
