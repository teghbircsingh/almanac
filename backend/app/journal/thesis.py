"""Theses: every version kept as written, and what has been reported since."""

import json
import sqlite3

from .. import companies, research
from ..fundamentals.statements import statements
from ..valuation import saved
from . import measures
from .diary import JournalError, day_of, entries
from .measures import DROPPED, REVIEW, STATUSES, TOO_EARLY

STAGES = {"researching": "Researching", "owned": "I own it", "passed": "I passed",
          "closed": "Closed"}  # fmt: skip
HORIZONS = {"under_1": "Under a year", "1_to_3": "1 to 3 years", "3_to_5": "3 to 5 years",
            "over_5": "Over 5 years"}  # fmt: skip
FIELDS = {
    "summary": "The idea", "horizon": "Time horizon", "for": "Evidence for",
    "against": "Evidence against", "wrong_if": "What would prove me wrong",
    "expected": "What I expect the figures to show", "catalysts": "Events that could matter",
    "questions": "Open questions", "valuation": "Valuation",
}  # fmt: skip


class Missing(Exception):
    """No such thesis or assumption."""


def _company(conn: sqlite3.Connection, company_id: int) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
    if row is None:
        raise JournalError("Download this company first, under Companies.")
    return row


def _books(conn: sqlite3.Connection, company_id: int) -> dict:
    kinds = {k: statements(conn, company_id, k) for k in ("annual", "quarterly")}
    ends = [s["periods"][0] for s in kinds.values() if s["periods"]]
    newest = max(ends, key=lambda p: p["end"], default=None)
    return {**kinds, "currency": kinds["annual"]["currency"], "newest": newest}


# --- what can be tested ---


def choices(conn: sqlite3.Connection, company_id: int) -> dict:
    """The figures an assumption can be tied to, with their latest values for this company."""
    company, books = _company(conn, company_id), _books(conn, company_id)
    out = []
    for measure, unit in measures.UNITS.items():
        item = {"id": measure, "unit": unit}
        for every in ("annual", "quarterly"):
            periods = books[every]["periods"]
            allowed = periods and not (every == "quarterly" and measure in measures.ONLY_YEARLY)
            found = measures.reading(measure, periods, 0, company["sic_code"]) if allowed else None
            item[every] = found
        out.append(item)
    told = research.summary(conn, company_id)
    points = {s["id"]: [{"text": i["text"], "sources": i["sources"]} for i in s["items"]]
              for s in told["sections"] if s["id"] in ("for", "against")}  # fmt: skip
    return {"currency": books["currency"], "measures": out, "points": points,
            "valuations": [{"id": s["id"], "name": s["name"], "saved_at": s["saved_at"]}
                           for s in saved.saved(conn, company_id)]}  # fmt: skip


# --- writing ---


def _evidence(conn: sqlite3.Connection, company_id: int, wanted: dict, before: dict | None) -> dict:
    """Almanac's own points keep their filing. Text that only claims to be Almanac's does not."""
    known: dict[str, list] = {}
    if any(i["from"] == "almanac" for side in ("for", "against") for i in wanted[side]):
        for section in research.summary(conn, company_id)["sections"]:
            known.update({i["text"]: i["sources"] for i in section["items"]})
        for side in ("for", "against"):
            known.update({i["text"]: i["sources"] for i in (before or {}).get(side, ())
                          if i["from"] == "almanac"})  # fmt: skip
    return {side: [
        {"text": i["text"], "from": "almanac", "url": None, "sources": known[i["text"]]}
        if i["from"] == "almanac" and i["text"] in known else
        {"text": i["text"], "from": "you", "url": i["url"], "sources": []}
        for i in wanted[side]] for side in ("for", "against")}  # fmt: skip


