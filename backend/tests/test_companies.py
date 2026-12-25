"""Search, the company page's figures, and the help text."""

import pytest

from app import companies, db
from app.explain import ENTRIES
from app.fundamentals.lines import LINES
from app.fundamentals.metrics import METRICS, metrics
from app.ingest import sec

LISTINGS = [
    ("AAPL", 320193, "Apple Inc.", "Nasdaq"),
    ("APLE", 1418121, "Apple Hospitality REIT, Inc.", "NYSE"),
    ("AAP", 1158449, "ADVANCE AUTO PARTS INC", "NYSE"),
    ("BRK-B", 1067983, "BERKSHIRE HATHAWAY INC", "NYSE"),
    ("BRK-A", 1067983, "BERKSHIRE HATHAWAY INC", "NYSE"),
    ("PNPL", 99, "Pineapple Express 100% Fun", "OTC"),
]


@pytest.fixture
def stocked(client, config):
    with db.session(config.db_path) as conn:
        conn.executemany("INSERT INTO sec_listings VALUES (?, ?, ?, ?)", LISTINGS)
        conn.execute(
            "INSERT INTO companies (id, cik, name, sic_code) "
            "VALUES (1, 320193, 'Apple Inc.', '3571')"
        )
        conn.execute(
            "INSERT INTO securities (id, company_id, kind, name) VALUES (1, 1, 'stock', 'x')"
        )
        conn.execute(
            "INSERT INTO ticker_history (ticker, security_id, valid_from) "
            "VALUES ('AAPL', 1, '2026-01-01')"
        )
        conn.executemany(
            "INSERT INTO prices_daily VALUES (1, ?, 'alpaca', ?, ?, ?, ?, 1)",
            [("2026-12-21", *[400.0] * 4), ("2026-12-22", *[110.0] * 4)],
        )
        conn.execute(
            "INSERT INTO corporate_actions (security_id, kind, effective_on, ratio, source_id) "
            "VALUES (1, 'split', '2026-12-22', '4:1', 'alpaca')"
        )
    return client


def tickers(client, text):
    return [r["ticker"] for r in client.get("/api/search", params={"q": text}).json()["results"]]


def test_search_by_ticker_and_name(stocked):
    assert tickers(stocked, "aapl") == ["AAPL"]
    assert tickers(stocked, "apple") == ["AAPL", "APLE", "PNPL"]  # already loaded comes first
    assert tickers(stocked, "aap")[0] == "AAP"
    assert tickers(stocked, "brk.b") == ["BRK-B"]
    assert tickers(stocked, "hathaway") == ["BRK-A"]  # one line per company
    assert tickers(stocked, "%") == ["PNPL"] and tickers(stocked, "_") == []
    assert tickers(stocked, "  ") == []
    assert stocked.get("/api/search?q=aapl").json()["results"][0]["company_id"] == 1


def test_empty_list_is_reported_and_never_downloaded_by_searching(client, monkeypatch):
    monkeypatch.setattr(sec, "get_json", lambda *a, **k: pytest.fail("searching downloaded"))
    body = client.get("/api/search?q=apple").json()
    assert body == {"listed": 0, "has_email": False, "results": []}
    refused = client.post("/api/listings")
    assert refused.status_code == 404 and "contact email" in refused.json()["detail"]


def test_prices_route_adjusts_for_the_split(stocked):
    body = stocked.get("/api/companies/1/prices").json()
    assert body["days"][0] == ["2026-12-21", 400.0, 100.0, 100.0]
    assert stocked.get("/api/companies/9/prices").status_code == 404


def test_overview_does_not_mistake_a_split_for_a_fall(stocked):
    body = stocked.get("/api/companies/1").json()
    assert body["price"]["change"] == pytest.approx(0.10)
    assert body["market_cap"]["value"] is None and body["market_cap"]["missing"]
    assert stocked.get("/api/companies/9").status_code == 404


