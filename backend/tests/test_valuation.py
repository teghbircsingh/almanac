"""Valuation, multiples, the calculator and the summary, on real and made-up companies."""

import json

import pytest
from test_twelve_companies import COMPANIES, load

from app import db
from app.explain import ENTRIES
from app.fundamentals.statements import statements
from app.outlook import LABELS, outlook
from app.research import money, percent, summary
from app.valuation import company as valuation
from app.valuation.company import Changes, value_company
from app.valuation.multiples import FOR_BANKS, FOR_OTHERS, multiples

CODES = {
    "Apple Inc.": "3571", "BERKSHIRE HATHAWAY INC": "6331", "CATERPILLAR INC": "3531",
    "COSTCO WHOLESALE CORP /NEW": "5331", "Figma, Inc.": "7372", "JPMORGAN CHASE & CO": "6021",
    "MCDONALDS CORP": "5812", "MICROSOFT CORP": "7372", "NVIDIA CORP": "3674",
    "PROGRESSIVE CORP/OH/": "6331", "Rivian Automotive, Inc. / DE": "3711",
    "TAIWAN SEMICONDUCTOR MANUFACTURING CO LTD": "3674",
}  # fmt: skip
REAL = {c["company"]: c for c in COMPANIES}


def add_price(conn, close=100.0, day="2026-12-23"):
    conn.execute("INSERT OR IGNORE INTO securities (id, company_id, kind, name) "
                 "VALUES (1, 1, 'stock', 'x')")  # fmt: skip
    conn.execute("INSERT OR IGNORE INTO ticker_history (ticker, security_id, valid_from) "
                 "VALUES ('X', 1, '2010-01-01')")  # fmt: skip
    conn.execute("INSERT INTO prices_daily VALUES (1, ?, 'alpaca', ?, ?, ?, ?, 1)",
                 (day, *[close] * 4))  # fmt: skip


def real(conn, name, price=100.0):
    load(conn, REAL[name])
    conn.execute("UPDATE companies SET sic_code = ?, industry = 'test'", (CODES[name],))
    if price:
        add_price(conn, price)


def simple(conn, sic="5331", years=6, price=20.0, drop=(), pace=1.1, **latest):
    """Round numbers: sales 1,000 growing 10%, 20% margin, 25% tax, 100 shares."""
    facts = []
    for i in range(years):
        year, size = 2026 - years + i, pace**i
        span, filed = (f"{year}-01-01", f"{year}-12-31"), f"{year + 1}-02-15"
        figures = {
            "Revenues": 1000 * size, "OperatingIncomeLoss": 200 * size, "InterestExpense": 0,
            "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest":  # noqa: E501
                200 * size,
            "IncomeTaxExpenseBenefit": 50 * size, "NetIncomeLoss": 150 * size,
            "NetCashProvidedByUsedInOperatingActivities": 160 * size, "ShareBasedCompensation": 10,
            "PaymentsToAcquirePropertyPlantAndEquipment": 40 * size,
            "PaymentsOfDividends": 75 * size,
        }  # fmt: skip
        balances = {"StockholdersEquity": 1000 * size,
                    "DebtLongtermAndShorttermCombinedAmount": 300,
                    "CashAndCashEquivalentsAtCarryingValue": 100, "Assets": 2000 * size,
                    "Goodwill": 50, "IntangibleAssetsNetExcludingGoodwill": 50}  # fmt: skip
        if i == years - 1:
            for k, v in latest.items():
                (figures if k in figures else balances)[k] = v
        facts += [["us-gaap", k, "USD", *span, v, "10-K", filed]
                  for k, v in figures.items() if k not in drop]  # fmt: skip
        facts += [["us-gaap", k, "USD", "", span[1], v, "10-K", filed]
                  for k, v in balances.items() if k not in drop]  # fmt: skip
        facts.append(["us-gaap", "WeightedAverageNumberOfDilutedSharesOutstanding", "shares", *span,
                      100, "10-K", filed])  # fmt: skip
    load(conn, {"facts": facts})
    conn.execute("UPDATE companies SET sic_code = ?, industry = 'test'", (sic,))
    if price:
        for year in range(2021, 2028):
            add_price(conn, price, f"{year}-02-16")


# --- choosing a method ---