def _write(conn: sqlite3.Connection, thesis_id: int, version: int, company_id: int, wanted: dict,
           before: dict | None) -> None:  # fmt: skip
    if wanted["valuation"] == "keep":
        valuation = before and before["valuation"]
    elif wanted["valuation"] is None:
        valuation = None
    elif found := saved.one(conn, company_id, wanted["valuation"]):
        valuation = {k: found[k] for k in ("saved_at", "name", "changes", "result")}
    else:
        raise JournalError("That saved valuation no longer exists.")
    price = companies.last_price(companies.price_history(conn, company_id)["days"])
    body = {
        **{k: wanted[k] for k in ("summary", "horizon", "wrong_if", "expected", "catalysts",
                                  "questions")},
        **_evidence(conn, company_id, wanted, before),
        "valuation": valuation, "price_day": price and price["day"],
        "change_note": wanted["change_note"],
    }  # fmt: skip
    conn.execute(
        "INSERT INTO thesis_versions (thesis_id, version, author, classification, "
        "price_at_writing, body_json) VALUES (?, ?, 'user', ?, ?, ?)",
        (thesis_id, version, wanted["stage"], price and price["close"], json.dumps(body)),
    )


def create(conn: sqlite3.Connection, company_id: int, wanted: dict) -> int:
    _company(conn, company_id)
    if (security := companies.main_security(conn, company_id)) is None:
        raise JournalError("This company has no ticker, so a thesis cannot be linked to it.")
    thesis_id = conn.execute(
        "INSERT INTO theses (security_id) VALUES (?)", (security,)
    ).lastrowid  # fmt: skip
    _write(conn, thesis_id, 1, company_id, wanted, None)
    for a in wanted["assumptions"]:
        assume(conn, thesis_id, a)
    return thesis_id


def _find(conn: sqlite3.Connection, thesis_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT t.id, t.created_at, t.security_id, s.company_id, c.name, c.sic_code, "
        "(SELECT ticker FROM ticker_history h WHERE h.security_id = s.id AND valid_to IS NULL "
        "LIMIT 1) AS ticker FROM theses t JOIN securities s ON s.id = t.security_id "
        "JOIN companies c ON c.id = s.company_id WHERE t.id = ?", (thesis_id,),
    ).fetchone()  # fmt: skip
    if row is None:
        raise Missing
    return row


def _versions(conn: sqlite3.Connection, thesis_id: int) -> list[dict]:
    """Oldest first."""
    return [{"version": r["version"], "made_at": r["created_at"], "stage": r["classification"],
             "price": r["price_at_writing"], **json.loads(r["body_json"])}
            for r in conn.execute("SELECT * FROM thesis_versions WHERE thesis_id = ? "
                                  "ORDER BY version", (thesis_id,))]  # fmt: skip


def update(conn: sqlite3.Connection, thesis_id: int, wanted: dict) -> None:
    """Adds a version. The ones before it stay as they were."""
    found = _find(conn, thesis_id)
    before = _versions(conn, thesis_id)[-1]
    if not wanted["change_note"]:
        raise JournalError("Say in a few words what changed and why.")
    _write(conn, thesis_id, before["version"] + 1, found["company_id"], wanted, before)


def assume(conn: sqlite3.Connection, thesis_id: int, wanted: dict) -> None:
    found = _find(conn, thesis_id)
    books, measure, start = _books(conn, found["company_id"]), wanted["measure"], None
    newest = books["newest"]
    if measure:
        periods = books[wanted["every"]]["periods"]
        newest = periods[0] if periods else None
        if newest:
            start = measures.reading(measure, periods, 0, found["sic_code"])
    conn.execute(
        "INSERT INTO assumptions (thesis_id, statement, breaks, measure, test, level, every, "
        "known_to, start_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (thesis_id, wanted["statement"], int(wanted["breaks"]), measure, wanted["test"],
         wanted["level"], wanted["every"], newest and newest["end"],
         json.dumps(start) if start else None),
    )  # fmt: skip