def add_shares(conn, form, currency="USD"):
    conn.execute("INSERT INTO filings (id, company_id, accession, form, filed_on, url) "
                 "VALUES (1, 1, 'a', ?, '2026-11-01', '')", (form,))  # fmt: skip
    for i, (tag, unit, value) in enumerate((
        ("NetIncomeLoss", currency, 5.0),
        ("WeightedAverageNumberOfDilutedSharesOutstanding", "shares", 1000.0),
    )):  # fmt: skip
        conn.execute("INSERT INTO concepts VALUES (?, 'us-gaap', ?, ?)", (i + 1, tag, unit))
        conn.execute(
            "INSERT INTO facts VALUES (1, ?, '2025-10-01', '2026-09-30', 1, ?)", (i + 1, value)
        )


def test_market_value_uses_split_adjusted_shares(stocked, config):
    with db.session(config.db_path) as conn:
        add_shares(conn, "10-K")
        # 1,000 shares filed before the 4-for-1 split are 4,000 now.
        assert companies.overview(conn, 1)["market_cap"]["value"] == 110 * 4000


@pytest.mark.parametrize(("form", "currency"), [("20-F", "USD"), ("10-K", "EUR")])
def test_market_value_is_not_guessed_for_foreign_shares(stocked, config, form, currency):
    with db.session(config.db_path) as conn:
        add_shares(conn, form, currency)
        found = companies.overview(conn, 1)["market_cap"]
    assert found["value"] is None and found["missing"]


def period(year, **values):
    filed = {"filed_on": f"{year + 1}-02-01", "url": ""}
    figures = {k: {"value": v, **filed} for k, v in values.items()}
    return {"label": f"Year {year}", "end": f"{year}-12-31", "figures": figures}


def latest(periods, sic="3571"):
    return {m["id"]: m["history"][0] for m in metrics(periods, sic)}


def test_metrics_by_hand():
    now = period(2025, revenue=120, gross_profit=60, operating_income=30, net_income=24,
                 free_cash_flow=18, equity=110, current_assets=50, current_liabilities=40,
                 total_debt=70, cash=90, interest_expense=5, stock_pay=6)  # fmt: skip
    found = {k: v["value"] for k, v in latest([now, period(2024, revenue=100, equity=90)]).items()}
    assert found == pytest.approx({
        "revenue_growth": 0.20, "gross_margin": 0.50, "operating_margin": 0.25, "net_margin": 0.20,
        "free_cash_flow_margin": 0.15, "return_on_equity": 0.24, "current_ratio": 1.25,
        "debt_minus_cash": -20, "interest_coverage": 6, "stock_pay_share": 0.05,
    })  # fmt: skip


def test_metrics_say_why_they_are_missing():
    found = latest([period(2025, revenue=120, net_income=5, equity=-3), period(2023, revenue=100)])
    assert all(m["value"] is None and m["missing"] for k, m in found.items() if k != "net_margin")
    both = [period(2025, net_income=5, equity=-3), period(2024, equity=4)]
    assert "negative" in latest(both)["return_on_equity"]["missing"]
    bank = latest([period(2025, revenue=10, operating_income=5)], "6021")
    assert "bank" in bank["operating_margin"]["missing"]
    assert all(m["history"] == [] for m in metrics([], None))


def test_every_line_and_metric_has_help():
    ids = [e.id for e in ENTRIES]
    assert len(ids) == len(set(ids))
    assert {x.id for x in LINES} | {m.id for m in METRICS} | {"market_cap"} <= set(ids)
    for entry in ENTRIES:
        assert set(entry.related) <= set(ids) - {entry.id}, entry.id
        assert all(20 < len(t) < 260 for t in (entry.what, entry.why, entry.watch_out)), entry.id


def test_help_is_served(client):
    assert {"id", "title", "what", "why", "watch_out", "formula", "related"} <= set(
        client.get("/api/explain").json()[0]
    )
