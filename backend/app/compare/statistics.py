"""Correlation of daily returns, with no database and no company knowledge.

- Returns, never prices: two prices that both rise for years look alike whatever they do.
- Only days on which both shares traded. A return runs from one shared day to the next, so a day
  missing on one side cannot shift the two series against each other.
- Returns include dividends and are adjusted for splits.
"""

import math
from collections.abc import Sequence
from statistics import fmean, pstdev

WINDOWS = (
    ("30d", "30 days", 30), ("90d", "90 days", 90), ("180d", "180 days", 180),
    ("1y", "1 year", 252), ("3y", "3 years", 756), ("5y", "5 years", 1260),
)  # fmt: skip
ROLLING = 90
UNSTABLE = 0.4  # a gap between the highest and lowest 90-day value that we call unstable


def aligned_returns(
    *series: Sequence[tuple[str, float]], skip: frozenset[str] = frozenset()
) -> list[tuple]:
    """(day, return of each series) between days on which every series has a price.

    A return that spans a day in `skip` is left out: on a spin-off day the price falls by the value
    handed out, which is not a loss.
    """
    if not series or not all(series):
        return []
    maps = [dict(s) for s in series]
    days = sorted(set(maps[0]).intersection(*maps[1:]))
    out = []
    for before, day in zip(days, days[1:], strict=False):
        if any(before < s <= day for s in skip):
            continue
        out.append((day, *(m[day] / m[before] - 1 for m in maps)))
    return out


def correlation(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    """Pearson's r. None when one side never moved."""
    n = len(xs)
    if n < 3 or n != len(ys):
        return None
    mx, my = fmean(xs), fmean(ys)
    sxx = math.fsum((x - mx) ** 2 for x in xs)
    syy = math.fsum((y - my) ** 2 for y in ys)
    if sxx <= 1e-18 or syy <= 1e-18:
        return None
    sxy = math.fsum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True))
    return max(-1.0, min(1.0, sxy / math.sqrt(sxx * syy)))


def likely_range(r: float, n: int, controls: int = 0) -> tuple[float, float] | None:
    """95% range by Fisher's transformation. Assumes independent, roughly normal days."""
    free = n - controls - 3
    if free < 1 or abs(r) >= 1:
        return None
    middle, reach = math.atanh(r), 1.959964 / math.sqrt(free)
    return math.tanh(middle - reach), math.tanh(middle + reach)


def without(r_ab: float, r_am: float, r_bm: float) -> float | None:
    """Partial correlation: what is left of A and B after removing what each shares with M."""
    rest = (1 - r_am**2) * (1 - r_bm**2)
    if rest <= 1e-12:
        return None
    return max(-1.0, min(1.0, (r_ab - r_am * r_bm) / math.sqrt(rest)))


def rolling(rows: Sequence[tuple], size: int = ROLLING, every: int = 5) -> list[tuple[str, float]]:
    """The correlation of the last `size` days, once a week, always ending on the newest day."""
    out = []
    for end in range(len(rows), size - 1, -every):
        part = rows[end - size : end]
        r = correlation([p[1] for p in part], [p[2] for p in part])
        if r is not None:
            out.append((part[-1][0], r))
    return out[::-1]


def strength(r: float) -> str:
    size = abs(r)
    word = ("almost no" if size < 0.2 else "a weak" if size < 0.4 else
            "a moderate" if size < 0.7 else "a strong")  # fmt: skip
    if size < 0.2:
        return f"{word} pattern"
    return f"{word} tendency to move " + ("together" if r > 0 else "in opposite directions")


def biggest_day(rows: list[tuple]) -> dict | None:
    """The day with the most unusual move, and the correlation without it."""
    sides = [[r[i] for r in rows] for i in (1, 2)]
    middle = [fmean(s) for s in sides]
    spread = [pstdev(s) for s in sides]
    if len(rows) < 4 or not all(spread):
        return None

    def unusual(i: int) -> float:
        return max(abs(sides[k][i] - middle[k]) / spread[k] for k in (0, 1))

    top = max(range(len(rows)), key=unusual)
    left = correlation(*([v for i, v in enumerate(s) if i != top] for s in sides))
    return {"day": rows[top][0], "a": rows[top][1], "b": rows[top][2], "without": left}
