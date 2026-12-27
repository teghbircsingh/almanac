import json
from copy import deepcopy

import pytest

from app import connections, db
from app.connections.guide import KINDS
from app.connections.store import STARTER, sync
from app.connections.store import connections as read
from app.connections.walk import surroundings

REAL = json.loads(STARTER.read_text())
DOCS = {
    "old": {"publisher": "A", "document": "A 10-K", "filed_on": "2024-02-01",
            "period_end": "2023-12-31", "url": "https://www.sec.gov/old"},
    "new": {"publisher": "A", "document": "A 10-K", "filed_on": "2025-02-01",
            "period_end": "2024-12-31", "url": "https://www.sec.gov/new"},
}  # fmt: skip


def line(a, b, type="supplies", document="old", active=True, share=None):
    proof = {"document": document, "summary": "Says so.", "find": "words"}
    if share:
        proof |= {"amount": share, "unit": "percent", "amount_of": "revenue", "is_share": True}
    return {"from": a, "to": b, "type": type, "active": active, "summary": f"{a} to {b}",
            "limits": "None known.", "evidence": [proof]}  # fmt: skip


def world(*lines, checked_on="2026-01-01", **extra):
    keys = sorted({x[end] for x in lines for end in ("from", "to")})
    return {
        "checked_on": checked_on, "documents": DOCS, "connections": list(lines),
        "entities": [{"key": k, "name": k.upper(), "kind": "company"} | extra.get(k, {})
                     for k in keys],
    }  # fmt: skip


def names(found):
    return [n["key"] for n in found["nodes"]]


# --- walking ---


def test_loops_end_and_nothing_appears_twice(conn):
    sync(conn, world(line("a", "b"), line("b", "c"), line("c", "a"), line("c", "b", "competes")))
    found = surroundings(conn, "a", ["a", "b", "c"])
    assert sorted(names(found)) == ["a", "b", "c"]
    assert len(found["links"]) == 4
    assert all(n["hidden"] == 0 for n in found["nodes"])


def test_several_paths_to_one_company_keep_the_shortest(conn):
    sync(conn, world(line("a", "b"), line("a", "c"), line("b", "d"), line("c", "d")))
    found = surroundings(conn, "a", ["b", "c"])
    d = next(n for n in found["nodes"] if n["key"] == "d")
    assert d["distance"] == 2 and names(found).count("d") == 1
    assert len(found["links"]) == 4


def test_only_opened_companies_show_their_own_lines(conn):
    sync(conn, world(line("a", "b"), line("a", "c"), line("b", "c"), line("c", "d")))
    closed = surroundings(conn, "a")
    assert sorted(names(closed)) == ["a", "b", "c"]
    assert {(x["from"], x["to"]) for x in closed["links"]} == {("a", "b"), ("a", "c")}
    assert {n["key"]: n["hidden"] for n in closed["nodes"]} == {"a": 0, "b": 0, "c": 1}
    assert "d" in names(surroundings(conn, "a", ["c"]))


def test_opening_something_out_of_reach_changes_nothing(conn):
    sync(conn, world(line("a", "b"), line("c", "d")))
    assert surroundings(conn, "a", ["c", "nonsense"]) == surroundings(conn, "a")
    assert surroundings(conn, "nonsense") is None


def test_the_limit_keeps_the_most_relevant_and_says_what_was_left_out(conn):
    sync(conn, world(
        line("a", "b", active=False), line("a", "c", "competes"), line("a", "d"),
        line("a", "e", share=30), line("a", "f", share=10),
    ))  # fmt: skip
    found = surroundings(conn, "a", most=4)
    assert names(found) == ["a", "e", "f", "d"] and found["left_out"] == 2


# --- storing ---


def test_loading_twice_adds_nothing(conn):
    connections.sync(conn)
    before = [tuple(conn.execute(f"SELECT count(*) FROM {t}").fetchone()) for t in
              ("entities", "connections", "connection_evidence")]  # fmt: skip
    connections.sync(conn)
    after = [tuple(conn.execute(f"SELECT count(*) FROM {t}").fetchone()) for t in
             ("entities", "connections", "connection_evidence")]  # fmt: skip
    assert before == after


def test_a_newer_report_adds_evidence_and_an_ended_link_stays_visible(conn):
    sync(conn, world(line("a", "b", share=20)))
    sync(conn, world(line("a", "b", document="new", active=False), checked_on="2026-06-01"))
    [link] = surroundings(conn, "a")["links"]
    assert link["active"] is False
    assert [e["period_end"] for e in link["evidence"]] == ["2024-12-31", "2023-12-31"]
    assert (link["first_seen"], link["last_checked"]) == ("2024-02-01", "2026-06-01")
    assert link["amount"]["amount"] == 20 and link["amount"]["period_end"] == "2023-12-31"


def test_two_way_links_are_stored_once_in_either_order(conn):
    sync(conn, world(line("a", "b", "competes")))
    sync(conn, world(line("b", "a", "competes", "new")))
    [link] = read(conn)
    assert len(link["evidence"]) == 2


def test_what_the_user_added_is_left_alone(conn):
    sync(conn, world(line("a", "b")))
    conn.execute("UPDATE connections SET added_by = 'user', summary = 'Mine'")
    sync(conn, world(line("a", "b")))
    assert read(conn)[0]["summary"] == "Mine"


def test_a_line_without_evidence_is_refused(conn):
    bare = line("a", "b")
    bare["evidence"] = []
    with pytest.raises(ValueError, match="no evidence"):
        sync(conn, world(bare))


