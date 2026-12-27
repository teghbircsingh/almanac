"""Downloads, tested without the network: every reply here is written by hand."""

import gzip
import json
import urllib.error
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from app import db, keychain, storage
from app.ingest import alpaca, client, sec
from app.ingest.client import Reply, SourceError

URL = "https://data.sec.gov/x.json"


class Web:
    """Stands in for the internet. Replies are used in order, or looked up by address."""

    def __init__(self):
        self.replies, self.pages, self.calls, self.waits = [], {}, [], []

    def send(self, url, headers, max_bytes):
        self.calls.append((url, headers))
        reply = self.replies.pop(0) if self.replies else self.pages[url.split("?")[0]]
        if callable(reply):
            reply = reply(url)
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, Reply) else Reply(200, {}, json.dumps(reply).encode())


@pytest.fixture
def web(monkeypatch):
    fake = Web()
    monkeypatch.setattr(client, "_send", fake.send)
    monkeypatch.setattr(client.time, "sleep", fake.waits.append)
    for policy in (client.SEC, client.ALPACA):
        monkeypatch.setattr(policy, "_next_at", 0.0)
    return fake


@pytest.fixture
def keys(monkeypatch):
    held = {}
    monkeypatch.setattr(keychain, "read", held.get)
    monkeypatch.setattr(keychain, "save", held.__setitem__)
    monkeypatch.setattr(keychain, "delete", lambda name: held.pop(name, None))
    return held


@pytest.fixture
def ready(config):
    db.migrate(config)
    return config


# --- the shared client ---


def test_busy_source_is_retried_after_the_time_it_asks_for(web, ready):
    web.replies = [Reply(429, {"retry-after": "7"}, b""), Reply(503, {}, b""), {"ok": 1}]
    assert client.get_json(ready, client.SEC, URL)[0] == {"ok": 1}
    assert 7.0 in web.waits and 2.0 in web.waits


def test_a_very_long_wait_is_capped(web, ready):
    web.replies = [Reply(429, {"retry-after": "86400"}, b""), {}]
    client.get_json(ready, client.SEC, URL)
    assert max(web.waits) == client.LONGEST_WAIT


def test_dropped_connection_gives_up_politely(web, ready):
    web.replies = [urllib.error.URLError("x"), TimeoutError(), OSError(), OSError()]
    with pytest.raises(SourceError, match="could not be reached"):
        client.get_json(ready, client.SEC, URL)
    assert len(web.calls) == client.ATTEMPTS


@pytest.mark.parametrize("status", [301, 400, 401, 403, 404])
def test_refusals_are_not_repeated(web, ready, status):
    web.replies = [Reply(status, {}, b"")]
    with pytest.raises(SourceError):
        client.get_json(ready, client.SEC, URL)
    assert len(web.calls) == 1


@pytest.mark.parametrize("url", ["http://data.sec.gov/x", "https://evil.example/x"])
def test_only_listed_hosts_are_contacted(web, ready, url):
    with pytest.raises(SourceError):
        client.get_json(ready, client.SEC, url)
    assert not web.calls


def test_full_disk_stops_downloads_before_they_start(web, ready):
    with pytest.raises(storage.StorageLimitError):
        client.get_json(replace(ready, app_limit_bytes=1), client.SEC, URL)
    assert not web.calls


def test_oversized_and_compressed_replies(web, ready, monkeypatch):
    monkeypatch.setattr(client.SEC, "max_bytes", 1000)
    packed = {"content-encoding": "gzip"}
    web.replies = [Reply(200, packed, gzip.compress(b'{"a": 1}'))]
    assert client.get_json(ready, client.SEC, URL)[0] == {"a": 1}
    web.replies = [Reply(200, packed, gzip.compress(b" " * 100_000))]
    with pytest.raises(SourceError, match="larger"):
        client.get_json(ready, client.SEC, URL)


def test_requests_are_spaced_out(web, ready):
    for _ in range(3):
        web.replies = [{}]
        client.get_json(ready, client.SEC, URL)
    assert len(web.waits) == 2 and 0.3 < web.waits[-1] <= 0.4


# --- SEC ---

LISTINGS = {
    "fields": ["cik", "name", "ticker", "exchange"],
    "data": [[7, "Example Co", "EXM", "NYSE"], [7, "Example Co", "EXM-B", "NYSE"]]
    + [[i, f"Filler {i}", f"F{i}", "Nasdaq"] for i in range(1000, 2000)],
}


