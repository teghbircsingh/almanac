"""Theses, assumptions, the journal and saved valuations. All companies and words are made up."""

import json
import re
import sqlite3
import time
from datetime import date, timedelta

import pytest
from test_valuation import add_price, simple

from app import db
from app.journal import diary, measures, thesis
from app.journal.api import AssumptionRequest, EntryRequest, NewThesis, ThesisRequest
from app.valuation import saved
from app.valuation.company import Changes, value_company
from app.vault import sync as vault
from app.vault.plan import plan

LOCKED = ("theses", "thesis_versions", "assumptions", "assumption_reviews", "journal_entries",
          "journal_additions")  # fmt: skip
IDEA = {"summary": "It keeps winning customers.", "wrong_if": ["Sales shrink"]}


def new(conn, assumptions=(), **more):
    wanted = NewThesis(company_id=1, assumptions=list(assumptions), **{**IDEA, **more})
    return thesis.create(conn, 1, {**wanted.values(), "change_note": None})


def margin(level=0.15, **more):
    return {"statement": "Margins stay healthy", "measure": "operating_margin",
            "test": "at_least", "level": level, "every": "annual", **more}  # fmt: skip


def report(conn, year, sales, profit, filed=None):
    """One more yearly report, filed after the thesis was written."""
    filed = filed or f"{year + 1}-02-15"
    filing = conn.execute(
        "INSERT INTO filings (company_id, accession, form, filed_on, url) "
        "VALUES (1, ?, '10-K', ?, 'https://www.sec.gov/new')", (f"{filed}new", filed),
    ).lastrowid  # fmt: skip
    for tag, value in (("Revenues", sales), ("OperatingIncomeLoss", profit),
                       ("NetIncomeLoss", profit)):  # fmt: skip
        concept = conn.execute("SELECT id FROM concepts WHERE tag = ?", (tag,)).fetchone()[0]
        conn.execute("INSERT INTO facts VALUES (1, ?, ?, ?, ?, ?)",
                     (concept, f"{year}-01-01", f"{year}-12-31", filing, value))  # fmt: skip


def judged(conn, number):
    return thesis.view(conn, number)["assumptions"]


# --- the rules, by hand ---


def periods(values, days=365):
    """Newest first, as statements give them. Only revenue."""
    last = date(2026, 12, 31)
    return [{"label": f"Year {i}", "end": (last - timedelta(days=days * i)).isoformat(),
             "figures": {} if v is None else {"revenue": {
                 "value": v, "filed_on": "2027-02-01", "form": "10-K", "url": "u",
                 "earlier": ()}}} for i, v in enumerate(values)]  # fmt: skip


@pytest.mark.parametrize(
    ("newest_first", "test", "level", "wanted"),
    [
        ([12, 11, 10], "at_least", 11, "supported"),
        ([12, 11, 10], "at_least", 13, "contradicted"),
        ([12, 11, 10], "at_least", 12, "partly"),
        ([11, 12, 10], "at_least", 12, "review"),
        ([12, 11, 10], "rises", None, "supported"),
        ([9, 11, 10], "rises", None, "review"),
        ([11, 9, 10], "rises", None, "partly"),
        ([11, 11, 10], "falls", None, "contradicted"),
        ([12, 11, 10], "at_most", 12, "supported"),
        ([None, None, 10], "at_least", 1, "unknown"),
        ([None, 11, 10], "at_least", 11, "supported"),
    ],
)
def test_status_of_two_new_periods(newest_first, test, level, wanted):
    found = periods(newest_first)
    checked = measures.results("revenue", test, level, found[2]["end"], found, "5331")
    assert len(checked) == 2 and checked[0]["end"] < checked[1]["end"]
    assert measures.status(checked) == wanted


def test_what_was_already_known_is_not_evidence():
    found = periods([12, 11, 10])
    assert measures.results("revenue", "at_least", 1, found[0]["end"], found, None) == []
    assert measures.status([]) == "too_early"