@pytest.mark.parametrize(
    ("name", "kind"),
    [("Apple Inc.", "steady"), ("CATERPILLAR INC", "cyclical"), ("NVIDIA CORP", "cyclical"),
     ("JPMORGAN CHASE & CO", "financial"), ("PROGRESSIVE CORP/OH/", "financial"),
     ("Rivian Automotive, Inc. / DE", "unprofitable")],
)  # fmt: skip
def test_method_follows_the_business(conn, name, kind):
    real(conn, name)
    result = value_company(conn, 1)
    assert (result["type"], result["problem"]) == (kind, None)
    assert result["method"] == ("residual_income" if kind == "financial" else "dcf")
    assert result["type_reason"]


@pytest.mark.parametrize("name", CODES)
def test_every_company_gives_a_result_or_a_reason(conn, name):
    real(conn, name)
    result = value_company(conn, 1)
    assert result["problem"] or set(result["results"]) == {"bear", "base", "bull"}
    text = summary(conn, 1)
    rating = outlook(conn, 1)
    assert rating["long"]["rating"] in LABELS and rating["short"]["rating"] in LABELS
    assert rating["long"]["lean"] or rating["long"]["missing"]
    json.dumps([result, text, rating, multiples(conn, 1)], allow_nan=False)


def test_the_user_can_switch_the_method(conn):
    simple(conn)
    result = value_company(conn, 1, Changes(type="financial"))
    assert (result["type"], result["suggested_type"]) == ("financial", "steady")
    assert result["method"] == "residual_income"


# --- the numbers ---


def test_the_whole_calculation_by_hand(conn):
    """No growth and no fade, so the answer is one division a reader can check."""
    simple(conn)
    revenue = 1000 * 1.1**5
    changes = Changes(tax_rate=0.25, reinvestment=0.05, final_reinvestment=0.05,
                      terminal_growth=0, discount_rate=0.10,
                      base={"growth": 0, "margin": 0.20})  # fmt: skip
    result = value_company(conn, 1, changes)
    business = revenue * (0.20 * 0.75 - 0.05) / 0.10
    middle = result["results"]["base"][1]
    assert middle["business"] == pytest.approx(business)
    assert middle["equity"] == pytest.approx(business - 300 + 100)
    assert middle["share"] == pytest.approx((business - 200) / 100)
    assert middle["above_price"] is (middle["share"] > 20)


def test_starting_assumptions_come_from_history(conn):
    simple(conn)
    result = value_company(conn, 1)
    assert result["scenarios"]["base"] == pytest.approx({"growth": 0.10, "margin": 0.20}, abs=1e-3)
    assert result["scenarios"]["bear"]["growth"] == pytest.approx(0.05, abs=1e-3)
    assert result["shared"]["tax_rate"] == pytest.approx(0.25)
    # Profit after tax 150, free cash 120 less stock pay of 10: 40 reinvested on sales of 1,000.
    last = [(150 * s - (120 * s - 10)) / (1000 * s) for s in (1.1**i for i in range(1, 6))]
    assert result["shared"]["reinvestment"] == pytest.approx(sum(last) / 5)
    assert result["yours"] == []


def test_fast_growth_is_held_back_and_the_page_says_so(conn):
    simple(conn, pace=1.6)
    result = value_company(conn, 1)
    assert result["scenarios"]["base"]["growth"] == 0.25  # sales are under $10 billion
    assert "held to 25.0%" in result["how"]["growth"]


def test_discount_rates_form_a_range_and_terminal_growth_stays_below(conn):
    simple(conn)
    result = value_company(conn, 1)
    assert result["rates"] == [0.08, 0.10, 0.12]
    shares = [r["share"] for r in result["results"]["base"]]
    assert shares == sorted(shares, reverse=True)
    close = value_company(conn, 1, Changes(discount_rate=0.05, terminal_growth=0.04))
    assert close["results"]["base"][0] is None  # 3% is below growth of 4%
    with pytest.raises(valuation.AssumptionError):
        value_company(conn, 1, Changes(discount_rate=0.05, terminal_growth=0.05))


@pytest.mark.parametrize("sic", ["5331", "6021"])
def test_sensitivity_middle_equals_the_base_case(conn, sic):
    simple(conn, sic=sic)
    result = value_company(conn, 1)
    for table in result["sensitivities"]:
        assert table["cells"][2][2] == pytest.approx(result["results"]["base"][1]["share"])


