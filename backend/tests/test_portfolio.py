"""Saving, importing and showing portfolios. Every holding and file here is made up."""

from datetime import date, timedelta

import pytest

from app import db
from app.ingest import alpaca, sec
from app.ingest.client import NoDataError, SourceError
from app.portfolio import imports, view

SCHWAB = """"Transactions for account XXXX-1234 as of 03/31/2025"

"Date","Action","Symbol","Description","Quantity","Price","Fees & Comm","Amount"
"03/14/2025 as of 03/13/2025","Qualified Dividend","EXA","EXAMPLE A","","","","$2.40"
"03/10/2025","Sell","EXA","EXAMPLE A","4","$30.00","$0.01","$119.99"
"03/05/2025","Reinvest Shares","EXA","EXAMPLE A","0.1","$25.00","","-$2.50"
"03/05/2025","Reinvest Dividend","EXA","EXAMPLE A","","","","$2.50"
"03/04/2025","Buy to Open","EXA 04/17/2025 30.00 C","CALL EXAMPLE A","1","$1.00","$0.65","-$100.65"
"03/03/2025","Buy","EXA","EXAMPLE A","10","$25.00","","-$250.00"
"03/03/2025","Buy","EXA","EXAMPLE A","10","$25.00","","-$250.00"
"03/01/2025","MoneyLink Transfer","","Tfr BANK","","","","$1,000.00"
"Transactions Total","","","","","","","$521.09"
"""
FIDELITY = """\ufeff

Run Date,Action,Symbol,Description,Type,Quantity,Price ($),Commission ($),Fees ($),Accrued Interest ($),Amount ($),Settlement Date
 03/04/2025,"YOU BOUGHT EXAMPLE EXCHANGE TRADED FUND (EXF) (Cash)", EXF,"EXAMPLE FUND",Cash,2.5,100,1,0.5,,-251.5,03/05/2025
 03/03/2025,"Electronic Funds Transfer Received (Cash)", ,"No Description",Cash,0.000,,,,,500,
 03/20/2025,"DIVIDEND RECEIVED EXAMPLE FUND (EXF) (Cash)", EXF,"EXAMPLE FUND",Cash,0.000,,,,,1.25,
 03/21/2025,"FOREIGN TAX PAID EXAMPLE FUND (EXF) (Cash)", EXF,"EXAMPLE FUND",Cash,0.000,,,,,-0.25,
"The data is provided for information only"
"""  # noqa: E501
ROBINHOOD = """"Activity Date","Process Date","Settle Date","Instrument","Description","Trans Code","Quantity","Price","Amount"
"3/6/2025","3/6/2025","3/7/2025","EXB.A","Example B","Sell","1","$12.00","$12.00"
"3/4/2025","3/4/2025","3/5/2025","EXB.A","Example B","Buy","3","$10.00","($30.00)"
"3/3/2025","3/3/2025","3/5/2025","","ACH Deposit","ACH","","","$100.00"
"3/5/2025","3/5/2025","3/5/2025","","Interest Payment","INT","","","$0.02"
"3/7/2025","3/7/2025","3/7/2025","","ACH Withdrawal","ACH","","","($20.00)"
"""  # noqa: E501


@pytest.fixture
def made(client):
    """A portfolio that follows cash. Calls return the new view."""

    class Made:
        id = client.post("/api/portfolios", json={"name": "Test", "kind": "actual"}).json()["id"]
        url = f"/api/portfolios/{id}"

        def add(self, kind, day, status=201, **fields):
            reply = client.post(f"{self.url}/entries", json={"kind": kind, "day": day, **fields})
            assert reply.status_code == status, reply.text
            return reply.json()

        def view(self):
            return client.get(self.url).json()

        def file(self, text, path="imports", **more):
            return client.post(
                f"{self.url}/{path}", json={"file_name": "f.csv", "text": text, **more}
            )

    return Made()


def closes(config, ticker, prices, start="2025-03-03"):
    """Give a ticker one price per trading day, as if it had been downloaded."""
    day = date.fromisoformat(start)
    with db.session(config.db_path) as conn:
        security = conn.execute("SELECT security_id FROM ticker_history WHERE ticker = ?",
                                (ticker,)).fetchone()[0]  # fmt: skip
        for price in prices:
            conn.execute("INSERT INTO prices_daily VALUES (?,?,'alpaca',?,?,?,?,1)",
                         (security, day.isoformat(), price, price, price, price))  # fmt: skip
            day += timedelta(days=3 if day.weekday() == 4 else 1)
    return security