def fact(value, end, filed, accession, start="", form="10-K"):
    entry = {"val": value, "end": end, "filed": filed, "accn": accession, "form": form}
    return {**entry, **({"start": start} if start else {})}


def about(cik=7, tickers=("EXM",)):
    return {
        "cik": str(cik), "name": "Example Co", "sic": "3571", "sicDescription": "Computers",
        "fiscalYearEnd": "1231", "tickers": list(tickers), "exchanges": ["NYSE"] * len(tickers),
        "filings": {"recent": {
            "accessionNumber": ["0-1", "0-9"], "form": ["10-K", "4"],
            "filingDate": ["2025-02-01", "2025-03-01"], "reportDate": ["2024-12-31", ""],
            "primaryDocument": ["annual.htm", "x.xml"]}},
    }  # fmt: skip


def company_facts(entries, cik=7):
    return {"cik": cik, "facts": {"us-gaap": {"Assets": {"units": {"USD": entries}}},
                                  "ffd": {"Fee": {"units": {"USD": entries}}}}}  # fmt: skip


@pytest.fixture
def edgar(web, ready):
    web.pages = {
        sec.LISTINGS_URL: LISTINGS,
        sec.SUBMISSIONS_URL.format(cik=7): about(),
        sec.FACTS_URL.format(cik=7): company_facts([fact(100, "2024-12-31", "2025-02-01", "0-1")]),
    }
    with db.session(ready.db_path) as conn:
        conn.execute("INSERT INTO settings (key, value) VALUES ('sec_contact_email', 'a@b.co')")
    return web


def rows(config, sql):
    with db.session(config.db_path) as conn:
        return [tuple(r) for r in conn.execute(sql)]


def expire(config):
    with db.session(config.db_path) as conn:
        conn.execute("UPDATE fetches SET fetched_at = '2020-01-01T00:00:00+00:00'")


def test_company_is_loaded_with_its_filing_link(edgar, ready):
    sec.load_company(ready, "exm")
    assert rows(ready, "SELECT ticker FROM ticker_history") == [("EXM",)]
    assert rows(ready, "SELECT accession, period_end, url FROM filings") == [
        ("0-1", "2024-12-31", "https://www.sec.gov/Archives/edgar/data/7/01/annual.htm")
    ]
    assert rows(ready, "SELECT taxonomy, tag FROM concepts") == [("us-gaap", "Assets")]
    source = rows(ready, "SELECT status, last_error FROM sources WHERE id = 'sec-edgar'")
    assert source == [("active", None)]


def test_contact_email_is_sent_to_the_sec_only(edgar, ready):
    sec.load_company(ready, "EXM")
    assert all("a@b.co" in headers["User-Agent"] for _, headers in edgar.calls)
    assert {url.split("/")[2] for url, _ in edgar.calls} == {"www.sec.gov", "data.sec.gov"}


def test_recent_data_is_not_downloaded_again(edgar, ready):
    first = sec.load_company(ready, "EXM")
    count = len(edgar.calls)
    assert sec.load_company(ready, "EXM") == first
    assert len(edgar.calls) == count


def test_restatement_is_added_and_the_original_kept(edgar, ready):
    sec.load_company(ready, "EXM")
    expire(ready)
    edgar.pages[sec.FACTS_URL.format(cik=7)] = company_facts([
        fact(100, "2024-12-31", "2025-02-01", "0-1"), fact(90, "2024-12-31", "2026-02-01", "0-2"),
    ])  # fmt: skip
    sec.load_company(ready, "EXM")
    stored = rows(
        ready, "SELECT value, filed_on FROM facts JOIN filings ON id = filing_id ORDER BY filed_on"
    )
    assert stored == [(100.0, "2025-02-01"), (90.0, "2026-02-01")]


def test_reused_ticker_gets_a_new_security(edgar, ready):
    first = sec.load_company(ready, "EXM")
    edgar.pages[sec.SUBMISSIONS_URL.format(cik=8)] = about(8)
    edgar.pages[sec.FACTS_URL.format(cik=8)] = company_facts(
        [fact(1, "2024-12-31", "2025-02-01", "8-1")], 8
    )
    with db.session(ready.db_path) as conn:
        conn.execute("UPDATE ticker_history SET valid_from = '2020-01-01'")
    second = sec.load_company(ready, "8")
    owners = rows(
        ready,
        "SELECT company_id, valid_to IS NULL FROM ticker_history "
        "JOIN securities ON id = security_id ORDER BY valid_from",
    )
    assert owners == [(first, 0), (second, 1)]