def test_reverse_answer_reproduces_the_price(conn):
    simple(conn)
    first = value_company(conn, 1)
    reverse, later = first["reverse"], first["shared"]["final_reinvestment"]
    again = value_company(conn, 1, Changes(base={"growth": reverse["value"]}))
    assert again["results"]["base"][1]["share"] == pytest.approx(20, abs=1e-4)
    at_return = value_company(
        conn, 1, Changes(discount_rate=reverse["returns"]["base"], final_reinvestment=later)
    )
    assert at_return["results"]["base"][1]["share"] == pytest.approx(20, abs=1e-4)


def test_reverse_for_a_bank_reproduces_the_price(conn):
    simple(conn, sic="6021")
    reverse = value_company(conn, 1)["reverse"]
    roe = reverse["value"]
    again = value_company(conn, 1, Changes(base={"roe": roe, "final_roe": roe}))
    assert again["results"]["base"][1]["share"] == pytest.approx(20, abs=1e-4)


# --- gaps ---


def test_missing_debt_is_never_zero(conn):
    simple(conn, drop=("DebtLongtermAndShorttermCombinedAmount",))
    result = value_company(conn, 1)
    middle = result["results"]["base"][1]
    assert middle["business"] and middle["equity"] is None and middle["share"] is None
    assert result["unit"] == "business"
    assert any("missing does not mean none" in w for w in result["warnings"])
    assert "Total debt" in result["reverse"]["missing"]
    fixed = value_company(conn, 1, Changes(total_debt=300))
    assert fixed["results"]["base"][1]["equity"] == pytest.approx(middle["business"] - 200)
    debt = next(b for b in fixed["bridge"] if b["id"] == "total_debt")
    assert debt["yours"] and debt["method"] == "Entered by you"


def test_investments_that_vanish_from_the_data_are_mentioned(conn):
    """As with NVIDIA, whose latest reports use a label that covers only part of them."""
    simple(conn, MarketableSecuritiesCurrent=70)
    said = "Short-term investments were in earlier reports"
    assert not any(said in w for w in value_company(conn, 1)["warnings"])
    conn.execute(
        "UPDATE facts SET period_end = '2024-12-31' WHERE concept_id = "
        "(SELECT id FROM concepts WHERE tag = 'MarketableSecuritiesCurrent')"
    )
    assert any(said in w for w in value_company(conn, 1)["warnings"])


def test_tsmc_needs_a_share_ratio_and_an_exchange_rate(conn):
    real(conn, "TAIWAN SEMICONDUCTOR MANUFACTURING CO LTD")
    result = value_company(conn, 1)
    middle = result["results"]["base"][1]
    assert (result["unit"], result["currency"], middle["share"]) == ("equity", "TWD", None)
    assert middle["equity"]
    yours = value_company(conn, 1, Changes(share_ratio=5, exchange_rate=32))
    share = yours["results"]["base"][1]["share"]
    assert share == pytest.approx(middle["equity"] / yours["shares"]["value"] * 5 / 32)


def test_berkshire_has_no_value_per_share(conn):
    real(conn, "BERKSHIRE HATHAWAY INC")
    result = value_company(conn, 1)
    assert result["unit"] == "equity"
    assert any("no share count" in w for w in result["warnings"])


def test_no_price_still_gives_a_value(conn):
    simple(conn, price=None)
    result = value_company(conn, 1)
    assert result["results"]["base"][1]["above_price"] is None
    assert result["reverse"]["missing"] == "Prices have not been downloaded."


def test_preferred_stock_is_not_the_ordinary_owners(conn):
    simple(conn, sic="6021", PreferredStockValue=200)
    result = value_company(conn, 1)
    assert result["shared"]["book"] == pytest.approx(1000 * 1.1**5 - 200)


def test_runway_counts_cash_and_investments(conn):
    real(conn, "Rivian Automotive, Inc. / DE")
    runway = value_company(conn, 1)["runway"]
    assert runway["years"] == pytest.approx(runway["cash"] / runway["burn"])


def test_heavy_investment_eases_when_growth_slows(conn):
    simple(conn, NetCashProvidedByUsedInOperatingActivities=0)
    shared = value_company(conn, 1)["shared"]
    assert shared["final_reinvestment"] == pytest.approx(0.20 * 0.75 * 0.025 / 0.10, rel=1e-3)
    assert shared["final_reinvestment"] < shared["reinvestment"]


def test_insurance_brokers_use_cash_flow(conn):
    simple(conn, sic="6411")
    assert value_company(conn, 1)["method"] == "dcf"


