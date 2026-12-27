"""Correlation against independent references, paths on the map, and honest gaps."""

import math
import random
import statistics
from datetime import date, timedelta

import pytest

from app import connections, db
from app.compare.links import paths, relations
from app.compare.statistics import (
    aligned_returns,
    biggest_day,
    correlation,
    likely_range,
    rolling,
    strength,
    without,
)
from app.connections import shapes
from app.ingest import alpaca

random.seed(7)


def moves(count=400):
    market = [random.gauss(0, 0.01) for _ in range(count)]
    a = [1.2 * m + random.gauss(0, 0.01) for m in market]
    b = [0.8 * m + random.gauss(0, 0.012) for m in market]
    return market, a, b


def test_correlation_against_the_standard_library():
    market, a, b = moves()
    assert correlation(a, b) == pytest.approx(statistics.correlation(a, b), abs=1e-12)
    # Anscombe's first set, whose correlation is published as 0.816.
    x = [10, 8, 13, 9, 11, 14, 6, 4, 12, 7, 5]
    y = [8.04, 6.95, 7.58, 8.81, 8.33, 9.96, 7.24, 4.26, 10.84, 4.82, 5.68]
    assert correlation(x, y) == pytest.approx(0.81642, abs=1e-5)
    assert correlation(a, a) == pytest.approx(1) and correlation(a, [-v for v in a]) == -1
    assert correlation(a, [0.0] * len(a)) is None and correlation([1, 2], [1, 2]) is None


def test_removing_the_market_equals_correlating_what_regression_leaves():
    market, a, b = moves()

    def left_over(ys):
        slope, start = statistics.linear_regression(market, ys)
        return [y - start - slope * m for y, m in zip(ys, market, strict=True)]

    expected = statistics.correlation(left_over(a), left_over(b))
    found = without(correlation(a, b), correlation(a, market), correlation(b, market))
    assert found == pytest.approx(expected, abs=1e-12)
    assert without(0.5, 1.0, 0.5) is None


def test_likely_range():
    # Worked example: r = 0.5 from 30 pairs gives 0.17 to 0.73.
    assert likely_range(0.5, 30) == pytest.approx((0.170, 0.729), abs=0.001)
    assert likely_range(0.5, 3) is None and likely_range(1.0, 50) is None


def test_days_missing_on_one_side_do_not_shift_the_returns():
    a = [("d1", 100.0), ("d2", 110.0), ("d3", 121.0), ("d4", 121.0)]
    b = [("d1", 50.0), ("d3", 60.0), ("d4", 66.0), ("d5", 1.0)]
    rows = aligned_returns(a, b)
    assert [r[0] for r in rows] == ["d3", "d4"]
    assert rows[0][1:] == pytest.approx((0.21, 0.20)) and rows[1][1:] == pytest.approx((0, 0.1))
    assert [r[0] for r in aligned_returns(a, b, skip=frozenset({"d2"}))] == ["d4"]
    assert aligned_returns(a, []) == []


def test_prices_that_only_rise_together_are_not_called_similar():
    a, b, one, two = [], [], 100.0, 100.0
    for i in range(300):
        one *= 1.002 + random.gauss(0, 0.01)
        two *= 1.002 + random.gauss(0, 0.01)
        a.append((f"{i:04}", one))
        b.append((f"{i:04}", two))
    assert correlation([p for _, p in a], [p for _, p in b]) > 0.6  # what not to do
    rows = aligned_returns(a, b)
    assert abs(correlation([r[1] for r in rows], [r[2] for r in rows])) < 0.2


def test_rolling_ends_on_the_newest_day():
    _, a, b = moves(200)
    rows = [(f"{i:04}", x, y) for i, (x, y) in enumerate(zip(a, b, strict=True))]
    line = rolling(rows)
    assert line[-1] == ("0199", pytest.approx(statistics.correlation(a[-90:], b[-90:])))
    assert [d for d, _ in line] == sorted(d for d, _ in line) and len(line) == 23
    assert rolling(rows[:89]) == []


