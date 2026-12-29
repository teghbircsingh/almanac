"""The health section: fixed questions with fixed limits, each answered good, watch or unknown.

The limits are common rules of thumb, not laws. They are shown beside each answer.
"""

from statistics import stdev

LARGE_COMPANY, LARGE_SECTOR, HIDDEN = 0.20, 0.40, 0.25
MUCH_CASH, FEW_HOLDINGS, ALIKE = 0.25, 5, 0.6
BIG_BETA, BELOW_HIGH, UNUSUAL, USUAL_DAYS = 1.3, -0.10, 3, 60
MUCH_TWICE = 0.10
NOT_COVERED = ("Upcoming events, such as earnings dates: planned with the calendar.",)


def _check(name: str, title: str, watch: bool | None, text: str, rule: str) -> dict:
    tone = "unknown" if watch is None else "watch" if watch else "good"
    return {"id": name, "title": title, "tone": tone, "text": text, "rule": rule}


def _pct(value: float) -> str:
    return f"{abs(value):.0%}" if abs(value) >= 0.095 or not value else f"{abs(value):.1%}"


def urgent_first(checks: list[dict]) -> list[dict]:
    order = {"watch": 0, "unknown": 1, "good": 2}
    return sorted(checks, key=lambda c: order[c["tone"]])


def unusual_move(split_adjusted: list[float]) -> tuple[float, float] | None:
    """(the latest daily change, the usual size), when the change is far outside the usual."""
    recent = split_adjusted[-USUAL_DAYS - 2 :]
    if len(recent) < USUAL_DAYS + 2:
        return None
    moves = [b / a - 1 for a, b in zip(recent, recent[1:], strict=False)]
    usual = stdev(moves[:-1])
    return (moves[-1], usual) if abs(moves[-1]) > UNUSUAL * usual > 0 else None


def ratings_check(rated: list[dict]) -> dict | None:
    """What Almanac's own outlook says about the companies held."""
    if not rated:
        return None
    selling = [r for r in rated if r["lean"] == "sell"]
    known = [r for r in rated if r["lean"]]
    names = ", ".join(r["ticker"] for r in selling)
    return _check(
        "ratings", "Does Almanac's outlook lean against anything?",
        bool(selling) if known else None,
        f"It leans sell on {names}. Read the reasons on the company page." if selling else
        f"It leans sell on none of the {len(known)} companies it could rate." if known else
        "It has too little data to rate any of these companies.",
        "Watch when a long-term rating leans sell. In our test on past data these ratings did not "
        "reliably beat owning everything.")  # fmt: skip


