"""The pictures of sales and cash must add up, and match the figures printed in the reports."""

import pytest
from test_twelve_companies import COMPANIES, load

from app.fundamentals.statements import statements
from app.money_flow import cash_steps, money_flow, sales_steps


def fig(**values):
    return {k: {"value": float(v), "method": None} for k, v in values.items()}


FULL = fig(revenue=200, cost_of_revenue=80, gross_profit=120, research=20, sga=30,
           operating_income=60, interest_expense=4, pretax_income=62, income_tax=12,
           net_income=49, operating_cash_flow=70, depreciation=10, stock_pay=5, deferred_tax=-2,
           receivables_rise=8, inventory_rise=-3, payables_rise=4, capital_spending=25,
           free_cash_flow=45)  # fmt: skip


def adds_up(steps):
    level = steps[0]["after"]
    for step in steps[1:]:
        if step["kind"] == "change":
            level += step["amount"]
        else:
            assert step["amount"] == pytest.approx(level)
        assert step["after"] == pytest.approx(level)


def test_sales_by_hand():
    steps, problem = sales_steps(FULL, False)
    assert problem is None
    adds_up(steps)
    assert {s["id"]: s["per_100"] for s in steps} == pytest.approx({
        "revenue": 100, "cost_of_revenue": -40, "gross_profit": 60, "research": -10, "sga": -15,
        "other_operating": -5, "operating_income": 30, "interest_expense": -2, "other_income": 3,
        "pretax_income": 31, "income_tax": -6, "minority": -0.5, "net_income": 24.5,
    })  # fmt: skip


def test_cash_by_hand():
    steps, _ = cash_steps(FULL, False)
    adds_up(steps)
    found = {s["id"]: s["amount"] for s in steps}
    # A rise in unpaid customer bills uses cash. A fall in unsold goods frees it.
    assert (found["receivables_rise"], found["inventory_rise"], found["payables_rise"]) == (
        -8,
        3,
        4,
    )
    assert found["other_cash"] == 70 - (49 + 10 + 5 - 2 - 8 + 3 + 4)
    assert found["free_cash_flow"] == 45


@pytest.mark.parametrize("gone", [
    ("cost_of_revenue", "gross_profit"), ("operating_income",), ("interest_expense",),
    ("research", "sga"), ("pretax_income",), ("income_tax",), ("net_income",),
    ("operating_income", "pretax_income"), ("depreciation", "stock_pay", "capital_spending"),
])  # fmt: skip
def test_missing_lines_never_break_the_sum(gone):
    figures = {k: v for k, v in FULL.items() if k not in gone}
    for build in (sales_steps, cash_steps):
        steps, problem = build(figures, False)
        assert steps or problem
        if steps:
            adds_up(steps)
            assert not {s["line"] for s in steps} & set(gone)


def test_no_picture_without_sales_or_profit():
    assert sales_steps(fig(revenue=0, net_income=1), False)[1]
    assert sales_steps(fig(net_income=1), False)[1]
    assert sales_steps(fig(revenue=5), False)[1]
    assert "mislead" in cash_steps(FULL, True)[1]


@pytest.mark.parametrize("company", COMPANIES, ids=lambda c: c["company"])
def test_pictures_match_the_printed_reports(conn, company):
    load(conn, company)
    year = money_flow(conn, 1)["years"][0]
    printed = company["printed"]
    for part in ("sales", "cash"):
        steps = year[part]["steps"]
        assert steps or year[part]["problem"]
        if not steps:
            continue
        adds_up(steps)
        for s in steps:
            if s["line"] in printed:
                assert abs(s["amount"]) == pytest.approx(abs(printed[s["line"]]))
    last = year["sales"]["steps"][-1]
    assert last["per_100"] == pytest.approx(printed["net_income"] / printed["revenue"] * 100)


def test_banks_get_their_own_picture(conn):
    load(conn, next(c for c in COMPANIES if c["company"].startswith("JPM")))
    conn.execute("UPDATE companies SET sic_code = '6021'")
    year = money_flow(conn, 1)["years"][0]
    ids = [s["id"] for s in year["sales"]["steps"]]
    assert ids == ["revenue", "other_income", "pretax_income", "income_tax", "net_income"]
    assert year["cash"]["steps"] == [] and year["cash"]["problem"]


def test_a_pay_report_does_not_replace_the_annual_report(conn):
    """Arista's proxy statement gave net income as 3511, leaving out the millions."""
    company = next(c for c in COMPANIES if c["company"].startswith("NVIDIA"))
    load(conn, company)
    start, end = conn.execute(
        "SELECT period_start, facts.period_end FROM facts JOIN concepts ON concepts.id = "
        "concept_id WHERE tag = 'NetIncomeLoss' ORDER BY facts.period_end DESC, period_start "
        "LIMIT 1").fetchone()  # fmt: skip
    concept = conn.execute("SELECT id FROM concepts WHERE tag = 'NetIncomeLoss'").fetchone()[0]
    conn.execute("INSERT INTO filings (id, company_id, accession, form, filed_on, url) "
                 "VALUES (999, 1, 'proxy', 'DEF 14A', '2099-01-01', '')")  # fmt: skip
    conn.execute("INSERT INTO facts VALUES (1, ?, ?, ?, 999, 120067)", (concept, start, end))
    found = statements(conn, 1)["periods"][0]["figures"]["net_income"]
    assert found["value"] == company["printed"]["net_income"] and found["form"] == "10-K"


def test_route(client):
    assert client.get("/api/companies/9/money-flow").status_code == 404