# --- entries ---


def test_entries_become_holdings_and_returns(client, config, made):
    made.add("deposit", "2025-03-03", amount="1000")
    made.add("buy", "2025-03-03", ticker="exa", quantity="10", price="50", fees="1")
    security = closes(config, "EXA", [50, 55, 60, 66])
    made.add("deposit", "2025-03-06", amount="500")
    seen = made.view()
    totals, holding = seen["totals"], seen["holdings"][0]
    # Cash 1000 - 501 + 500 = 999; shares 10 x 66 = 660.
    assert totals["value"] == 1659 and totals["cash"] == 999
    assert totals["put_in"] == 1500 and totals["gain"] == 159
    assert holding["cost"] == 501 and holding["gain"] == 159 and holding["ticker"] == "EXA"
    assert holding["price"] == {"value": 66, "day": "2025-03-06", "change": pytest.approx(0.1),
                                "source": "Alpaca, end of day"}  # fmt: skip
    # Day values: 999, 1049, 1099, then 1159 + 500 new money.
    time = seen["performance"]["time"]
    assert time["total"] == pytest.approx(1099 / 1000 * 1659 / 1599 - 1)
    assert time["yearly"] is None and time["from"] == "2025-03-03"
    latest = seen["performance"]["latest_day"]
    assert latest["change"] == 60 and latest["percent"] == pytest.approx(1659 / 1599 - 1)
    assert seen["performance"]["money"]["total"] == pytest.approx(0.1337, abs=0.03)
    assert security == holding["security_id"] and holding["old_price"]


def test_impossible_entries_are_refused_and_change_nothing(client, made):
    made.add("buy", "2025-03-03", ticker="EXA", quantity="10", price="50")
    assert "only 10 were held" in made.add("sell", "2025-03-04", 409, ticker="EXA", quantity="11",
                                           price="50")["detail"]  # fmt: skip
    made.add("sell", "2025-03-04", ticker="EXA", quantity="10", price="60")
    buy = next(e for e in made.view()["entries"] if e["kind"] == "buy")
    reply = client.delete(f"{made.url}/entries/{buy['id']}")
    assert reply.status_code == 409 and len(made.view()["entries"]) == 2


@pytest.mark.parametrize("body", [
    {"kind": "buy", "day": "2025-03-03", "quantity": "1", "price": "1"},
    {"kind": "buy", "day": "2025-03-03", "ticker": "EXA", "price": "1"},
    {"kind": "buy", "day": "2025-03-03", "ticker": "EXA", "quantity": "-1", "price": "1"},
    {"kind": "buy", "day": "2025-03-03", "ticker": "<b>", "quantity": "1", "price": "1"},
    {"kind": "buy", "day": "2999-03-03", "ticker": "EXA", "quantity": "1", "price": "1"},
    {"kind": "deposit", "day": "2025-03-03", "amount": "0"},
    {"kind": "deposit", "day": "2025-03-03", "amount": "NaN"},
    {"kind": "deposit", "day": "2025-03-03", "amount": "-5"},
    {"kind": "trade", "day": "2025-03-03", "amount": "5"},
])  # fmt: skip
def test_bad_entries_are_rejected(client, made, body):
    assert client.post(f"{made.url}/entries", json=body).status_code == 422
    assert made.view()["entries"] == []


def test_money_is_exact(client, made):
    for _ in range(10):
        made.add("deposit", "2025-03-03", amount="0.10")
    assert made.view()["totals"]["cash"] == 1
    made.add("withdrawal", "2025-03-04", amount="1")
    assert made.view()["totals"]["cash"] == 0


def test_real_and_hypothetical_stay_apart(client, made):
    other = client.post("/api/portfolios", json={"name": "Idea", "kind": "hypothetical"}).json()
    made.add("deposit", "2025-03-03", amount="5")
    assert client.get(f"/api/portfolios/{other['id']}").json()["entries"] == []
    assert client.put(made.url, json={"kind": "hypothetical"}).status_code == 422
    entry = made.view()["entries"][0]["id"]
    # An entry cannot be reached through another portfolio.
    assert client.delete(f"/api/portfolios/{other['id']}/entries/{entry}").status_code == 409
    assert client.delete(made.url).status_code == 409
    assert client.put(made.url, json={"archived": True}).json()["archived_at"]
    assert client.delete(f"/api/portfolios/{other['id']}").status_code == 200
    assert client.get("/api/portfolios/99").status_code == 404


