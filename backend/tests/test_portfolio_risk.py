"""Risk figures against published examples, a second method, or sums done by hand.

All holdings and prices are made up.
"""

import math
import random
import statistics
from datetime import date, timedelta

import pytest

from app import db, market_hours
from app.ingest import alpaca
from app.portfolio import risk, risk_page
from app.portfolio.health import ratings_check, unusual_move
from app.portfolio.returns import ReturnError
from app.portfolio.sectors import SECTORS, sector
from app.portfolio.stress import Asset, change_between, scenarios

YEAR = math.sqrt(252)


def trading_days(start, count):
    day, found = date.fromisoformat(start), []
    while len(found) < count:
        if market_hours.session_hours(day):
            found.append(day.isoformat())
        day += timedelta(days=1)
    return found


def walk(seed, count, start=100.0, swing=0.01, pull=None, slope=0.0):
    """Made-up prices. With `pull`, each move follows another series by `slope`."""
    luck, out = random.Random(seed), [start]
    for i in range(1, count):
        base = slope * (pull[i] / pull[i - 1] - 1) if pull else 0.0004
        out.append(out[-1] * (1 + base + luck.gauss(0, swing)))
    return out


# --- the math ---


def test_beta_matches_a_published_regression():
    """Anscombe's first data set: slope 0.500, standard error 0.118."""
    x = [10, 8, 13, 9, 11, 14, 6, 4, 12, 7, 5]
    y = [8.04, 6.95, 7.58, 8.81, 8.33, 9.96, 7.24, 4.26, 10.84, 4.82, 5.68]
    slope, low, high = risk.beta(y, x)
    assert slope == pytest.approx(0.500, abs=0.001)
    assert (high - low) / 2 / 1.959964 == pytest.approx(0.118, abs=0.0005)
    assert risk.beta(y, [1.0] * 11) is None


def test_beta_and_volatility_match_the_statistics_library():
    luck = random.Random(4)
    for _ in range(50):
        market = [luck.gauss(0, 0.01) for _ in range(80)]
        mine = [luck.gauss(0, 0.01) + 1.3 * m for m in market]
        assert risk.beta(mine, market)[0] == pytest.approx(
            statistics.linear_regression(market, mine).slope)  # fmt: skip
        assert risk.volatility(mine) == pytest.approx(
            math.sqrt(statistics.variance(mine) * 252))  # fmt: skip


def test_sortino_matches_the_published_example():
    """Red Rock Capital's eight yearly returns with a target of zero give 4.417."""
    returns = [0.17, 0.15, 0.23, -0.05, 0.12, 0.09, 0.13, -0.04]
    assert risk.sortino(returns, 0) / YEAR == pytest.approx(4.417, abs=0.001)
    assert risk.sortino([0.01, 0.02], 0) is None


def test_sharpe_by_hand():
    """Moves of 1%, 3% and 2%: average 2%, sample swing 1%, so 2 for a day."""
    ratio, low, high = risk.sharpe([0.01, 0.03, 0.02], 0)
    assert ratio / YEAR == pytest.approx(2)
    assert (high - ratio) / YEAR == pytest.approx(1.959964 * math.sqrt((1 + 2) / 3))
    assert low < ratio < high
    # A cash rate equal to the average return leaves nothing.
    assert risk.sharpe([0.01, 0.03, 0.02], 1.02**252 - 1)[0] == pytest.approx(0)
    assert risk.sharpe([0.01, 0.01, 0.01], 0) is None


def test_the_largest_fall_by_hand():
    days = ["d1", "d2", "d3", "d4", "d5", "d6"]
    found = risk.falls(days, [1.0, 1.2, 0.9, 1.2, 1.3, 1.17])
    assert found["depth"] == pytest.approx(-0.25)
    assert (found["from"], found["to"], found["recovered"]) == ("d2", "d3", "d4")
    assert found["now"] == pytest.approx(-0.1) and found["high_day"] == "d5"
    # A loss on the very first day counts, and a steady rise has no fall.
    assert risk.falls(["d1", "d2"], [0.9, 0.95])["depth"] == pytest.approx(-0.1)
    assert risk.falls(["d1", "d2"], [1.0, 1.1])["from"] is None


