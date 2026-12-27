"""Two honest answers to "how did I do?", which can differ a lot.

Time-weighted: what each dollar earned, whatever the timing of deposits. It judges the investments.
Money-weighted: what your own dollars earned, timing included. It judges your experience.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

YEAR = 365  # the same year length as a spreadsheet's XIRR
SMALLEST = 0.005  # half a cent


class ReturnError(ValueError):
    """Why a return cannot be given. The message is safe to show."""


@dataclass(frozen=True)
class Point:
    """The end of one day. Money in and out covers everything since the point before."""

    day: str
    value: float
    money_in: float = 0.0
    money_out: float = 0.0


def days_between(start: str, end: str) -> int:
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


def growth(points: Sequence[Point]) -> list[float]:
    """What 1 became by each point. The first point starts from its own money put in, if any.

    New money counts from the start of its day and money taken out leaves at the end, so a first
    purchase and a final sale both work. Flows on one day are netted first.
    """
    result: list[float] = []
    level, before = 1.0, 0.0
    for i, p in enumerate(points):
        net = p.money_in - p.money_out
        put, taken = max(net, 0.0), max(-net, 0.0)
        if before < SMALLEST:  # starting from nothing, so a same-day purchase and sale both count
            put, taken = p.money_in, p.money_out
        start = before + put
        if start >= SMALLEST:
            level *= max(p.value + taken, 0.0) / start
        elif abs(p.value) >= SMALLEST and i > 0:
            raise ReturnError(f"The value on {p.day} came from no recorded money.")
        result.append(level)
        before = p.value
    return result


def yearly(total: float, days: int) -> float | None:
    """The steady yearly rate. Under a year it would only exaggerate, so there is none."""
    return (1 + total) ** (YEAR / days) - 1 if days >= YEAR else None


def money_weighted(flows: Sequence[tuple[str, float]], end_day: str, end_value: float) -> float:
    """The return over the whole period at which every flow grows into the end value.

    Same equation as XIRR. Solved for the whole period, not per year, so short periods behave.
    """
    if not flows:
        raise ReturnError("No money has been put in yet.")
    start = min(day for day, _ in flows)
    length = days_between(start, end_day)
    if length <= 0:
        raise ReturnError("At least one day must pass first.")
    terms = [(amount, days_between(day, end_day) / length) for day, amount in flows]
    put_in = sum(amount for amount, _ in terms if amount > 0)
    if end_value < SMALLEST and all(amount >= 0 for amount, _ in terms):
        return -1.0

    def gap(log_growth: float) -> float:
        # Divided by the money put in, so the size of the portfolio does not matter.
        return (sum(a * math.exp(log_growth * t) for a, t in terms) - end_value) / put_in

    if put_in <= 0:
        raise ReturnError("No money has been put in yet.")
    steps = [i / 20 for i in range(-280, 281)]  # from a loss of 99.9999% to a million-fold gain
    signs = [gap(s) for s in steps]
    crossings = [i for i in range(len(steps) - 1) if (signs[i] < 0) != (signs[i + 1] < 0)]
    if len(crossings) != 1:
        raise ReturnError(
            "Money went in and out in a pattern that has no single money-weighted answer."
        )
    low, high = steps[crossings[0]], steps[crossings[0] + 1]
    rising = signs[crossings[0]] < 0
    for _ in range(80):
        middle = (low + high) / 2
        if (gap(middle) < 0) == rising:
            low = middle
        else:
            high = middle
    return math.exp((low + high) / 2) - 1