# --- prices ---


def test_missing_prices_are_said_not_guessed(client, config, made):
    made.add("deposit", "2025-03-03", amount="1000")
    made.add("buy", "2025-03-03", ticker="EXA", quantity="1", price="50")
    made.add("buy", "2025-03-03", ticker="FUNDX", quantity="10", price="20")
    closes(config, "EXA", [50, 55])
    seen = made.view()
    assert seen["totals"]["value"] is None and seen["totals"]["missing"] == ["FUNDX"]
    assert seen["totals"]["known_value"] == 805
    assert "FUNDX" in seen["performance"]["time_missing"]
    fund = next(h for h in seen["holdings"] if h["ticker"] == "FUNDX")
    assert fund["value"] is None and fund["weight"] is None

    own = f"{made.url}/own-prices/{fund['security_id']}"
    seen = client.put(own, json={"day": "2025-03-04", "price": "21"}).json()
    assert seen["totals"]["value"] == 750 + 55 + 210
    assert seen["performance"]["money"]["total"] == pytest.approx(0.015)
    # One price is enough for your own return, but not for a daily one.
    assert seen["performance"]["time"] is None
    assert "FUNDX has none" in seen["performance"]["time_missing"]
    assert client.delete(f"{own}/2025-03-04").json()["totals"]["value"] is None


def test_a_split_and_its_missed_dividends(client, config, made):
    made.add("deposit", "2025-03-03", amount="1000")
    made.add("buy", "2025-03-03", ticker="EXA", quantity="10", price="100")
    security = closes(config, "EXA", [100, 100, 50, 50])
    with db.session(config.db_path) as conn:
        conn.executemany(
            "INSERT INTO corporate_actions (security_id, kind, effective_on, ratio, cash_amount, "
            "source_id) VALUES (?, ?, ?, ?, ?, 'alpaca')",
            [
                (security, "split", "2025-03-05", "2:1", None),
                (security, "cash_dividend", "2025-03-06", None, "0.5"),
            ],
        )
    seen = made.view()
    assert seen["holdings"][0]["shares"] == 20 and seen["totals"]["gain"] == 0
    assert seen["performance"]["time"]["total"] == pytest.approx(0)
    said = " ".join(n["text"] for n in seen["notes"])
    assert "split 2 for 1" in said and "1 dividend " in said and "$10.00" in said
    made.add("dividend", "2025-03-20", ticker="EXA", amount="10")
    assert "dividend" not in " ".join(n["text"] for n in made.view()["notes"])


def test_a_price_far_from_the_market_is_questioned(config, made):
    made.add("deposit", "2025-03-03", amount="1000")
    made.add("buy", "2025-03-03", ticker="EXA", quantity="40", price="25")
    closes(config, "EXA", [100, 100])
    assert "far from that day's trading range" in made.view()["notes"][0]["text"]


def test_a_missing_deposit_blocks_only_the_daily_return(client, config, made):
    made.add("buy", "2025-03-03", ticker="EXA", quantity="10", price="50")
    made.add("deposit", "2025-03-05", amount="500")
    closes(config, "EXA", [50, 55, 60, 66])
    found = made.view()["performance"]
    assert found["time"] is None and "deposit is probably missing" in found["time_missing"]
    client.put(made.url, json={"tracks_cash": False})
    seen = made.view()
    assert seen["performance"]["time"]["total"] == pytest.approx(0.32)
    assert seen["performance"]["money"]["total"] == pytest.approx(0.32)
    assert seen["totals"]["value"] == 660 and seen["totals"]["cash"] is None


def test_a_gap_in_prices_shortens_the_daily_return(config, made):
    made.add("deposit", "2025-02-03", amount="500")
    made.add("buy", "2025-02-03", ticker="EXA", quantity="10", price="40")
    made.add("buy", "2025-02-03", ticker="EXB", quantity="1", price="40")
    closes(config, "EXB", [40] * 30, start="2025-02-03")
    closes(config, "EXA", [50, 55, 60, 66])
    time = made.view()["performance"]["time"]
    assert time["from"] == "2025-03-03" and "EXA has no price before" in time["partial"]
    assert time["total"] == pytest.approx((660 + 60 + 40) / (500 + 60 + 40) - 1)