def health(holdings: list[dict], exposure: dict, risk: dict, missing: list[str],
           cash: float | None, unusual: list[dict], inside: dict | None = None,
           ) -> list[dict]:  # fmt: skip
    """`holdings` have weights; `unusual` lists holdings whose latest move stands out.

    `inside` is what the same-bet checker found. Once a fund is open, its companies count too.
    """
    limit = f"Watch when one holding is over {LARGE_COMPANY:.0%}."
    if missing:
        have = "has" if len(missing) == 1 else "have"
        text = f"Unknown until {', '.join(missing)} {have} a price."
        return [_check("prices", "Is everything priced?", None, text,
                       "Shares of the total need a price for every holding.")]  # fmt: skip
    out = []
    opened = inside is not None and inside["opened"]
    companies = [h for h in holdings if h["sector"]]
    other = [h for h in holdings if (h["ticker"] in inside["closed"] if inside else
                                     not h["sector"])]  # fmt: skip
    if opened and inside["top"]:
        top = inside["top"]
        out.append(_check(
            "company", "Does one company decide a lot?", top["weight"] > LARGE_COMPANY,
            f"Counting what your funds hold, your largest company, {top['name']}, is "
            f"{_pct(top['weight'])} of the total. If it halved, you would lose "
            f"{_pct(top['weight'] / 2)}.", limit))  # fmt: skip
        if first := inside["sector"]:
            out.append(_check(
                "sector", "Does one sector decide a lot?", first["weight"] > LARGE_SECTOR,
                f"Counting what your funds hold, your largest known sector, {first['name']}, is at "
                f"least {_pct(first['weight'])} of the total.",
                f"Watch when one sector is over {LARGE_SECTOR:.0%}."))  # fmt: skip
    elif companies:
        top = max(companies, key=lambda h: h["weight"])
        out.append(_check(
            "company", "Does one company decide a lot?", top["weight"] > LARGE_COMPANY,
            f"Your largest company, {top['ticker']}, is {_pct(top['weight'])} of the total. If it "
            f"halved, you would lose {_pct(top['weight'] / 2)}.", limit))  # fmt: skip
        first = next(s for s in exposure["sectors"] if s["known"])
        out.append(_check(
            "sector", "Does one sector decide a lot?", first["weight"] > LARGE_SECTOR,
            f"Your largest sector, {first['name']}, is {_pct(first['weight'])} of the total.",
            f"Watch when one sector is over {LARGE_SECTOR:.0%}."))  # fmt: skip
    hidden = sum(h["weight"] for h in other)
    out.append(_check(
        "hidden", "Can Almanac see what you own?", hidden > HIDDEN,
        f"{_pct(hidden)} is in {', '.join(h['ticker'] for h in other)}. Each is a fund, or a "
        "company you have not downloaded. A fund may be widely spread, or hold the companies you "
        "already own. Open them under Same bet?." if other else
        "Yes. Every holding is a known company or a fund whose report you opened." if opened else
        "Yes. Every holding is a known company.",
        f"Watch when more than {HIDDEN:.0%} is unknown."))  # fmt: skip
    if inside is not None:
        twice = sum(t["weight"] for t in inside["twice"])
        names = ", ".join(f"{t['name']} ({' and '.join(t['tickers'][:3])})"
                          for t in inside["twice"][:3])  # fmt: skip
        out.append(_check(
            "twice", "Do you own the same company twice?",
            True if twice > MUCH_TWICE else None if other else False,
            f"{_pct(twice)} of the total is in companies you hold in more than one way, such as "
            f"{names}." if inside["twice"] else
            f"Unknown until you open {', '.join(h['ticker'] for h in other)}." if other else
            "No company appears in two of your holdings.",
            f"Watch above {MUCH_TWICE:.0%}. It means less spread than the number of holdings "
            "suggests."))  # fmt: skip
    equal = inside["equal"] if opened else exposure["equal_holdings"]
    count = "Your holdings, funds included," if opened else f"Your {len(holdings)} holdings"
    out.append(_check(
        "spread", "Is it spread out?", equal < FEW_HOLDINGS if equal and not other else None,
        "This cannot be judged while something you hold is not opened, or holds no shares."
        if other or not equal else f"{count} are spread about as well as {equal:.1f} equal "
        f"{'companies' if opened else 'ones'}.",
        f"Watch below {FEW_HOLDINGS}. Not judged while a fund is not opened."))  # fmt: skip
    average = exposure["correlation"]["average"]
    out.append(_check(
        "alike", "Do your holdings move together?", None if average is None else average > ALIKE,
        exposure["correlation"]["missing"] if average is None else
        f"Their average correlation over the past year is {average:.2f}.".replace("-", "−"),
        f"Watch above {ALIKE}. In a crisis it usually rises."))  # fmt: skip
    slope = risk["beta"]["value"]
    out.append(_check(
        "beta", "Does it swing more than the market?", None if slope is None else slope > BIG_BETA,
        risk["beta"]["missing"] if slope is None else
        f"For each 1% the market moved, this portfolio moved about {slope:.2f}%."
        .replace("-", "−"), f"Watch when beta is over {BIG_BETA}."))  # fmt: skip
    now = risk["fall"]["now"]
    out.append(_check(
        "below", "Is it far below its high?", None if now is None else now <= BELOW_HIGH,
        risk["fall"]["missing"] if now is None else
        "It is at its highest point so far, not counting deposits." if now > -0.0005 else
        f"It is {_pct(now)} below its highest point, not counting deposits.",
        f"Watch from {-BELOW_HIGH:.0%} below."))  # fmt: skip
    if cash is not None:
        out.append(_check(
            "cash", "How much is in cash?", not 0 <= cash <= MUCH_CASH,
            "Cash is below zero, so a deposit is probably missing." if cash < 0 else
            f"{_pct(cash)} is cash. It softens falls and holds back gains.",
            f"Watch above {MUCH_CASH:.0%}. That can be a choice, not a mistake."))  # fmt: skip
    moves = [f"{u['ticker']} moved {'+' if u['change'] > 0 else '−'}{abs(u['change']):.1%} on "
             f"{u['day']}, against a usual {u['usual']:.1%}" for u in unusual]  # fmt: skip
    out.append(_check(
        "unusual", "Did anything unusual happen?", bool(moves),
        "; ".join(moves) + ". Look for news before drawing conclusions." if moves else
        "No holding's latest daily move stands out.",
        f"Watch when the latest move is over {UNUSUAL} times its usual size over "
        f"{USUAL_DAYS} days."))  # fmt: skip
    return urgent_first(out)
