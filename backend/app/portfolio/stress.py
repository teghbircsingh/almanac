"""What-if falls. Simple sums with the assumptions beside them, never predictions.

Two kinds: a fall you choose, and today's holdings put through a fall that really happened.
"""

from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass, field

from ..compare.statistics import aligned_returns
from .ledger import apart
from .risk import beta
from .view import OLD_PRICE_DAYS

BETA_DAYS, FEWEST_DAYS = 252, 60
# Closing highs and lows of the S&P 500. The size of each fall is read from stored prices.
EPISODES = (
    ("2020", "The pandemic, early 2020", "2020-02-19", "2020-03-23",
     "A sudden stop of the economy, in five weeks."),
    ("2022", "Fast rising interest rates, 2022", "2022-01-03", "2022-10-12",
     "Inflation and higher rates, over nine months. Costly growth shares fell most."),
    ("2025", "The tariff shock, spring 2025", "2025-02-19", "2025-04-08",
     "Worry about trade, in seven weeks."),
)  # fmt: skip


@dataclass
class Asset:
    security_id: int
    ticker: str
    value: float
    sector: str | None
    days: list[tuple[str, float]]  # total-return prices
    spin_offs: frozenset[str] = frozenset()
    beta: float | None = None
    beta_days: int = 0
    beta_range: tuple[float, float] | None = field(default=None)
    inside: dict[str, float] | None = None  # for an opened fund, the known share of each sector

    def share_in(self, sector: str) -> float:
        if self.inside is not None:
            return self.inside.get(sector, 0.0)
        return float(self.sector == sector)


def measure_beta(asset: Asset, fund: Sequence[tuple[str, float]]) -> None:
    rows = aligned_returns(asset.days, fund, skip=asset.spin_offs)[-BETA_DAYS:]
    asset.beta_days = len(rows)
    if len(rows) >= FEWEST_DAYS:
        found = beta([r[1] for r in rows], [r[2] for r in rows])
        if found:
            asset.beta, asset.beta_range = found[0], found[1:]


def change_between(days: Sequence[tuple[str, float]], start: str, end: str) -> float | None:
    """The return between two days, or None when either has no recent price."""
    found = []
    for wanted in (start, end):
        i = bisect_right(days, wanted, key=lambda d: d[0])
        if not i or apart(days[i - 1][0], wanted) > OLD_PRICE_DAYS:
            return None
        found.append(days[i - 1][1])
    return found[1] / found[0] - 1


def _like_market(asset: Asset, market: float) -> tuple[float, str]:
    """A share can lose everything, but not more."""
    if asset.beta is None:
        return max(market, -1.0), "Assumed to move like the market: too few shared prices"
    return (max(asset.beta * market, -1.0),
            f"Beta {asset.beta:.2f} × the market".replace("-", "−"))  # fmt: skip


def _scenario(kind: str, title: str, assumes: str, assets: Sequence[Asset], total: float,
              effect, **more) -> dict:  # fmt: skip
    rows = []
    for a in assets:
        change, how = effect(a)
        rows.append({"ticker": a.ticker, "change": change, "amount": a.value * change, "how": how})
    amount = sum(r["amount"] for r in rows)
    rows.sort(key=lambda r: r["amount"])
    return {"id": kind, "title": title, "assumes": assumes, "amount": amount,
            "percent": amount / total if total > 0 else None, "rows": rows,
            "guessed": [r["ticker"] for r in rows if r["how"].startswith("Assumed")],
            **more}  # fmt: skip


def scenarios(assets: Sequence[Asset], total: float, fund: Sequence[tuple[str, float]],
              market: float, sector: str | None, sector_fall: float, security: int | None,
              company_fall: float) -> list[dict]:  # fmt: skip
    """`total` includes cash, which no scenario changes. Falls are given as positive shares."""
    out = [_scenario(
        "market", f"The whole market falls {market:.0%}",
        "Each holding moves by its beta: how far it has usually moved for each 1% of the market. "
        "In a real crisis many shares fall more than that.",
        assets, total, lambda a: _like_market(a, -market),
    )]  # fmt: skip
    if sector:

        def in_sector(a: Asset) -> tuple[float, str]:
            share = a.share_in(sector)
            if a.inside is not None:
                return -sector_fall * share, f"{share:.0%} of this fund is known to be in it"
            if share:
                return -sector_fall, "In this sector"
            return 0.0, a.sector or "Not known to be in this sector"

        out.append(_scenario(
            "sector", f"{sector} falls {sector_fall:.0%}",
            "Only what Almanac puts in this sector falls. Funds count for the part it knows, "
            "once you open them under Same bet?.",
            assets, total, in_sector,
        ))  # fmt: skip
    if hit := next((a for a in assets if a.security_id == security), None):
        out.append(_scenario(
            "company", f"{hit.ticker} alone falls {company_fall:.0%}",
            "Bad news about one holding, while everything else stays the same.",
            assets, total,
            lambda a: (-company_fall, "The one that falls") if a is hit else (0.0, "No change"),
        ))  # fmt: skip
    for kind, title, start, end, about in EPISODES:
        fell = change_between(fund, start, end)

        def replay(a: Asset, start=start, end=end, fell=fell) -> tuple[float, str]:
            own = change_between(a.days, start, end)
            if own is not None:
                return own, "What it did then"
            change, how = _like_market(a, fell)
            return change, how if a.beta is None else f"No price then, so estimated: {how}"

        if fell is None and any(change_between(a.days, start, end) is None for a in assets):
            out.append({"id": kind, "title": title, "assumes": about, "amount": None,
                        "percent": None, "rows": [], "guessed": [], "market": None,
                        "from": start, "to": end,
                        "missing": "Some holdings have no price from then, and the market fund, "
                                   "which would fill the gap, has none either."})  # fmt: skip
            continue
        out.append(_scenario(
            kind, title, f"{about} Today's holdings, moved as they did then.", assets, total,
            replay, **{"market": fell, "from": start, "to": end},
        ))  # fmt: skip
    return [{"missing": None, "market": None, "from": None, "to": None, **s} for s in out]
