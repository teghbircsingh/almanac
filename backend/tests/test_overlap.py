"""The same-bet checker. All funds, holdings and reports are made up."""

import random
from fractions import Fraction

import pytest
from test_ingest import Web
from test_portfolio_risk import add_prices, trading_days, walk

from app import db
from app.ingest import client as web_client
from app.ingest import funds, sec
from app.ingest.client import NoDataError, Reply, SourceError
from app.portfolio import overlap
from app.portfolio.names import Names, keys
from app.portfolio.overlap import closed, direct, fund

# --- names ---


def test_names_written_in_two_ways_match():
    listed = {
        1: "AMAZON COM INC", 2: "SCHWAB CHARLES CORP", 3: "TJX COMPANIES INC /DE/",
        4: "O REILLY AUTOMOTIVE INC", 5: "LOWES COMPANIES INC", 6: "TARGET CORP",
        7: "TARGET GROUP INC.", 8: "PRICE T ROWE GROUP INC", 9: "Rivian Automotive, Inc. / DE",
    }  # fmt: skip
    names = Names(list(listed.items()))
    for text, cik in (
        ("Amazon.com, Inc.", 1), ("Charles Schwab Corp/The", 2), ("TJX Cos Inc/The", 3),
        ("O'Reilly Automotive Inc", 4), ("Lowe's Cos Inc", 5), ("Target Corp", 6),
        ("T Rowe Price Group Inc", 8), ("Rivian Automotive Inc", 9),
    ):  # fmt: skip
        assert names.cik(text) == cik, text
    assert names.cik("Unknown Co") is None


def test_a_name_that_fits_two_companies_is_not_guessed():
    names = Names([(1, "FIRST BANCORP"), (2, "First Bancorp Inc")])
    assert names.cik("First BanCorp") is None
    assert keys("Estée Lauder Cos Inc/The")[0] == keys("ESTEE LAUDER COMPANIES INC")[0]
    assert keys("Co")[0]  # a name of legal words only still has a key


# --- the math ---


def test_exposure_by_hand():
    """40% in A, 50% in a fund that is 20% A, 30% B, 45% bonds: A is 40% + 10%."""
    held = [direct("A", 0.4, "a"),
            fund("F", 0.5, [("a", "share", 20), ("b", "share", 30)], {"bond": 45})]  # fmt: skip
    rows = {r["key"]: r for r in overlap.companies(held)}
    assert rows["a"]["weight"] == pytest.approx(0.5) and rows["a"]["direct"] == pytest.approx(0.4)
    assert [r["ticker"] for r in rows["a"]["routes"]] == ["A", "F"]
    assert rows["b"]["weight"] == pytest.approx(0.15) and rows["b"]["direct"] == 0
    split = overlap.parts(held)
    assert split["bonds"] == pytest.approx(0.225) and split["cash"] == pytest.approx(0.025)
    # Invested is 0.9, so the shares are 5/9 and 1/6: 1 / (25/81 + 1/36).
    assert overlap.equal_companies(held) == pytest.approx(1 / (25 / 81 + 1 / 36))


def test_everything_adds_up_and_matches_exact_fractions():
    luck = random.Random(9)
    for _ in range(60):
        names = [f"c{i}" for i in range(8)]
        weights = [Fraction(luck.randint(1, 50)) for _ in range(4)]
        total = sum(weights) + luck.randint(0, 40)  # the rest is cash
        held, exact, rest = [], dict.fromkeys(names, Fraction(0)), Fraction(0)
        for i, w in enumerate(weights):
            share = w / total
            if i == 0:
                held.append(direct("D", float(share), "c0"))
                exact["c0"] += share
                continue
            rows = [(luck.choice(names), "share", Fraction(luck.randint(-50, 3000), 100))
                    for _ in range(6)]  # fmt: skip
            bonds = Fraction(luck.randint(0, 2000), 100)
            held.append(fund(f"F{i}", float(share), [(k, t, float(p)) for k, t, p in rows],
                             {"bond": float(bonds)}))  # fmt: skip
            for k, _, p in rows:
                exact[k] += share * p / 100
            rest += share * (1 - sum(p for *_, p in rows) / 100)
        found = {r["key"]: r["weight"] for r in overlap.companies(held)}
        for name in names:
            assert found.get(name, 0) == pytest.approx(float(exact[name]), abs=1e-12)
        assert sum(overlap.parts(held).values()) == pytest.approx(float(rest), abs=1e-12)
        whole = sum(found.values()) + sum(overlap.parts(held).values())
        assert whole == pytest.approx(sum(h.weight for h in held))


