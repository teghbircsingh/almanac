"""Lessons learned: kept as written, and marked when you no longer believe them."""

import sqlite3

from .diary import JournalError

TOPICS = {
    "reasoning": "How I reason", "information": "Information I missed",
    "valuation": "Price and value", "patience": "Patience and timing",
    "feelings": "Feelings", "luck": "Luck and risk", "other": "Other",
}  # fmt: skip


def add(conn: sqlite3.Connection, wanted: dict) -> int:
    if (
        wanted["entry_id"] is not None
        and not conn.execute(
            "SELECT 1 FROM journal_entries WHERE id = ?", (wanted["entry_id"],)
        ).fetchone()
    ):
        raise JournalError("That journal entry does not exist.")
    return conn.execute(
        "INSERT INTO lessons (topic, text, next_time, entry_id) VALUES (?, ?, ?, ?)",
        tuple(wanted[k] for k in ("topic", "text", "next_time", "entry_id")),
    ).lastrowid


def note(conn: sqlite3.Connection, lesson_id: int, text: str, retired: bool) -> bool:
    if not conn.execute("SELECT 1 FROM lessons WHERE id = ?", (lesson_id,)).fetchone():
        return False
    conn.execute("INSERT INTO lesson_notes (lesson_id, text, retired) VALUES (?, ?, ?)",
                 (lesson_id, text, int(retired)))  # fmt: skip
    return True


def listing(conn: sqlite3.Connection) -> list[dict]:
    """The ones you still hold true come first, then newest first."""
    notes: dict[int, list[dict]] = {}
    for r in conn.execute("SELECT * FROM lesson_notes ORDER BY id"):
        notes.setdefault(r["lesson_id"], []).append(
            {"id": r["id"], "written_at": r["written_at"], "text": r["text"],
             "retired": bool(r["retired"])})  # fmt: skip
    out = [{
        "id": r["id"], "written_at": r["written_at"], "topic": r["topic"],
        "topic_label": TOPICS[r["topic"]], "text": r["text"], "next_time": r["next_time"],
        "entry": r["entry_id"] and {"id": r["entry_id"], "kind": r["kind"], "day": r["day"],
                                    "ticker": r["ticker"]},
        "notes": notes.get(r["id"], []),
        "retired": bool(notes.get(r["id"]) and notes[r["id"]][-1]["retired"]),
    } for r in conn.execute(
        "SELECT l.*, e.kind, e.day, e.ticker FROM lessons l "
        "LEFT JOIN journal_entries e ON e.id = l.entry_id ORDER BY l.id DESC")]  # fmt: skip
    return sorted(out, key=lambda x: x["retired"])
