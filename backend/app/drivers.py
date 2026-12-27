"""What a company's profit and estimated value are made of, and what happens if one part changes.

Two trees:
- Last year's profit, replayed with your numbers. It is arithmetic on a finished year, not a
  forecast.
- The estimated value, from the same code as the Valuation tab.

Drivers that the SEC's data does not cover, such as units sold, are shown as ideas without numbers.
"""

import sqlite3
from collections.abc import Callable
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from .connections.store import connections, entities
from .fundamentals.metrics import is_financial
from .fundamentals.statements import statements
from .valuation.company import Books, Changes, value_books

Part = Annotated[float, Field(ge=-5, le=5)]
OVERHEAD = ("research", "sga", "other_operating")
LABELS = {
    "cost_of_revenue": "Cost of revenue", "research": "Research and development",
    "sga": "Selling, general and administrative", "other_operating": "Other operating items",
    "costs": "All costs before tax",
}  # fmt: skip
VALUE_INPUTS = {
    "growth": ("Sales growth, years 1 to 5", "revenue_growth", 0.01),
    "margin": ("Operating margin from year 5", "operating_margin", 0.01),
    "roe": ("Return on equity, years 1 to 5", "return_on_equity", 0.01),
    "final_roe": ("Return on equity from year 10", "final_roe", 0.01),
    "discount_rate": ("Discount rate", "discount_rate", 0.01),
    "terminal_growth": ("Growth after year 10", "terminal_growth", 0.005),
    "reinvestment": ("Reinvestment, share of sales", "reinvestment", 0.01),
    "tax_rate": ("Tax rate", "tax_rate", 0.01),
    "payout": ("Payout, share of profit", "payout", 0.05),
}  # fmt: skip
IN_CASE = ("growth", "margin", "roe", "final_roe")