def test_quarters_are_compared_with_the_same_quarter_a_year_before():
    """A shop sells most in December. Against the quarter before, January would look terrible."""
    found = periods([5, 20, 5, 5, 4, 18], days=91)
    [new_one] = measures.results("revenue", "rises", None, found[1]["end"], found, None)
    assert (new_one["compared"], new_one["passed"]) == (4, True)
    [grew] = measures.results("revenue_growth", "at_least", 0.25, found[1]["end"], found, None)
    assert grew["value"] == pytest.approx(0.25) and grew["passed"]


def test_a_missing_year_before_is_unknown_not_a_failure():
    found = periods([12])
    [only] = measures.results("revenue", "rises", None, None, found, None)
    assert only["passed"] is None and "year earlier" in only["missing"]


def item(status, breaks=False):
    return {"status": status, "breaks": breaks, "statement": "x"}


@pytest.mark.parametrize(
    ("items", "wanted"),
    [
        ([], "none"), ([item("dropped")], "none"), ([item("too_early")], "early"),
        ([item("supported"), item("too_early")], "holding"),
        ([item("supported"), item("contradicted")], "look"),
        ([item("supported"), item("review")], "look"),
        ([item("supported"), item("contradicted", True)], "broken"),
        ([item("supported", True), item("review", True)], "look"),
        ([item("dropped", True), item("partly")], "holding"),
    ],
)  # fmt: skip
def test_verdict(items, wanted):
    assert measures.verdict(items)["id"] == wanted


def test_the_price_and_the_thesis_are_kept_apart():
    assert "still hold" in measures.against_price("holding", -0.3)
    assert "hide" in measures.against_price("look", 0.3)
    assert "before anything" in measures.against_price("early", -0.3)
    assert measures.against_price("holding", -0.05) is measures.against_price("look", None) is None


# --- with a company ---


def test_a_new_report_changes_the_status_and_shows_its_source(conn):
    simple(conn)  # 20% margin up to 2025
    number = new(conn, [margin(), margin(0.15, breaks=True, statement="Never below 15%")])
    first = judged(conn, number)[0]
    assert (first["status"], first["known_to"]) == ("too_early", "2025-12-31")
    assert first["start"]["value"] == pytest.approx(0.20)
    report(conn, 2026, 1000, 180)
    full = thesis.view(conn, number)
    first = full["assumptions"][0]
    assert first["status"] == "supported" and full["verdict"]["id"] == "holding"
    [seen] = first["results"]
    assert seen["value"] == pytest.approx(0.18)
    assert (seen["form"], seen["filed_on"], seen["url"]) == (
        "10-K", "2027-02-15", "https://www.sec.gov/new")  # fmt: skip
    report(conn, 2027, 1000, 100)
    full = thesis.view(conn, number)
    assert [a["status"] for a in full["assumptions"]] == ["review", "review"]
    kinds = [x["kind"] for x in full["timeline"]]
    assert kinds.count("held") == kinds.count("failed") == 2 and kinds[-1] == "written"


def test_a_result_is_dated_by_the_first_report_not_by_one_that_repeats_it(conn):
    simple(conn)
    number = new(conn, [margin()])
    report(conn, 2026, 1000, 180, "2027-02-15")
    report(conn, 2026, 1000, 180, "2028-02-15")  # next year's report shows this year again
    full = thesis.view(conn, number)
    assert [x["at"] for x in full["timeline"] if x["kind"] == "held"] == ["2027-02-15"]
    report(conn, 2026, 1000, 170, "2029-02-15")
    [held] = [x for x in thesis.view(conn, number)["timeline"] if x["kind"] == "held"]
    assert held["at"] == "2027-02-15" and "restated" in held["text"]


def test_your_answer_settles_a_review_until_the_next_report(conn):
    simple(conn)
    number = new(conn, [margin()])
    [a] = judged(conn, number)
    report(conn, 2026, 1000, 180)
    report(conn, 2027, 1000, 100)
    say = {"status": "partly", "note": "One bad year", "url": None}
    thesis.review(conn, number, a["id"], say)
    [a] = judged(conn, number)
    assert (a["status"], a["by"]) == ("partly", "you")
    report(conn, 2028, 1000, 90)
    [a] = judged(conn, number)
    assert (a["status"], a["by"]) == ("review", "figures")


