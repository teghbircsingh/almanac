"""Where each $100 of sales goes, and how profit turns into cash.

Every picture adds up exactly. Lines the SEC's data does not split out are gathered in one
"everything else" step, worked out as what is left. Nothing is guessed.
"""

import sqlite3

from .fundamentals.metrics import is_financial
from .fundamentals.statements import statements

MOST_YEARS = 10
NO_SALES = "This needs sales above zero, and the SEC's data has none for this year."


def _value(figures: dict, line: str) -> float | None:
    return figures[line]["value"] if line in figures else None


class _Steps:
    """Builds a waterfall: known totals, and the changes that lead from one to the next."""

    def __init__(self, figures: dict):
        self.figures, self.steps, self.level = figures, [], 0.0

    def total(self, step_id: str, label: str, line: str | None = None, method=None) -> None:
        """A level reached. With a line, it is the reported figure and must already add up."""
        if line:
            self.level = self.figures[line]["value"]
        self._add(step_id, label, "total", self.level, line, method)

    def change(self, step_id: str, label: str, line: str, sign: int) -> None:
        amount = sign * self.figures[line]["value"]
        self.level += amount
        self._add(step_id, label, "change", amount, line, None)

    def rest(self, step_id: str, label: str, target: float, method: str) -> None:
        """Whatever is still needed to reach a reported total."""
        amount = target - self.level
        self.level = target
        if abs(amount) >= 0.5:  # less than a dollar is rounding inside the computer
            self._add(step_id, label, "change", amount, None, method)

    def _add(self, step_id, label, kind, amount, line, method) -> None:
        figure = self.figures.get(line) if line else None
        self.steps.append({
            "id": step_id, "label": label, "kind": kind, "amount": amount,
            "after": self.level, "line": line, "figure": figure,
            "method": method or (figure or {}).get("method"),
        })  # fmt: skip


def sales_steps(figures: dict, financial: bool) -> tuple[list[dict], str | None]:
    """From sales to net income, using as many reported totals as there are."""
    sales = _value(figures, "revenue")
    if sales is None or sales <= 0:
        return [], NO_SALES
    has = figures.__contains__
    if not (has("net_income") or has("pretax_income") or has("operating_income")):
        return [], "The SEC's data has sales for this year, but no profit figure to compare with."
    s = _Steps(figures)
    s.total("revenue", "Revenue", "revenue")
    if not financial:
        if has("cost_of_revenue") and has("gross_profit"):
            s.change("cost_of_revenue", "Cost of revenue", "cost_of_revenue", -1)
            s.total("gross_profit", "Gross profit", "gross_profit")
        for line, label in (("research", "Research and development"),
                            ("sga", "Selling, general and administrative")):  # fmt: skip
            if has(line):
                s.change(line, label, line, -1)
        if has("operating_income"):
            split = len(s.steps) > 1
            s.rest("other_operating", "Other operating items" if split else "All running costs",
                   figures["operating_income"]["value"],
                   "What is left between the lines above and operating income")  # fmt: skip
            s.total("operating_income", "Operating income", "operating_income")
            if has("interest_expense") and has("pretax_income"):
                s.change("interest_expense", "Interest expense", "interest_expense", -1)
    if has("pretax_income"):
        if financial or not has("operating_income"):
            label = "Claims, staff and all other costs" if financial else "All other costs"
        elif has("interest_expense"):
            label = "Other income and costs"
        else:
            label = "Interest and other items"
        s.rest("other_income", label, figures["pretax_income"]["value"],
               "What is left between the figures above and income before tax")  # fmt: skip
        s.total("pretax_income", "Income before tax", "pretax_income")
        if has("income_tax"):
            s.change("income_tax", "Income tax", "income_tax", -1)
    if has("net_income"):
        known = has("pretax_income") and has("income_tax")
        s.rest("minority", "Minority owners and other items" if known else "Tax and other items",
               figures["net_income"]["value"],
               "What is left between the figures above and net income. It can include the share of "
               "minority owners and businesses that were sold")  # fmt: skip
        s.total("net_income", "Net income", "net_income")
    elif has("pretax_income") and has("income_tax"):
        s.total("after_tax", "Profit after tax", None,
                "Income before tax minus income tax. The SEC's data does not give net income for "
                "the company's own shareholders")  # fmt: skip
    for step in s.steps:
        step["per_100"] = step["amount"] / sales * 100
        step["after_per_100"] = step["after"] / sales * 100
    return s.steps, None


def cash_steps(figures: dict, financial: bool) -> tuple[list[dict], str | None]:
    """From net income to cash from operations, then to free cash flow."""
    if financial:
        return [], (
            "For a bank or insurer, customers' money and trading flow through cash from "
            "operations, so this picture would mislead."
        )
    for line, name in (("net_income", "net income"),
                       ("operating_cash_flow", "cash from operations")):  # fmt: skip
        if line not in figures:
            return [], f"The SEC's data has no usable figure for {name} in this year."
    s = _Steps(figures)
    s.total("net_income", "Net income", "net_income")
    for line, label, sign in (
        ("depreciation", "Add back depreciation and amortization", 1),
        ("stock_pay", "Add back stock-based pay", 1),
        ("deferred_tax", "Tax charged but due later", 1),
        ("receivables_rise", "Change in unpaid customer bills", -1),
        ("inventory_rise", "Change in unsold goods", -1),
        ("payables_rise", "Change in unpaid supplier bills", 1),
    ):  # fmt: skip
        if line in figures:
            s.change(line, label, line, sign)
    s.rest("other_cash", "Everything else", figures["operating_cash_flow"]["value"],
           "What is left between the lines above and cash from operations: other items that moved "
           "profit without moving cash, and other bills paid early or late")  # fmt: skip
    s.total("operating_cash_flow", "Cash from operations", "operating_cash_flow")
    if "capital_spending" in figures:
        s.change("capital_spending", "Capital spending", "capital_spending", -1)
        s.total("free_cash_flow", "Free cash flow", "free_cash_flow")
    return s.steps, None


