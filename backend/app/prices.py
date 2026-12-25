"""Adjusted prices, worked out from prices as traded plus splits and dividends.

Split-adjusted: what the price would have been with today's number of shares.
Total return: also assumes each dividend bought more shares at the close before it
was detached. This is the standard back-adjustment method.
"""

import sqlite3
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Day:
    day: str
    close: float  # as traded
    split_adjusted: float
    total_return: float


def split_ratio(text: str) -> Fraction:
    new, old = (Fraction(part) for part in text.split(":"))
    if new <= 0 or old <= 0:
        raise ValueError(f"impossible split ratio: {text}")
    return new / old


def adjust(
    closes: list[tuple[str, float]],
    splits: list[tuple[str, str]],
    dividends: list[tuple[str, str]],
) -> list[Day]:
    """Work backwards from the newest day. Input days must be in order."""
    result: list[Day] = []
    shares, reinvested = 1.0, 1.0
    splits, dividends = sorted(splits), sorted(dividends)
    # An event after the newest price has not affected any price we hold.
    newest = closes[-1][0] if closes else ""
    splits = [s for s in splits if s[0] <= newest]
    dividends = [d for d in dividends if d[0] <= newest]
    for day, close in reversed(closes):
        # An event on day X changes the price from X on, so it adjusts the days before X.
        # A split on the same day comes first: the dividend is per new share.
        ratio = 1.0
        while splits and splits[-1][0] > day:
            ratio *= float(split_ratio(splits.pop()[1]))
        paid = 0.0
        while dividends and dividends[-1][0] > day:
            paid += float(dividends.pop()[1])
        shares *= ratio
        if paid and paid < close / ratio:
            reinvested *= 1 - paid / (close / ratio)
        adjusted = close / shares
        result.append(Day(day, close, adjusted, adjusted * reinvested))
    return result[::-1]


def history(conn: sqlite3.Connection, security_id: int, source_id: str = "alpaca") -> list[Day]:
    closes = [
        (r["day"], r["close"])
        for r in conn.execute(
            "SELECT day, close FROM prices_daily WHERE security_id = ? AND source_id = ? "
            "ORDER BY day",
            (security_id, source_id),
        )
    ]
    events = conn.execute(
        "SELECT kind, effective_on, ratio, cash_amount, detail FROM corporate_actions "
        "WHERE security_id = ? AND source_id = ?",
        (security_id, source_id),
    ).fetchall()
    return adjust(
        closes,
        [(e["effective_on"], e["ratio"]) for e in events if e["kind"] == "split"],
        [(e["effective_on"], e["cash_amount"]) for e in events if e["kind"] == "cash_dividend"],
    )