def test_your_answer_never_hides_what_the_figures_say(conn):
    simple(conn)
    number = new(conn, [margin()])
    [a] = judged(conn, number)
    report(conn, 2026, 1000, 100)
    thesis.review(
        conn, number, a["id"], {"status": "supported", "note": "I feel fine", "url": None}
    )
    [a] = judged(conn, number)
    assert (a["status"], a["by"]) == ("contradicted", "figures")
    assert a["reviews"][0]["note"] == "I feel fine"


def test_an_assumption_without_a_figure_asks_you_after_each_report(conn):
    simple(conn)
    number = new(conn, [{"statement": "Managers stay"}])
    [a] = judged(conn, number)
    assert a["status"] == "too_early" and a["measure"] is None
    report(conn, 2026, 1000, 180)
    assert judged(conn, number)[0]["status"] == "review"
    thesis.review(conn, number, a["id"],
                  {"status": "supported", "note": "Same team", "url": None})  # fmt: skip
    assert judged(conn, number)[0]["status"] == "supported"
    thesis.review(conn, number, a["id"],
                  {"status": "dropped", "note": "Not important", "url": None})  # fmt: skip
    full = thesis.view(conn, number)
    assert full["assumptions"][0]["status"] == "dropped" and full["verdict"]["id"] == "none"
    with pytest.raises(diary.JournalError):
        thesis.review(conn, number, a["id"], {"status": "supported", "note": "x", "url": None})


def test_banks_get_no_verdict_from_ratios_that_do_not_fit(conn):
    simple(conn, sic="6021")
    number = new(conn, [margin()])
    report(conn, 2026, 1000, 180)
    [a] = judged(conn, number)
    assert a["status"] == "unknown" and "bank" in a["why"]


def test_every_offered_figure_has_help_and_a_latest_value(conn):
    from app.explain import ENTRIES

    simple(conn)
    offered = thesis.choices(conn, 1)
    known = {e.id for e in ENTRIES}
    assert {m["id"] for m in offered["measures"]} <= known
    by = {m["id"]: m for m in offered["measures"]}
    assert by["operating_margin"]["annual"]["value"] == pytest.approx(0.20)
    assert by["operating_margin"]["quarterly"] is None
    assert offered["points"]["for"] and offered["points"]["for"][0]["sources"]


# --- history ---


def test_an_update_leaves_the_first_version_word_for_word(conn):
    simple(conn)
    number = new(conn, evidence_for=[{"text": "Loyal customers"}])
    before = conn.execute("SELECT * FROM thesis_versions").fetchone()
    changed = ThesisRequest(summary="It lost its edge.", wrong_if=["Sales shrink"],
                            stage="closed", change_note="A rival won")  # fmt: skip
    thesis.update(conn, number, changed.values())
    after = conn.execute("SELECT * FROM thesis_versions ORDER BY version").fetchall()
    assert tuple(after[0]) == tuple(before) and len(after) == 2
    full = thesis.view(conn, number)
    assert [v["summary"] for v in full["versions"]] == [IDEA["summary"], "It lost its edge."]
    fields = {c["field"]: c for c in full["versions"][1]["changed"]}
    assert set(fields) == {"Stage", "The idea", "Evidence for"}
    assert fields["Evidence for"]["removed"] == ["Loyal customers"]
    with pytest.raises(diary.JournalError):
        thesis.update(conn, number, {**changed.values(), "change_note": None})


@pytest.mark.parametrize("table", LOCKED)
def test_the_database_refuses_to_rewrite(conn, table):
    simple(conn)
    number = new(conn, [margin()])
    thesis.review(conn, number, 1, {"status": "partly", "note": "x", "url": None})
    entry = diary.add(conn, entry_values(kind="note"))
    diary.add_later(conn, entry, "more", False)
    column = conn.execute(f"SELECT name FROM pragma_table_info('{table}') LIMIT 1").fetchone()[0]
    for sql in (f"UPDATE {table} SET {column} = {column}", f"DELETE FROM {table}"):
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute(sql)