def test_shared_part_of_two_funds():
    a = fund("A", 1, [("x", "share", 50), ("y", "share", 50)], {})
    b = fund("B", 1, [("x", "share", 20), ("z", "share", 80)], {})
    assert overlap.shared(a, b) == overlap.shared(b, a) == pytest.approx(0.2)
    assert overlap.shared(a, a) == pytest.approx(1)
    assert overlap.shared(direct("X", 1, "x"), b) == pytest.approx(0.2)
    short = fund("S", 1, [("x", "share", -30)], {})
    assert overlap.shared(a, short) == 0


def test_nothing_is_judged_while_something_is_closed():
    assert overlap.equal_companies([direct("A", 0.5, "a"), closed("F", 0.5)]) is None
    nested = fund("T", 0.5, [("other", "fund", 90)], {})
    assert overlap.equal_companies([direct("A", 0.5, "a"), nested]) is None
    assert overlap.verdict(None, 5, 0, 0)["id"] == "unknown"


def test_adding_with_new_money_and_with_cash():
    held = [direct("A", 0.6, "a")]  # 60 of 100, the rest is cash
    grown = overlap.add(held, direct("B", 1, "b"), 100, 100, True)
    assert [h.weight for h in grown] == pytest.approx([0.3, 0.5])
    moved = overlap.add(held, direct("B", 1, "b"), 100, 40, False)
    assert [h.weight for h in moved] == pytest.approx([0.6, 0.4])
    more = overlap.add(held, direct("A", 1, "a"), 100, 20, False)
    assert len(more) == 1 and more[0].weight == pytest.approx(0.8)
    assert held[0].weight == 0.6  # the real one is untouched


@pytest.mark.parametrize(
    ("equal", "sector", "wanted"),
    [((10, 8), (0.3, 0.4), "more"), ((10, 10), (0.3, 0.4), "more"), ((10, 12), (0.4, 0.3), "less"),
     ((10, 12), (0.4, 0.4), "less"), ((10, 12), (0.3, 0.4), "mixed"),
     ((10, 8), (0.4, 0.3), "mixed"), ((10, 10.05), (0.3, 0.305), "same")],
)  # fmt: skip
def test_the_verdict_follows_both_measures(equal, sector, wanted):
    assert overlap.verdict(*equal, *sector)["id"] == wanted


# --- reports ---

ACCESSION = "0000000001-26-000001"
FOLDER = "https://www.sec.gov/Archives/edgar/data/777/000000000126000001/"


def holding(name, percent, asset="EC", issuer="CORP", country="US", payoff="Long", other=False):
    kind = (f'<assetConditional desc="x" assetCat="{asset}"/>' if other
            else f"<assetCat>{asset}</assetCat>")  # fmt: skip
    return (f"<invstOrSec><name>{name}</name><title>t</title><identifiers><isin value='x'/>"
            f"</identifiers><pctVal>{percent}</pctVal><payoffProfile>{payoff}</payoffProfile>{kind}"
            f"<issuerCat>{issuer}</issuerCat><invCountry>{country}</invCountry>"
            "</invstOrSec>")  # fmt: skip


def report(*rows, series="S000000001", name="Example Fund", day="2026-09-30"):
    return (f'<?xml version="1.0"?><edgarSubmission xmlns="http://www.sec.gov/edgar/nport">'
            f"<formData><genInfo><regName>Trust</regName><seriesName>{name}</seriesName>"
            f"{f'<seriesId>{series}</seriesId>' if series else ''}<repPdEnd>2026-12-31</repPdEnd>"
            f"<repPdDate>{day}</repPdDate></genInfo><invstOrSecs>{''.join(rows)}</invstOrSecs>"
            "</formData></edgarSubmission>").encode()  # fmt: skip


