"""Real SEC data for 12 varied companies must give the figures printed in their reports.

Covers each company's latest annual report, and its latest 10-Q (11 of them file one).

To repeat the check by hand, open the `report` link in the fixture.
"""

import json
from pathlib import Path

import pytest

from app.fundamentals.statements import statements

FIXTURES = Path(__file__).parent / "fixtures"
COMPANIES = json.loads((FIXTURES / "twelve_companies.json").read_text())["companies"]
QUARTERS = json.loads((FIXTURES / "latest_quarters.json").read_text())["companies"]


def load(conn, company):
    conn.execute("INSERT INTO companies (id, cik, name) VALUES (1, 1, 'x')")
    for taxonomy, tag, unit, start, end, value, form, filed in company["facts"]:
        conn.execute("INSERT OR IGNORE INTO concepts (taxonomy, tag, unit) VALUES (?, ?, ?)",
                     (taxonomy, tag, unit))  # fmt: skip
        conn.execute(
            "INSERT OR IGNORE INTO filings (company_id, accession, form, filed_on, url) "
            "VALUES (1, ?, ?, ?, '')",
            (f"{filed}{form}", form, filed),
        )
        conn.execute(
            "INSERT OR IGNORE INTO facts SELECT 1, c.id, ?, ?, f.id, ? FROM concepts c, filings f "
            "WHERE (taxonomy, tag, unit) = (?, ?, ?) AND accession = ?",
            (start, end, value, taxonomy, tag, unit, f"{filed}{form}"),
        )


def values(period, wanted):
    return {k: period["figures"][k]["value"] for k in wanted}


def test_the_sets_are_complete():
    assert (len(COMPANIES), len(QUARTERS)) == (12, 11)
    assert sum(len(c["printed"]) for c in COMPANIES) == 255
    assert sum(len(c["printed"]) for c in QUARTERS) == 192


@pytest.mark.parametrize("company", COMPANIES, ids=lambda c: c["company"])
def test_year_matches_the_printed_report(conn, company):
    load(conn, company)
    result = statements(conn, 1)
    latest = result["periods"][0]
    assert (latest["end"], result["currency"]) == (company["year_end"], company["currency"])
    assert values(latest, company["printed"]) == pytest.approx(company["printed"])
    # Sums of printed parts, such as both kinds of debt.
    assert values(latest, company["added_up"]) == pytest.approx(company["added_up"])
    assert all(latest["figures"][k]["basis"] == "calculated" for k in company["added_up"])
    # Known gaps must stay gaps, never a partial figure.
    assert not set(company["missing"]) & set(latest["figures"])


@pytest.mark.parametrize("company", QUARTERS, ids=lambda c: c["company"])
def test_quarter_matches_the_printed_report(conn, company):
    load(conn, company)
    periods = statements(conn, 1, "quarterly")["periods"]
    quarter = next(p for p in periods if p["end"] == company["quarter_end"])
    assert values(quarter, company["printed"]) == pytest.approx(company["printed"])
    worked_out = company["from_running_totals"]
    assert values(quarter, worked_out) == pytest.approx(worked_out)
    assert all(quarter["figures"][k]["basis"] == "calculated" for k in worked_out)