@pytest.mark.parametrize("profit", [30, 600])
def test_bank_scenarios_stay_in_order_and_one_off_returns_are_held(conn, profit):
    """A weak bank, and one with returns too high to last."""
    simple(conn, sic="6021", pace=1.0, NetIncomeLoss=profit)
    conn.execute("UPDATE facts SET value = ? WHERE concept_id = "
                 "(SELECT id FROM concepts WHERE tag = 'NetIncomeLoss')", (profit,))  # fmt: skip
    result = value_company(conn, 1)
    shares = [result["results"][n][1]["share"] for n in ("bear", "base", "bull")]
    assert shares == sorted(shares)
    assert result["scenarios"]["bull"]["roe"] <= 0.30


def test_cash_can_be_entered_when_missing(conn):
    simple(conn, drop=("CashAndCashEquivalentsAtCarryingValue",))
    before = value_company(conn, 1)
    after = value_company(conn, 1, Changes(cash=100))
    assert any("Cash is not in" in w for w in before["warnings"])
    gap = after["results"]["base"][1]["equity"] - before["results"]["base"][1]["equity"]
    assert gap == pytest.approx(100)


SALES = "RevenueFromContractWithCustomerExcludingAssessedTax"


def add_fact(conn, tag, start, value):
    conn.execute("INSERT OR IGNORE INTO concepts (taxonomy, tag, unit) "
                 "VALUES ('us-gaap', ?, 'USD')", (tag,))  # fmt: skip
    conn.execute(
        "INSERT INTO facts SELECT f.company_id, (SELECT id FROM concepts WHERE tag = ?), ?, "
        "?, f.filing_id, ? FROM facts f JOIN concepts r ON r.id = f.concept_id "
        "AND r.tag = 'Revenues' AND f.period_end = '2025-12-31' LIMIT 1",
        (tag, start[0], start[1], value),
    )


@pytest.mark.parametrize(
    ("sales", "more", "expected"),
    [
        (16000, None, 16000),  # under a quarter of sales
        (1600, ("Revenues", 1100), 1600),  # less than its own first nine months
        (1600, ("CostOfRevenue", 1200), 1600),  # below the cost of goods, yet profitable
        (1600, ("OperatingExpenses", 1400), 1600),  # costs plus profit give the larger figure
        (1600, ("OperatingExpenses", 800), 1000),  # they give the lower one, as at Mastercard
        (1600, ("Revenues", 700), 1000),  # nothing contradicts it, as after hedging losses
    ],
)
def test_a_partial_revenue_label_is_not_used(conn, sales, more, expected):
    simple(conn, pace=1.0)
    add_fact(conn, SALES, ("2025-01-01", "2025-12-31"), sales)
    if more:
        end = "2025-09-30" if more[0] == "Revenues" else "2025-12-31"
        add_fact(conn, more[0], ("2025-01-01", end), more[1])
    assert statements(conn, 1)["periods"][0]["figures"]["revenue"]["value"] == expected


# --- multiples ---


def test_multiples_by_hand(conn):
    simple(conn)
    rows = {r["id"]: r for r in multiples(conn, 1)["rows"]}
    size = 1.1**5
    assert rows["price_to_earnings"]["value"] == pytest.approx(2000 / (150 * size))
    assert rows["price_to_sales"]["value"] == pytest.approx(2000 / (1000 * size))
    ev = rows["enterprise_value_to_operating_income"]["value"]
    assert ev == pytest.approx((2000 + 300 - 100) / (200 * size))
    assert len(rows["price_to_earnings"]["history"]) == 6
    usual, prices = rows["price_to_earnings"]["usual"], rows["price_to_earnings"]["prices"]
    assert prices["middle"] == pytest.approx(usual["middle"] * 150 * size / 100)


def test_past_multiples_ignore_later_corrections(conn):
    simple(conn)
    filing = conn.execute(
        "INSERT INTO filings (company_id, accession, form, filed_on, url) "
        "VALUES (1, 'late', '10-K/A', '2026-06-01', '') RETURNING id").fetchone()[0]  # fmt: skip
    conn.execute(
        "INSERT INTO facts SELECT 1, id, '2024-01-01', '2024-12-31', ?, 1 FROM concepts "
        "WHERE tag = 'NetIncomeLoss'", (filing,))  # fmt: skip
    history = next(r for r in multiples(conn, 1)["rows"] if r["id"] == "price_to_earnings")
    year = next(h for h in history["history"] if h["end"] == "2024-12-31")
    assert year["value"] == pytest.approx(2000 / (150 * 1.1**4))