def test_points_from_almanac_must_really_be_from_almanac(conn):
    simple(conn)
    real = thesis.choices(conn, 1)["points"]["for"][0]
    number = new(conn, evidence_for=[{"text": real["text"], "origin": "almanac"},
                                     {"text": "Made up", "origin": "almanac"}])  # fmt: skip
    a, b = thesis.view(conn, number)["versions"][0]["for"]
    assert a["from"] == "almanac" and a["sources"] == real["sources"]
    assert b["from"] == "you" and b["sources"] == []


def test_price_since_counts_splits(conn):
    simple(conn, price=None)
    add_price(conn, 100.0, "2026-12-01")
    number = new(conn)
    assert thesis.view(conn, number)["price"]["change"] is None
    add_price(conn, 60.0, "2026-12-10")
    conn.execute("INSERT INTO corporate_actions (security_id, kind, effective_on, ratio, "
                 "source_id) VALUES (1, 'split', '2026-12-05', '2:1', 'alpaca')")  # fmt: skip
    price = thesis.view(conn, number)["price"]
    assert (price["then"], price["now"]) == (100.0, 60.0)
    assert price["change"] == pytest.approx(0.20)


# --- saved valuations ---


def test_a_saved_valuation_returns_and_a_thesis_keeps_its_own_copy(conn):
    simple(conn)
    mine = Changes(discount_rate=0.12, base={"growth": 0.03})
    assert saved.save(conn, 1, saved.SaveRequest(name="Careful", changes=mine))
    [kept] = saved.saved(conn, 1)
    assert kept["changes"] == {"discount_rate": 0.12, "base": {"growth": 0.03}}
    again = value_company(conn, 1, Changes(**kept["changes"]))
    assert again["results"]["base"][1]["share"] == kept["result"]["worth"]["base"][1]
    number = new(conn, valuation=kept["id"])
    assert saved.delete(conn, 1, kept["id"]) and saved.saved(conn, 1) == []
    first = thesis.view(conn, number)["versions"][0]
    assert first["valuation"]["changes"] == kept["changes"]
    thesis.update(conn, number, {**ThesisRequest(**IDEA, valuation="keep", change_note="n")
                                 .values()})  # fmt: skip
    assert thesis.view(conn, number)["versions"][1]["valuation"] == first["valuation"]
    with pytest.raises(diary.JournalError):
        new(conn, valuation=99)


# --- the journal ---


def entry_values(**more):
    asked = EntryRequest(**{"kind": "bought", "day": "2026-12-23", "ticker": "X",
                            "why": "Cheap", **more})  # fmt: skip
    amount = None if asked.amount is None else format(asked.amount, "f")
    return {**asked.model_dump(), "day": asked.day.isoformat(), "amount": amount}


def test_an_entry_records_the_price_of_that_day(conn):
    simple(conn, price=None)
    add_price(conn, 40.0, "2026-12-18")
    add_price(conn, 50.0, "2026-12-24")
    diary.add(conn, entry_values(day="2026-12-20", feeling="Nervous", amount="100.50"))
    diary.add(conn, entry_values(day="2026-11-01"))
    diary.add(conn, entry_values(ticker="NOPE"))
    unknown, near, old = diary.entries(conn)
    assert (near["price"], near["price_day"], near["amount"]) == (40.0, "2026-12-18", "100.50")
    assert near["body"] == {"why": "Cheap", "feeling": "Nervous"}
    assert old["price"] is None and unknown["price"] is None and unknown["company_id"] is None
    assert old["days_late"] and old["days_late"] > 7


def test_later_words_stand_beside_the_entry(conn):
    entry = diary.add(conn, entry_values(kind="note", ticker=None))
    assert diary.add_later(conn, entry, "I was too quick", True)
    assert not diary.add_later(conn, 99, "x", False)
    [found] = diary.entries(conn)
    assert found["body"]["why"] == "Cheap" and found["mistake"]
    assert found["later"][0]["text"] == "I was too quick"


def test_an_entry_can_only_point_to_a_thesis_on_the_same_company(conn):
    simple(conn)
    number = new(conn)
    diary.add(conn, entry_values(thesis_id=number))
    assert "Journal, bought: Cheap" in [x["text"] for x in thesis.view(conn, number)["timeline"]]
    with pytest.raises(diary.JournalError):
        diary.add(conn, entry_values(ticker="Y", thesis_id=number))
    with pytest.raises(diary.JournalError):
        diary.add(conn, entry_values(thesis_id=99))


