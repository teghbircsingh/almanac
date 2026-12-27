"""Loads the hand-checked starter set, and reads the map back.

Loading it again is safe. Rows are matched by name, evidence is only ever added, and anything the
user added is left alone.
"""

import json
import sqlite3
from pathlib import Path

from .guide import KINDS

STARTER = Path(__file__).with_name("starter.json")


def connection_key(row: dict) -> str:
    """One name per relationship. For two-way ones, A-B and B-A are the same."""
    ends = [row["from"], row["to"]]
    if KINDS[row["type"]].two_way:
        ends.sort()
    return f"{ends[0]}:{row['type']}:{ends[1]}"


def sync(conn: sqlite3.Connection, starter: dict | None = None) -> None:
    data = starter or json.loads(STARTER.read_text())
    for row in data["entities"]:
        given = {x: row.get(x) for x in
                 ("key", "name", "kind", "cik", "ticker", "sector", "country", "note")}  # fmt: skip
        conn.execute(
            "INSERT INTO entities (key, name, kind, cik, ticker, sector, country, note) VALUES "
            "(:key, :name, :kind, :cik, :ticker, :sector, :country, :note) "
            "ON CONFLICT (key) DO UPDATE SET name = excluded.name, kind = excluded.kind, "
            "cik = excluded.cik, ticker = excluded.ticker, sector = excluded.sector, "
            "country = excluded.country, note = excluded.note",
            given,
        )
    ids = dict(conn.execute("SELECT key, id FROM entities").fetchall())
    for row in data["connections"]:
        kind = KINDS[row["type"]]
        evidence = [e | data["documents"][e["document"]] for e in row["evidence"]]
        if not evidence:
            raise ValueError(f"{connection_key(row)} has no evidence.")
        conn.execute(
            "INSERT INTO connections (key, from_id, to_id, type, two_way, direct, confidence, "
            "active, summary, provides, depends, importance, limits, first_seen, last_checked) "
            "VALUES (:key, :from_id, :to_id, :type, :two_way, :direct, :confidence, :active, "
            ":summary, :provides, :depends, :importance, :limits, :first_seen, :checked) "
            "ON CONFLICT (key) DO UPDATE SET confidence = excluded.confidence, "
            "active = excluded.active, summary = excluded.summary, provides = excluded.provides, "
            "depends = excluded.depends, importance = excluded.importance, "
            "limits = excluded.limits, first_seen = min(first_seen, excluded.first_seen), "
            "last_checked = max(last_checked, excluded.last_checked) WHERE added_by = 'almanac'",
            {
                "key": connection_key(row), "from_id": ids[row["from"]], "to_id": ids[row["to"]],
                "type": kind.id, "two_way": kind.two_way, "direct": kind.direct,
                "confidence": row.get("confidence", "confirmed"), "active": row["active"],
                "summary": row["summary"], "provides": row.get("provides"),
                "depends": row.get("depends"), "importance": row.get("importance"),
                "limits": row["limits"], "first_seen": min(e["filed_on"] for e in evidence),
                "checked": data["checked_on"],
            },
        )  # fmt: skip
        connection_id = conn.execute(
            "SELECT id FROM connections WHERE key = ?", (connection_key(row),)
        ).fetchone()[0]
        conn.executemany(
            "INSERT INTO connection_evidence (connection_id, publisher, document, url, filed_on, "
            "period_end, summary, find_text, amount, unit, amount_of, is_share) VALUES "
            "(:connection_id, :publisher, :document, :url, :filed_on, :period_end, :summary, "
            ":find, :amount, :unit, :amount_of, :is_share) "
            # The same report again: only our own reading of it can have been corrected.
            "ON CONFLICT (connection_id, url, period_end) DO UPDATE SET "
            "summary = excluded.summary, find_text = excluded.find_text, "
            "amount = excluded.amount, unit = excluded.unit, amount_of = excluded.amount_of, "
            "is_share = excluded.is_share",
            [
                {"amount": None, "unit": None, "amount_of": None, "is_share": False}
                | e | {"connection_id": connection_id}
                for e in evidence
            ],
        )  # fmt: skip


def entities(conn: sqlite3.Connection) -> dict[int, dict]:
    """Today's ticker comes from the company's own record when we have it."""
    rows = conn.execute(
        "SELECT entities.*, companies.id AS company_id, COALESCE((SELECT ticker FROM "
        "ticker_history JOIN securities ON securities.id = security_id WHERE company_id = "
        "companies.id AND valid_to IS NULL ORDER BY security_id LIMIT 1), entities.ticker) AS now "
        "FROM entities LEFT JOIN companies ON companies.cik = entities.cik"
    )
    keep = ("key", "name", "kind", "cik", "sector", "country", "note", "company_id")
    return {r["id"]: {k: r[k] for k in keep} | {"ticker": r["now"]} for r in rows}


def connections(conn: sqlite3.Connection) -> list[dict]:
    """Every connection with its evidence, newest report first."""
    evidence: dict[int, list[dict]] = {}
    for row in conn.execute(
        "SELECT * FROM connection_evidence ORDER BY period_end DESC, filed_on DESC, id"
    ):
        one = {k: row[k] for k in row.keys() if k not in ("id", "connection_id")}
        evidence.setdefault(row["connection_id"], []).append(one)
    found = []
    for row in conn.execute("SELECT * FROM connections ORDER BY id"):
        proof = evidence.get(row["id"], [])
        amounts = [e for e in proof if e["amount"] is not None]
        found.append({
            **{k: row[k] for k in row.keys()},
            **{k: bool(row[k]) for k in ("two_way", "direct", "active")},
            "evidence": proof, "amount": amounts[0] if amounts else None,
        })  # fmt: skip
    return found


def key_for_cik(conn: sqlite3.Connection, cik: int) -> str | None:
    row = conn.execute("SELECT key FROM entities WHERE cik = ?", (cik,)).fetchone()
    return row[0] if row else None


def directory(conn: sqlite3.Connection) -> dict:
    """What can be searched for. Unnamed companies are reached through the one that reports them."""
    counts: dict[int, int] = {}
    links = connections(conn)
    for link in links:
        for end in (link["from_id"], link["to_id"]):
            counts[end] = counts.get(end, 0) + 1
    listed = [
        {k: e[k] for k in ("key", "name", "ticker", "sector")} | {"connections": counts.get(i, 0)}
        for i, e in entities(conn).items() if e["kind"] != "undisclosed"
    ]  # fmt: skip
    return {
        "entities": sorted(listed, key=lambda e: (-e["connections"], e["name"])),
        "total": len(links),
        "checked_on": max((x["last_checked"] for x in links), default=None),
    }