def review(conn: sqlite3.Connection, thesis_id: int, assumption_id: int, wanted: dict) -> None:
    found = _find(conn, thesis_id)
    row = conn.execute("SELECT every FROM assumptions WHERE id = ? AND thesis_id = ?",
                       (assumption_id, thesis_id)).fetchone()  # fmt: skip
    if row is None:
        raise Missing
    if _reviews(conn, thesis_id).get(assumption_id, [{"status": None}])[-1]["status"] == DROPPED:
        raise JournalError("You dropped this assumption. Add it again if you want it back.")
    books = _books(conn, found["company_id"])
    periods = books[row["every"]]["periods"] if row["every"] else None
    newest = (periods[0] if periods else None) if row["every"] else books["newest"]
    conn.execute(
        "INSERT INTO assumption_reviews (assumption_id, status, note, url, known_to) "
        "VALUES (?, ?, ?, ?, ?)",
        (assumption_id, wanted["status"], wanted["note"], wanted["url"], newest and newest["end"]),
    )


# --- reading ---


def _reviews(conn: sqlite3.Connection, thesis_id: int) -> dict[int, list[dict]]:
    out: dict[int, list[dict]] = {}
    for r in conn.execute(
        "SELECT r.* FROM assumption_reviews r JOIN assumptions a ON a.id = assumption_id "
        "WHERE thesis_id = ? ORDER BY r.id", (thesis_id,),
    ):  # fmt: skip
        out.setdefault(r["assumption_id"], []).append(
            {k: r[k] for k in ("made_at", "status", "note", "url", "known_to")})  # fmt: skip
    return out


def _when(period: dict | None) -> str:
    return period["label"][0].lower() + period["label"][1:] if period else ""


def _judge(row: sqlite3.Row, reviews: list[dict], books: dict, sic: str | None) -> dict:
    """The status, why, and the evidence behind it."""
    last = reviews[-1] if reviews else None
    checked, by = [], "you"
    if row["measure"]:
        periods = books[row["every"]]["periods"]
        checked = measures.results(row["measure"], row["test"], row["level"], row["known_to"],
                                   periods, sic)  # fmt: skip
        found, by = measures.status(checked), "figures"
        known = [r for r in checked if r["passed"] is not None]
        word = "year" if row["every"] == "annual" else "quarter"
        if not checked:
            why = f"No {word} has been reported since you wrote this."
        elif not known:
            why = f"A new {word} was reported, but it cannot be judged. {checked[-1]['missing']}"
        else:
            held = sum(r["passed"] for r in known)
            why = f"Held in {held} of {len(known)} {word}{'' if len(known) == 1 else 's'} "\
                  "reported since."  # fmt: skip
            if found == REVIEW:
                why += " It failed in the latest one."
            if gap := len(checked) - len(known):
                why += f" {gap} more could not be judged."
        newest = periods[0]["end"] if periods else None
        # Figures decide what they can. Where they ask for you, your answer counts until new ones.
        if last and found in (REVIEW, measures.UNKNOWN) and last["status"] != DROPPED \
                and last["known_to"] == newest:  # fmt: skip
            found, by, why = last["status"], "you", f"{why} You looked and decided."
    else:
        newest = books["newest"]
        seen = last["known_to"] if last else row["known_to"]
        if newest and (seen is None or newest["end"] > seen):
            found = REVIEW
            why = f"A newer report is in, for the {_when(newest)}. Does this still hold?"
        elif last:
            found, why = last["status"], "Your own answer. No reported figure tests this."
        else:
            found, why = TOO_EARLY, "No new report since you wrote this. No figure tests it, so " \
                                    "Almanac will ask you after the next one."  # fmt: skip
    if last and last["status"] == DROPPED:
        found, by, why = DROPPED, "you", "You dropped it. It stays here so the change is visible."
    return {
        **{k: row[k] for k in ("id", "made_at", "statement", "measure", "test", "level", "every",
                               "known_to")},
        "breaks": bool(row["breaks"]), "unit": measures.UNITS.get(row["measure"]),
        "start": json.loads(row["start_json"]) if row["start_json"] else None,
        "status": found, "status_label": STATUSES[found], "by": by, "why": why,
        "results": checked, "reviews": reviews,
    }  # fmt: skip