def test_duplicate_companies_are_refused(conn):
    twice = world(line("a", "b"), a={"cik": 5}, b={"cik": 5})
    with pytest.raises(db.sqlite3.IntegrityError):
        sync(conn, twice)


def test_a_new_ticker_follows_the_company(conn):
    sync(conn, world(line("a", "b"), a={"cik": 7, "ticker": "OLD"}))
    assert surroundings(conn, "a")["nodes"][0]["ticker"] == "OLD"
    conn.execute("INSERT INTO companies (id, cik, name) VALUES (3, 7, 'A')")
    conn.execute("INSERT INTO securities (id, company_id, kind, name) VALUES (1, 3, 'stock', 'A')")
    conn.execute("INSERT INTO ticker_history VALUES ('OLD', 1, '2020-01-01', '2025-01-01')")
    conn.execute("INSERT INTO ticker_history VALUES ('NEW', 1, '2025-01-01', NULL)")
    node = surroundings(conn, "a")["nodes"][0]
    assert (node["ticker"], node["company_id"]) == ("NEW", 3)


# --- the checked starter set ---


def test_starter_set_is_complete_and_sourced():
    keys = {e["key"] for e in REAL["entities"]}
    filers = {d["publisher"] for d in REAL["documents"].values()}
    assert len(filers) == 12
    used = set()
    for row in REAL["connections"]:
        assert row["type"] in KINDS and {row["from"], row["to"]} <= keys
        assert row["summary"].endswith(".") and row["limits"]
        used |= {row["from"], row["to"]}
        for proof in row["evidence"]:
            document = REAL["documents"][proof["document"]]
            assert document["url"].startswith("https://www.sec.gov/Archives/edgar/data/")
            assert document["period_end"] < document["filed_on"] <= REAL["checked_on"]
            assert len(proof["find"].split()) <= 16  # a phrase to search for, not a copy
    assert used == keys  # nothing floats without a connection


def test_unnamed_companies_stay_unnamed(conn):
    sync(conn)
    hidden = [e for e in REAL["entities"] if e["kind"] == "undisclosed"]
    assert hidden
    for e in hidden:
        assert "not named" in e["name"] and not {"cik", "ticker", "country"} & set(e)
        links = [x for x in REAL["connections"] if e["key"] in (x["from"], x["to"])]
        assert len(links) == 1 and "does not guess" in links[0]["limits"]
    assert not [e for e in connections.directory(conn)["entities"] if "not named" in e["name"]]


def test_directions_and_amounts_from_the_filings(conn):
    sync(conn)
    links = {(x["from"], x["type"], x["to"]): x for x in surroundings(conn, "anet")["links"]}
    assert ("avgo", "supplies", "anet") in links  # Broadcom sells to Arista, not the reverse
    microsoft = links["anet", "supplies", "msft"]
    assert microsoft["amount"]["amount"] == 20 and "2024" in microsoft["amount"]["amount_of"]
    assert "stopped naming" in microsoft["limits"]
    pair = [x["type"] for x in surroundings(conn, "nvda")["links"]
            if {x["from"], x["to"]} == {"nvda", "intc"}]  # fmt: skip
    assert sorted(pair) == ["competes", "invests"]
    ended = [x for x in read(conn) if not x["active"]]
    assert len(ended) == 2


# --- notes, views and routes ---


def test_a_note_links_named_companies_only(conn):
    sync(conn)
    text = connections.note(conn, "nvda")
    head, body = text.split("---\n")[1:3]
    assert 'ticker: "NVDA"' in head and '  - "[[TSMC]]"' in head
    assert (
        "- [[TSMC]]: makes its chips." in body and "filed 2026-02-25](https://www.sec.gov/" in body
    )
    assert "not named)" in body and "[[NVIDIA's largest" not in text
    assert "(ended)" in connections.note(conn, "mu")
    assert connections.note(conn, "nobody") is None


def test_note_for_a_company_with_no_connections(conn):
    data = deepcopy(world(line("a", "b")))
    data["entities"].append({"key": "c", "name": "C/D: E", "kind": "company"})
    sync(conn, data)
    text = connections.note(conn, "c")
    assert "# C D E" in text and "No defensible connection found." in text


def test_map_routes(client):
    listing = client.get("/api/connections").json()
    assert listing["total"] == len(REAL["connections"])
    assert listing["entities"][0]["key"] == "nvda"
    found = client.get("/api/connections/map?center=nvda&opened=intc,").json()
    assert found["center"] == "nvda" and any(n["key"] == "asml" for n in found["nodes"])
    assert {k["id"] for k in found["kinds"]} == set(KINDS)
    assert client.get("/api/connections/map?center=nope").status_code == 404


def test_saved_views(client):
    view = {"name": " AI chips ", "state": {"center": "nvda", "opened": ["intc"],
            "spots": {"intc": {"x": 10, "y": -5}}}}  # fmt: skip
    [saved] = client.post("/api/connections/views", json=view).json()
    assert saved["name"] == "AI chips" and saved["state"]["spots"]["intc"] == {"x": 10, "y": -5}
    again = client.post("/api/connections/views", json=view | {"name": "ai CHIPS"})
    assert again.status_code == 409 and "already" in again.json()["detail"]
    assert client.post("/api/connections/views", json=view | {"name": " "}).status_code == 422
    assert client.get("/api/connections/views").json() == [saved]
    assert client.delete(f"/api/connections/views/{saved['id']}").json() == []
    assert client.delete(f"/api/connections/views/{saved['id']}").status_code == 404
