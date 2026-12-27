"""Ratings checked on small made-up companies whose answers can be worked out by hand."""

import json
import sqlite3
from datetime import date, timedelta

import pytest

from app import outlook as rules
from app.ingest import alpaca, sec
from app.outlook import outlook, past_ratings, record

TODAY = "2026-03-02"
TAGS = {
    "revenue": "Revenues", "operating": "OperatingIncomeLoss", "profit": "NetIncomeLoss",
    "cash_in": "NetCashProvidedByUsedInOperatingActivities",
    "building": "PaymentsToAcquirePropertyPlantAndEquipment", "assets": "Assets",
    "equity": "StockholdersEquity", "cash": "CashAndCashEquivalentsAtCarryingValue",
    "debt": "DebtLongtermAndShorttermCombinedAmount", "interest": "InterestExpense",
    "shares": "WeightedAverageNumberOfDilutedSharesOutstanding",
}  # fmt: skip
BALANCES = {"assets", "equity", "cash", "debt"}
# Sales 5% a year, a 20% margin, all profit turned into cash, steady shares, cover of 20 times.
GOOD = {year: {
    "revenue": 1000 * 1.05 ** (year - 2021), "operating": 200 * 1.05 ** (year - 2021),
    "profit": 150, "cash_in": 200, "building": 50, "assets": 2000, "equity": 1000 + year - 2021,
    "cash": 100, "debt": 200, "interest": 10, "shares": 100,
} for year in range(2021, 2026)}  # fmt: skip


def days_to(last: str, count: int) -> list[str]:
    return [(date.fromisoformat(last) - timedelta(days=i)).isoformat() for i in range(count)][::-1]


@pytest.fixture
def company(conn):
    """company({year: changes}, price=..., sic=...) stores one company with 300 days of prices."""

    def build(changes=None, price=10.0, sic="7372", leave_out=(), closes=None, quarters=()):
        conn.execute(
            "INSERT INTO companies (id, cik, name, sic_code) VALUES (1, 1, 'x', ?)", (sic,)
        )
        for year, start in GOOD.items():
            conn.execute(
                "INSERT INTO filings (id, company_id, accession, form, filed_on, url) "
                "VALUES (?, 1, ?, '10-K', ?, 'https://www.sec.gov/x')",
                (year, str(year), f"{year + 1}-02-01"),
            )
            for name, value in (start | (changes or {}).get(year, {})).items():
                if name not in leave_out:
                    fact(name, "" if name in BALANCES else f"{year}-01-01", f"{year}-12-31", year,
                         value)  # fmt: skip
        for n, (start, end, filed, sales, earned) in enumerate(quarters):
            conn.execute(
                "INSERT INTO filings (id, company_id, accession, form, filed_on, url) "
                "VALUES (?, 1, ?, '10-Q', ?, 'https://www.sec.gov/q')", (n + 1, f"q{n}", filed),
            )  # fmt: skip
            fact("revenue", start, end, n + 1, sales)
            fact("operating", start, end, n + 1, earned)
            fact("profit", start, end, n + 1, 40)  # how a quarter is recognised
        conn.execute("INSERT INTO securities (id, company_id, kind, name) VALUES (1,1,'stock','x')")
        conn.execute("INSERT INTO ticker_history (security_id, ticker, valid_from) "
                     "VALUES (1, 'X', '2021-01-01')")  # fmt: skip
        closes = closes or ([price] * 300 if price else [])
        conn.executemany(
            "INSERT INTO prices_daily (security_id, day, close, source_id) VALUES (1,?,?,'alpaca')",
            zip(days_to(TODAY, len(closes)), closes, strict=True),
        )

    def fact(name, start, end, filing, value):
        unit = "shares" if name == "shares" else "USD"
        conn.execute("INSERT OR IGNORE INTO concepts (taxonomy, tag, unit) VALUES "
                     "('us-gaap', ?, ?)", (TAGS[name], unit))  # fmt: skip
        conn.execute("INSERT INTO facts SELECT 1, id, ?, ?, ?, ? FROM concepts WHERE tag = ?",
                     (start, end, filing, value, TAGS[name]))  # fmt: skip

    return build


