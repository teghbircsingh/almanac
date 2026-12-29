"""How rough the ride was, with no database and no company knowledge.

Everything here works on growth, never on value: a deposit would otherwise hide a fall.
"""

import math
from bisect import bisect_left, bisect_right
from collections.abc import Sequence
from statistics import fmean, stdev

from .returns import SMALLEST, ReturnError, days_between

YEAR_OF_DAYS = 252  # trading days
WAIT_DAYS = 7  # a fund price this old still counts, over a weekend and a holiday
SURE = 1.959964  # standard errors on each side of a 95% range


def changes(levels: Sequence[float]) -> list[float]:
    return [b / a - 1 for a, b in zip(levels, levels[1:], strict=False)]


def volatility(daily: Sequence[float]) -> float:
    """The usual size of a move, as if it covered a year."""
    return stdev(daily) * math.sqrt(YEAR_OF_DAYS)


def beta(mine: Sequence[float], market: Sequence[float]) -> tuple[float, float, float] | None:
    """(beta, low, high): the slope of a straight line through the daily moves, with a 95% range."""
    n = len(mine)
    if n < 3 or n != len(market):
        return None
    a, m = fmean(mine), fmean(market)
    spread = math.fsum((x - m) ** 2 for x in market)
    if spread <= 1e-18:
        return None
    slope = math.fsum((x - m) * (y - a) for x, y in zip(market, mine, strict=True)) / spread
    left = math.fsum((y - a - slope * (x - m)) ** 2 for x, y in zip(market, mine, strict=True))
    reach = SURE * math.sqrt(left / (n - 2) / spread)
    return slope, slope - reach, slope + reach


def _above_cash(daily: Sequence[float], cash_rate: float) -> list[float]:
    cash = (1 + cash_rate) ** (1 / YEAR_OF_DAYS) - 1
    return [r - cash for r in daily]


def sharpe(daily: Sequence[float], cash_rate: float) -> tuple[float, float, float] | None:
    """(ratio, low, high) for a year. The range is the usual large-sample one (Lo, 2002)."""
    extra = _above_cash(daily, cash_rate)
    swing = stdev(extra)
    if swing <= 1e-9:
        return None
    ratio, year = fmean(extra) / swing, math.sqrt(YEAR_OF_DAYS)
    reach = SURE * math.sqrt((1 + ratio**2 / 2) / len(extra))
    return ratio * year, (ratio - reach) * year, (ratio + reach) * year


def sortino(daily: Sequence[float], cash_rate: float) -> float | None:
    """Like Sharpe, but only days below the cash rate count as risk."""
    extra = _above_cash(daily, cash_rate)
    down = math.sqrt(math.fsum(min(r, 0.0) ** 2 for r in extra) / len(extra))
    return fmean(extra) / down * math.sqrt(YEAR_OF_DAYS) if down > 1e-9 else None


def falls(days: Sequence[str], levels: Sequence[float]) -> dict:
    """The deepest fall from an earlier high, whether it was made good, and where things stand.

    The start counts as a high of 1, so a loss on the first day is not missed.
    """
    high, high_day = 1.0, days[0]
    line, worst = [], {"depth": 0.0, "from": None, "to": None, "recovered": None}
    goal = 0.0
    for day, level in zip(days, levels, strict=True):
        if worst["from"] and worst["recovered"] is None and level >= goal:
            worst["recovered"] = day
        if level >= high:
            high, high_day = level, day
        depth = level / high - 1
        line.append(depth)
        if depth < worst["depth"]:
            worst = {"depth": depth, "from": high_day, "to": day, "recovered": None}
            goal = high
    return {**worst, "now": line[-1], "high_day": high_day, "line": line}


def same_deposits(flows: Sequence[tuple[str, float]], fund: Sequence[tuple[str, float]],
                  days: Sequence[str]) -> list[float]:  # fmt: skip
    """What a fund would be worth on each day, had the same money gone into it and out of it.

    `fund` holds total-return prices, so its dividends are reinvested. Money moves at the close of
    the day it arrived, or of the next trading day; until then it waits as cash.
    """
    fund_days, prices = [d for d, _ in fund], [p for _, p in fund]
    if not flows or not fund:
        raise ReturnError("There is nothing to compare yet.")
    if fund_days[0] > min(d for d, _ in flows):
        first = bisect_left(fund_days, min(d for d, _ in flows))
        if days_between(min(d for d, _ in flows), fund_days[first]) > WAIT_DAYS:
            raise ReturnError(f"The fund's prices start on {fund_days[0]}, after your first money "
                              "went in.")  # fmt: skip
    waiting = sorted(flows)
    units, result, settled = 0.0, [], 0
    for day in days:
        now = bisect_right(fund_days, day)
        cash = 0.0
        while settled < len(waiting) and waiting[settled][0] <= day:
            when = bisect_left(fund_days, waiting[settled][0])
            if when >= now:
                break
            units += waiting[settled][1] / prices[when]
            settled += 1
            done = settled == len(waiting) or bisect_left(fund_days, waiting[settled][0]) != when
            if done and units * prices[when] < -SMALLEST:
                raise ReturnError(
                    f"By {fund_days[when]} you had taken out more than the fund would have held, "
                    "so the two cannot be compared in dollars."
                )
        for when, amount in waiting[settled:]:
            if when > day:
                break
            cash += amount
        result.append(units * prices[now - 1] + cash if now else cash)
    return result


def equal_holdings(values: Sequence[float]) -> float | None:
    """How many equal-sized holdings would be spread as widely: 1 ÷ the sum of squared shares."""
    total = math.fsum(values)
    return total**2 / math.fsum(v * v for v in values) if total > 0 else None