def feed(*filings):
    rows = "".join(
        f"<entry><content><accession-number>{a}</accession-number><filing-date>{d}</filing-date>"
        f"<filing-href>https://www.sec.gov/Archives/edgar/data/777/{a.replace('-', '')}/{a}"
        f"-index.htm</filing-href><filing-type>{t}</filing-type></content></entry>"
        for a, d, t in filings)  # fmt: skip
    return f'<feed xmlns="http://www.w3.org/2005/Atom">{rows}</feed>'.encode()


def test_a_report_is_read_by_kind():
    found = funds.read_report(report(
        holding("Apple Inc", 6), holding("Vanguard Fund", 20, issuer="RF"),
        holding("US Treasury", 50, "DBT"), holding("Mortgage", 4, "ABS-MBS"),
        holding("Repo", 2, "RA"), holding("Swap", -1.5, "DE", other=True),
        holding("Shorted", 3, payoff="Short"), holding("Odd", 1, "OTHER", other=True),
    ))  # fmt: skip
    assert [(n, k, p) for n, k, _, p in found.holdings] == [
        ("Apple Inc", "share", 6), ("Vanguard Fund", "fund", 20),
        ("Shorted", "share", -3)]  # fmt: skip
    assert found.other == {"bond": 54, "cash": 2, "derivative": -1.5, "other": 1}
    assert (found.name, found.series_id, found.period_end) == (
        "Example Fund", "S000000001", "2026-09-30")  # fmt: skip


@pytest.mark.parametrize("bad", [
    b"<html>Sorry", report(), report(holding("A", "N/A")), report(holding("A", "nan")),
    report(holding("A", 1), day="soon"),
    b"<!DOCTYPE x [<!ENTITY a 'b'>]>" + report(holding("A", 1)),
])  # fmt: skip
def test_a_strange_report_is_refused(bad):
    with pytest.raises(SourceError):
        funds.read_report(bad)


def test_the_feed_gives_the_newest_report_and_later_corrections():
    found = funds.read_feed(feed(("0000000001-26-000003", "2026-12-01", "NPORT-P/A"),
                                 ("0000000001-26-000002", "2026-11-25", "NPORT-P"),
                                 ("0000000001-26-000001", "2026-08-25", "NPORT-P")))  # fmt: skip
    assert [f["accession"][-1] for f in found] == ["3", "2"]
    assert found[1]["folder"].endswith("/777/000000000126000002/")
    elsewhere = feed((ACCESSION, "2026-11-25", "NPORT-P")).replace(b"www.sec.gov", b"evil.example")
    with pytest.raises(SourceError):
        funds.read_feed(elsewhere)


# --- the whole chain ---

NVDA, MSFT, AMD, META = 1045810, 789019, 2488, 1326801
COMPANIES = {"NVDA": (NVDA, "NVIDIA CORP"), "MSFT": (MSFT, "MICROSOFT CORP"),
             "AMD": (AMD, "ADVANCED MICRO DEVICES INC"), "META": (META, "Meta Platforms, Inc."),
             "KO": (21344, "COCA COLA CO")}  # fmt: skip


class Sec(Web):
    """Answers by full address, because the feed differs only after the question mark."""

    def send(self, url, headers, max_bytes):
        self.calls.append((url, headers))
        reply = self.pages.get(url, Reply(404, {}, b""))
        return reply if isinstance(reply, Reply) else Reply(200, {}, reply)


@pytest.fixture
def site(monkeypatch):
    fake = Sec()
    monkeypatch.setattr(web_client, "_send", fake.send)
    monkeypatch.setattr(web_client.time, "sleep", fake.waits.append)
    for key in ("S000000001", "S000000002", "0000021344", "S000000009"):
        fake.pages[funds.FEED_URL.format(key=key)] = feed()
    fake.pages[funds.FEED_URL.format(key="S000000001")] = feed((ACCESSION, "2026-11-25", "NPORT-P"))
    fake.pages[f"{FOLDER}primary_doc.xml"] = report(
        holding("NVIDIA Corp", 40), holding("Microsoft Corp", 30), holding("Coca-Cola Co/The", 10),
        holding("Foreign Example AG", 15, country="DE"), holding("T-bill", 5, "STIV"))  # fmt: skip
    return fake