def differences(old: dict, new: dict) -> list[dict]:
    """What a version changed, field by field, in words."""

    def lines(body: dict, key: str) -> list[str]:
        value = body[key]
        if key in ("for", "against"):
            return [i["text"] for i in value]
        if key == "horizon":
            return [HORIZONS[value]] if value else []
        if key == "valuation":
            return [f"Saved {day_of(value['saved_at'])}"
                    + (f", {value['name']}" if value["name"] else "")] if value else []  # fmt: skip
        return value if isinstance(value, list) else [value]

    out = []
    if old["stage"] != new["stage"]:
        out.append({"field": "Stage", "added": [STAGES.get(new["stage"], new["stage"])],
                    "removed": [STAGES.get(old["stage"], old["stage"])]})  # fmt: skip
    for key, title in FIELDS.items():
        a, b = lines(old, key), lines(new, key)
        added, removed = [x for x in b if x not in a], [x for x in a if x not in b]
        if added or removed:
            out.append({"field": title, "added": added, "removed": removed})
    return out


def _first_reports(conn: sqlite3.Connection, company_id: int) -> dict[str, sqlite3.Row]:
    """The first filing about each period. Later filings repeat the same figures for years."""
    rows = conn.execute(
        "SELECT x.period_end, MIN(f.filed_on) AS filed_on, f.url FROM facts x "
        "JOIN filings f ON f.id = x.filing_id WHERE x.company_id = ? GROUP BY x.period_end",
        (company_id,))  # fmt: skip
    return {r["period_end"]: r for r in rows}


def _timeline(versions: list[dict], assumptions: list[dict], written: list[dict],
              reports: dict) -> list[dict]:  # fmt: skip
    """Everything that happened to the thesis, newest first. A result counts from the day its
    period was first reported."""
    out = []
    for before, v in zip([None, *versions], versions, strict=False):
        out.append({"at": day_of(v["made_at"]), "kind": "written" if before is None else "changed",
                    "text": "You wrote this thesis." if before is None else v["change_note"],
                    "version": v["version"], "url": None})  # fmt: skip
    for a in assumptions:
        if a["made_at"][:16] > versions[0]["made_at"][:16]:
            out.append({"at": day_of(a["made_at"]), "kind": "assumption", "version": None,
                        "text": f"Assumption added: {a['statement']}", "url": None})  # fmt: skip
        for r in a["results"]:
            if r["passed"] is not None:
                first = reports.get(r["end"], r)
                out.append({"at": first["filed_on"], "kind": "held" if r["passed"] else "failed",
                            "text": f"{r['label']}: “{a['statement']}” "
                                    f"{'held' if r['passed'] else 'failed'}."
                                    + (" Judged on the later, restated figure."
                                       if r["restated"] else ""),
                            "version": None, "url": first["url"] or None})  # fmt: skip
        for r in a["reviews"]:
            out.append({"at": day_of(r["made_at"]), "kind": "review", "version": None,
                        "text": f"You marked “{a['statement']}” as "
                                f"{STATUSES[r['status']].lower()}: {r['note']}",
                        "url": r["url"]})  # fmt: skip
    for e in written:
        if not e["mistake"]:
            out.append({"at": e["day"], "kind": "journal", "version": None, "url": None,
                        "text": f"Journal, {e['kind']}: {e['body']['why']}"})  # fmt: skip
    return sorted(reversed(out), key=lambda x: x["at"], reverse=True)


def _price(days: list[list], first: dict) -> dict:
    """The price then and now. The change counts splits and dividends."""
    now, worth = companies.last_price(days), {d[0]: d[3] for d in days}
    then = worth.get(first["price_day"])
    moved = then and now["day"] > first["price_day"]
    return {
        "then": first["price"], "then_day": first["price_day"],
        "now": now and now["close"], "now_day": now and now["day"],
        "change": days[-1][3] / then - 1 if moved else None,
    }  # fmt: skip


