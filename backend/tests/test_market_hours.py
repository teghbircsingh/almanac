"""Reference dates: NYSE Group's published 2026-2028 holiday calendar."""

from datetime import date, datetime

import pytest

from app.market_hours import NEW_YORK, early_closes, holidays, market_status

PUBLISHED = {
    2026: "01-01 01-19 02-16 04-03 05-25 06-19 07-03 09-07 11-26 12-25",
    2027: "01-01 01-18 02-15 03-26 05-31 06-18 07-05 09-06 11-25 12-24",
    2028: "01-17 02-21 04-14 05-29 06-19 07-04 09-04 11-23 12-25",
}
PUBLISHED_EARLY = {
    2026: {date(2026, 11, 27), date(2026, 12, 24)},
    2027: {date(2027, 11, 26)},
    2028: {date(2028, 7, 3), date(2028, 11, 24)},
}


@pytest.mark.parametrize("year", PUBLISHED)
def test_matches_published_calendar(year):
    assert " ".join(d.strftime("%m-%d") for d in sorted(holidays(year))) == PUBLISHED[year]
    assert early_closes(year) == PUBLISHED_EARLY[year]


@pytest.mark.parametrize(
    ("moment", "is_open", "changes_at"),
    [
        ((2026, 12, 23, 9, 29), False, "2026-12-23T09:30:00-05:00"),
        ((2026, 12, 23, 9, 30), True, "2026-12-23T16:00:00-05:00"),
        ((2026, 12, 24, 12, 59), True, "2026-12-24T13:00:00-05:00"),
        ((2026, 12, 24, 13, 0), False, "2026-12-28T09:30:00-05:00"),
        ((2026, 7, 2, 16, 0), False, "2026-07-06T09:30:00-04:00"),
        ((2026, 3, 6, 17, 0), False, "2026-03-09T09:30:00-04:00"),  # clocks change that Sunday
        ((2027, 12, 31, 17, 0), False, "2028-01-03T09:30:00-05:00"),
    ],
)
def test_status(moment, is_open, changes_at):
    result = market_status(datetime(*moment, tzinfo=NEW_YORK))
    assert (result["is_open"], result["changes_at"]) == (is_open, changes_at)
