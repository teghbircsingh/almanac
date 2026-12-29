"""Looking back: what followed a decision, your reviews of it, and the paper watchlist.

A decision is a journal entry of the kind bought, sold or passed. Nothing here rewrites it.
"""

import json
import sqlite3
from datetime import date

from .. import prices
from ..ingest.alpaca import MARKET_FUND, market_fund
from . import lessons
from .aftermath import aftermath, apart, look_back_on, period_name
from .diary import JournalError, day_of, entries, security

QUALITY = {"reasonable": "Reasonable", "mixed": "Partly reasonable", "weak": "Weak",
           "unsure": "Not sure"}  # fmt: skip
LUCK = {"luck": "Mostly luck, or events nobody could know", "both": "Some of both",
        "reasons": "Mostly the reasons I wrote down", "unsure": "Too early to tell"}  # fmt: skip
QUESTIONS = {
    "why": "Why I judge the decision this way", "reasoning": "Was my reasoning right?",
    "ignored": "Did I ignore anything that spoke against my view?",
    "drivers": "What moved the price since?", "missed": "What did I miss?",
    "company": "Did the company do differently from what I expected?",
    "case": "Is the case for it better or worse than it was then?",
    "again": "Knowing only what I knew then, would I decide the same?",
}  # fmt: skip
KINDS = ("bought", "sold", "passed")


class Missing(Exception):
    """No such decision."""


def _decisions(conn: sqlite3.Connection, amounts: bool) -> list[dict]:
    return [e for e in entries(conn, amounts=amounts) if e["kind"] in KINDS]


def reviews(conn: sqlite3.Connection) -> dict[int, list[dict]]:
    """By decision, oldest first."""
    out: dict[int, list[dict]] = {}
    for r in conn.execute(
        "SELECT r.*, e.kind FROM decision_reviews r JOIN journal_entries e ON e.id = r.entry_id "
        "ORDER BY r.id"
    ):
        result = json.loads(r["result_json"]) if r["result_json"] else None
        out.setdefault(r["entry_id"], []).append({
            "id": r["id"], "entry_id": r["entry_id"], "written_at": r["written_at"],
            "quality": r["quality"], "quality_label": QUALITY[r["quality"]],
            "luck": r["luck"], "luck_label": LUCK[r["luck"]],
            "body": json.loads(r["body_json"]), "result": result,
            "apart": apart(r["kind"], r["quality"], result),
        })  # fmt: skip
    return out


class _Prices:
    """Each share's history is read once, however many decisions are about it."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn, self.kept = conn, {}

    def of(self, security_id: int | None) -> list[prices.Day]:
        if security_id is None:
            return []
        if security_id not in self.kept:
            self.kept[security_id] = prices.history(self.conn, security_id)
        return self.kept[security_id]


def _full(conn: sqlite3.Connection, e: dict, known: _Prices, written: list[dict]) -> dict:
    # A company may have been downloaded only after the entry was written.
    share = e["security_id"] or security(conn, e["ticker"])
    if e["name"] is None and share:
        row = conn.execute("SELECT company_id, coalesce(c.name, s.name) AS name FROM securities s "
                           "LEFT JOIN companies c ON c.id = company_id WHERE s.id = ?",
                           (share,)).fetchone()  # fmt: skip
        e = {**e, **dict(row)}
    today, days = date.today(), known.of(share)
    after = aftermath(e["day"], e["hold_months"], days, known.of(market_fund(conn)), today)
    due_on = look_back_on(e["day"], e["hold_months"])
    start, spin_offs = after["start"], 0
    if start:
        spin_offs = conn.execute(
            "SELECT count(*) FROM corporate_actions WHERE security_id = ? AND kind = 'spin_off' "
            "AND effective_on > ? AND effective_on <= ?", (share, start["day"], days[-1].day),
        ).fetchone()[0]  # fmt: skip
    amount = float(e["amount"]) if e["amount"] else None
    if amount:
        for row in [*after["rows"], after["so_far"]]:
            if row and "value" in row:
                row["worth"] = amount * (1 + row["value"])
                row["market_worth"] = (None if row["market"] is None
                                       else amount * (1 + row["market"]))  # fmt: skip
    return {
        **e, "plan": period_name(e["hold_months"]) if e["hold_months"] else None,
        "after": after, "prices_to": days[-1].day if days else None, "spin_offs": spin_offs,
        "due_on": due_on, "reviews": written,
        "due": due_on <= today.isoformat()
        and not any(day_of(r["written_at"]) >= due_on for r in written),
    }  # fmt: skip


def listing(conn: sqlite3.Connection) -> list[dict]:
    """Newest decision first. Never sorted by gain: this is not a list of regrets."""
    known, written = _Prices(conn), reviews(conn)
    return [_full(conn, e, known, written.get(e["id"], []))
            for e in _decisions(conn, True) if not e["mistake"]]  # fmt: skip


def view(conn: sqlite3.Connection, entry_id: int) -> dict:
    found = next((e for e in _decisions(conn, True) if e["id"] == entry_id), None)
    if found is None:
        raise Missing
    return {
        **_full(conn, found, _Prices(conn), reviews(conn).get(entry_id, [])),
        "fund": {"ticker": MARKET_FUND[0], "name": MARKET_FUND[1]},
        "lessons": [x for x in lessons.listing(conn)
                    if x["entry"] and x["entry"]["id"] == entry_id],
    }  # fmt: skip


def review(conn: sqlite3.Connection, entry_id: int, wanted: dict) -> None:
    """Keeps the result of that day with it, so later prices cannot change what you judged."""
    now = view(conn, entry_id)
    if now["mistake"]:
        raise JournalError("You marked this entry as a mistake, so there is nothing to review.")
    result = now["after"]["so_far"]
    if result:  # the dollars stay with the entry
        result = {k: v for k, v in result.items() if k not in ("worth", "market_worth")}
    body = {k: wanted[k] for k in QUESTIONS if wanted.get(k)}
    conn.execute(
        "INSERT INTO decision_reviews (entry_id, quality, luck, body_json, result_json) "
        "VALUES (?, ?, ?, ?, ?)",
        (entry_id, wanted["quality"], wanted["luck"], json.dumps(body),
         json.dumps(result) if result else None),
    )  # fmt: skip


def shares(conn: sqlite3.Connection) -> tuple[dict[int, str], list[str]]:
    """The shares behind your decisions, and tickers Almanac has nothing on."""
    found, unknown = {}, set()
    for e in _decisions(conn, False):
        if e["mistake"]:
            continue
        if share := e["security_id"] or security(conn, e["ticker"]):
            now = conn.execute("SELECT ticker FROM ticker_history WHERE security_id = ? "
                               "AND valid_to IS NULL LIMIT 1", (share,)).fetchone()  # fmt: skip
            found[share] = now[0] if now else e["ticker"]
        else:
            unknown.add(e["ticker"])
    return found, sorted(unknown)