def view(conn: sqlite3.Connection, thesis_id: int) -> dict:
    found = _find(conn, thesis_id)
    books = _books(conn, found["company_id"])
    versions, reviews = _versions(conn, thesis_id), _reviews(conn, thesis_id)
    assumptions = [
        _judge(r, reviews.get(r["id"], []), books, found["sic_code"])
        for r in conn.execute("SELECT * FROM assumptions WHERE thesis_id = ? ORDER BY id",
                              (thesis_id,))]  # fmt: skip
    written = entries(conn, amounts=False, thesis_id=thesis_id)
    price = _price(companies.price_history(conn, found["company_id"])["days"], versions[0])
    state = measures.verdict(assumptions)
    newest = books["newest"]
    return {
        "id": found["id"], "company_id": found["company_id"], "name": found["name"],
        "ticker": found["ticker"], "created_at": found["created_at"],
        "stage": versions[-1]["stage"], "stage_label": STAGES[versions[-1]["stage"]],
        "currency": books["currency"], "verdict": state, "price": price,
        "price_note": measures.against_price(state["id"], price["change"]),
        "figures_to": newest and newest["end"],
        "versions": [{**v, "stage_label": STAGES[v["stage"]],
                      "horizon_label": HORIZONS.get(v["horizon"]),
                      "changed": differences(b, v) if b else []}
                     for b, v in zip([None, *versions], versions, strict=False)],
        "assumptions": assumptions,
        "timeline": _timeline(versions, assumptions, written,
                              _first_reports(conn, found["company_id"])),
    }  # fmt: skip


def listing(conn: sqlite3.Connection, company_id: int | None = None) -> list[dict]:
    """Open ones first, then the ones that need you, then the newest."""
    where = "" if company_id is None else "WHERE company_id = ?"
    ids = [r[0] for r in conn.execute(
        f"SELECT t.id FROM theses t JOIN securities s ON s.id = t.security_id {where} "
        "ORDER BY t.id DESC", () if company_id is None else (company_id,))]  # fmt: skip
    out = []
    for i in ids:
        full = view(conn, i)
        out.append({
            **{k: full[k] for k in ("id", "company_id", "name", "ticker", "created_at", "stage",
                                    "stage_label", "verdict", "price")},
            "summary": full["versions"][-1]["summary"],
            "statuses": [a["status"] for a in full["assumptions"] if a["status"] != DROPPED],
        })  # fmt: skip
    urgent = {"broken": 0, "look": 1}
    return sorted(out, key=lambda t: (t["stage"] == "closed", urgent.get(t["verdict"]["id"], 2)))


def holdings_check(conn: sqlite3.Connection, held: list[dict]) -> dict | None:
    """For the portfolio's health section: does your own reasoning still stand?"""
    mine = {h["company_id"]: h["ticker"] for h in held if h["company_id"]}
    if not mine:
        return None
    theses = [t for t in listing(conn) if t["company_id"] in mine and t["stage"] != "closed"]
    doubt = list(dict.fromkeys(mine[t["company_id"]] for t in theses
                               if t["verdict"]["id"] in ("broken", "look")))  # fmt: skip
    covered = {t["company_id"] for t in theses}
    if doubt:
        text = f"Look again at your reasons for {', '.join(doubt)}. The details are under Research."
    elif covered:
        text = f"Nothing reported so far speaks against your theses. {len(covered)} of " \
               f"{len(mine)} companies you hold have one."  # fmt: skip
    else:
        text = "You have not written a thesis for any company you hold, so there is nothing to " \
               "check."  # fmt: skip
    return {
        "id": "theses", "title": "Do your own reasons still hold?",
        "tone": "watch" if doubt else "good" if covered else "unknown", "text": text,
        "rule": "Watch when an assumption in your thesis is contradicted or needs your review.",
    }  # fmt: skip