@pytest.mark.parametrize(
    "broken",
    [
        {"cik": 7},
        {"cik": 7, "facts": None},
        {"cik": 7, "facts": {"us-gaap": {"Assets": {}}}},
        company_facts([fact(1, "2024-12-31", "2025-02-01", "0-1")], cik=99),
        [],
    ],
)
def test_unexpected_answers_change_nothing(edgar, ready, broken):
    edgar.pages[sec.FACTS_URL.format(cik=7)] = broken
    with pytest.raises(SourceError):
        sec.load_company(ready, "EXM")
    assert rows(ready, "SELECT count(*) FROM companies") == [(0,)]
    assert rows(ready, "SELECT outcome FROM job_runs") == [("failed",)]
    assert rows(ready, "SELECT last_error FROM sources WHERE id = 'sec-edgar'") != [(None,)]


def test_unusable_facts_are_counted_not_guessed():
    entries = [
        fact(None, "2024-12-31", "2025-02-01", "0-1"),
        fact(1, "2024-13-31", "2025-02-01", "0-1"),
        fact(1, "2024-12-31", "", "0-1"),
        fact(5, "2024-12-31", "2025-02-01", "0-1"),
    ]
    kept, skipped = sec.read_facts(company_facts(entries))
    assert [row[3] for row in kept] == [5.0] and skipped == 3


def test_unknown_ticker_and_missing_email_are_explained(client, web):
    web.pages = {sec.LISTINGS_URL: LISTINGS}
    reply = client.post("/api/companies", json={"ticker": "EXM"})
    assert reply.status_code == 404 and "contact email" in reply.json()["detail"]
    client.put("/api/settings", json={"sec_contact_email": "a@b.co"})
    reply = client.post("/api/companies", json={"ticker": "NOPE"})
    assert reply.status_code == 404 and "NOPE" in reply.json()["detail"]
    # Neither is the SEC's fault, so its health is untouched.
    sources = {s["id"]: s for s in client.get("/api/status").json()["sources"]}
    assert sources["sec-edgar"]["last_error"] is None


# --- Alpaca. Shapes follow the published API reference; not yet tried with a real account. ---

BARS = f"{alpaca.BASE}/v2/stocks/bars"
ACTIONS = f"{alpaca.BASE}/v1/corporate-actions"


def bar(day, close, **changes):
    return {"t": f"{day}T05:00:00Z", "o": close, "h": close, "l": close, "c": close, "v": 10,
            "n": 1, "vw": close, **changes}  # fmt: skip


def bars(*items, token=None, symbol="EXM"):
    return {"bars": {symbol: list(items)}, "next_page_token": token, "currency": "USD"}


@pytest.fixture
def market(edgar, ready, keys):
    keys.update({alpaca.KEY_ID: "K1", alpaca.SECRET: "S1"})
    edgar.pages[BARS] = lambda url: (
        bars(bar("2024-06-10", 50)) if "page_token=next" in url
        else bars(bar("2024-06-07", 100), token="next")
    )  # fmt: skip
    edgar.pages[ACTIONS] = {
        "corporate_actions": {
            "forward_splits": [{"id": "s1", "symbol": "EXM", "ex_date": "2024-06-10",
                                "new_rate": 2, "old_rate": 1, "process_date": "2024-06-10"}],
            "cash_dividends": [{"id": "d1", "symbol": "EXM", "ex_date": "2024-06-10",
                                "rate": 0.5, "special": False, "foreign": False}],
            "spin_offs": [{"id": "x", "source_symbol": "OLD", "new_symbol": "EXM", "new_rate": 1,
                           "source_rate": 5, "ex_date": "2020-01-02"}]},
        "next_page_token": None}  # fmt: skip
    return edgar