def test_the_largest_fall_matches_trying_every_pair():
    for seed in range(60):
        levels = [p / 100 for p in walk(seed, 60, swing=0.03)]
        slow = min(b / a - 1 for i, a in enumerate(levels) for b in levels[i:])
        assert risk.falls([str(i) for i in range(60)], levels)["depth"] == pytest.approx(slow)


def test_the_same_deposits_by_hand():
    """100 at 10 buys 10 units. 60 at 12 buys 5. Taking out 22 at 11 sells 2. 13 units at 14."""
    fund = [("2025-03-03", 10), ("2025-03-04", 12), ("2025-03-05", 11), ("2025-03-07", 14)]
    flows = [("2025-03-03", 100), ("2025-03-04", 60), ("2025-03-05", -22)]
    days = [d for d, _ in fund]
    assert risk.same_deposits(flows, fund, days) == pytest.approx([100, 180, 143, 182])


def test_weekend_money_waits_as_cash_until_the_next_trading_day():
    fund = [("2025-03-07", 10), ("2025-03-10", 20), ("2025-03-11", 30)]
    flows = [("2025-03-07", 100), ("2025-03-08", 40)]
    days = ["2025-03-07", "2025-03-08", "2025-03-10", "2025-03-11"]
    assert risk.same_deposits(flows, fund, days) == pytest.approx([100, 140, 240, 360])


def test_a_fund_that_runs_dry_or_starts_late_is_not_compared():
    fund = [("2025-03-03", 10), ("2025-03-04", 5)]
    with pytest.raises(ReturnError, match="taken out more"):
        risk.same_deposits([("2025-03-03", 100), ("2025-03-04", -60)], fund, ["2025-03-04"])
    with pytest.raises(ReturnError, match="start on 2025-03-03"):
        risk.same_deposits([("2024-03-03", 100)], fund, ["2025-03-04"])
    # In and out on one day are netted, whatever their order.
    same = [("2025-03-03", 100), ("2025-03-04", -60), ("2025-03-04", 60)]
    assert risk.same_deposits(same, fund, ["2025-03-04"]) == pytest.approx([50])


def test_equal_holdings():
    assert risk.equal_holdings([5, 5, 5, 5]) == pytest.approx(4)
    assert risk.equal_holdings([98, 1, 1]) == pytest.approx(1.041, abs=0.001)
    assert risk.equal_holdings([]) is None


def test_every_sector_rule_can_be_reached():
    known = {"3674": "Technology", "2834": "Health care", "2821": "Materials", "6021": "Finance",
             "6798": "Property", "4911": "Utilities", "4953": "Industry, transport and services",
             "7841": "Communication and media", "5331": "Retail, restaurants and leisure",
             "1311": "Energy", "3711": "Consumer goods and vehicles"}  # fmt: skip
    assert {code: sector(code) for code in known} == known
    assert {sector(str(c)) for c in range(100, 9000)} - {None} == set(SECTORS)
    assert sector(None) is None and sector("9999") is None and sector("x") is None


def test_an_unusual_move_is_compared_with_the_days_before_it():
    calm = walk(1, 61, swing=0.01)
    assert unusual_move([*calm, calm[-1] * 1.005]) is None
    change, usual = unusual_move([*calm, calm[-1] * 0.9])
    assert change == pytest.approx(-0.1) and usual == pytest.approx(0.01, abs=0.004)
    assert unusual_move(calm[:20]) is None


# --- stress tests ---


def _asset(i, value, slope, group="Technology", days=()):
    return Asset(i, f"EX{i}", value, group, list(days), beta=slope)


