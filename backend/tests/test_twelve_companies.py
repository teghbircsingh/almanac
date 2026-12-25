"""Real SEC data for 12 varied companies must give the figures printed in their reports.

To repeat the check by hand, open the `report` link in the fixture.
"""

import json
from pathlib import Path

import pytest

from app.fundamentals.statements import statements

FIXTURE = Path(__file__).parent / "fixtures" / "twelve_companies.json"
COMPANIES = json.loads(FIXTURE.read_text())["companies"]


def test_the_set_is_complete():
    assert len(COMPANIES) == 12
    assert sum(len(c["printed"]) for c in COMPANIES) == 200


@pytest.mark.parametrize("company", COMPANIES, ids=lambda c: c["company"])
def test_matches_the_printed_report(conn, company):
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
    result = statements(conn, 1)
    latest = result["periods"][0]
    assert (latest["end"], result["currency"]) == (company["year_end"], company["currency"])
    figures = {k: latest["figures"][k]["value"] for k in company["printed"]}
    assert figures == pytest.approx(company["printed"])