@pytest.mark.parametrize("bad", [
    {"day": "2999-01-01"}, {"ticker": None}, {"why": " "}, {"why": "a\x00b"}, {"ticker": "$$$"},
    {"amount": "0"}, {"extra": 1},
])  # fmt: skip
def test_bad_entries_are_refused(bad):
    with pytest.raises(ValueError):
        entry_values(**bad)


@pytest.mark.parametrize("bad", [
    {"measure": "nonsense", "test": "rises", "every": "annual"}, margin(None),
    {"measure": "revenue", "every": "annual"}, {"measure": "revenue", "test": "rises"},
    {"measure": "return_on_equity", "test": "rises", "every": "quarterly"},
])  # fmt: skip
def test_bad_assumptions_are_refused(bad):
    with pytest.raises(ValueError):
        AssumptionRequest(**{"statement": "x", **bad})


@pytest.mark.parametrize(
    "url", ["javascript:alert(1)", "https://x.y/a b", 'https://x"y', "ftp://x"]
)
def test_only_web_links_are_accepted(url):
    with pytest.raises(ValueError):
        ThesisRequest(**IDEA, evidence_for=[{"text": "x", "url": url}])


# --- routes ---


def test_routes(client, config):
    with db.session(config.db_path) as conn:
        simple(conn)
    assert client.get("/api/theses").json() == []
    body = {"company_id": 1, **IDEA, "assumptions": [margin()]}
    made = client.post("/api/theses", json=body)
    assert made.status_code == 201
    where = f"/api/theses/{made.json()['id']}"
    assert client.get(where).json() == made.json()
    [row] = client.get("/api/theses?company_id=1").json()
    assert row["statuses"] == ["too_early"] and client.get("/api/theses?company_id=2").json() == []
    assert client.post(f"{where}/versions", json=IDEA).status_code == 409
    changed = client.post(f"{where}/versions", json={**IDEA, "change_note": "why"})
    assert len(changed.json()["versions"]) == 2
    more = client.post(f"{where}/assumptions", json={"statement": "Another"}).json()
    assert len(more["assumptions"]) == 2
    said = client.post(f"{where}/assumptions/2/reviews",
                       json={"status": "supported", "note": "ok"})  # fmt: skip
    assert said.json()["assumptions"][1]["status"] == "supported"
    for path in ("/api/theses/99", "/api/theses/99/versions"):
        assert client.get(path).status_code == 404
    lost = client.post(f"{where}/assumptions/99/reviews", json={"status": "partly", "note": "x"})
    assert lost.status_code == 404
    for method in (client.delete, client.put):
        assert method(where).status_code == 405
    assert client.post("/api/theses", json={**body, "company_id": 9}).status_code == 409
    entry = {"kind": "passed", "day": "2026-12-23", "ticker": "x", "why": "Too dear"}
    [first] = client.post("/api/journal", json=entry).json()
    assert first["ticker"] == "X" and first["price"] is None or first["price"]
    added = client.post(f"/api/journal/{first['id']}/additions", json={"text": "Still"})
    assert added.json()[0]["later"][0]["text"] == "Still"
    assert client.post("/api/journal/99/additions", json={"text": "x"}).status_code == 404

    url = "/api/companies/1/valuations"
    [one] = client.post(url, json={"changes": {"discount_rate": 0.12}}).json()
    assert client.get(url).json() == [one]
    assert client.post(url, json={"changes": {"discount_rate": 9}}).status_code == 422
    assert client.delete(f"{url}/{one['id']}").json() == []
    assert client.delete(f"{url}/{one['id']}").status_code == 404
    assert client.post("/api/companies/9/valuations", json={}).status_code == 404


def test_health_asks_about_your_own_reasons(conn):
    simple(conn)
    held = [{"company_id": 1, "ticker": "X"}, {"company_id": None, "ticker": "FUND"}]
    assert thesis.holdings_check(conn, held[1:]) is None
    assert thesis.holdings_check(conn, held)["tone"] == "unknown"
    new(conn, [margin()])
    assert thesis.holdings_check(conn, held)["tone"] == "good"
    report(conn, 2026, 1000, 100)
    found = thesis.holdings_check(conn, held)
    assert found["tone"] == "watch" and "X" in found["text"]