def test_stress_sums_by_hand():
    assets = [_asset(1, 600, 1.5), _asset(2, 200, None, None), _asset(3, 100, -0.5, "Energy")]
    # The other 100 is cash. 600 x -30% = -180; 200 x -20% = -40; 100 x +10% = +10.
    whole, group, one, *past = scenarios(assets, 1000, [], 0.2, "Technology", 0.3, 3, 0.5)
    assert whole["amount"] == pytest.approx(-210) and whole["percent"] == pytest.approx(-0.21)
    assert whole["guessed"] == ["EX2"]
    assert group["amount"] == pytest.approx(-180) and one["amount"] == pytest.approx(-50)
    assert all(p["missing"] and p["amount"] is None for p in past)


def test_nothing_can_lose_more_than_everything():
    whole = scenarios([_asset(1, 100, 3)], 100, [], 0.5, None, 0.3, None, 0.5)[0]
    assert whole["amount"] == -100


def test_past_falls_use_real_prices_then_an_estimate():
    fund = [("2020-02-19", 100), ("2020-03-23", 66)]
    own = _asset(1, 100, 1, days=[("2020-02-19", 10), ("2020-03-23", 5)])
    young = _asset(2, 100, 2)
    found = {s["id"]: s for s in scenarios([own, young], 200, fund, 0.2, None, 0.3, None, 0.5)}
    rows = {r["ticker"]: r for r in found["2020"]["rows"]}
    assert rows["EX1"]["change"] == pytest.approx(-0.5) and rows["EX1"]["how"] == "What it did then"
    assert rows["EX2"]["change"] == pytest.approx(-0.68) and "estimated" in rows["EX2"]["how"]
    assert found["2020"]["market"] == pytest.approx(-0.34)
    assert found["2022"]["amount"] is None
    assert change_between(fund, "2020-02-19", "2020-06-01") is None  # the last price is too old


# --- the page ---


def add_prices(config, security, days, closes):
    with db.session(config.db_path) as conn:
        rows = [(security, d, p, p, p, p) for d, p in zip(days, closes, strict=True)]
        conn.executemany("INSERT INTO prices_daily VALUES (?,?,'alpaca',?,?,?,?,1)", rows)


@pytest.fixture
def desk(client, config):
    """A portfolio, a market fund, and one company the app knows."""

    class Desk:
        id = client.post("/api/portfolios", json={"name": "T", "kind": "hypothetical"}).json()["id"]
        url = f"/api/portfolios/{id}"

        def add(self, kind, day, **fields):
            reply = client.post(f"{self.url}/entries", json={"kind": kind, "day": day, **fields})
            assert reply.status_code == 201, reply.text

        def security(self, ticker):
            with db.session(config.db_path) as conn:
                return conn.execute("SELECT security_id FROM ticker_history WHERE ticker = ?",
                                    (ticker,)).fetchone()[0]  # fmt: skip

        def fund(self, days, closes):
            with db.session(config.db_path) as conn:
                security, _ = alpaca.market_security(conn)
            add_prices(config, security, days, closes)

        def company(self, ticker, sic):
            with db.session(config.db_path) as conn:
                new = conn.execute("INSERT INTO companies (cik, name, sic_code, industry) VALUES "
                                   "(?, ?, ?, 'Made up')", (int(ticker, 36), ticker, sic)
                                   ).lastrowid  # fmt: skip
                conn.execute("UPDATE securities SET company_id = ?, kind = 'stock' WHERE id = ?",
                             (new, self.security(ticker)))  # fmt: skip
            return new

        def risk(self):
            reply = client.get(f"{self.url}/risk")
            assert reply.status_code == 200, reply.text
            return reply.json()

        def stress(self, **asked):
            return client.post(f"{self.url}/stress", json=asked).json()

    return Desk()


def test_holding_the_market_fund_equals_the_market(desk, config):
    """The whole chain at once: the portfolio is the fund, so every comparison must be a tie."""
    days = trading_days("2024-01-02", 300)
    closes = [round(p, 2) for p in walk(7, 300)]
    desk.fund(days, closes)
    desk.add("deposit", days[0], amount=f"{closes[0] * 10:.2f}")
    desk.add("buy", days[0], ticker="SPY", quantity="10", price=str(closes[0]))
    desk.add("deposit", days[100], amount=f"{closes[100] * 5:.2f}")
    desk.add("buy", days[100], ticker="SPY", quantity="5", price=str(closes[100]))
    found = desk.risk()
    other, measured = found["comparison"], found["figures"]
    assert other["missing"] is None and other["yours"] == pytest.approx(other["market"], abs=0.02)
    assert all(d["value"] == pytest.approx(d["fund"], abs=0.02) for d in other["days"])
    assert measured["fall"]["value"] == pytest.approx(measured["fall"]["market"], abs=1e-3)
    assert measured["sharpe"]["missing"].endswith("Enter it below.")


