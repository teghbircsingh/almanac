"""Each warning fires on a small made-up company whose answer can be checked by hand, and only then.

The quiet company below has ordinary figures. Each case changes just enough to trigger one rule.
"""

import pytest

from app.explain import ENTRIES
from app.metric_warnings import metric_warnings

TAGS = {
    "revenue": "Revenues", "operating": "OperatingIncomeLoss", "profit": "NetIncomeLoss",
    "cash_in": "NetCashProvidedByUsedInOperatingActivities",
    "building": "PaymentsToAcquirePropertyPlantAndEquipment", "assets": "Assets",
    "equity": "StockholdersEquity", "cash": "CashAndCashEquivalentsAtCarryingValue",
    "debt": "DebtLongtermAndShorttermCombinedAmount", "goodwill": "Goodwill",
    "dividends": "PaymentsOfDividends",
    "shares": "WeightedAverageNumberOfDilutedSharesOutstanding",
}  # fmt: skip
BALANCES = {"assets", "equity", "cash", "debt", "goodwill"}
QUIET = {
    "revenue": 1000, "operating": 150, "profit": 100, "cash_in": 150, "building": 50,
    "assets": 1000, "equity": 600, "cash": 100, "debt": 200, "goodwill": 50, "dividends": 10,
    "shares": 100,
}  # fmt: skip


@pytest.fixture
def check(conn):
    """check({year: changes}, sic) stores yearly figures and returns the warnings by name."""

    def run(changes, sic="7372", prices=None, leave_out=()):
        conn.execute("INSERT INTO companies (id, cik, name, sic_code) VALUES (1, 1, 'x', ?)",
                     (sic,))  # fmt: skip
        for year in range(2021, 2026):
            conn.execute(
                "INSERT INTO filings (id, company_id, accession, form, filed_on, url) "
                "VALUES (?, 1, ?, '10-K', ?, 'https://www.sec.gov/x')",
                (year, str(year), f"{year + 1}-02-01"),
            )
            for name, value in (QUIET | changes.get(year, {})).items():
                if name in leave_out:
                    continue
                unit = "shares" if name == "shares" else "USD"
                conn.execute("INSERT OR IGNORE INTO concepts (taxonomy, tag, unit) VALUES "
                             "('us-gaap', ?, ?)", (TAGS[name], unit))  # fmt: skip
                start = "" if name in BALANCES else f"{year}-01-01"
                conn.execute(
                    "INSERT INTO facts SELECT 1, id, ?, ?, ?, ? FROM concepts WHERE tag = ?",
                    (start, f"{year}-12-31", year, value, TAGS[name]),
                )
        if prices:
            conn.execute(
                "INSERT INTO securities (id, company_id, kind, name) VALUES (1, 1, 'stock', 'x')"
            )
            conn.execute("INSERT INTO ticker_history (security_id, ticker, valid_from) "
                         "VALUES (1, 'X', '2021-01-01')")  # fmt: skip
            conn.executemany(
                "INSERT INTO prices_daily (security_id, day, close, source_id) "
                "VALUES (1, ?, ?, 'alpaca')", prices,
            )  # fmt: skip
        return {w["id"]: w for w in metric_warnings(conn, 1)}

    return run


def test_an_ordinary_company_gets_no_warnings(check):
    assert check({}) == {}


def test_an_unknown_company_and_one_without_figures(conn):
    assert metric_warnings(conn, 1) is None
    conn.execute("INSERT INTO companies (id, cik, name) VALUES (1, 1, 'x')")
    assert metric_warnings(conn, 1) == []


@pytest.mark.parametrize(
    ("name", "changes", "sic", "says"),
    [
        ("warn_growth", {2025: {"revenue": 1300, "operating": 100}}, "7372",
         "Revenue grew 30.0%, but operating income went from $150 to $100."),
        ("warn_growth", {2025: {"revenue": 1200, "building": 200}}, "7372",
         "Revenue grew 20.0%, but free cash flow was −$50."),
        ("warn_bought_growth", {2025: {"revenue": 1120, "goodwill": 200}}, "7372",
         "Revenue grew 12.0% in a year when goodwill rose by $150"),
        ("warn_roe", {y: {"equity": 200} for y in range(2021, 2026)}, "7372",
         "Return on equity was 50.0%, but equity was only 20.0% of assets."),
        ("warn_cash_flow", {2025: {"cash_in": 250}}, "7372",
         "Free cash flow went from $100 to $200 while net income rose 0.0%."),
        ("warn_low_debt", {2025: {"debt": 50, "revenue": 900}}, "7372",
         "Debt is only 5.0% of assets, but revenue fell 10.0%."),
        ("warn_cash", {2025: {"cash": 180}}, "7372",
         "The company holds $180 of cash, but it owes $200."),
        ("warn_peak", {2025: {"operating": 400}}, "3674",
         "The operating margin was 40.0%, the highest of the last 5 years, against an average "
         "of 20.0%."),
    ],
)  # fmt: skip
def test_each_rule_fires_alone_and_shows_its_figures(check, name, changes, sic, says):
    found = check(changes, sic)
    assert list(found) == [name]
    assert says in found[name]["because"]
    assert found[name]["sources"] and all(s["filed_on"] for s in found[name]["sources"])


def test_a_high_margin_outside_cyclical_industries_is_not_a_peak(check):
    assert check({2025: {"operating": 400}}) == {}


def test_banks_are_not_judged_on_thin_equity_or_debt(check):
    assert check({y: {"equity": 80, "cash": 180} for y in range(2021, 2026)}, "6021") == {}


def test_missing_figures_never_trigger_a_warning(check):
    # Debt is unknown, not zero, so "little debt" and "owes more than its cash" cannot be claimed.
    found = check({2025: {"cash": 180, "revenue": 900}}, leave_out=("debt",))
    assert found == {}


def test_dividend_and_book_warnings_need_a_price(check):
    changes = {2025: {"dividends": 120, "profit": 10}}
    prices = [("2025-01-02", 10), ("2026-01-05", 5)]  # market value 500, down by half
    found = check(changes, prices=prices)
    assert set(found) == {"warn_dividend", "warn_book"}
    assert found["warn_dividend"]["because"] == (
        "Dividends were 24.0% of market value, and the dividend cost $120, more than free cash "
        "flow of $100 and the share price fell 50.0% in a year."
    )
    assert found["warn_book"]["because"] == (
        "The shares cost 0.83 times equity, and it earned only 1.7% on that equity."
    )


def test_low_price_to_earnings_needs_a_past_and_a_reason(check):
    # At 20 a share for four reports, the ratio was 20. Now it is 5 / 0.8 = 6.25, with profit down.
    prices = [(f"{y}-02-02", 20) for y in range(2022, 2026)] + [("2026-02-02", 5)]
    found = check({2025: {"profit": 80}}, prices=prices)
    assert "Price to earnings is 6.2, below its usual range of 20.0 to 20.0" in \
        found["warn_low_pe"]["because"]  # fmt: skip
    assert "net income fell 20.0%" in found["warn_low_pe"]["because"]


def test_a_low_price_alone_is_not_a_warning(check):
    prices = [(f"{y}-02-02", 20) for y in range(2022, 2026)] + [("2026-02-02", 7)]
    assert "warn_low_pe" not in check({}, prices=prices)


def test_every_warning_has_help_text():
    from inspect import getsource

    from app import metric_warnings as module

    used = {w for w in getsource(module).split('"') if w.startswith("warn_")}
    assert used == {e.id for e in ENTRIES if e.category == "warning"} and len(used) == 10


def test_route(client):
    assert client.get("/api/companies/9/warnings").status_code == 404