@pytest.fixture
def desk(client, config, site):
    """100 shares at $10 each of NVDA and of FUNDX, and $1,000 of cash."""
    client.put("/api/settings", json={"sec_contact_email": "test@example.com"})
    with db.session(config.db_path) as conn:
        conn.executemany("INSERT INTO sec_listings VALUES (?, ?, ?, 'X')",
                         [(t, c, n) for t, (c, n) in COMPANIES.items()])  # fmt: skip
        conn.executemany("INSERT INTO fund_listings VALUES (?, ?, ?)", [
            ("FUNDX", 777, "S000000001"), ("MONEY", 777, "S000000009")])  # fmt: skip
        for url in (funds.FUNDS_URL, sec.LISTINGS_URL):
            web_client.record_fetch(conn, web_client.SEC, url, 1)

    class Desk:
        id = client.post("/api/portfolios", json={"name": "T", "kind": "hypothetical"}).json()["id"]
        url = f"/api/portfolios/{id}"

        def buy(self, ticker, shares=100):
            reply = client.post(f"{self.url}/entries", json={
                "kind": "buy", "day": "2025-03-03", "ticker": ticker, "quantity": str(shares),
                "price": "10"})  # fmt: skip
            assert reply.status_code == 201, reply.text
            with db.session(config.db_path) as conn:
                security = conn.execute("SELECT security_id FROM ticker_history WHERE ticker = ?",
                                        (ticker,)).fetchone()[0]  # fmt: skip
                conn.execute("INSERT OR REPLACE INTO own_prices VALUES (?, '2026-12-24', '10')",
                             (security,))  # fmt: skip
            return security

        def know(self, ticker, sic="3674"):
            cik, name = COMPANIES[ticker]
            with db.session(config.db_path) as conn:
                new = conn.execute("INSERT INTO companies (cik, name, sic_code, industry) VALUES "
                                   "(?, ?, ?, 'Chips')", (cik, name, sic)).lastrowid  # fmt: skip
                conn.execute("UPDATE securities SET company_id = ? WHERE id = (SELECT security_id "
                             "FROM ticker_history WHERE ticker = ?)", (new, ticker))  # fmt: skip

        def look(self):
            return client.get(f"{self.url}/overlap").json()

        def open(self, **asked):
            return client.post(f"{self.url}/overlap/funds", json=asked).json()

        def test(self, ticker, amount, new_money=True):
            return client.post(f"{self.url}/overlap/try", json={
                "ticker": ticker, "amount": amount, "new_money": new_money}).json()  # fmt: skip

    found = Desk()
    client.post(f"{found.url}/entries",
                json={"kind": "deposit", "day": "2025-03-03", "amount": "3000"})  # fmt: skip
    found.buy("NVDA")
    found.know("NVDA")
    found.buy("FUNDX")
    return found


def test_a_company_held_directly_and_in_a_fund_counts_once(desk, client):
    before = desk.look()
    assert before["ready"] and before["closed"] == ["FUNDX"] and not before["opened"]
    assert before["equal"] is None and before["pairs"] is None
    assert {p["id"]: p["weight"] for p in before["parts"]} == {"closed": pytest.approx(1 / 3)}
    after = desk.open()
    assert after["problems"] == []
    seen = after["view"]
    nvda = seen["companies"][0]
    assert nvda["name"] == "NVIDIA CORP" and nvda["ticker"] == "NVDA"
    assert nvda["weight"] == pytest.approx(1 / 3 + 0.4 / 3)
    assert [(r["ticker"], r["fund"]) for r in nvda["routes"]] == [("NVDA", False), ("FUNDX", True)]
    foreign = next(c for c in seen["companies"] if c["name"] == "Foreign Example AG")
    assert foreign["matched"] is False and foreign["ticker"] is None
    # Every overlap can be traced: the report's address, period and filing date.
    source = next(h for h in seen["holdings"] if h["ticker"] == "FUNDX")
    assert source["state"] == "fund" and source["report"]["url"] == f"{FOLDER}{ACCESSION}-index.htm"
    assert (source["report"]["period_end"], source["report"]["filed_on"]) == (
        "2026-09-30", "2026-11-25")  # fmt: skip
    parts = sum(p["weight"] for p in seen["parts"])
    assert seen["in_companies"] + parts + seen["cash"] == pytest.approx(1)
    assert seen["twice"] == {"count": 1, "weight": pytest.approx(1.4 / 3)}
    assert seen["pairs"]["cells"][0][1] == pytest.approx(0.4)
    assert {c["name"]: c["weight"] for c in seen["countries"]}["DE"] == pytest.approx(0.05)


