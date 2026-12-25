"""Statement rules, each on a small made-up company whose answers can be checked by hand."""

import pytest

from app.fundamentals.lines import HELPERS, LINES
from app.fundamentals.statements import statements

YEAR = ("2024-01-01", "2024-12-31")


@pytest.fixture
def book(conn):
    """book(tag, value, start, end, filed) adds one reported figure."""
    conn.execute("INSERT INTO companies (id, cik, name) VALUES (1, 1, 'Example Co')")

    def add(tag, value, start, end, filed, form="10-K", unit="USD", taxonomy="us-gaap"):
        conn.execute("INSERT OR IGNORE INTO concepts (taxonomy, tag, unit) VALUES (?, ?, ?)",
                     (taxonomy, tag, unit))  # fmt: skip
        conn.execute(
            "INSERT OR IGNORE INTO filings (company_id, accession, form, filed_on, url) "
            "VALUES (1, ?, ?, ?, 'https://www.sec.gov/x')",
            (f"{filed}-{form}", form, filed),
        )
        conn.execute(
            "INSERT INTO facts SELECT 1, c.id, ?, ?, f.id, ? FROM concepts c, filings f "
            "WHERE c.tag = ? AND c.unit = ? AND f.accession = ?",
            (start, end, value, tag, unit, f"{filed}-{form}"),
        )

    add.conn = conn
    return add


def year(book, end="2024-12-31", as_of=None):
    periods = statements(book.conn, 1, "annual", as_of)["periods"]
    return next(p for p in periods if p["end"] == end)["figures"]


def quarters(book):
    result = statements(book.conn, 1, "quarterly")["periods"]
    return {p["end"]: p["figures"] for p in result}


def test_every_line_is_defined_once():
    ids = [line.id for line in LINES] + list(HELPERS)
    assert len(ids) == len(set(ids))


def test_latest_version_wins_and_as_of_goes_back(book):
    book("NetIncomeLoss", 100, *YEAR, "2025-02-01")
    book("NetIncomeLoss", 80, *YEAR, "2026-02-01")
    now = year(book)["net_income"]
    assert now["value"] == 80 and [v["value"] for v in now["earlier"]] == [100]
    then = year(book, as_of="2025-06-30")["net_income"]
    assert then["value"] == 100 and not then["earlier"]
    assert statements(book.conn, 1, "annual", "2024-06-30")["periods"] == []


def test_rounded_repeat_does_not_replace_the_exact_figure(book):
    book("NetIncomeLoss", 57_048_000_000, *YEAR, "2025-02-01")
    book("NetIncomeLoss", 57_000_000_000, *YEAR, "2025-05-01", form="10-Q")
    figure = year(book)["net_income"]
    assert figure["value"] == 57_048_000_000 and not figure["earlier"]


def test_real_change_to_a_round_number_is_a_restatement(book):
    book("NetIncomeLoss", 57_748_000_000, *YEAR, "2025-02-01")
    book("NetIncomeLoss", 57_000_000_000, *YEAR, "2026-02-01")
    assert year(book)["net_income"]["value"] == 57_000_000_000


def test_missing_lines_are_absent_not_zero(book):
    book("NetIncomeLoss", 5, *YEAR, "2025-02-01")
    assert set(year(book)) == {"net_income"}


def test_worked_out_lines_say_how(book):
    for tag, value in {"Revenues": 1000, "CostOfRevenue": 600, "ProfitLoss": 95,
                       "NetIncomeLossAttributableToNoncontrollingInterest": -5,
                       "IncomeTaxExpenseBenefit": 25,
                       "NetCashProvidedByUsedInOperatingActivities": 150,
                       "PaymentsToAcquirePropertyPlantAndEquipment": 40}.items():  # fmt: skip
        book(tag, value, *YEAR, "2025-02-01")
    for tag, value in {"Assets": 500, "MinorityInterest": 10,
                       "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest": 210
                       }.items():  # fmt: skip
        book(tag, value, "", "2024-12-31", "2025-02-01")
    f = year(book)
    expected = {"gross_profit": 400, "net_income": 100, "pretax_income": 120,
                "free_cash_flow": 110, "equity": 200, "total_liabilities": 290}  # fmt: skip
    assert {k: f[k]["value"] for k in expected} == expected
    assert all(f[k]["basis"] == "calculated" and f[k]["method"] for k in expected)
    assert f["revenue"]["basis"] == "reported"


def test_pretax_is_not_guessed_when_a_business_was_sold(book):
    book("NetIncomeLoss", 100, *YEAR, "2025-02-01")
    book("IncomeTaxExpenseBenefit", 25, *YEAR, "2025-02-01")
    book("IncomeLossFromDiscontinuedOperationsNetOfTax", 30, *YEAR, "2025-02-01")
    assert "pretax_income" not in year(book)


def test_partial_gross_profit_label_is_replaced_and_disclosed(book):
    for tag, value in {"NetIncomeLoss": 1, "Revenues": 152_703, "CostOfRevenue": 132_886,
                       "GrossProfit": 16_465}.items():  # fmt: skip
        book(tag, value, *YEAR, "2025-02-01")
    figure = year(book)["gross_profit"]
    assert (figure["value"], figure["original_value"]) == (19_817, 16_465)