def test_only_tickers_are_sent_and_only_when_asked(client, config, made, monkeypatch):
    asked = []

    def load(_, security_id, ticker):
        asked.append(ticker)
        if ticker == "FUNDX":
            raise NoDataError("Alpaca has no prices for FUNDX.")

    monkeypatch.setattr(alpaca, "load_security", load)
    for ticker in ("EXA", "FUNDX", "EXB"):
        made.add("buy", "2025-03-03", ticker=ticker, quantity="7", price="50")
    made.view()
    assert asked == []
    found = client.post(f"{made.url}/prices").json()
    assert asked == ["EXA", "EXB", "FUNDX"] and found["loaded"] == 2
    assert found["problems"] == ["FUNDX: Alpaca has no prices for FUNDX."]

    def refuse(*_):
        raise SourceError("Alpaca did not answer.")

    monkeypatch.setattr(alpaca, "load_security", refuse)
    assert client.post(f"{made.url}/prices").json()["problems"] == [
        "Stopped at EXA: Alpaca did not answer."]  # fmt: skip


def test_the_market_fund_and_companies_share_one_record(client, config, made):
    made.add("buy", "2025-03-03", ticker="SPY", quantity="1", price="50")
    made.add("buy", "2025-03-03", ticker="EXA", quantity="1", price="50")
    with db.session(config.db_path) as conn:
        fund = alpaca.market_fund(conn)
        assert fund is not None and alpaca.market_security(conn)[0] == fund
        # The company is downloaded after the holding was typed in.
        company = conn.execute(
            "INSERT INTO companies (cik, name) VALUES (7, 'Example A')"
        ).lastrowid
        sec._save_ticker(conn, company, "Example A", "EXA", "NYSE")
        assert conn.execute("SELECT count(*) FROM securities").fetchone()[0] == 2
    held = {h["ticker"]: h for h in made.view()["holdings"]}
    assert held["EXA"]["company_id"] == company and held["EXA"]["name"] == "Example A"
    assert held["SPY"]["company_id"] is None
    assert [c["name"] for c in client.get("/api/companies").json()] == ["Example A"]


def test_the_expected_day_skips_weekends_and_holidays(monkeypatch):
    monkeypatch.setattr(view, "last_finished_day", lambda _: date(2026, 12, 27))
    assert view.expected_day() == "2026-12-24"


# --- files ---


def test_a_file_in_schwabs_layout(made):
    found = made.file(SCHWAB, "imports/preview").json()
    rows = {r["line"]: r for r in found["rows"]}
    assert found["problem"] is None and found["counts"] == {"new": 7, "duplicate": 0, "skipped": 2}
    assert rows[4]["day"] == "2025-03-13" and rows[4]["kind"] == "dividend"
    assert (rows[5]["amount"], rows[5]["fees"]) == ("119.99", "0.01")
    assert (rows[6]["kind"], rows[7]["kind"]) == ("buy", "dividend")
    assert "Options" in rows[8]["reason"] and "date" in rows[12]["reason"]
    assert made.view()["entries"] == [], "a preview saves nothing"
    totals = made.file(SCHWAB).json()["totals"]
    assert totals["cash"] == 1000 - 500 + 2.5 - 2.5 + 119.99 + 2.4


def test_a_file_in_fidelitys_layout(made):
    found = made.file(FIDELITY, "imports/preview").json()
    kinds = {r["kind"]: r for r in found["rows"] if r["status"] == "new"}
    assert set(kinds) == {"buy", "deposit", "dividend", "fee"}
    assert (kinds["buy"]["fees"], kinds["buy"]["amount"]) == ("1.5", "-251.5")
    assert kinds["buy"]["ticker"] == "EXF" and found["new_tickers"] == ["EXF"]


def test_a_file_in_robinhoods_layout(made):
    seen = made.file(ROBINHOOD).json()
    assert seen["totals"]["cash"] == pytest.approx(100 - 30 + 12 + 0.02 - 20)
    assert seen["holdings"][0]["ticker"] == "EXB-A" and seen["totals"]["realized"] == 2


def test_the_same_file_twice_adds_nothing(client, made):
    made.file(SCHWAB)
    again = made.file(SCHWAB, "imports/preview").json()
    assert again["counts"] == {"new": 0, "duplicate": 7, "skipped": 2}
    made.file(SCHWAB)
    seen = made.view()
    assert len(seen["entries"]) == 7 and len(seen["imports"]) == 1
    # Two equal trades in one file are two trades.
    assert sum(e["kind"] == "buy" and e["quantity"] == "10" for e in seen["entries"]) == 2
    after = client.delete(f"{made.url}/imports/{seen['imports'][0]['id']}").json()
    assert after["entries"] == [] and after["imports"] == []


