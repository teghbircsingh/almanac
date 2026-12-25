"""Scheduled NYSE hours, worked out from the exchange's published holiday rules.

Unscheduled closures (for example a national day of mourning) are not known here,
so the interface must describe this as the *scheduled* status.
"""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo("America/New_York")
OPEN, CLOSE, EARLY_CLOSE = time(9, 30), time(16, 0), time(13, 0)


def _nth_weekday(year: int, month: int, weekday: int, nth: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (nth - 1))


def _easter(year: int) -> date:
    """Anonymous Gregorian algorithm."""
    a, (b, c) = year % 19, divmod(year, 100)
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    month, day = divmod(h + m - 7 * n + 114, 31)
    return date(year, month, day + 1)


def _observed(day: date) -> date:
    return day + timedelta(days={5: -1, 6: 1}.get(day.weekday(), 0))


def holidays(year: int) -> dict[date, str]:
    new_year = date(year, 1, 1)
    last_may = date(year, 5, 31)
    result = {
        _nth_weekday(year, 1, 0, 3): "Martin Luther King Jr. Day",
        _nth_weekday(year, 2, 0, 3): "Washington's Birthday",
        _easter(year) - timedelta(days=2): "Good Friday",
        last_may - timedelta(days=last_may.weekday()): "Memorial Day",
        _observed(date(year, 6, 19)): "Juneteenth",
        _observed(date(year, 7, 4)): "Independence Day",
        _nth_weekday(year, 9, 0, 1): "Labor Day",
        _nth_weekday(year, 11, 3, 4): "Thanksgiving",
        _observed(date(year, 12, 25)): "Christmas",
    }
    if new_year.weekday() != 5:  # a Saturday New Year's Day is not made up on Friday
        result[_observed(new_year)] = "New Year's Day"
    return result


def early_closes(year: int) -> set[date]:
    days = {_nth_weekday(year, 11, 3, 4) + timedelta(days=1)}
    if date(year, 7, 4).weekday() in (1, 2, 3, 4):
        days.add(date(year, 7, 3))
    if date(year, 12, 24).weekday() < 4:
        days.add(date(year, 12, 24))
    return days


def session_hours(day: date) -> tuple[datetime, datetime] | None:
    if day.weekday() >= 5 or day in holidays(day.year):
        return None
    close = EARLY_CLOSE if day in early_closes(day.year) else CLOSE
    return (
        datetime.combine(day, OPEN, NEW_YORK),
        datetime.combine(day, close, NEW_YORK),
    )


def market_status(now: datetime) -> dict:
    local = now.astimezone(NEW_YORK)
    hours = session_hours(local.date())
    is_open = hours is not None and hours[0] <= local < hours[1]
    if is_open:
        changes_at = hours[1]
    else:
        day = local.date()
        while (upcoming := session_hours(day)) is None or upcoming[0] <= local:
            day += timedelta(days=1)
        changes_at = upcoming[0]
    return {
        "is_open": is_open,
        "changes_at": changes_at.isoformat(),
        "early_close": local.date() in early_closes(local.year),
        "holiday": holidays(local.year).get(local.date()),
        "basis": "scheduled",
    }
