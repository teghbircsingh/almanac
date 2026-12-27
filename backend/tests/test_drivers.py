"""The driver tree: sums checked by hand, and values checked against the Valuation tab."""

import pytest
from test_money_flow import FULL
from test_twelve_companies import COMPANIES, load

from app.drivers import DriverRequest, Replay, drivers, finished_year, replay
from app.valuation.company import Changes, value_company

YEAR = {"revenue": 200.0, "cost_of_revenue": 80.0, "research": 20.0, "sga": 30.0,
        "other_operating": 10.0, "other_income": 2.0, "pretax_income": 62.0,
        "tax_rate": 12 / 62, "minority": -1.0}  # fmt: skip


def test_the_year_is_read_from_the_figures():
    year, problem = finished_year(FULL, False)
    assert problem is None and year == pytest.approx(YEAR)
    again = replay(year, Replay())
    assert (again["operating_income"], again["net_income"]) == pytest.approx((60, 49))


def test_replay_by_hand():
    # Sales 10% higher: 220. Costs of 70% follow, so operating income is 66. Plus 2, less tax.
    found = replay(YEAR, Replay(sales_change=0.1))
    assert found["operating_income"] == pytest.approx(66)
    assert found["net_income"] == pytest.approx(68 * (1 - 12 / 62) - 1)
    # With all overhead fixed, only the 40% cost of revenue follows: 220 − 88 − 60 = 72.
    fixed = replay(YEAR, Replay(sales_change=0.1, fixed_overhead=1))
    assert fixed["operating_income"] == pytest.approx(72)
    assert replay(YEAR, Replay(cost_of_revenue=0.5))["gross_profit"] == pytest.approx(100)
    assert replay(YEAR, Replay(tax_rate=0))["net_income"] == pytest.approx(61)
    shares = replay({**YEAR, "shares": 10.0}, Replay(share_change=-0.02))
    assert shares["per_share"] == pytest.approx(49 / 9.8)


def walk(node):
    yield node
    for child in node["children"]:
        yield from walk(child)


SIGN = {None: 1, "+": 1, "−": -1}


@pytest.mark.parametrize("company", COMPANIES, ids=lambda c: c["company"])
def test_every_branch_adds_up_for_real_companies(conn, company):
    load(conn, company)
    asked = DriverRequest(replay={"sales_change": 0.07, "fixed_overhead": 0.4})
    found = drivers(conn, 1, asked)["profit"]
    assert found["problem"] is None
    top = found["tree"]
    if top["id"] == "per_share":
        profit, shares = top["children"]
        for when in ("was", "now"):
            assert top[when] == pytest.approx(profit[when] / shares[when])
        top = profit
    assert top["was"] == pytest.approx(company["printed"]["net_income"])
    for node in walk(top):
        if node["children"]:
            for when in ("was", "now"):
                total = sum(SIGN[c["sign"]] * c[when] for c in node["children"])
                assert node[when] == pytest.approx(total, abs=2), node["id"]


def test_value_is_the_same_as_on_the_valuation_tab(conn):
    load(conn, next(c for c in COMPANIES if c["company"].startswith("COSTCO")))
    before = value_company(conn, 1)
    base = drivers(conn, 1, DriverRequest())["value"]
    unit = base["unit"]
    assert base["now"] == base["was"] == before["results"]["base"][1][unit]
    changed = {"base": {"margin": 0.05}, "discount_rate": 0.09}
    found = drivers(conn, 1, DriverRequest(value=changed))["value"]
    by_hand = value_company(conn, 1, Changes.model_validate(changed))
    assert found["now"] == by_hand["results"]["base"][1][unit]
    assert found["was"] == base["was"] and found["yours"] == ["discount_rate", "margin"]
    # Each "one step up" is the same as typing that number in.
    growth = next(e for e in base["effects"] if e["id"] == "growth")
    start = before["scenarios"]["base"]["growth"]
    typed = value_company(conn, 1, Changes(base={"growth": start + 0.01}))
    assert growth["up"] == pytest.approx(typed["results"]["base"][1][unit] - base["now"])


def test_impossible_and_unknown(client):
    assert client.post("/api/companies/9/drivers", json={}).status_code == 404
    for bad in ({"replay": {"sales_change": 99}}, {"replay": {"x": 1}}, {"value": {"x": 1}}):
        assert client.post("/api/companies/1/drivers", json=bad).status_code == 422