def test_a_loss_has_no_price_to_earnings(conn):
    simple(conn, NetIncomeLoss=-5)
    row = next(r for r in multiples(conn, 1)["rows"] if r["id"] == "price_to_earnings")
    assert row["value"] is None and "zero or negative" in row["missing"]


# --- summary ---


def test_summary_figures_match_stored_facts_and_name_their_source(conn):
    simple(conn)
    result = summary(conn, 1)
    parts = {s["id"]: s["items"] for s in result["sections"]}
    first = parts["changed"][0]
    assert "revenue was $1,611. It rose 10.0% from $1,464 in the year before." in first["text"]
    assert first["sources"][0]["filed_on"] == "2026-02-15"
    assert all(i["sources"] for items in parts.values() for i in items)
    assert all(i["kind"] in ("fact", "calculated", "estimate") for x in parts.values() for i in x)
    assert result["not_covered"] and len(result["questions"]) == 5


def test_summary_raises_simple_concerns(conn):
    simple(conn, Revenues=1000, ShareBasedCompensation=200)
    against = next(s for s in summary(conn, 1)["sections"] if s["id"] == "against")["items"]
    text = " ".join(i["text"] for i in against)
    assert "Sales fell" in text and "Stock-based pay was 20.0% of sales" in text


@pytest.mark.parametrize("name", CODES)
def test_summary_help_links_exist(conn, name):
    real(conn, name)
    used = {i["about"] for s in summary(conn, 1)["sections"] for i in s["items"]}
    assert used - {None} <= {e.id for e in ENTRIES}


def test_money_and_percent_wording():
    assert money(1.5e9, "USD") == "$1.5 billion"
    assert money(-2e12, "TWD") == "−TWD 2 trillion"
    assert (percent(-0.0301), percent(-0.00001)) == ("−3.0%", "0.0%")


# --- help and routes ---


def test_every_idea_on_the_valuation_page_has_help():
    ids = {e.id for e in ENTRIES}
    wanted = {*FOR_BANKS, *FOR_OTHERS, "dcf", "reverse_dcf", "residual_income", "discount_rate",
              "terminal_growth", "terminal_value", "reinvestment", "tax_rate", "payout",
              "final_roe",
              "scenarios", "sensitivity", "enterprise_value", "cyclical", "usual_range",
              "cash_runway", "implied_return", "goodwill", "preferred_stock"}  # fmt: skip
    assert wanted <= ids
    assert all(r in ids for e in ENTRIES for r in e.related)


def test_routes(client, config):
    with db.session(config.db_path) as conn:
        simple(conn)
    assert client.post("/api/companies/1/valuation", json={}).json()["type"] == "steady"
    refused = client.post("/api/companies/1/valuation",
                          json={"discount_rate": 0.05, "terminal_growth": 0.06})  # fmt: skip
    assert refused.status_code == 422 and "lower than the discount" in refused.json()["detail"]
    for bad in ({"discount_rate": 9}, {"unknown": 1}, {"base": {"growth": 5}}):
        assert client.post("/api/companies/1/valuation", json=bad).status_code == 422
    assert client.get("/api/companies/1/multiples").json()["rows"]
    assert client.get("/api/companies/1/summary").json()["sections"]
    assert client.post("/api/companies/9/valuation", json={}).status_code == 404
    assert client.get("/api/companies/9/multiples").status_code == 404
    assert client.get("/api/companies/9/summary").status_code == 404


def test_calculator(client):
    given = {"revenue": 1000, "growth": 0, "start_margin": 0.2, "margin": 0.2, "tax_rate": 0.25,
             "reinvestment": 0.05, "final_reinvestment": 0.05,
             "discount_rate": 0.10, "terminal_growth": 0, "debt": 300,
             "cash": 100, "shares": 100, "price": 8}  # fmt: skip
    body = client.post("/api/tools/dcf", json=given).json()
    assert body["business"] == pytest.approx(1000)
    assert body["share"] == pytest.approx(8)
    assert body["implied_growth"] == pytest.approx(0, abs=1e-6)
    given["terminal_growth"] = 0.10
    assert client.post("/api/tools/dcf", json=given).status_code == 422