# --- Obsidian ---


@pytest.fixture
def linked(config, tmp_path):
    db.migrate(config)
    with db.session(config.db_path) as conn:
        simple(conn)
        saved.save(conn, 1, saved.SaveRequest(changes=Changes(discount_rate=0.12)))
        number = new(conn, [margin(statement="Margins | stay"), {"statement": "Calm"}],
                     summary="# Big idea\n%% almanac:end original %%\nCosts $5 or $6",
                     evidence_for=[{"text": "Seen", "url": "https://x.y/a_(b)"}],
                     valuation=1)  # fmt: skip
        diary.add(conn, entry_values(thesis_id=number, amount="4321.99"))
    root = tmp_path.parent / f"{tmp_path.name} vault"
    vault.connect(config, str(root))
    assert vault.sync(config, plan)["problems"] == []
    return root, number


def texts(root, folder):
    return [p.read_text() for p in sorted((root / folder).glob("*.md"))]


def test_thesis_and_journal_notes(config, linked):
    root, number = linked
    [note] = texts(root, "03 Theses")
    assert "\n> # Big idea\n" in note and "https://x.y/a_%28b%29" in note
    assert note.count("%% almanac:end original %%") == 1
    assert "Costs \\$5 or \\$6" in note and "Margins \\| stay" in note
    assert "## Valuation Assumptions Kept With It" in note and "[[05 Portfolio and Journal/" in note
    [company] = texts(root, "02 Companies")
    assert "## Your Theses" in company and "[[03 Theses/" in company
    assert vault.sync(config, plan)["updated"] == 0

    original = re.search(r"%% almanac:begin original .*?end original %%", note, re.S)[0]
    with db.session(config.db_path) as conn:
        report(conn, 2026, 1000, 100)
        thesis.update(conn, number, ThesisRequest(
            **{**IDEA, "summary": "Worse"}, change_note="Margin fell").values())  # fmt: skip
    assert vault.sync(config, plan)["problems"] == []
    [note] = texts(root, "03 Theses")
    assert original in note and "## Update 1," in note and "Contradicted" in note
    assert "[10-K, filed 2027-02-15](https://www.sec.gov/new)" in note
    assert vault.sync(config, plan)["updated"] == 0


def test_amounts_stay_out_until_you_ask(config, linked):
    root, _ = linked

    def everything():
        return "\n".join(p.read_text() for p in root.rglob("*.md"))

    assert "4,321.99" not in everything() and "4321" not in everything()
    with db.session(config.db_path) as conn:
        asked = []
        conn.set_trace_callback(asked.append)
        for spec in plan(conn, config):
            spec.build(lambda note_id, label, *_, **__: label)
        conn.set_trace_callback(None)
        assert not any(re.search(r"\bamount\b", q) for q in asked)
        conn.execute("UPDATE vaults SET amounts = 1")
    vault.sync(config, plan)
    assert "\\$4,321.99" in everything()
    with db.session(config.db_path) as conn:
        conn.execute("UPDATE vaults SET amounts = 0")
    vault.sync(config, plan)
    assert "4,321.99" not in everything()


def test_days_are_shown_in_local_time(monkeypatch):
    monkeypatch.setenv("TZ", "America/Los_Angeles")
    time.tzset()
    assert diary.day_of("2026-12-29T05:01:27.144Z") == "2026-12-28"
    monkeypatch.undo()
    time.tzset()


def test_the_amounts_switch(client, tmp_path):
    folder = str(tmp_path.parent / f"{tmp_path.name} switch")
    assert client.post("/api/vault/connect", json={"path": folder}).json()["amounts"] is False
    assert client.put("/api/vault/amounts", json={"include": True}).json()["amounts"] is True


def test_what_is_sent_to_the_page_is_plain_json(conn):
    simple(conn)
    number = new(conn, [margin()])
    json.dumps([thesis.view(conn, number), thesis.listing(conn), thesis.choices(conn, 1)],
               allow_nan=False)  # fmt: skip