def test_the_biggest_day_is_named_and_can_be_left_out():
    _, a, b = moves(100)
    a[40], b[40] = 0.4, -0.3
    found = biggest_day([(str(i), x, y) for i, (x, y) in enumerate(zip(a, b, strict=True))])
    assert (found["day"], found["a"], found["b"]) == ("40", 0.4, -0.3)
    del a[40], b[40]
    assert found["without"] == pytest.approx(statistics.correlation(a, b))
    assert biggest_day([("d", 0.0, 0.1)] * 9) is None


def test_words():
    assert strength(0.75) == "a strong tendency to move together"
    assert strength(-0.5) == "a moderate tendency to move in opposite directions"
    assert strength(0.05) == "almost no pattern"


# --- paths ---


def link(i, a, b, direct=True, active=True):
    return {"id": i, "from_id": a, "to_id": b, "direct": direct, "active": active}


def test_paths_end_despite_loops_and_come_best_first():
    ring = [link(1, 1, 2), link(2, 2, 3), link(3, 3, 1), link(4, 3, 4), link(5, 2, 4, direct=False)]
    found = [[x["id"] for x in p] for p in paths(ring, 1, 4)]
    assert found == [[3, 4], [1, 5], [1, 2, 4], [3, 2, 5]]
    assert paths(ring, 1, 9) == []
    # Two lines between the same pair give one path, through the direct one.
    assert [[x["id"] for x in p] for p in paths([link(1, 1, 2, False), link(2, 1, 2)], 1, 2)] == [
        [2]
    ]


def test_relations_on_the_real_map(conn):
    connections.sync(conn)
    chips = relations(conn, "nvda", "mu")
    assert chips["direct"] == ["mu:supplies:nvda"]
    keys = {x["key"] for x in chips["links"]}
    assert all(set(p["links"]) <= keys for p in chips["paths"])
    assert all(x["evidence"] for x in chips["links"])
    rivals = relations(conn, "nvda", "amd")
    assert {"TSMC", "Samsung Electronics"} <= {x["name"] for x in rivals["shared"]["suppliers"]}
    nothing = relations(conn, "zeiss", "groq")
    assert (nothing["direct"], nothing["paths"], nothing["missing"]) == ([], [], None)
    assert "not on the connections map" in relations(conn, "nvda", None)["missing"]


def test_shapes(conn):
    connections.sync(conn)
    found = shapes(conn, "avgo")
    assert [x["key"] for x in found["chain"]["-1"]] == ["tsm"]
    onward = {x["key"]: x["via"] for x in found["chain"]["2"]}
    assert onward == {"msft": "anet", "meta": "anet"}
    assert found["depends"][0]["key"] == "avgo-a" and found["depends"][0]["share"] == 49
    # A share of the seller's sales says nothing about how much the buyer depends on it.
    assert all(d["share"] is None for d in shapes(conn, "msft")["depends"])
    keys = {n["key"] for n in found["nodes"]}
    for center in keys:
        view = shapes(conn, center)
        known = {n["key"] for n in view["nodes"]}
        lines = {x["key"] for x in view["links"]}
        for row in [*(x for step in view["chain"].values() for x in step), *view["depends"]]:
            assert row["key"] in known and row["link"] in lines and row["key"] != center
    assert shapes(conn, "nobody") is None


# --- the whole comparison ---


def stock(conn, number, name, sic="3674", days=None, cik=None):
    conn.execute("INSERT INTO companies (id, cik, name, sic_code, industry) VALUES (?,?,?,?,?)",
                 (number, cik or number, name, sic, f"Industry {sic}"))  # fmt: skip
    conn.execute("INSERT INTO securities (id, company_id, kind, name) VALUES (?,?,'stock','x')",
                 (number, number))  # fmt: skip
    conn.execute("INSERT INTO ticker_history (ticker, security_id, valid_from) VALUES (?,?,'2020')",
                 (f"T{number}", number))  # fmt: skip
    prices(conn, number, days or [])