def test_figures_match_a_second_calculation(desk, client, config):
    days = trading_days("2024-01-02", 300)
    index = walk(1, 300)
    mine = walk(2, 300, swing=0.005, pull=index, slope=1.4)
    desk.fund(days, index)
    desk.add("deposit", days[0], amount="1000")
    desk.add("buy", days[0], ticker="EXA", quantity="10", price="100")
    add_prices(config, desk.security("EXA"), days, mine)
    client.put("/api/settings", json={"cash_rate": "4"})
    found = desk.risk()["figures"]
    a = [y / x - 1 for x, y in zip(mine, mine[1:], strict=False)]
    m = [y / x - 1 for x, y in zip(index, index[1:], strict=False)]
    cash = 1.04 ** (1 / 252) - 1
    assert found["volatility"]["value"] == pytest.approx(statistics.stdev(a) * YEAR)
    assert found["volatility"]["market"] == pytest.approx(statistics.stdev(m) * YEAR)
    assert found["beta"]["value"] == pytest.approx(statistics.linear_regression(m, a).slope)
    low, high = found["beta"]["range"]
    assert low < 1.4 < high
    assert found["sharpe"]["value"] == pytest.approx(
        (statistics.mean(a) - cash) / statistics.stdev(a) * YEAR)  # fmt: skip
    down = math.sqrt(sum(min(x - cash, 0) ** 2 for x in a) / len(a))
    assert found["sortino"]["value"] == pytest.approx((statistics.mean(a) - cash) / down * YEAR)


def test_too_few_days_give_reasons_not_numbers(desk, config):
    desk.add("deposit", "2025-03-03", amount="1000")
    desk.add("buy", "2025-03-03", ticker="EXA", quantity="10", price="50")
    add_prices(config, desk.security("EXA"), trading_days("2025-03-03", 30), walk(3, 30, 50))
    found = desk.risk()
    measured = found["figures"]
    assert measured["fall"]["value"] < 0
    for name in ("volatility", "beta", "sharpe", "sortino"):
        assert measured[name]["value"] is None and "60 daily returns" in measured[name]["missing"]
    assert "SPY" in found["comparison"]["missing"] and found["comparison"]["fund"]["behind"]
    assert found["exposure"]["sectors"][0]["known"] is False


def test_prices_typed_once_a_week_give_no_volatility(desk, client, config):
    days = trading_days("2024-01-02", 400)[::5]
    desk.add("deposit", days[0], amount="1000")
    desk.add("buy", days[0], ticker="EXF", quantity="10", price="50")
    security = desk.security("EXF")
    with db.session(config.db_path) as conn:
        conn.executemany("INSERT INTO own_prices VALUES (?, ?, ?)",
                         [(security, d, "50") for d in days])  # fmt: skip
    assert "nearly every trading day" in desk.risk()["figures"]["volatility"]["missing"]


