"""The same-bet checker: what you own once your funds are opened up. Pure math, no database.

Every holding is split into parts that add up to it exactly: shares of companies, funds inside the
fund, bonds, cash and the rest. A company held directly and through funds is added up once.
"""

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

# Parts that are not shares of a named company.
CLOSED, FUNDS, BONDS, CASH, DERIVATIVES, OTHER = (
    "closed", "funds", "bonds", "cash", "derivatives", "other")  # fmt: skip
PART_NAMES = {
    CLOSED: "Not opened", FUNDS: "Other funds inside your funds", BONDS: "Bonds",
    CASH: "Cash and rounding inside funds", DERIVATIVES: "Derivatives", OTHER: "Other",
}  # fmt: skip


@dataclass
class Holding:
    """One line of the portfolio. `inside` gives each company's share of it; 1 for a plain share."""

    ticker: str
    weight: float  # of the whole portfolio, cash included
    inside: dict[str, float] = field(default_factory=dict)
    parts: dict[str, float] = field(default_factory=dict)
    is_fund: bool = False


def fund(ticker: str, weight: float, rows: Iterable[tuple[str, str, float]],
         other: dict[str, float]) -> Holding:  # fmt: skip
    """`rows` are (company, share or fund, percent). What is left to 100% counts as cash."""
    inside: dict[str, float] = {}
    funds = []
    for key, kind, percent in rows:
        if kind == "fund":
            funds.append(percent / 100)
        else:
            inside[key] = inside.get(key, 0.0) + percent / 100
    parts = {
        FUNDS: math.fsum(funds), BONDS: other.get("bond", 0) / 100,
        DERIVATIVES: other.get("derivative", 0) / 100, OTHER: other.get("other", 0) / 100,
    }  # fmt: skip
    parts[CASH] = 1 - math.fsum(inside.values()) - math.fsum(parts.values())
    return Holding(ticker, weight, inside, parts, True)


def direct(ticker: str, weight: float, company: str) -> Holding:
    return Holding(ticker, weight, {company: 1.0})


def closed(ticker: str, weight: float) -> Holding:
    return Holding(ticker, weight, {}, {CLOSED: 1.0})


def companies(holdings: Sequence[Holding]) -> list[dict]:
    """Every company once, largest first, with the holdings it comes from."""
    found: dict[str, dict] = {}
    for h in holdings:
        for key, share in h.inside.items():
            row = found.setdefault(key, {"key": key, "direct": 0.0, "routes": []})
            if not h.is_fund:
                row["direct"] += h.weight * share
            row["routes"].append({"ticker": h.ticker, "weight": h.weight * share, "share": share,
                                  "fund": h.is_fund})  # fmt: skip
    for row in found.values():
        row["weight"] = math.fsum(r["weight"] for r in row["routes"])
        row["routes"].sort(key=lambda r: (r["fund"], -r["weight"], r["ticker"]))
    return sorted(found.values(), key=lambda r: (-r["weight"], r["key"]))


def parts(holdings: Sequence[Holding]) -> dict[str, float]:
    out = dict.fromkeys(PART_NAMES, 0.0)
    for h in holdings:
        for name, share in h.parts.items():
            out[name] += h.weight * share
    return out


def shared(a: Holding, b: Holding) -> float:
    """How much of two holdings is the same: the smaller share of each company, added up."""
    return math.fsum(max(min(share, b.inside[key]), 0.0)
                     for key, share in a.inside.items() if key in b.inside)  # fmt: skip


def equal_companies(holdings: Sequence[Holding]) -> float | None:
    """How many companies of equal size would be spread as widely, idle cash left out.

    None while something is not opened. Bonds, and cash inside funds, count as widely spread.
    """
    invested = math.fsum(h.weight for h in holdings)
    if invested <= 0 or any(h.parts.get(CLOSED) or h.parts.get(FUNDS, 0) > 0.01 for h in holdings):
        return None
    squares = math.fsum((c["weight"] / invested) ** 2 for c in companies(holdings))
    return 1 / squares if squares > 0 else None


def add(holdings: Sequence[Holding], extra: Holding, value: float, amount: float,
        new_money: bool) -> list[Holding]:  # fmt: skip
    """The portfolio after putting `amount` into `extra`. The weight it came with is ignored."""
    total = value + amount if new_money else value
    out = [Holding(h.ticker, h.weight * value / total, h.inside, h.parts, h.is_fund)
           for h in holdings]  # fmt: skip
    same = next((h for h in out if h.ticker == extra.ticker), None)
    if same:
        same.weight += amount / total
    else:
        out.append(Holding(extra.ticker, amount / total, extra.inside, extra.parts, extra.is_fund))
    return out


MUCH = 0.01  # changes smaller than this are called small


def verdict(equal_before: float | None, equal_after: float | None,
            sector_before: float, sector_after: float) -> dict:  # fmt: skip
    """More, less or mixed concentration, from two measures that can disagree."""
    if equal_before is None or equal_after is None:
        return {"id": "unknown", "label": "Cannot be judged yet",
                "text": "Something in the comparison has not been opened, so its companies are "
                        "unknown."}  # fmt: skip
    spread = equal_after / equal_before - 1
    sector = sector_after - sector_before
    wider, narrower = spread > MUCH, spread < -MUCH
    if (narrower and sector > -MUCH) or (not wider and sector > MUCH):
        return {"id": "more", "label": "Adds to bets you already have",
                "text": "Your money would depend on fewer companies, or more on one "
                        "sector."}  # fmt: skip
    if (wider and sector < MUCH) or (not narrower and sector < -MUCH):
        return {"id": "less", "label": "Spreads your money more widely",
                "text": "Your money would depend less on single companies or on one sector. That "
                        "can still fail in a crisis, when most shares fall together."}  # fmt: skip
    if wider or narrower:
        return {"id": "mixed", "label": "Better in one way, worse in another",
                "text": "The spread over companies and the spread over sectors move in opposite "
                        "directions."}  # fmt: skip
    return {"id": "same", "label": "Changes little",
            "text": "The amount is small, or it holds much the same as you already "
                    "do."}  # fmt: skip
