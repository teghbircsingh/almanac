"""Journal entries: why you bought, sold or passed, in your words, at the time."""

import json
import sqlite3
from datetime import date, datetime

from .. import prices

KINDS = {"bought": "Bought", "sold": "Sold", "passed": "Passed", "note": "Note"}
PARTS = {
    "why": "Why", "expected": "What I expect to happen", "unsure": "What I am unsure about",
    "drew": "What drew me to it", "catalysts": "Events that could matter",
    "evidence": "What influenced me", "feeling": "How I feel about it",
    "change_mind": "What would change my mind", "horizon": "How long I plan to hold or wait",
}  # fmt: skip
LATE_DAYS, OLD_PRICE_DAYS = 7, 7


class JournalError(ValueError):
    """A request that cannot be done. The message is safe to show."""


def day_of(moment: str) -> str:
    """Moments are saved in UTC. In the evening in America, that is already tomorrow."""
    return datetime.fromisoformat(moment).astimezone().date().isoformat()


def security(conn: sqlite3.Connection, ticker: str | None) -> int | None:
    row = ticker and conn.execute(
        "SELECT security_id FROM ticker_history WHERE ticker = ? AND valid_to IS NULL", (ticker,)
    ).fetchone()  # fmt: skip
    return row[0] if row else None


def _price(conn: sqlite3.Connection, security_id: int | None, day: str) -> tuple:
    """The last close on or before that day, as traded. Nothing older than a week."""
    before = [d for d in prices.history(conn, security_id) if d.day <= day] if security_id else []
    if not before or _apart(before[-1].day, day) > OLD_PRICE_DAYS:
        return None, None
    return before[-1].close, before[-1].day


def _apart(a: str, b: str) -> int:
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def _late(day: str, written: str) -> int | None:
    return late if (late := _apart(day, written)) > LATE_DAYS else None


def add(conn: sqlite3.Connection, wanted: dict) -> int:
    security_id = security(conn, wanted["ticker"])
    if wanted["thesis_id"] is not None:
        row = conn.execute("SELECT security_id FROM theses WHERE id = ?",
                           (wanted["thesis_id"],)).fetchone()  # fmt: skip
        if row is None:
            raise JournalError("That thesis does not exist.")
        if row[0] != security_id:
            raise JournalError("That thesis is about another company.")
    body = {k: wanted[k] for k in PARTS if wanted.get(k)}
    return conn.execute(
        "INSERT INTO journal_entries (kind, day, ticker, security_id, thesis_id, price, "
        "price_day, amount, body_json, hold_months) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (wanted["kind"], wanted["day"], wanted["ticker"], security_id, wanted["thesis_id"],
         *_price(conn, security_id, wanted["day"]), wanted["amount"], json.dumps(body),
         wanted["hold_months"]),
    ).lastrowid  # fmt: skip


def add_later(conn: sqlite3.Connection, entry_id: int, text: str, mistake: bool) -> bool:
    if not conn.execute("SELECT 1 FROM journal_entries WHERE id = ?", (entry_id,)).fetchone():
        return False
    conn.execute("INSERT INTO journal_additions (entry_id, text, mistake) VALUES (?, ?, ?)",
                 (entry_id, text, int(mistake)))  # fmt: skip
    return True


def entries(conn: sqlite3.Connection, amounts: bool = True, thesis_id: int | None = None):
    """Newest decision first. Without `amounts`, the dollars are not even read."""
    later: dict[int, list[dict]] = {}
    for r in conn.execute("SELECT * FROM journal_additions ORDER BY id"):
        later.setdefault(r["entry_id"], []).append(
            {"id": r["id"], "written_at": r["written_at"], "text": r["text"],
             "mistake": bool(r["mistake"])})  # fmt: skip
    where = "" if thesis_id is None else "WHERE e.thesis_id = ?"
    rows = conn.execute(
        "SELECT e.id, e.written_at, e.kind, e.day, e.ticker, e.thesis_id, e.price, e.price_day, "
        "e.security_id, e.hold_months, "
        f"e.body_json, {'e.amount' if amounts else 'NULL'} AS dollars, s.company_id, "
        "coalesce(c.name, s.name) AS name FROM journal_entries e "
        "LEFT JOIN securities s ON s.id = e.security_id "
        f"LEFT JOIN companies c ON c.id = s.company_id {where} ORDER BY e.day DESC, e.id DESC",
        () if thesis_id is None else (thesis_id,),
    )
    return [{
        "id": r["id"], "written_at": r["written_at"], "kind": r["kind"], "day": r["day"],
        "ticker": r["ticker"], "name": r["name"], "company_id": r["company_id"],
        "security_id": r["security_id"], "hold_months": r["hold_months"],
        "thesis_id": r["thesis_id"], "price": r["price"], "price_day": r["price_day"],
        "amount": r["dollars"], "body": json.loads(r["body_json"]),
        # Writing about a decision afterwards invites hindsight, so the gap is shown.
        "days_late": _late(r["day"], day_of(r["written_at"])),
        "later": later.get(r["id"], []),
        "mistake": any(x["mistake"] for x in later.get(r["id"], [])),
    } for r in rows]  # fmt: skip
