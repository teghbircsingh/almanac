"""How two shares moved together, from the prices already on this Mac."""

import sqlite3

from .. import prices
from ..companies import main_security
from ..ingest.alpaca import MARKET_FUND, market_fund
from .statistics import (
    ROLLING,
    UNSTABLE,
    WINDOWS,
    aligned_returns,
    biggest_day,
    correlation,
    likely_range,
    rolling,
    strength,
    without,
)

LIMITS = (
    "A correlation shows that two shares moved together. It never shows why, or that one caused "
    "the other.",
    "The past number can change quickly, most of all in a crisis, when many shares fall together.",
    "Only days on which both shares traded are used. Dividends and splits are included.",
    "The likely range assumes calm, independent days, so the real uncertainty is larger.",
)


def _security_days(conn: sqlite3.Connection, security_id: int | None) -> list[tuple[str, float]]:
    if security_id is None:
        return []
    return [(d.day, d.total_return) for d in prices.history(conn, security_id)]


def _spin_offs(conn: sqlite3.Connection, *securities: int | None) -> frozenset[str]:
    return frozenset(
        r[0] for s in securities if s is not None
        for r in conn.execute("SELECT effective_on FROM corporate_actions WHERE kind = 'spin_off' "
                              "AND security_id = ?", (s,)))  # fmt: skip


def _signed(value: float) -> str:
    return f"{value:.2f}".replace("-", "−")


def _window(label: str, size: int, rows: list[tuple], market: list[tuple]) -> dict:
    out = {"label": label, "days": size, "value": None, "range": None, "missing": None,
           "from": None, "to": None, "market": None, "market_range": None,
           "market_missing": None, "words": None, "biggest": None}  # fmt: skip
    if len(rows) < size:
        out["missing"] = f"Needs {size:,} shared trading days. There are {len(rows):,}."
        return out
    part = rows[-size:]
    r = correlation([p[1] for p in part], [p[2] for p in part])
    out |= {"from": part[0][0], "to": part[-1][0]}
    if r is None:
        out["missing"] = "One of the two prices did not move, so there is nothing to compare."
        return out
    out |= {"value": r, "range": likely_range(r, size)}
    out["words"] = f"{_signed(r)} means {strength(r)}."
    out["biggest"] = biggest_day(part)
    # The market must cover exactly the same days, or the two numbers could not be compared.
    same = {row[0]: row for row in market}
    if any(p[0] not in same for p in part):
        out["market_missing"] = (
            "The market fund has no prices for all of these days. Update it below."
            if market else "Prices of the market fund have not been downloaded yet."
        )  # fmt: skip
        return out
    a, b, m = zip(*(same[p[0]][1:] for p in part), strict=True)
    r_ab, r_am, r_bm = correlation(a, b), correlation(a, m), correlation(b, m)
    if None not in (r_ab, r_am, r_bm) and (left := without(r_ab, r_am, r_bm)) is not None:
        out |= {"market": left, "market_range": likely_range(left, size, 1)}
    else:
        out["market_missing"] = "This cannot be worked out for these days."
    return out


def _market_words(year: dict) -> str | None:
    if year["market"] is None or year["value"] is None:
        return None
    before, after = year["value"], year["market"]
    text = (f"Over one year the correlation is {_signed(before)}, and {_signed(after)} after "
            "taking out the whole market.")  # fmt: skip
    low, high = year["market_range"] or (0, 0)
    if low <= 0 <= high:
        return text + " What is left could be chance, so the market may explain all of it."
    if abs(after) < abs(before) - 0.1:
        return text + " The market explains part of it, but not all."
    if abs(after) > abs(before) + 0.1:
        return text + " The market was hiding part of the pattern between these two."
    return text + " The market explains little of it."


def movement(conn: sqlite3.Connection, a: int | None, b: int | None) -> dict:
    """`a` and `b` are company ids, or None when a company has not been downloaded."""
    empty = {"missing": None, "limits": LIMITS}
    if a is None or b is None:
        return {**empty, "missing": "Both companies must be downloaded before their prices can be "
                                    "compared."}  # fmt: skip
    first, second = main_security(conn, a), main_security(conn, b)
    one, two = _security_days(conn, first), _security_days(conn, second)
    if not one or not two:
        return {**empty, "missing": "Prices of both companies are needed, and at least one has "
                                    "none on this Mac."}  # fmt: skip
    fund = market_fund(conn)
    index = _security_days(conn, fund)
    skip = _spin_offs(conn, first, second)
    rows = aligned_returns(one, two, skip=skip)
    market = aligned_returns(one, two, index, skip=skip) if index else []
    if len(rows) < WINDOWS[0][2]:
        return {**empty, "missing": f"The two share only {len(rows)} trading days with prices. At "
                                    f"least {WINDOWS[0][2]} are needed."}  # fmt: skip
    windows = [{"id": i, **_window(label, size, rows, market)} for i, label, size in WINDOWS]
    longest = WINDOWS[-1][2]
    line = rolling(rows[-(longest + ROLLING) :])
    values = [v for _, v in line]
    spread = max(values) - min(values) if values else None
    stable = None
    if len(line) > 26:  # at least half a year of weekly points
        ends = f"between {_signed(min(values))} and {_signed(max(values))}"
        stable = (f"The 90-day correlation has moved {ends}. "
                  + ("That is unstable: do not rely on one number."
                     if spread >= UNSTABLE else "That is fairly steady."))  # fmt: skip
    year = windows[3]
    return {
        **empty, "source": "Alpaca", "freshness": "End of day", "to": rows[-1][0],
        "from": rows[0][0], "count": len(rows), "left_out": len(skip), "windows": windows,
        "rolling": [{"day": d, "value": v} for d, v in line], "rolling_days": ROLLING,
        "stability": stable, "unstable": None if stable is None else spread >= UNSTABLE,
        "points": [[d, x, y] for d, x, y in rows[-longest:]],
        "market_fund": {"ticker": MARKET_FUND[0], "name": MARKET_FUND[1],
                        "to": index[-1][0] if index else None},
        "market_words": _market_words(year),
    }  # fmt: skip
