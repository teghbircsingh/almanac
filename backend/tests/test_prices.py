"""Adjusted prices, checked against published events and an independent calculation."""

import pytest

from app.prices import adjust, split_ratio


def test_apple_2020_split():
    # Apple closed at 499.23 on Aug 28, 2020, then split 4-for-1 on Aug 31 and closed at 129.04.
    days = adjust([("2020-08-28", 499.23), ("2020-08-31", 129.04)], [("2020-08-31", "4:1")], [])
    assert days[0].split_adjusted == pytest.approx(124.8075)
    assert days[0].close == 499.23 and days[1].split_adjusted == 129.04
    assert days[1].split_adjusted / days[0].split_adjusted - 1 == pytest.approx(0.0339, abs=1e-4)


def test_reverse_split_and_share_dividend():
    assert adjust([("a", 1.0), ("b", 10.0)], [("b", "1:10")], [])[0].split_adjusted == 10
    assert float(split_ratio("1.05:1")) == 1.05
    with pytest.raises(ValueError):
        split_ratio("0:1")


def test_total_return_matches_actually_holding_the_shares():
    """Independent check: follow one investor who reinvests, instead of adjusting backwards."""
    closes = [("01", 100.0), ("02", 98.0), ("03", 51.0), ("04", 50.0), ("05", 55.0)]
    splits, dividends = [("03", "2:1")], [("02", "3.00"), ("03", "0.50"), ("05", "1.25")]
    shares, previous = 1.0, None
    for day, close in closes:
        for d, ratio in splits:
            if d == day:
                shares *= float(split_ratio(ratio))
                previous /= float(split_ratio(ratio))
        for d, cash in dividends:
            if d == day:  # buys at the last close, without the dividend attached
                shares *= previous / (previous - float(cash))
        previous = close
    held = shares * closes[-1][1] / closes[0][1]
    result = adjust(closes, splits, dividends)
    assert result[-1].total_return / result[0].total_return == pytest.approx(held)


def test_events_outside_the_price_range_change_nothing():
    closes = [("2024-01-02", 10.0), ("2024-01-03", 11.0)]
    days = adjust(closes, [("2025-01-01", "2:1"), ("2020-01-01", "3:1")], [("2025-01-01", "1")])
    assert [d.total_return for d in days] == [10.0, 11.0]
    assert adjust([], [("2025-01-01", "2:1")], []) == []


def test_event_on_a_day_with_no_trading_still_counts():
    days = adjust([("2024-01-05", 100.0), ("2024-01-08", 50.0)], [("2024-01-06", "2:1")], [])
    assert days[0].split_adjusted == 50