def test_shares_filed_without_the_millions(book):
    book("NetIncomeLoss", 8_563_000_000, *YEAR, "2025-02-01")
    book("EarningsPerShareDiluted", 11.95, *YEAR, "2025-02-01", unit="USD/shares")
    book("WeightedAverageNumberOfDilutedSharesOutstanding", 716.4, *YEAR, "2025-02-01",
         unit="shares")  # fmt: skip
    figure = year(book)["shares_diluted"]
    assert figure["value"] == pytest.approx(716_400_000) and figure["original_value"] == 716.4
    assert "millions" in figure["method"]


def test_years_filed_before_a_split_are_restated_and_keep_the_original(book):
    for end, value in (("2020", 10.0), ("2021", 12.0)):
        dates = (f"{end}-01-01", f"{end}-12-31")
        filed = f"{int(end) + 1}-02-01"
        book("NetIncomeLoss", 1000, *dates, filed)
        book("EarningsPerShareDiluted", value, *dates, filed, unit="USD/shares")
        book("WeightedAverageNumberOfDilutedSharesOutstanding", 100, *dates, filed, unit="shares")
    book("WeightedAverageNumberOfDilutedSharesOutstanding", 400, "2021-01-01", "2021-12-31",
         "2023-02-01", unit="shares")  # fmt: skip
    book("EarningsPerShareDiluted", 3.0, "2021-01-01", "2021-12-31", "2023-02-01",
         unit="USD/shares")  # fmt: skip
    old = year(book, "2020-12-31")
    assert (old["eps_diluted"]["value"], old["eps_diluted"]["original_value"]) == (2.5, 10.0)
    assert (old["shares_diluted"]["value"], old["shares_diluted"]["original_value"]) == (400, 100)
    assert old["eps_diluted"]["basis"] == "calculated"
    assert "4-for-1" in old["eps_diluted"]["method"]
    restated = year(book, "2021-12-31")["eps_diluted"]
    assert (restated["value"], restated["basis"]) == (3.0, "reported")
    # The price source also knows this split. It must not be applied twice.
    split(book, "2022-08-01", "4:1")
    assert year(book, "2020-12-31")["eps_diluted"]["value"] == 2.5


def split(book, day, ratio):
    book.conn.execute("INSERT OR IGNORE INTO securities (id, company_id, kind, name) "
                      "VALUES (1, 1, 'stock', 'x')")  # fmt: skip
    book.conn.execute("INSERT INTO corporate_actions (security_id, kind, effective_on, ratio, "
                      "source_id) VALUES (1, 'split', ?, ?, 'alpaca')", (day, ratio))  # fmt: skip


def test_a_recent_split_counts_before_any_report_shows_it(book):
    book("NetIncomeLoss", 1000, *YEAR, "2025-02-01")
    book("EarningsPerShareDiluted", 10, *YEAR, "2025-02-01", unit="USD/shares")
    split(book, "2025-06-10", "10:1")
    split(book, "2025-09-10", "1:2")
    assert year(book)["eps_diluted"]["value"] == pytest.approx(2)
    assert year(book, as_of="2025-03-01")["eps_diluted"]["value"] == 10
    assert year(book, as_of="2025-07-01")["eps_diluted"]["value"] == 1


# --- lines that need care ---


def balance(book, **tags):
    book("NetIncomeLoss", 1, *YEAR, "2025-02-01")
    for tag, value in tags.items():
        book(tag, value, "", "2024-12-31", "2025-02-01")
    return {k: f["value"] for k, f in year(book).items() if k.endswith("_debt")}


def test_debt_is_added_from_its_parts(book):
    found = balance(book, CommercialPaper=20, LongTermDebtCurrent=99, LongTermDebtNoncurrent=682,
                    LongTermDebt=781)  # fmt: skip
    assert found == {"short_term_debt": 119, "long_term_debt": 682, "total_debt": 801}


def test_debt_the_company_can_refinance_is_not_counted_twice(book):
    found = balance(book, CommercialPaper=8, LongTermDebtCurrent=7, LongTermDebtNoncurrent=400,
                    LongTermDebt=400)  # fmt: skip
    assert found == {"long_term_debt": 400, "total_debt": 400}


def test_total_debt_is_unavailable_when_a_part_is_missing(book):
    assert balance(book, ShortTermBorrowings=55, LongTermDebtNoncurrent=307) == {
        "long_term_debt": 307
    }


def test_repayment_schedule_fills_in_debt_due_soon(book):
    found = balance(book, ShortTermBorrowings=55, LongTermDebtNoncurrent=307,
                    LongTermDebtMaturitiesRepaymentsOfPrincipalInNextTwelveMonths=71)  # fmt: skip
    assert found["total_debt"] == 433


def test_two_part_lines_need_both_parts(book):
    book("NetIncomeLoss", 1, *YEAR, "2025-02-01")
    book("SellingAndMarketingExpense", 60, *YEAR, "2025-02-01")
    assert "sga" not in year(book)
    book("GeneralAndAdministrativeExpense", 40, *YEAR, "2025-02-01")
    assert year(book)["sga"]["value"] == 100


