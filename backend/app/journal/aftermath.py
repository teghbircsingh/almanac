"""What a share did after a decision, beside the market. Pure rules: no database, no opinions."""

from calendar import monthrange
from datetime import date, timedelta

from ..ingest.alpaca import MARKET_FUND
from ..market_hours import session_hours
from ..prices import Day

STEPS = (("month_1", "1 month", 1), ("month_3", "3 months", 3), ("month_6", "6 months", 6),
         ("year_1", "1 year", 12))  # fmt: skip
OLD_PRICE_DAYS = 7
DEFAULT_MONTHS = 12  # when to look back if no holding time was planned
CLOSE_TO_MARKET = 0.05  # differences this small say little either way
SHORT_DAYS = 365
FUND = MARKET_FUND[0]


def add_months(day: date, months: int) -> date:
    """January 31 plus one month is the last day of February."""
    years, month = divmod(day.month - 1 + months, 12)
    year = day.year + years
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def period_name(months: int) -> str:
    size, word = (months // 12, "year") if months % 12 == 0 else (months, "month")
    return f"{size} {word}{'' if size == 1 else 's'}"


def look_back_on(day: str, hold_months: int | None) -> str:
    return add_months(date.fromisoformat(day), hold_months or DEFAULT_MONTHS).isoformat()


def _close_on(days: list[Day], day: str) -> Day | None:
    """The last close on or before that day, unless it is more than a week older."""
    found = next((d for d in reversed(days) if d.day <= day), None)
    if found is None:
        return None
    gap = date.fromisoformat(day) - date.fromisoformat(found.day)
    return found if gap.days <= OLD_PRICE_DAYS else None


def _last_session(day: date) -> date:
    while session_hours(day) is None:
        day -= timedelta(days=1)
    return day


def _between(start: Day, end: Day, fund: dict[str, float]) -> dict:
    """Total return of the share and of the market fund over exactly the same days."""
    value = end.total_return / start.total_return - 1
    market = reason = None
    if not fund:
        reason = f"Prices of {FUND}, the fund that stands for the market, are not on this Mac."
    elif start.day not in fund or end.day not in fund:
        reason = f"{FUND} has no price on this Mac for both days."
    else:
        market = fund[end.day] / fund[start.day] - 1
    return {"from": start.day, "to": end.day, "value": value, "market": market,
            "difference": None if market is None else value - market,
            "market_missing": reason}  # fmt: skip


def aftermath(
    day: str, hold_months: int | None, days: list[Day], fund: list[Day], today: date
) -> dict:
    """One row per time span, counted from the decision. A row is done, waiting or missing."""
    decided, start = date.fromisoformat(day), _close_on(days, day)
    market = {d.day: d.total_return for d in fund}
    wanted = [("week_1", "1 week", decided + timedelta(days=7), False)]
    wanted += [(i, name, add_months(decided, m), m == hold_months) for i, name, m in STEPS]
    if hold_months and hold_months not in [m for *_, m in STEPS]:
        wanted.append(("plan", period_name(hold_months), add_months(decided, hold_months), True))
    wanted.sort(key=lambda w: w[2])

    problem = None
    if not days:
        problem = "Prices of this company are not on this Mac."
    elif start is None:
        problem = "There is no price from the week before this decision, so nothing can be " \
                  "counted from it."  # fmt: skip
    rows = []
    for key, label, target, planned in wanted:
        row = {"id": key, "label": label, "target": target.isoformat(), "planned": planned,
               "state": "missing", "missing": problem}  # fmt: skip
        rows.append(row)
        needed = _last_session(target)
        if needed >= today:
            row |= {"state": "waiting", "missing": None}
        elif start and days[-1].day < needed.isoformat():
            row["missing"] = f"Prices on this Mac end on {days[-1].day}."
        elif start:
            end = _close_on(days, target.isoformat())
            if end is None or end.day <= start.day:
                row["missing"] = "There is no price from the week before this day."
            else:
                row |= {"state": "done", **_between(start, end, market)}
    moved = start is not None and days[-1].day > start.day
    return {
        "missing": problem, "rows": rows,
        "start": start and {"day": start.day, "close": start.close},
        "so_far": _between(start, days[-1], market) if moved else None,
    }  # fmt: skip


def apart(kind: str, quality: str, result: dict | None) -> str:
    """Puts the decision and the result side by side, without letting one judge the other."""
    if result is None:
        return "No result can be shown yet, so this is about the decision alone."
    gap = result["difference"]
    if gap is None:
        return "Without the market fund, a rise or fall cannot be told apart from the whole " \
               "market moving."  # fmt: skip
    span = (date.fromisoformat(result["to"]) - date.fromisoformat(result["from"])).days
    if abs(gap) < CLOSE_TO_MARKET:
        text = "The share did about the same as the market, so the result says little either way."
    else:
        with_you = (gap > 0) == (kind == "bought")
        went = "went your way" if with_you else "went against you"
        text = {
            ("reasonable", True): "You judged the decision reasonable, and the result {}. One "
                                  "result does not prove the reasoning.",
            ("reasonable", False): "You judged the decision reasonable, and the result {}. That "
                                   "happens to good decisions too. One result is no reason to "
                                   "change how you decide.",
            ("weak", True): "You judged the decision weak, and the result still {}. Take care: "
                            "luck like this can feel like skill.",
            ("weak", False): "You judged the decision weak, and the result {}. The weak part is "
                             "how you decided, and it would be weak with a better result too.",
        }.get((quality, with_you), "The result {}. That does not settle whether the decision was "
                                   "sound.").format(went)  # fmt: skip
    if span < SHORT_DAYS:
        text += " Less than a year has passed, and over so short a time chance decides most of it."
    return text
