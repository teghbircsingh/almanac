"""Ratios for the company page, worked out from the yearly statements.

Each result keeps the figures it used, or says in words why it is unavailable.
"""

from dataclasses import dataclass

PERCENT, TIMES, MONEY = "percent", "times", "money"
NOT_FOR_FINANCIALS = "This does not describe a bank, insurer or investment firm well."
LABELS = {
    "revenue": "revenue", "gross_profit": "gross profit", "operating_income": "operating income",
    "net_income": "net income", "free_cash_flow": "free cash flow", "equity": "equity",
    "current_assets": "current assets", "current_liabilities": "current liabilities",
    "total_debt": "total debt", "cash": "cash", "interest_expense": "interest expense",
    "stock_pay": "stock-based pay",
}  # fmt: skip


@dataclass(frozen=True)
class Metric:
    id: str
    unit: str
    lines: tuple[str, ...]
    kind: str  # "ratio", "growth", "average", "difference"
    financials: bool = True  # meaningful for banks and insurers?


METRICS = (
    Metric("revenue_growth", PERCENT, ("revenue",), "growth"),
    Metric("gross_margin", PERCENT, ("gross_profit", "revenue"), "ratio", False),
    Metric("operating_margin", PERCENT, ("operating_income", "revenue"), "ratio", False),
    Metric("net_margin", PERCENT, ("net_income", "revenue"), "ratio"),
    Metric("free_cash_flow_margin", PERCENT, ("free_cash_flow", "revenue"), "ratio", False),
    Metric("return_on_equity", PERCENT, ("net_income", "equity"), "average"),
    Metric("current_ratio", TIMES, ("current_assets", "current_liabilities"), "ratio", False),
    Metric("debt_minus_cash", MONEY, ("total_debt", "cash"), "difference", False),
    Metric("interest_coverage", TIMES, ("operating_income", "interest_expense"), "ratio", False),
    Metric("stock_pay_share", PERCENT, ("stock_pay", "revenue"), "ratio"),
)


def is_financial(sic_code: str | None) -> bool:
    """Banks, lenders, brokers and insurers, by the SEC's industry code."""
    return bool(sic_code) and sic_code.isdigit() and 6000 <= int(sic_code) <= 6411


def _consecutive(period: dict, before: dict | None) -> bool:
    return before is not None and int(period["end"][:4]) - int(before["end"][:4]) <= 1


def _one(metric: Metric, period: dict, before: dict | None) -> tuple[float | None, str | None]:
    """(value, reason it is missing)"""
    figures = period["figures"]
    for line in metric.lines:
        if line not in figures:
            return None, f"No usable figure for {LABELS[line]} in the SEC's data."
    first, last = (figures[x]["value"] for x in (metric.lines[0], metric.lines[-1]))
    if metric.kind == "difference":
        return first - last, None
    if metric.kind in ("growth", "average"):
        if not _consecutive(period, before) or metric.lines[-1] not in before["figures"]:
            return None, f"Needs {LABELS[metric.lines[-1]]} for the year before."
        earlier = before["figures"][metric.lines[-1]]["value"]
        if metric.kind == "growth":
            if earlier <= 0:
                return None, "The year before had no revenue to compare with."
            return first / earlier - 1, None
        if earlier <= 0 or last <= 0:
            return None, "Equity is negative or zero, so this ratio has no meaning."
        return first / ((last + earlier) / 2), None
    if last <= 0:
        return None, f"The figure for {LABELS[metric.lines[-1]]} is zero or negative."
    return first / last, None


def metrics(periods: list[dict], sic_code: str | None) -> list[dict]:
    """Newest year first, as `statements` returns them. Up to five years of history."""
    results = []
    for metric in METRICS:
        history = []
        for i, period in enumerate(periods[:5]):
            before = periods[i + 1] if i + 1 < len(periods) else None
            value, missing = _one(metric, period, before)
            if is_financial(sic_code) and not metric.financials:
                value, missing = None, NOT_FOR_FINANCIALS
            history.append({"label": period["label"], "end": period["end"],
                            "value": value, "missing": missing})  # fmt: skip
        used = [periods[0]["figures"][x] for x in metric.lines if x in periods[0]["figures"]] \
            if periods else []  # fmt: skip
        newest = max(used, key=lambda f: f["filed_on"]) if used else None
        results.append({
            "id": metric.id, "unit": metric.unit, "lines": metric.lines, "history": history,
            "filed_on": newest and newest["filed_on"], "url": newest and newest["url"],
        })  # fmt: skip
    return results