def test_exposure_and_health(desk, config):
    days = trading_days("2025-01-02", 100)
    index = walk(5, 100)
    desk.fund(days, index)
    desk.add("deposit", days[0], amount="1000")
    for ticker, sic, count, seed in (("EXA", "3674", 6, 11), ("EXB", "7372", 2, 12)):
        desk.add("buy", days[0], ticker=ticker, quantity=str(count), price="100")
        add_prices(config, desk.security(ticker), days,
                   walk(seed, 100, swing=0.001, pull=index, slope=1))  # fmt: skip
        desk.company(ticker, sic)
    found = desk.risk()
    seen = found["exposure"]
    assert [s["name"] for s in seen["sectors"]] == ["Technology"]
    assert seen["sectors"][0]["weight"] + seen["cash"]["weight"] == pytest.approx(1)
    assert seen["correlation"]["average"] > 0.9
    tones = {c["id"]: c["tone"] for c in found["health"]}
    assert tones["company"] == tones["sector"] == tones["alike"] == tones["spread"] == "watch"
    assert tones["hidden"] == tones["cash"] == "good"
    assert found["health"][0]["tone"] == "watch"  # what needs attention comes first

    tested = desk.stress(market=0.1)
    assert tested["sector"] == "Technology"
    assert tested["scenarios"][0]["percent"] == pytest.approx(-0.1 * (1 - seen["cash"]["weight"]),
                                                              abs=0.01)  # fmt: skip
    assert tested["scenarios"][2]["title"].startswith("EXA alone")
    assert desk.stress(sector="Nonsense")["sector"] == "Technology"


def test_a_missing_price_is_named_everywhere(desk):
    desk.add("deposit", "2025-03-03", amount="1000")
    desk.add("buy", "2025-03-03", ticker="EXA", quantity="10", price="50")
    found = desk.risk()
    assert found["missing"] == ["EXA"] and found["exposure"] is None
    assert found["health"][0]["tone"] == "unknown" and "EXA" in found["health"][0]["text"]
    assert "EXA" in desk.stress()["missing"]


def test_a_missing_deposit_stops_the_comparison(desk, config):
    days = trading_days("2025-03-03", 80)
    desk.fund(days, walk(1, 80))
    desk.add("buy", days[0], ticker="EXA", quantity="1", price="100")
    add_prices(config, desk.security("EXA"), days, walk(2, 80))
    found = desk.risk()
    assert "deposit is probably missing" in found["comparison"]["missing"]
    assert "deposit is probably missing" in found["figures"]["fall"]["missing"]


def test_empty_and_unknown_portfolios(desk, client):
    assert desk.risk() == {"ready": False}
    assert desk.stress()["scenarios"] == []
    assert client.get("/api/portfolios/99/risk").status_code == 404
    assert client.post(f"{desk.url}/stress", json={"market": 1.5}).status_code == 422
    assert client.post(f"{desk.url}/stress", json={"market": "nan"}).status_code == 422


def test_ratings_sit_beside_holdings_and_are_reused(desk, config, client, monkeypatch):
    days = trading_days("2025-03-03", 5)
    desk.add("deposit", days[0], amount="1000")
    desk.add("buy", days[0], ticker="EXA", quantity="1", price="100")
    desk.add("buy", days[0], ticker="EXF", quantity="1", price="100")
    add_prices(config, desk.security("EXA"), days, walk(2, 5))
    company = desk.company("EXA", "3674")
    first = client.get(f"{desk.url}/ratings").json()
    assert [(r["ticker"], r["company_id"]) for r in first["holdings"]] == [("EXA", company)]
    assert first["holdings"][0]["long"] == "Insufficient evidence"
    assert first["check"]["tone"] == "unknown"
    sell = ratings_check([{"ticker": "EXA", "lean": "sell"}, {"ticker": "EXB", "lean": "hold"}])
    assert sell["tone"] == "watch" and "on EXA." in sell["text"]
    assert ratings_check([]) is None

    def never(*_):
        raise AssertionError("worked out twice")

    monkeypatch.setattr(risk_page.outlook, "outlook", never)
    assert client.get(f"{desk.url}/ratings").json() == first


def test_risk_pages_send_nothing_out(desk, config, client, monkeypatch):
    def never(*_, **__):
        raise AssertionError("a request left this Mac")

    monkeypatch.setattr("app.ingest.client.get_json", never)
    monkeypatch.setattr("urllib.request.urlopen", never)
    desk.add("deposit", "2025-03-03", amount="1000")
    desk.add("buy", "2025-03-03", ticker="EXA", quantity="10", price="50")
    add_prices(config, desk.security("EXA"), trading_days("2025-03-03", 70), walk(3, 70, 50))
    desk.risk()
    desk.stress()
    client.get(f"{desk.url}/ratings")