def test_shared_suppliers_come_with_their_documents(desk):
    """On the map, TSMC makes chips for NVIDIA, and NVIDIA and Microsoft both use others."""
    desk.buy("AMD", 0.01)
    desk.know("AMD")
    seen = desk.open()["view"]
    tsmc = next(s for s in seen["shared"] if s["key"] == "tsm")
    assert tsmc["role"] == "supplier" and tsmc["held"] is None
    assert {c["key"] for c in tsmc["companies"]} == {"nvda", "amd"}
    links = {x["key"]: x for x in seen["map"]["links"]}
    for shared in seen["shared"]:
        assert len(shared["companies"]) > 1
        for company in shared["companies"]:
            assert links[company["link"]]["evidence"][0]["url"].startswith("https://")
            assert links[company["link"]]["active"]
    assert all("not named" not in s["name"] for s in seen["shared"])
    held = {n["key"] for n in seen["map"]["nodes"] if n["distance"] == 0}
    assert {"nvda", "amd", "msft"} <= held and "ko" not in held


def test_opening_again_downloads_nothing_new(desk, site, config):
    desk.open()
    count = len(site.calls)
    assert desk.open()["problems"] == [] and len(site.calls) == count
    assert all("test@example.com" in h["User-Agent"] for _, h in site.calls)
    # The next quarter's report is added beside the old one.
    with db.session(config.db_path) as conn:
        conn.execute("DELETE FROM fetches WHERE url LIKE '%browse-edgar%'")
    newer = "0000000001-27-000001"
    site.pages[funds.FEED_URL.format(key="S000000001")] = feed(
        (newer, "2027-02-25", "NPORT-P"), (ACCESSION, "2026-11-25", "NPORT-P"))  # fmt: skip
    site.pages[FOLDER.replace("126000001", "127000001") + "primary_doc.xml"] = report(
        holding("NVIDIA Corp", 100), day="2026-12-31")  # fmt: skip
    seen = desk.open()["view"]
    assert seen["companies"][0]["weight"] == pytest.approx(2 / 3)
    with db.session(config.db_path) as conn:
        assert conn.execute("SELECT count(*) FROM fund_reports").fetchone()[0] == 2


def test_other_holdings_get_a_plain_answer(desk):
    for ticker in ("KO", "MONEY", "ZZZZ"):
        desk.buy(ticker, 1)
    found = desk.open()
    state = {h["ticker"]: h for h in found["view"]["holdings"]}
    assert state["KO"]["state"] == "company"  # listed, and files no fund report
    assert "Money market" in state["MONEY"]["problem"] and state["MONEY"]["state"] == "closed"
    assert "not on the SEC's" in state["ZZZZ"]["problem"]
    coke = next(c for c in found["view"]["companies"] if c["ticker"] == "KO")
    assert coke["direct"] > 0 and len(coke["routes"]) == 2


def test_a_report_about_another_fund_is_refused(desk, site):
    site.pages[f"{FOLDER}primary_doc.xml"] = report(holding("A", 1), series="S000000002")
    found = desk.open()
    assert "different fund" in found["problems"][0] and found["view"]["closed"] == ["FUNDX"]


def test_without_an_email_nothing_is_asked(desk, site, client, config):
    client.put("/api/settings", json={"sec_contact_email": ""})
    reply = client.post(f"{desk.url}/overlap/funds", json={})
    assert reply.status_code == 404 and "contact email" in reply.json()["detail"]
    assert site.calls == []
    with pytest.raises(NoDataError):
        funds.open_many(config, ["FUNDX"])


def test_looking_sends_nothing_out(desk, site):
    desk.open()
    site.calls.clear()
    desk.look()
    desk.test("NVDA", 100)
    assert site.calls == []