class Replay(BaseModel):
    """Last year with other numbers. Anything left out stays as it was."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    sales_change: float | None = Field(default=None, ge=-0.9, le=5)
    cost_of_revenue: Part | None = None  # each is a share of sales
    research: Part | None = None
    sga: Part | None = None
    other_operating: Part | None = None
    costs: Part | None = None
    fixed_overhead: float | None = Field(default=None, ge=0, le=1)
    tax_rate: float | None = Field(default=None, ge=-1, le=1)
    share_change: float | None = Field(default=None, ge=-0.9, le=5)


class DriverRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    replay: Replay = Replay()
    value: Changes = Changes()


# --- last year's profit ---


def replay(year: dict, asked: Replay) -> dict:
    """The arithmetic, with no company knowledge. `year` holds amounts of one finished year.

    A cost given as a share of sales grows with sales, except the part of overhead said to be
    fixed: that part stays at the same amount of money.
    """
    given = asked.model_dump(exclude_none=True)
    old_sales = year["revenue"]
    sales = old_sales * (1 + given.get("sales_change", 0))
    fixed = given.get("fixed_overhead", 0)
    out = {"revenue": sales}
    for name in ("cost_of_revenue", *OVERHEAD, "costs"):
        if name not in year:
            continue
        share = given.get(name, year[name] / old_sales)
        still = fixed if name in OVERHEAD else 0
        out[name] = share * (sales * (1 - still) + old_sales * still)
    if "costs" in year:
        out["pretax_income"] = sales - out["costs"]
    else:
        if "cost_of_revenue" in out:
            out["gross_profit"] = sales - out["cost_of_revenue"]
        out["operating_income"] = (
            sales - out.get("cost_of_revenue", 0) - sum(out.get(x, 0) for x in OVERHEAD)
        )
        out["other_income"] = year["other_income"]  # interest does not depend on sales
        out["pretax_income"] = out["operating_income"] + out["other_income"]
    out["tax_rate"] = given.get("tax_rate", year["tax_rate"])
    out["income_tax"] = out["pretax_income"] * out["tax_rate"]
    out["minority"] = year["minority"]
    out["net_income"] = out["pretax_income"] - out["income_tax"] + out["minority"]
    if "shares" in year:
        out["shares"] = year["shares"] * (1 + given.get("share_change", 0))
        out["per_share"] = out["net_income"] / out["shares"]
    return out


def finished_year(figures: dict, financial: bool) -> tuple[dict | None, str | None]:
    """The amounts `replay` needs, or the reason they are not all there."""
    f = {k: v["value"] for k, v in figures.items()}
    names = {"revenue": "revenue", "pretax_income": "income before tax",
             "income_tax": "income tax", "net_income": "net income"}  # fmt: skip
    if gone := [name for line, name in names.items() if line not in f]:
        return None, f"The SEC's data has no usable figure for {' or '.join(gone)} in this year."
    if f["revenue"] <= 0 or f["pretax_income"] == 0:
        return None, "This needs sales above zero and a profit or loss before tax."
    year = {"revenue": f["revenue"]}
    if financial or "operating_income" not in f:
        year["costs"] = f["revenue"] - f["pretax_income"]
    else:
        left = f["revenue"] - f["operating_income"]
        for line in ("cost_of_revenue", "research", "sga"):
            if line in f:
                year[line] = f[line]
                left -= f[line]
        if abs(left) >= 0.5:  # less than a dollar is rounding inside the computer
            year["other_operating"] = left
        year["other_income"] = f["pretax_income"] - f["operating_income"]
    year["pretax_income"] = f["pretax_income"]
    year["tax_rate"] = f["income_tax"] / f["pretax_income"]
    year["minority"] = f["net_income"] - (f["pretax_income"] - f["income_tax"])
    if f.get("shares_diluted", 0) > 0:
        year["shares"] = f["shares_diluted"]
    return year, None


def _large_customers(conn: sqlite3.Connection, cik: int) -> list[dict]:
    """Customers whose share of sales the company disclosed, from the connections map."""
    people = entities(conn)
    me = next((i for i, e in people.items() if e["cik"] == cik), None)
    found = []
    for link in connections(conn) if me else ():
        proof = link["amount"]
        if link["from_id"] == me and link["active"] and proof and proof["is_share"] \
                and link["type"] in ("supplies", "manufactures", "licenses"):  # fmt: skip
            found.append({"name": people[link["to_id"]]["name"], "share": proof["amount"],
                          "of": proof["amount_of"], "document": proof["document"],
                          "filed_on": proof["filed_on"], "url": proof["url"]})  # fmt: skip
    return sorted(found, key=lambda c: -c["share"])


IDEAS = {
    "revenue": (
        ("customers", "Number of customers", "More buyers, or fewer leaving."),
        ("units", "Units sold", "How much each customer buys."),
        ("price", "Average price", "Raising it lifts sales with almost no extra cost, until "
                                   "customers leave."),
        ("places", "New countries and products", "Growth from places it did not sell before."),
    ),
    "cost_of_revenue": (
        ("materials", "Materials and suppliers", "Dearer parts lower the profit on each sale."),
        ("wages", "Wages and factories", "A half-empty factory costs almost as much as a full "
                                         "one."),
    ),
    "costs": (
        ("losses", "Claims or bad loans", "They swing with the economy, and part is an estimate."),
        ("staff", "Staff and offices", "The largest steady cost of most financial firms."),
    ),
}  # fmt: skip


def _profit_tree(period: dict, asked: Replay, financial: bool, customers: list[dict]) -> dict:
    year, problem = finished_year(period["figures"], financial)
    top = {"label": period["label"], "end": period["end"], "problem": problem}
    if year is None:
        return top
    was, now = replay(year, Replay()), replay(year, asked)
    figures = period["figures"]
    given = asked.model_dump(exclude_none=True)

    def node(node_id, label, sign=None, line=None, help_id=None, children=(), key=None, **more):
        source = figures.get(line or node_id)
        return {
            "id": node_id, "label": label, "sign": sign, "was": was.get(node_id),
            "now": now.get(node_id), "unit": more.pop("unit", "money"),
            "help": help_id or line or node_id, "input": key,
            "filed_on": source and source["filed_on"], "url": source and source["url"],
            "basis": source["basis"] if source else "calculated", "children": list(children),
            "ideas": [{"id": i, "label": a, "text": b} for i, a, b in IDEAS.get(node_id, ())],
            "customers": [], **more,
        }  # fmt: skip

    def cost(name):
        return node(name, LABELS[name], "−", name if name in figures else None,
                    name if name in figures else "remainder", key=name)  # fmt: skip

    revenue = node("revenue", "Revenue", key="sales_change", customers=customers)
    if "costs" in year:
        parts = [revenue, cost("costs")]
    else:
        overhead = [cost(x) for x in OVERHEAD if x in year]
        if "gross_profit" in was:
            made = node("gross_profit", "Gross profit", children=[revenue, cost("cost_of_revenue")])
        else:
            made = revenue
        operating = node("operating_income", "Operating income", children=[made, *overhead])
        parts = [operating, node("other_income", "Interest and other items", "+",
                                 help_id="interest_expense")]  # fmt: skip
    pretax = node("pretax_income", "Income before tax", children=parts)
    result = node("net_income", "Net income", children=[
        pretax, node("income_tax", "Income tax", "−", key="tax_rate"),
        *([node("minority", "Minority owners and other items", "+", help_id="remainder")]
          if abs(year["minority"]) >= 0.5 else []),
    ])  # fmt: skip
    if "shares" in year:
        result = node("per_share", "Net income per share", help_id="eps_diluted", unit="per_share",
                      children=[result, node("shares", "Diluted shares", "÷", "shares_diluted",
                                             key="share_change", unit="shares")])  # fmt: skip
    sales = year["revenue"]
    inputs = [{"id": "sales_change", "label": "Change in sales", "help": "revenue_growth",
               "start": 0.0, "low": -0.5, "high": 1.0}]  # fmt: skip
    for name in ("cost_of_revenue", *OVERHEAD, "costs"):
        if name in year:
            inputs.append({"id": name, "label": f"{LABELS[name]}, share of sales",
                           "help": name if name in figures else "remainder",
                           "start": year[name] / sales, "low": -1.0, "high": 5.0})  # fmt: skip
    if "costs" not in year:
        inputs.append(
            {
                "id": "fixed_overhead",
                "label": "Overhead that stays fixed",
                "help": "operating_leverage",
                "start": 0.0,
                "low": 0.0,
                "high": 1.0,
            }
        )
    if -1 <= year["tax_rate"] <= 1:
        inputs.append({"id": "tax_rate", "label": "Tax, share of income before tax",
                       "help": "tax_rate", "start": year["tax_rate"], "low": -1.0,
                       "high": 1.0})  # fmt: skip
    if "shares" in year:
        inputs.append(
            {
                "id": "share_change",
                "label": "Change in number of shares",
                "help": "shares_diluted",
                "start": 0.0,
                "low": -0.5,
                "high": 1.0,
            }
        )
    return {
        **top, "tree": result, "inputs": inputs, "yours": sorted(given),
        "effects": _profit_effects(year), "takeaway": _profit_words(was, now, given),
    }  # fmt: skip


def _profit_effects(year: dict) -> list[dict]:
    """What one point of each driver would have done to net income, largest first."""
    base = replay(year, Replay())["net_income"]
    sales, rows = year["revenue"], []
    trials = [("sales_change", "Sales 1% higher", 0.01)]
    # A dollar saved is a dollar saved, whichever cost it comes from, so one row stands for all.
    cost = next((k for k in ("cost_of_revenue", *OVERHEAD, "costs") if year.get(k)), None)
    if cost:
        trials.append((cost, "Any cost lower by 1 point of sales", year[cost] / sales - 0.01))
    if year["pretax_income"] > 0:
        trials.append(("tax_rate", "Tax rate 1 point lower", year["tax_rate"] - 0.01))
    for key, label, value in trials:
        # Built without the size checks: they protect what the user types, not our own figures.
        moved = replay(year, Replay.model_construct(**{key: value}))["net_income"]
        rows.append({"id": key, "label": label, "effect": moved - base,
                     "share": (moved - base) / abs(base) if base else None})  # fmt: skip
    return sorted(rows, key=lambda r: -abs(r["effect"]))


def _profit_words(was: dict, now: dict, given: dict) -> str:
    if not given:
        return "Change a number to see what it would have done to last year's profit."
    a, b = was["net_income"], now["net_income"]
    if a <= 0 or b <= 0:
        text = (
            "There would have been a loss."
            if b < 0
            else "The loss would have become a profit."
            if a < 0
            else "Profit would be zero."
        )
    else:
        change = b / a - 1
        word = "higher" if change > 0 else "lower"
        text = (f"Net income would have been {abs(change) * 100:.1f}% {word}."
                if abs(change) >= 0.0005 else "Net income would have been the same.")  # fmt: skip
        moved = now["revenue"] / was["revenue"] - 1
        if set(given) <= {"sales_change", "fixed_overhead"} and abs(moved) >= 0.0005:
            text += f" Sales changed by {moved * 100:+.1f}%.".replace("-", "−")
            if abs(change) > abs(moved) + 0.0005:
                text += " Profit moves more than sales because some costs did not move."
    return text


# --- the estimated value ---


def _with(changes: Changes, key: str, value: float) -> Changes:
    data = changes.model_dump(exclude_unset=True)
    if key in IN_CASE:
        data["base"] = {**(data.get("base") or {}), key: value}
    else:
        data[key] = value
    return Changes.model_validate(data)


def _worth(result: dict) -> float | None:
    """The base case at the chosen discount rate, in the unit the Valuation tab uses."""
    if result["problem"]:
        return None
    middle = result["results"]["base"][1]
    return middle and middle[result["unit"]]


def _value_tree(books: Books, changes: Changes) -> dict:
    was, now = value_books(books, Changes()), value_books(books, changes)
    if now["problem"] or was["problem"]:
        return {"problem": now["problem"] or was["problem"]}

    def of(result: dict, key: str) -> float | None:
        return result["scenarios"]["base"].get(key, result["shared"].get(key))

    keys = [k for k in VALUE_INPUTS if of(now, k) is not None]
    inputs = [{"id": k, "label": VALUE_INPUTS[k][0], "help": VALUE_INPUTS[k][1],
               "in_case": k in IN_CASE, "start": of(was, k), "now": of(now, k)}
              for k in keys]  # fmt: skip
    unit = now["unit"]
    here, effects = _worth(now), []
    for k in keys if here is not None else ():
        step = VALUE_INPUTS[k][2]

        def moved(size: float, k=k) -> float | None:
            try:
                worth = _worth(value_books(books, _with(changes, k, of(now, k) + size)))
            except ValueError:  # outside what can be valued, such as growth above the rate
                return None
            return None if worth is None else worth - here

        effects.append({"id": k, "label": VALUE_INPUTS[k][0], "step": step,
                        "up": moved(step), "down": moved(-step)})  # fmt: skip
    size: Callable[[dict], float] = lambda e: max(abs(e["up"] or 0), abs(e["down"] or 0))  # noqa: E731
    effects.sort(key=size, reverse=True)
    price = books.price["close"] if books.price and unit == "share" else None
    words = "Change a number to see what it does to the estimated value."
    # The discount rate is the reader's own demand, not something to find out about the company.
    business = [e for e in effects if e["id"] not in ("discount_rate", "terminal_growth")]
    if business and size(business[0]):
        words = (f"Of the things you can research, “{business[0]['label'].lower()}” moves this "
                 "estimate most.")  # fmt: skip
        if effects[0]["id"] == "discount_rate":
            words += " The discount rate moves it even more, and that one is your own choice."
    return {
        "problem": None, "method": now["method"], "unit": unit, "currency": books.currency,
        "was": _worth(was), "now": here, "price": price,
        "price_day": books.price["day"] if books.price else None, "inputs": inputs,
        "effects": effects, "bridge": now["bridge"], "basis": now["basis"],
        "shares": now["shares"], "takeaway": words, "warnings": now["warnings"],
        "yours": sorted(k for k in keys if of(was, k) != of(now, k)),
    }  # fmt: skip


def drivers(conn: sqlite3.Connection, company_id: int, asked: DriverRequest) -> dict | None:
    company = conn.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
    if company is None:
        return None
    found = statements(conn, company_id)
    financial = is_financial(company["sic_code"])
    profit = {"problem": "The SEC's data has no usable yearly statements."}
    if found["periods"]:
        customers = _large_customers(conn, company["cik"])
        profit = _profit_tree(found["periods"][0], asked.replay, financial, customers)
    return {"currency": found["currency"], "profit": profit,
            "value": _value_tree(Books(conn, company), asked.value)}  # fmt: skip