def _coins(value: float, currency: str | None) -> str:
    sign = "−" if round(value, 2) < 0 else ""
    if currency == "USD":
        return f"{sign}${abs(value):,.2f}"
    return f"{sign}{currency} {abs(value):,.2f}"


def _sales_takeaway(steps: list[dict], currency: str | None) -> str:
    hundred = "$100" if currency == "USD" else f"{currency} 100"
    last = steps[-1]
    costs = [s for s in steps if s["kind"] == "change" and s["amount"] < 0]
    text = f"Of each {hundred} of sales, "
    if last["per_100"] >= 0:
        text += f"{_coins(last['per_100'], currency)} was left as {last['label'].lower()}."
    else:
        text = (f"For each {hundred} of sales, the company lost "
                f"{_coins(-last['per_100'], currency)}.")  # fmt: skip
    if costs:
        top = min(costs, key=lambda s: s["amount"])
        text += (f" The largest step down was “{top['label'].lower()}”: "
                 f"{_coins(-top['per_100'], currency)}.")  # fmt: skip
    return text


def _cash_takeaway(steps: list[dict], currency: str | None) -> str:
    profit = steps[0]["amount"]
    cash = next(s for s in steps if s["id"] == "operating_cash_flow")["amount"]
    if profit <= 0 < cash:
        text = "The company made a loss, but its daily business still brought in cash."
    elif cash <= 0 < profit:
        text = "The company reported a profit, but its daily business used up cash."
    elif profit <= 0:
        text = "The company made a loss, and its daily business used up cash."
    else:
        one = "$1" if currency == "USD" else f"{currency} 1"
        text = (f"For each {one} of profit, the business brought in "
                f"{_coins(cash / profit, currency)} of cash.")  # fmt: skip
    changes = [s for s in steps if s["kind"] == "change" and s["id"] != "capital_spending"]
    if changes:
        top = max(changes, key=lambda s: abs(s["amount"]))
        word = "added" if top["amount"] > 0 else "took away"
        text += (
            f" The largest step between the two was “{top['label'].lower()}”, which {word} most."
        )
    return text


def _compare(years: list[dict]) -> list[dict]:
    """One row per step, with each year's amount per $100. Newest year first, like `years`."""
    drawn = [y for y in years if not y["sales"]["problem"]]
    rows: dict[str, dict] = {}
    for year in drawn:
        for step in year["sales"]["steps"]:
            rows.setdefault(step["id"], {k: step[k] for k in ("id", "label", "kind", "line")})
    order = ["revenue", "cost_of_revenue", "gross_profit", "research", "sga", "other_operating",
             "operating_income", "interest_expense", "other_income", "pretax_income",
             "income_tax", "minority", "after_tax", "net_income"]  # fmt: skip
    for row in rows.values():
        row["values"] = [
            next((s["per_100"] for s in y["sales"]["steps"] if s["id"] == row["id"]), None)
            for y in drawn
        ]
        first, last = row["values"][-1], row["values"][0]
        known = len(drawn) > 1 and first is not None and last is not None
        row["change"] = last - first if known else None
    return sorted(rows.values(), key=lambda r: order.index(r["id"]))


def _trend(rows: list[dict], years: list[dict], currency: str | None) -> str | None:
    """The biggest move since the oldest year shown, in words."""
    moved = [r for r in rows if r["kind"] == "change" and r["change"] is not None]
    end = next((r for r in rows if r["id"] == "net_income"), None)
    if not moved or not end or end["change"] is None:
        return None
    top = max(moved, key=lambda r: abs(r["change"]))
    word = "more" if top["change"] > 0 else "less"
    was, now = (_coins(end["values"][i], currency) for i in (-1, 0))
    return (f"Since the year ended {years[-1]['label'].split(' ended ')[-1]}, net income per 100 "
            f"of sales went from {was} to {now}. The biggest single move was "
            f"“{top['label'].lower()}”, which now leaves {_coins(abs(top['change']), currency)} "
            f"{word}.")  # fmt: skip


def money_flow(conn: sqlite3.Connection, company_id: int) -> dict | None:
    company = conn.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
    if company is None:
        return None
    found = statements(conn, company_id)
    financial, currency = is_financial(company["sic_code"]), found["currency"]
    years = []
    for period in found["periods"][:MOST_YEARS]:
        year = {"label": period["label"], "end": period["end"]}
        for name, build in (("sales", sales_steps), ("cash", cash_steps)):
            steps, problem = build(period["figures"], financial)
            words = None
            if not problem:
                words = (_sales_takeaway(steps, currency) if name == "sales"
                         else _cash_takeaway(steps, currency))  # fmt: skip
            year[name] = {"steps": steps, "problem": problem, "takeaway": words}
        years.append(year)
    rows = _compare(years)
    drawn = [y for y in years if not y["sales"]["problem"]]
    return {
        "currency": currency, "is_financial": financial, "years": years, "rows": rows,
        "row_years": [{"label": y["label"], "end": y["end"]} for y in drawn],
        "trend": _trend(rows, drawn, currency), "warnings": found["warnings"],
    }  # fmt: skip