def test_industries_are_looked_up_once(desk, site, client):
    desk.open()
    assert desk.look()["to_look_up"]["count"] == 2
    site.pages[sec.SUBMISSIONS_URL.format(cik=MSFT)] = (
        b'{"cik": "789019", "sic": "7372", "sicDescription": "Software"}')  # fmt: skip
    found = client.post(f"{desk.url}/overlap/industries").json()
    assert found["done"] == 2  # Coca-Cola's page is missing here, and is not asked for again
    seen = found["view"]
    assert seen["to_look_up"]["count"] == 0
    tech = seen["sectors"][0]
    assert tech["name"] == "Technology" and tech["weight"] == pytest.approx((1 + 0.4 + 0.3) / 3)
    assert seen["sectors"][-1]["known"] is False


def test_trying_an_addition_changes_nothing(desk, client):
    desk.open()
    before = client.get(desk.url).json()
    more = desk.test("NVDA", 3000)
    assert more["ready"] and more["verdict"]["id"] == "more" and more["weight"] == 0.5
    assert more["already"]["share"] == 1 and more["already"]["new_count"] == 0
    assert more["after"]["largest"]["weight"] == pytest.approx(0.5 + (1 + 0.4) / 6)
    again = desk.test("FUNDX", 500, new_money=False)
    assert again["is_fund"] and again["already"]["share"] == pytest.approx(0.95)
    assert again["report"]["url"].startswith(FOLDER)
    assert client.get(desk.url).json() == before


def test_an_unknown_addition_can_be_opened_first(desk):
    desk.open()
    asked = desk.test("KO", 100)
    assert asked["ready"] is False and asked["can_open"] is True
    desk.open(ticker="KO")
    found = desk.test("KO", 100)
    assert found["ready"] and found["name"] == "COCA COLA CO"
    assert "cash" in desk.test("KO", 5000, new_money=False)["missing"]


def test_moving_together_uses_stored_prices(desk, config):
    desk.open()
    days = trading_days("2025-03-03", 100)
    line = walk(1, 100)
    with db.session(config.db_path) as conn:
        ids = dict(conn.execute("SELECT ticker, security_id FROM ticker_history").fetchall())
    add_prices(config, ids["NVDA"], days, line)
    add_prices(config, ids["FUNDX"], days, [2 * p for p in line])
    found = desk.test("FUNDX", 100)["moves"]
    assert [(m["ticker"], m["days"]) for m in found] == [("NVDA", 99)]
    assert found[0]["value"] == pytest.approx(1)


def test_health_and_stress_see_inside_an_opened_fund(desk, client):
    def checks():
        return {c["id"]: c for c in client.get(f"{desk.url}/risk").json()["health"]}

    before = checks()
    assert before["twice"]["tone"] == "unknown" and before["hidden"]["tone"] == "watch"
    desk.open()
    after = checks()
    assert after["hidden"]["tone"] == "good" and after["spread"]["tone"] == "watch"
    assert after["twice"]["tone"] == "watch" and "NVDA (NVDA and FUNDX)" in after["twice"]["text"]
    assert "47%" in after["company"]["text"]
    tested = client.post(f"{desk.url}/stress", json={"sector": "Technology"}).json()
    rows = {r["ticker"]: r for r in tested["scenarios"][1]["rows"]}
    assert rows["FUNDX"]["change"] == pytest.approx(-0.3 * 0.4)
    assert rows["NVDA"]["change"] == pytest.approx(-0.3)


def test_portfolios_without_holdings_or_prices_say_why(client, desk):
    empty = client.post("/api/portfolios", json={"name": "E", "kind": "research"}).json()["id"]
    assert client.get(f"/api/portfolios/{empty}/overlap").json()["ready"] is False
    assert client.get("/api/portfolios/99/overlap").status_code == 404
    bad = {"ticker": "a b;", "amount": 1}
    assert client.post(f"{desk.url}/overlap/try", json=bad).status_code == 422
    assert client.post(f"{desk.url}/overlap/try",
                       json={"ticker": "KO", "amount": 0}).status_code == 422  # fmt: skip