def test_an_entry_typed_by_hand_is_not_imported_again(made):
    made.add("deposit", "2025-03-01", amount="1000")
    found = made.file(SCHWAB, "imports/preview").json()
    assert found["counts"]["duplicate"] == 1
    assert any(r["reason"] == "Same as an entry you typed." for r in found["rows"])


def test_a_file_that_starts_too_late_is_refused(made):
    text = "Date,Action,Symbol,Quantity,Price,Amount\n2025-03-03,Sell,EXA,5,10,50\n"
    assert "earlier purchase" in made.file(text, "imports/preview").json()["problem"]
    assert made.file(text).status_code == 409 and made.view()["entries"] == []


def test_columns_can_be_chosen(made):
    text = "When,What,Which,Many,Each,Date\n2025-03-03,Buy,EXA,5,10,x\n"
    found = made.file(text, "imports/preview")
    assert found.status_code == 422  # nothing recognizable
    text = "Date,What,Symbol,Quantity,Price\n2025-03-03,Buy,EXA,5,10\n"
    found = made.file(text, "imports/preview").json()
    assert "type of entry" in found["problem"] and found["header"][1] == "What"
    chosen = {**found["columns"], "kind": "What"}
    assert made.file(text, "imports/preview", columns=chosen).json()["counts"]["new"] == 1


@pytest.mark.parametrize("line, reason", [
    ("2025-03-03,Buy,EXA,5,10,900", "does not match"),
    ("2025-03-03,Buy,037833100,5,10,-50", "not a share"),
    ("2025-03-03,Buy,EXA,,10,-50", "number of shares"),
    ("2025-03-03,Buy,EXA,5,,", "price and the amount"),
    ("2025-03-03,Buy,EXA,five5,10,-50", "cannot be read"),
    ("2025-03-03,Transfer,EXA,5,10,50", "Shares moved"),
    ("2025-03-03,Mystery,EXA,5,10,50", "does not know"),
    ("2025-03-03,Merger,EXA,5,,0", "Mergers"),
    ("2999-03-03,Buy,EXA,5,10,-50", "future"),
    ("2025-13-45,Buy,EXA,5,10,-50", "no date"),
    ("2025-03-03,Dividend,EXA,,,", "amount is missing"),
])  # fmt: skip
def test_rows_that_cannot_be_used_say_why(line, reason):
    row = imports.read_file(f"Date,Action,Symbol,Quantity,Price,Amount\n{line}\n")["rows"][0]
    assert row.status == "skipped" and reason in row.reason


def test_dates_and_numbers_in_other_styles():
    def days(*texts):
        table = "Date;Action;Amount\n" + "".join(f"{t};Deposit;5\n" for t in texts)
        return [r.day for r in imports.read_file(table)["rows"]]

    assert days("03/04/2025", "03/05/2025") == ["2025-03-04", "2025-03-05"]
    assert days("03/04/2025", "25/04/2025", "26/04/2025") == ["2025-04-03", "2025-04-25",
                                                              "2025-04-26"]  # fmt: skip
    assert days("2025-03-04 10:30:00") == ["2025-03-04"]
    texts = ("$1,234.50", "(5)", "-$3", "\u22122", "", "abc", "1e5")
    assert [str(imports.number(t)) for t in texts] == ["1234.50", "-5", "-3", "-2", "None", "None",
                                                       "None"]  # fmt: skip


@pytest.mark.parametrize("text", ["PK\x03\x04zip", "%PDF-1.7", "hello", "a,b\n1,2\n"])
def test_files_that_are_not_tables(made, text):
    assert made.file(text, "imports/preview").status_code == 422


def test_nothing_private_reaches_the_log(client, config, made):
    made.add("buy", "2025-03-03", ticker="SECRETX", quantity="7", price="123.45")
    made.file(SCHWAB)
    client.post(f"{made.url}/entries", json={"kind": "buy", "ticker": "SECRETX"})
    log = "".join(p.read_text() for p in config.log_dir.iterdir())
    assert "SECRETX" not in log and "123.45" not in log and "EXA" not in log