def test_partly_restated_balance_sheet_is_flagged(book):
    book("NetIncomeLoss", 1, *YEAR, "2025-02-01")
    for tag, value in {"Assets": 1000, "Liabilities": 600, "StockholdersEquity": 400}.items():
        book(tag, value, "", "2024-12-31", "2025-02-01")
    assert year(book)["equity"]["notes"] == ()
    book("StockholdersEquity", 480, "", "2024-12-31", "2026-02-01")
    assert "does not add up" in year(book)["equity"]["notes"][0]


def test_home_currency_is_used_not_the_translation(book):
    for end in ("2023", "2024"):
        book("ProfitLossAttributableToOwnersOfParent", 32_000, f"{end}-01-01", f"{end}-12-31",
             "2025-04-01", "20-F", "TWD", "ifrs-full")  # fmt: skip
    book("ProfitLossAttributableToOwnersOfParent", 1_000, *YEAR, "2025-04-01", "20-F", "USD",
         "ifrs-full")  # fmt: skip
    assert statements(book.conn, 1)["currency"] == "TWD"
    assert year(book)["net_income"]["value"] == 32_000


def test_report_missing_from_the_data_is_announced(book):
    book("NetIncomeLoss", 1, *YEAR, "2025-02-01")
    assert statements(book.conn, 1)["warnings"] == []
    book.conn.execute(
        "INSERT INTO filings (company_id, accession, form, filed_on, period_end) "
        "VALUES (1, 'new', '10-K', '2026-02-01', '2025-12-31')"
    )
    (warning,) = statements(book.conn, 1)["warnings"]
    assert "Dec 31, 2025" in warning and "does not include" in warning


# --- quarters ---


def running_totals(book, tag, first, half, nine, full):
    book(tag, first, "2024-01-01", "2024-03-31", "2024-05-01", "10-Q")
    book(tag, half, "2024-01-01", "2024-06-30", "2024-08-01", "10-Q")
    book(tag, nine, "2024-01-01", "2024-09-30", "2024-11-01", "10-Q")
    book(tag, full, *YEAR, "2025-02-01")


def test_quarters_from_running_totals_add_back_to_the_year(book):
    running_totals(book, "NetCashProvidedByUsedInOperatingActivities", 10, 25, 45, 100)
    q = quarters(book)
    values = [q[end]["operating_cash_flow"]["value"] for end in sorted(q)]
    assert values == [10, 15, 20, 55] and sum(values) == 100
    assert q["2024-03-31"]["operating_cash_flow"]["basis"] == "reported"
    assert q["2024-12-31"]["operating_cash_flow"]["basis"] == "calculated"


def test_fourth_quarter_uses_totals_from_the_same_time(book):
    running_totals(book, "NetIncomeLoss", 10, 20, 30, 45)
    book("NetIncomeLoss", 90, *YEAR, "2026-02-01")  # the year is restated much later
    figure = quarters(book)["2024-12-31"]["net_income"]
    assert figure["value"] == 15 and "restated later" in figure["notes"][0]


def test_per_share_figures_are_never_subtracted(book):
    running_totals(book, "NetIncomeLoss", 10, 20, 30, 45)
    book("EarningsPerShareDiluted", 3, "2024-01-01", "2024-09-30", "2024-11-01", "10-Q",
         "USD/shares")  # fmt: skip
    book("EarningsPerShareDiluted", 4.5, *YEAR, "2025-02-01", unit="USD/shares")
    assert "eps_diluted" not in quarters(book)["2024-12-31"]


def test_twelve_and_sixteen_week_quarters(book):
    start = "2025-09-01"
    totals = {"2025-11-23": 20, "2026-02-15": 41, "2026-05-10": 63, "2026-08-30": 93}
    for end, value in totals.items():
        form = "10-K" if end == "2026-08-30" else "10-Q"
        book("NetIncomeLoss", value, start, end, end, form)
    q = quarters(book)
    assert [q[e]["net_income"]["value"] for e in totals] == [20, 21, 22, 30]


def test_missing_quarter_stops_rather_than_covering_six_months(book):
    book("NetIncomeLoss", 10, "2024-01-01", "2024-03-31", "2024-05-01", "10-Q")
    book("NetIncomeLoss", 30, "2024-01-01", "2024-09-30", "2024-11-01", "10-Q")
    book("NetIncomeLoss", 45, *YEAR, "2025-02-01")
    assert list(quarters(book)) == ["2024-03-31"]


def test_cost_found_only_in_quarterly_reports_is_not_trusted(book):
    running_totals(book, "NetIncomeLoss", 10, 20, 30, 45)
    running_totals(book, "Revenues", 100, 200, 300, 400)
    book("CostOfRevenue", 9, "2024-01-01", "2024-03-31", "2024-05-01", "10-Q")
    first = quarters(book)["2024-03-31"]
    assert "cost_of_revenue" not in first and "gross_profit" not in first