def passed(found) -> dict:
    return {c["id"]: c["passed"] for c in found["long"]["checks"]}


def every_year(**changes) -> dict:
    return {year: changes for year in GOOD}


def test_a_good_business_passes_every_check(conn, company):
    company()
    found = outlook(conn, 1, TODAY)
    assert passed(found) == dict.fromkeys(("growth", "profit", "cash", "dilution", "debt"), True)
    assert found["long"]["business"] == "strong"


@pytest.mark.parametrize(
    "changes, failed",
    [
        ({2025: {"revenue": 1050 * 1.02**3}}, "growth"),  # 2% a year from 2022's 1050
        (every_year(operating=90), "profit"),
        ({2025: {"operating": 100}}, "profit"),  # a good average, but slipping
        (every_year(building=100), "cash"),  # 100 of cash for 150 of profit
        ({2025: {"shares": 110}}, "dilution"),  # 3.2% a year
        ({2025: {"interest": 60}}, "debt"),  # 243 / 60 is about 4 times
    ],
)
def test_each_check_fails_on_its_own(conn, company, changes, failed):
    company(changes)
    assert [k for k, ok in passed(outlook(conn, 1, TODAY)).items() if not ok] == [failed]


def test_more_cash_than_debt_passes_without_interest(conn, company):
    company({2025: {"cash": 300}}, leave_out=("interest",))
    assert passed(outlook(conn, 1, TODAY))["debt"] is True


def test_missing_is_unknown_and_not_a_fail(conn, company):
    company(leave_out=("interest",))
    found = outlook(conn, 1, TODAY)
    assert passed(found)["debt"] is None
    assert found["long"]["business"] == "strong"  # four of four known


def test_too_many_unknowns_give_no_rating(conn, company):
    company(leave_out=("interest", "cash_in"))
    long = outlook(conn, 1, TODAY)["long"]
    assert (long["rating"], long["lean"]) == ("insufficient", None)
    assert "Only 3 of the 5 checks" in long["missing"]


def test_losing_money_fails_the_cash_check(conn, company):
    company(every_year(profit=-10))
    assert passed(outlook(conn, 1, TODAY))["cash"] is False


def test_the_price_decides_low_fair_or_high(conn, company):
    company()
    price = outlook(conn, 1, TODAY)["long"]["price"]
    base, bull = price["base"], price["bull"]
    assert 0 < base < bull

    def at(close):
        conn.execute("UPDATE prices_daily SET close = ?", (close,))
        long = outlook(conn, 1, TODAY)["long"]
        return long["price"]["position"], long["rating"], long["lean"]

    assert at(base * 0.9) == ("low", "long_term_investment", "buy")
    assert at((base + bull) / 2) == ("fair", "research_priority", "hold")
    assert at(bull * 1.1) == ("high", "watchlist", "hold")


def test_above_the_bull_case_is_fair_while_price_to_earnings_is_below_usual(
    conn, company, monkeypatch
):
    company()
    bull = outlook(conn, 1, TODAY)["long"]["price"]["bull"]
    conn.execute("UPDATE prices_daily SET close = ?", (bull * 1.1,))
    for now, position in ((15, "fair"), (25, "high")):
        row = {"id": "price_to_earnings", "value": now, "usual": {"middle": 20}}
        monkeypatch.setattr(rules, "multiples", lambda *_, row=row: {"rows": [row]})
        assert outlook(conn, 1, TODAY)["long"]["price"]["position"] == position


def test_a_weak_business_never_leans_buy():
    assert {lean for (business, _), (_, lean) in rules.RATINGS.items() if business == "weak"} == {
        "hold", "sell"}  # fmt: skip
    assert [k for k, (_, lean) in rules.RATINGS.items() if lean == "buy"] == [("strong", "low")]


def test_a_bank_gets_its_own_checks(conn, company):
    company(sic="6021")
    found = outlook(conn, 1, TODAY)
    assert passed(found) == dict.fromkeys(("growth", "profit", "steady", "dilution", "book"), True)