def prices(conn, security, returns):
    day, price = date(2024, 1, 1), 100.0
    for r in [0.0, *returns]:
        price *= 1 + r
        conn.execute("INSERT INTO prices_daily (security_id, day, source_id, close) "
                     "VALUES (?,?,'alpaca',?)", (security, day.isoformat(), price))  # fmt: skip
        day += timedelta(days=1)


@pytest.fixture
def pair(client, config):
    market, a, b = moves(300)
    with db.session(config.db_path) as conn:
        stock(conn, 1, "ALPHA CORP /DE/", days=a)
        stock(conn, 2, "Beta Inc", days=b)
        stock(conn, 3, "Gamma Inc", "6021")
    return client, config, market, a, b


def test_two_companies(pair):
    client, config, market, a, b = pair
    found = client.get("/api/compare?a=1&b=2").json()
    assert found["a"]["name"] == "ALPHA CORP"
    windows = {w["id"]: w for w in found["movement"]["windows"]}
    assert windows["1y"]["value"] == pytest.approx(statistics.correlation(a[-252:], b[-252:]))
    assert windows["3y"]["value"] is None and "300" in windows["3y"]["missing"]
    assert (
        windows["1y"]["market"] is None and "not been downloaded" in windows["1y"]["market_missing"]
    )
    states = {e["id"]: e["state"] for e in found["explanations"]}
    assert states["industry"] == "found" and states["direct"] == "unknown"
    assert states["rates"] == "unknown"

    with db.session(config.db_path) as conn:
        security, ticker = alpaca._market_security(conn)
        assert ticker == "SPY" and alpaca._market_security(conn)[0] == security
        prices(conn, security, market)
    year = client.get("/api/compare?a=1&b=2").json()["movement"]["windows"][3]
    assert year["market"] < year["value"]
    # The fund is not a company, so it appears in no list of companies.
    assert len(client.get("/api/companies").json()) == 3


def test_a_market_fund_that_stops_early_is_not_used(pair):
    client, config, market, *_ = pair
    with db.session(config.db_path) as conn:
        prices(conn, alpaca._market_security(conn)[0], market[:-5])
    year = client.get("/api/compare?a=1&b=2").json()["movement"]["windows"][3]
    assert (
        year["value"] is not None and year["market"] is None and "Update" in year["market_missing"]
    )


def test_missing_prices_unknown_companies_and_twins(pair):
    client, config, *_ = pair
    found = client.get("/api/compare?a=1&b=3").json()
    assert found["movement"]["missing"] and found["figures"]["missing"]
    assert client.get("/api/compare?a=1&b=nope").status_code == 404
    assert client.get("/api/compare?a=1&b=1").status_code == 404
    on_map = client.get("/api/compare?a=nvda&b=mu").json()
    assert "deal with each other directly" in on_map["takeaway"]
    assert client.get("/api/connections/shapes?center=nope").status_code == 404
    refs = [c["ref"] for c in client.get("/api/compare/choices").json()]
    assert len(refs) == len(set(refs)) and {"1", "nvda"} <= set(refs)


def test_a_spin_off_day_is_left_out(pair):
    client, config, _, a, b = pair
    with db.session(config.db_path) as conn:
        conn.execute(
            "INSERT INTO corporate_actions (security_id, kind, effective_on, ratio, source_id) "
            "VALUES (1, 'spin_off', '2024-10-01', '1:1', 'alpaca')"
        )
    found = client.get("/api/compare?a=1&b=2").json()["movement"]
    assert found["count"] == 299 and found["left_out"] == 1
    assert "2024-10-01" not in {p[0] for p in found["points"]}
    assert math.isfinite(found["windows"][0]["value"])
