"""Tests an assumption against reported figures. Pure rules: no database and no dates of today.

Only periods reported after the assumption was written count. What was already known when you
wrote it proves nothing about whether you were right.
"""

from datetime import date

from ..fundamentals.metrics import METRICS, NOT_FOR_FINANCIALS, _one, is_financial

RATIOS = {m.id: m for m in METRICS}
LINES = {"revenue": "money", "net_income": "money", "free_cash_flow": "money",
         "total_debt": "money", "shares_diluted": "shares"}  # fmt: skip
UNITS = {**{m.id: m.unit for m in METRICS}, **LINES}
ONLY_YEARLY = {"return_on_equity"}  # one quarter of profit on a year's equity means little
TESTS = ("at_least", "at_most", "rises", "falls")
SUPPORTED, PARTLY, CONTRADICTED = "supported", "partly", "contradicted"
TOO_EARLY, UNKNOWN, REVIEW, DROPPED = "too_early", "unknown", "review", "dropped"
STATUSES = {
    SUPPORTED: "Supported", PARTLY: "Partly supported", CONTRADICTED: "Contradicted",
    TOO_EARLY: "Too early to say", UNKNOWN: "Not enough information", REVIEW: "Needs your review",
    DROPPED: "Dropped",
}  # fmt: skip


def _year_before(periods: list[dict], i: int) -> int | None:
    """The same period a year earlier. A quarter against the one before it would show seasons."""
    end = date.fromisoformat(periods[i]["end"])
    for j in range(i + 1, len(periods)):
        if 350 <= (end - date.fromisoformat(periods[j]["end"])).days <= 380:
            return j
    return None


def _value(measure: str, periods: list[dict], i: int, sic: str | None):
    """(value, reason it is missing, the figures used)"""
    period, before = periods[i], _year_before(periods, i)
    earlier = None if before is None else periods[before]
    if measure in LINES:
        figure = period["figures"].get(measure)
        if figure is None:
            return None, "This figure is not in the SEC's data for this period.", []
        return figure["value"], None, [figure]
    ratio = RATIOS[measure]
    if is_financial(sic) and not ratio.financials:
        return None, NOT_FOR_FINANCIALS, []
    value, missing = _one(ratio, period, earlier)
    used = [period["figures"][x] for x in ratio.lines if x in period["figures"]]
    if earlier and ratio.kind in ("growth", "average"):
        used += [earlier["figures"][x] for x in ratio.lines[-1:] if x in earlier["figures"]]
    return value, missing, used


def reading(measure: str, periods: list[dict], i: int, sic: str | None) -> dict:
    """One period's value, with its source."""
    value, missing, used = _value(measure, periods, i, sic)
    newest = max(used, key=lambda f: f["filed_on"], default=None) if value is not None else None
    return {
        "label": periods[i]["label"], "end": periods[i]["end"], "value": value, "missing": missing,
        "form": newest and newest["form"], "filed_on": newest and newest["filed_on"],
        "url": newest and newest["url"],
        "restated": value is not None and any(f["earlier"] for f in used),
    }  # fmt: skip


def results(measure: str, test: str, level: float | None, known_to: str | None,
            periods: list[dict], sic: str | None) -> list[dict]:  # fmt: skip
    """Every period reported since, oldest first. `passed` is None when it cannot be judged."""
    out = []
    for i in reversed(range(len(periods))):
        if known_to and periods[i]["end"] <= known_to:
            continue
        found = {**reading(measure, periods, i, sic), "compared": None, "passed": None}
        value = found["value"]
        if test in ("at_least", "at_most"):
            found["compared"] = level
        elif (j := _year_before(periods, i)) is not None:
            before = reading(measure, periods, j, sic)
            found["compared"] = before["value"]
            if value is not None and before["value"] is None:
                found["missing"] = "The same figure a year earlier is unavailable."
        elif value is not None:
            found["missing"] = "There is no matching period a year earlier."
        target = found["compared"]
        if value is not None and target is not None:
            found["passed"] = {"at_least": value >= target, "at_most": value <= target,
                               "rises": value > target, "falls": value < target}[test]  # fmt: skip
        out.append(found)
    return out


def status(checked: list[dict]) -> str:
    known = [r["passed"] for r in checked if r["passed"] is not None]
    if not checked:
        return TOO_EARLY
    if not known:
        return UNKNOWN
    if all(known):
        return SUPPORTED
    if not any(known):
        return CONTRADICTED
    # It held before and just failed: exactly the moment to look again.
    return PARTLY if known[-1] else REVIEW


def verdict(items: list[dict]) -> dict:
    """What the assumptions together say about the thesis, before any look at the price."""
    active = [a for a in items if a["status"] != DROPPED]
    broken = [a for a in active if a["breaks"] and a["status"] == CONTRADICTED]
    doubtful = [a for a in active if a["status"] in (CONTRADICTED, REVIEW)]
    good = [a for a in active if a["status"] in (SUPPORTED, PARTLY)]
    if not active:
        return {"id": "none", "label": "Nothing to check",
                "text": "This thesis has no assumptions to test yet."}  # fmt: skip
    if broken:
        return {"id": "broken", "label": "Broken by your own rule",
                "text": f"You wrote that the thesis fails if this proves wrong: "
                        f"“{broken[0]['statement']}”."}  # fmt: skip
    if doubtful:
        n = len(doubtful)
        return {"id": "look", "label": "Needs another look",
                "text": f"{n} of {len(active)} assumptions {'is' if n == 1 else 'are'} "
                        "contradicted or waiting for your review."}  # fmt: skip
    if good:
        rest = len(active) - len(good)
        return {"id": "holding", "label": "Holding so far",
                "text": f"{len(good)} of {len(active)} assumptions held up in what was reported "
                        "since." + (f" {rest} cannot be judged yet." if rest else "")}  # fmt: skip
    return {"id": "early", "label": "Too early to say",
            "text": "Nothing reported since then can judge the assumptions yet."}  # fmt: skip


def against_price(state: str, change: float | None) -> str | None:
    """A price move and a thesis are two different things, so say when they disagree."""
    if change is None or abs(change) < 0.10:
        return None
    if change < 0 and state == "holding":
        return ("The shares fell, but the assumptions still hold. A lower price alone does not "
                "make the reasoning wrong. Others may know something your assumptions do not "
                "cover.")  # fmt: skip
    if change > 0 and state in ("broken", "look"):
        return ("The shares rose while the assumptions weakened. A rising price can hide a "
                "business that is getting worse.")  # fmt: skip
    if change < 0 and state in ("broken", "look"):
        return "The shares fell and the assumptions weakened as well."
    if change > 0 and state == "holding":
        return ("The shares rose and the assumptions hold. That is not proof that one caused the "
                "other.")  # fmt: skip
    return "The price moved before anything was reported that could test the assumptions."