def test_prices_follow_every_page_and_store_events_once(market, ready):
    company = sec.load_company(ready, "EXM")
    alpaca.load_prices(ready, company)
    expire(ready)
    alpaca.load_prices(ready, company)
    assert rows(ready, "SELECT day, close FROM prices_daily") == [
        ("2024-06-07", 100.0), ("2024-06-10", 50.0),
    ]  # fmt: skip
    events = rows(ready, "SELECT kind, ratio, cash_amount FROM corporate_actions ORDER BY kind")
    assert events == [("cash_dividend", None, "0.5"), ("split", "2:1", None)]


def test_the_market_fund_is_stored_without_a_company(market, ready):
    market.pages[BARS] = bars(bar("2024-06-07", 500), symbol="SPY")
    alpaca.load_market(ready)
    asked = len(market.sent) if hasattr(market, "sent") else None
    alpaca.load_market(ready)  # recent, so nothing is downloaded again
    assert asked is None or len(market.sent) == asked
    assert rows(ready, "SELECT company_id, kind FROM securities") == [(None, "etf")]
    assert rows(ready, "SELECT count(*), max(close) FROM prices_daily") == [(1, 500.0)]


def test_keys_reach_only_the_price_host_and_never_the_database(market, ready):
    alpaca.load_prices(ready, sec.load_company(ready, "EXM"))
    for url, headers in market.calls:
        assert ("APCA-API-SECRET-KEY" in headers) == url.startswith("https://data.alpaca.markets/")
        assert "S1" not in url
    with db.session(ready.db_path) as conn:
        assert "S1" not in "\n".join(conn.iterdump())


def test_impossible_price_saves_nothing(market, ready):
    company = sec.load_company(ready, "EXM")
    market.pages[BARS] = bars(bar("2024-06-07", 100, h=90))
    with pytest.raises(SourceError, match="impossible"):
        alpaca.load_prices(ready, company)
    assert rows(ready, "SELECT count(*) FROM prices_daily") == [(0,)]


def test_todays_unfinished_price_is_not_requested():
    evening_in_new_york = datetime(2026, 12, 24, 2, 0, tzinfo=UTC)
    assert alpaca.last_finished_day(evening_in_new_york).isoformat() == "2026-12-22"
    assert alpaca._bar_day("2024-07-01T04:00:00Z") == "2024-07-01"  # summer time


def test_financials_are_kept_when_prices_fail(client, edgar, keys):
    client.put("/api/settings", json={"sec_contact_email": "a@b.co"})
    body = client.post("/api/companies", json={"ticker": "EXM"}).json()
    assert body["fact_count"] == 1 and "Alpaca account" in body["price_problem"]
    listed = client.get("/api/companies").json()
    assert [c["ticker"] for c in listed] == ["EXM"] and listed[0]["last_price_on"] is None


def test_refused_keys_do_not_replace_working_ones(client, web, keys):
    keys.update({alpaca.KEY_ID: "GOODKEY", alpaca.SECRET: "GOODSECRET"})
    web.pages = {BARS: Reply(403, {}, b"")}
    reply = client.put("/api/keys/alpaca", json={"key_id": "BADKEY", "secret": "BADSECRET"})
    assert reply.status_code == 502 and "BADSECRET" not in reply.text
    assert keys == {alpaca.KEY_ID: "GOODKEY", alpaca.SECRET: "GOODSECRET"}
    web.pages = {BARS: bars(bar("2026-01-02", 1), symbol="SPY")}
    assert client.put(
        "/api/keys/alpaca", json={"key_id": "NEWKEY", "secret": "NEWSECRET"}
    ).json() == {"saved": True}
    assert client.get("/api/keys/alpaca").text == '{"saved":true}'
    assert client.delete("/api/keys/alpaca").json() == {"saved": False} and not keys


# --- the real Keychain, under a separate name that is removed afterwards ---


def test_real_keychain_round_trip(monkeypatch):
    monkeypatch.setattr(keychain, "SERVICE", "AlmanacAutomatedTest")
    try:
        assert keychain.read("test-key") is None
        keychain.save("test-key", "First1")
        keychain.save("test-key", "Second2")
        assert keychain.read("test-key") == "Second2"
    finally:
        keychain.delete("test-key")
    assert keychain.read("test-key") is None


@pytest.mark.parametrize("value", ["", "a b", 'x"\ndelete-keychain', "x\n", "é"])
def test_keychain_refuses_anything_that_is_not_a_key(value):
    with pytest.raises(keychain.KeychainError):
        keychain.save("test-key", value)