def test_no_price_means_no_rating(conn, company):
    company(price=None)
    found = outlook(conn, 1, TODAY)
    assert found["long"]["rating"] == found["short"]["rating"] == "insufficient"
    assert "no share price" in found["long"]["missing"]


QUARTERS = [("2026-01-01", "2026-03-31", "2026-05-01", 300, 60),
            ("2025-01-01", "2025-03-31", "2025-05-01", 250, 50)]  # fmt: skip


@pytest.mark.parametrize("closes, quarters, rating", [
    ([10 + i / 10 for i in range(300)], QUARTERS, "favorable"),
    ([50 - i / 10 for i in range(300)], QUARTERS, "mixed"),
    ([50 - i / 10 for i in range(300)], [(*QUARTERS[0][:3], 200, 40), QUARTERS[1]], "unfavorable"),
    ([10 + i / 10 for i in range(300)], (), "insufficient"),
    ([10 + i / 10 for i in range(100)], QUARTERS, "insufficient"),
])  # fmt: skip
def test_short_term_counts_three_signs(conn, company, closes, quarters, rating):
    company(closes=closes, quarters=quarters)
    short = outlook(conn, 1, "2026-05-04")["short"]
    assert short["rating"] == rating, short["checks"]


def test_momentum_leaves_out_the_latest_month(conn, company):
    # Up for a year, then a sharp fall inside the latest 21 trading days.
    company(closes=[10 + i / 10 for i in range(290)] + [5.0] * 10)
    signs = {c["id"]: c["passed"] for c in outlook(conn, 1, TODAY)["short"]["checks"]}
    assert (signs["momentum"], signs["trend"]) == (True, False)


def test_a_past_date_sees_only_what_was_filed_by_then(conn, company):
    company({2025: {"operating": -500}}, closes=[10.0] * 400)
    before, after = outlook(conn, 1, "2026-01-15"), outlook(conn, 1, TODAY)
    assert (before["figures_to"], after["figures_to"]) == ("2024-12-31", "2025-12-31")
    assert before["price_on"] == "2026-01-15"
    assert passed(before)["profit"] is True and passed(after)["profit"] is False


def test_the_record_is_kept_once_a_day_and_cannot_change(conn, company):
    company(closes=[10.0] * 299 + [12.0])
    assert record(conn, 1) is True
    assert record(conn, 1) is False  # same price day and rules
    row = conn.execute("SELECT * FROM outlook_log").fetchone()
    assert (row["price_day"], row["price"], row["rules"]) == (TODAY, 12.0, rules.RULES)
    assert set(json.loads(row["body_json"])["checks"]) >= {"growth", "trend"}
    for change in ("UPDATE outlook_log SET lean = 'buy'", "DELETE FROM outlook_log"):
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute(change)


def test_the_record_shows_the_return_since(conn, company):
    company(closes=[10.0] * 300)
    record(conn, 1)
    days = [[TODAY, 10.0, 10.0, 10.0], ["2026-03-03", 11.0, 11.0, 11.0]]
    assert past_ratings(conn, 1, days)[0]["since"] == pytest.approx(0.10)
    assert past_ratings(conn, 1, days[:1])[0]["since"] is None  # nothing has happened yet


def test_the_page_and_a_download_that_saves_a_rating(client, conn, company, monkeypatch):
    company()
    conn.commit()
    body = client.get("/api/companies/1/outlook").json()
    assert body["past"] == [] and body["long"]["checks"]
    assert {r["label"] for r in body["tested"]["long"]} >= {"Leans buy", "Leans sell"}
    assert client.get("/api/companies/9/outlook").status_code == 404
    monkeypatch.setattr(sec, "load_company", lambda *_: 1)
    monkeypatch.setattr(alpaca, "load_prices", lambda *_: None)
    assert client.post("/api/companies", json={"ticker": "X"}).status_code == 200
    assert len(client.get("/api/companies/1/outlook").json()["past"]) == 1
