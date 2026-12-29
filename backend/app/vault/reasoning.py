"""Notes made from the user's own reasoning: one per thesis, one journal and
one note of decision reviews per year, and one for lessons.

The database keeps the originals and refuses to change them. These notes are copies. A dollar
amount is read from the database only when the user asked for amounts in the vault.
"""

import re
import sqlite3
from datetime import date

from ..journal import decisions, diary
from ..journal.aftermath import period_name
from ..journal.diary import day_of
from ..journal.thesis import FIELDS
from ..research import money, percent
from .blocks import Note
from .company import APP, _callout, _document, _value, cell, note_id, table
from .library import _link_text

TESTS = {"at_least": "at least", "at_most": "at most", "rises": "higher than a year earlier",
         "falls": "lower than a year earlier"}  # fmt: skip


def _stamp(moment: str) -> str:
    return re.sub(r"\D", "", moment)


def thesis_id(number: int, created_at: str) -> str:
    """With the moment, so a restored database can never write over another thesis's note."""
    return f"almanac-thesis-{number}-{_stamp(created_at)}"


def _own(text: str) -> str:
    """The user's words as a quote, so a sign in them cannot change the rest of the note."""
    text = text.replace("%%", "% %")
    return "\n".join(f"> {x}".rstrip() for x in text.splitlines())


def _inline(text: str) -> str:
    return " ".join(text.replace("%%", "% %").split())


def _dollars(note: dict[str, str]) -> dict[str, str]:
    return {k: v.replace("$", "\\$") for k, v in note.items()}


def _named(t: dict) -> str:
    return f"{t['name']}, {day_of(t['created_at'])}"


def thesis_lines(theses, link) -> str:
    return "\n".join(
        f"- {link(thesis_id(t['id'], t['created_at']), _named(t))}: "
        f"{t['verdict']['label'].lower()} ({t['stage_label'].lower()})" for t in theses
    )  # fmt: skip


def _points(points: list[dict]) -> list[str]:
    out = []
    for p in points:
        text = f"- {_inline(p['text'])}"
        if p["from"] == "almanac":
            seen = "; ".join(_document(s["label"], s["filed_on"], s["url"]) for s in p["sources"])
            text += f" *(from Almanac{'; ' + seen if seen else ''})*"
        elif p["url"]:
            text += f" ([source]({_target(p['url'])}))"
        out.append(text)
    return out


def _target(url: str) -> str:
    return url.replace("(", "%28").replace(")", "%29")


def _original(v: dict) -> str:
    out = [f"## The Thesis as First Written, {day_of(v['made_at'])}", "",
           "*This is a copy. The original is locked in Almanac and cannot be changed.*", "",
           _own(v["summary"]), ""]  # fmt: skip
    if v["price"]:
        out.append(f"- **Price then:** ${v['price']:,.2f}, close on {v['price_day']}")
    if v["horizon_label"]:
        out.append(f"- **Time horizon:** {v['horizon_label']}")
    for key in ("for", "against", "wrong_if", "expected", "catalysts", "questions"):
        if key in ("for", "against"):
            lines = _points(v[key]) or ["None written."]
        else:
            lines = [f"- {_inline(x)}" for x in v[key]]
        if lines:
            out += ["", f"### {FIELDS[key]}", "", *lines]
    return "\n".join(out)


def _needs(a: dict, currency: str | None) -> str:
    if not a["measure"]:
        return "No reported figure tests this"
    name = a["measure"].replace("_", " ")
    level = f" {_number(a['level'], a['unit'], currency)}" if a["level"] is not None else ""
    return f"{name.capitalize()}: {TESTS[a['test']]}{level}"


def _number(value: float, unit: str, currency: str | None) -> str:
    return f"{value / 1e6:,.0f} million" if unit == "shares" else _value(value, unit, currency)


def _assumptions(t: dict) -> str:
    out = ["## Assumptions", ""]
    if not t["assumptions"]:
        return "\n".join([*out, "None written yet."])
    rows = [[cell(_inline(a["statement"])) + (" **(essential)**" if a["breaks"] else ""),
             a["status_label"], cell(_needs(a, t["currency"])), cell(a["why"])]
            for a in t["assumptions"]]  # fmt: skip
    out.append(table(["Assumption", "Status", "Test", "Why"], rows))
    for a in t["assumptions"]:
        checked = [[cell(r["label"]),
                    "Unavailable" if r["value"] is None else
                    _number(r["value"], a["unit"], t["currency"]),
                    "Unavailable" if r["compared"] is None else
                    _number(r["compared"], a["unit"], t["currency"]),
                    {True: "Yes", False: "No", None: "Unknown"}[r["passed"]],
                    _document(r["form"], r["filed_on"], r["url"]) if r["filed_on"] else
                    cell(r["missing"] or "")]
                   for r in a["results"]]  # fmt: skip
        said = [f"- {day_of(r['made_at'])}, {r['status'].replace('_', ' ')}: {_inline(r['note'])}"
                + (f" ([source]({_target(r['url'])}))" if r["url"] else "")
                for r in a["reviews"]]  # fmt: skip
        if checked or said:
            text = table(["Period", "Value", "Compared with", "Held", "Source and date"],
                         checked) if checked else ""  # fmt: skip
            text += ("\n\n" if checked and said else "") + "\n".join(said)
            title = f"Evidence: {_inline(a['statement'])}"
            out += ["", _callout("abstract", title, text)]
    return "\n".join(out)


def _valuation(v: dict) -> str:
    kept = v["valuation"]
    result = kept["result"]
    name = f" as {_inline(kept['name'])}" if kept["name"] else ""
    out = ["## Valuation Assumptions Kept With It", "",
           f"Saved {day_of(kept['saved_at'])}{name}. An estimate, not a forecast.", ""]  # fmt: skip
    if result["problem"]:
        return "\n".join([*out, f"No estimate. {result['problem']}"])

    def show(value: float | None) -> str:
        if value is None:
            return "Unavailable"
        if value < 0:
            return "Below zero"
        return f"${value:,.2f}" if result["unit"] == "share" else money(value, result["currency"])

    names = {"growth": "sales growth", "margin": "margin", "roe": "early return on equity",
             "final_roe": "later return on equity"}  # fmt: skip
    rows = [[case.capitalize(),
             ", ".join(f"{names[k]} {percent(x)}" for k, x in result["scenarios"][case].items()),
             *map(show, result["worth"][case])] for case in ("bear", "base", "bull")]  # fmt: skip
    heads = ["Case", "Assumes", *(f"At {percent(r)}" for r in result["rates"])]
    return "\n".join([*out, table(heads, rows)])


def _change(v: dict) -> str:
    out = [
        f"## Update {v['version'] - 1}, {day_of(v['made_at'])}",
        "",
        _own(v["change_note"]),
        "",
    ]
    if v["price"]:
        out += [f"Price then: ${v['price']:,.2f}, close on {v['price_day']}.", ""]
    for c in v["changed"]:
        out.append(f"- **{c['field']}**")
        out += [f"  - Now: {_inline(x)}" for x in c["added"]]
        out += [f"  - Before: {_inline(x)}" for x in c["removed"]]
    return "\n".join(out).rstrip()


def thesis_note(t: dict, title: str, conn: sqlite3.Connection, link) -> Note:
    company = conn.execute("SELECT * FROM companies WHERE id = ?", (t["company_id"],)).fetchone()
    about = link(note_id(company), title.rsplit(" thesis ", 1)[0])
    price, first = t["price"], t["versions"][0]
    status = [f"> [!summary] {t['verdict']['label']}. {_inline(t['verdict']['text'])}", "",
              f"- **Company:** {about}", f"- **Stage:** {t['stage_label']}",
              f"- **Figures up to:** {t['figures_to'] or 'unavailable'}"]  # fmt: skip
    if price["now"]:
        moved = "" if price["change"] is None else (
            f", {percent(price['change'])} since you wrote this, dividends included")  # fmt: skip
        status.append(f"- **Price:** ${price['now']:,.2f} on {price['now_day']}{moved}")
    if t["price_note"]:
        status += ["", t["price_note"]]
    blocks = {"status": "\n".join(status), "original": _original(first),
              "assumptions": _assumptions(t)}  # fmt: skip
    if first["valuation"]:
        blocks["valuation"] = _valuation(first)
    for v in t["versions"][1:]:
        blocks[f"update-{v['version']}"] = _change(v)
    rows = conn.execute("SELECT DISTINCT substr(day, 1, 4) FROM journal_entries WHERE "
                        "thesis_id = ? ORDER BY 1", (t["id"],)).fetchall()  # fmt: skip
    if rows:
        blocks["journal"] = "## Journal\n\n" + "\n".join(
            f"- {link(f'almanac-journal-{r[0]}', f'Journal {r[0]}')}: what you did because of "
            "this thesis" for r in rows)  # fmt: skip
    blocks["source"] = (f"[Open this thesis in Almanac]({APP}/research/theses/{t['id']}), while "
                        "it is running.")  # fmt: skip
    today = date.today().isoformat()
    return Note(title, {
        "id": thesis_id(t["id"], t["created_at"]), "title": title, "note_type": "thesis",
        "ticker": t["ticker"] or "", "created": day_of(t["created_at"]), "updated": today,
        "status": t["stage"], "horizon": t["versions"][-1]["horizon_label"] or "",
        "data_freshness": price["now_day"] or "",
        "related": [about] if about.startswith("[[") else [], "generated_by": "user",
        "tags": ["thesis"],
    }, _dollars(blocks), True)  # fmt: skip


# --- the journal ---


def by_year(conn: sqlite3.Connection, amounts: bool) -> dict[str, list[dict]]:
    """Oldest first, so a new entry usually goes at the end."""
    out: dict[str, list[dict]] = {}
    for e in reversed(diary.entries(conn, amounts=amounts)):
        out.setdefault(e["day"][:4], []).append(e)
    return out


def _heading(e: dict) -> str:
    return f"{e['day']}: " + " ".join(filter(None, (diary.KINDS[e["kind"]], e["ticker"])))


def _to_entry(e: dict, link) -> str:
    year = e["day"][:4]
    return link(f"almanac-journal-{year}", _heading(e), _link_text(_heading(e)))


def _entry(e: dict, conn: sqlite3.Connection, link, looked_back) -> str:
    out = [f"## {_heading(e)}", ""]
    if e["mistake"]:
        out += ["> [!warning] You marked this entry as a mistake.", ""]
    company = e["company_id"] and conn.execute(
        "SELECT * FROM companies WHERE id = ?", (e["company_id"],)
    ).fetchone()  # fmt: skip
    if company:
        out.append(f"- **Company:** {link(note_id(company), e['name'])}")
    if e["price"]:
        out.append(f"- **Price:** ${e['price']:,.2f}, close on {e['price_day']}")
    if e["amount"]:
        label = "Imagined amount" if e["kind"] == "passed" else "Amount"
        out.append(f"- **{label}:** ${float(e['amount']):,.2f}")
    if e["hold_months"]:
        out.append(f"- **Planned time:** {period_name(e['hold_months'])}")
    if e["thesis_id"]:
        made = conn.execute("SELECT created_at FROM theses WHERE id = ?",
                            (e["thesis_id"],)).fetchone()[0]  # fmt: skip
        out.append(f"- **Thesis:** {link(thesis_id(e['thesis_id'], made), day_of(made))}")
    if e["days_late"]:
        out.append(f"- **Written:** {day_of(e['written_at'])}, {e['days_late']} days afterwards")
    years = sorted({day_of(r["written_at"])[:4] for r in looked_back})
    if years:
        out.append("- **Looked back:** " + ", ".join(
            link(f"almanac-reviews-{y}", f"Decision reviews {y}") for y in years))  # fmt: skip
    for key, title in diary.PARTS.items():
        if key in e["body"]:
            out += ["", f"**{title}**", "", _own(e["body"][key])]
    for x in e["later"]:
        out += ["", f"**Added {day_of(x['written_at'])}**", "", _own(x["text"])]
    return "\n".join(out)


def journal_note(year: str, entries: list[dict], conn: sqlite3.Connection, link, reviews) -> Note:
    blocks = {"about": "> [!summary] Why you decided what you did, in your own words.\n\n"
                       "Entries are locked in Almanac. Add later thoughts there, or below under "
                       "My Personal Notes."}  # fmt: skip
    for e in entries:
        blocks[f"entry-{e['id']}-{_stamp(e['written_at'])}"] = _entry(
            e, conn, link, reviews.get(e["id"], ())
        )
    today, title = date.today().isoformat(), f"Journal {year}"
    return Note(title, {
        "id": f"almanac-journal-{year}", "title": title, "note_type": "journal", "created": today,
        "updated": today, "generated_by": "user", "tags": ["journal"],
    }, _dollars(blocks))  # fmt: skip


# --- looking back, and lessons ---


def reviews_by_year(reviews: dict[int, list[dict]]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in sorted((r for rows in reviews.values() for r in rows), key=lambda r: r["id"]):
        out.setdefault(day_of(r["written_at"])[:4], []).append(r)
    return out


def _review(r: dict, e: dict, link) -> str:
    out = [f"## {day_of(r['written_at'])}: Looking Back at {e['ticker']}", "",
           f"- **Decision:** {_to_entry(e, link)}",
           f"- **The decision, judged by you:** {r['quality_label']}",
           f"- **What decided the result, in your view:** {r['luck_label']}"]  # fmt: skip
    if found := r["result"]:
        market = "unavailable" if found["market"] is None else percent(found["market"])
        out.append(f"- **The share, {found['from']} to {found['to']}:** {percent(found['value'])}, "
                   f"splits and dividends included. The market fund: {market}.")  # fmt: skip
    out += ["", r["apart"]]
    for key, title in decisions.QUESTIONS.items():
        if key in r["body"]:
            out += ["", f"**{title}**", "", _own(r["body"][key])]
    return "\n".join(out)


def reviews_note(year: str, rows: list[dict], entries: dict[int, dict], link) -> Note:
    blocks = {"about": "> [!summary] How your decisions look later. The decision and its result "
                       "are judged apart.\n\nThe results are as they stood on the day of each "
                       "review."}  # fmt: skip
    for r in rows:
        blocks[f"review-{r['id']}-{_stamp(r['written_at'])}"] = _review(
            r, entries[r["entry_id"]], link)  # fmt: skip
    today, title = date.today().isoformat(), f"Decision reviews {year}"
    return Note(title, {
        "id": f"almanac-reviews-{year}", "title": title, "note_type": "decision_review",
        "created": today, "updated": today, "generated_by": "user", "tags": ["journal"],
    }, _dollars(blocks))  # fmt: skip


def _lesson(x: dict, link) -> str:
    out = [f"## {day_of(x['written_at'])}: {x['topic_label']}", ""]
    if x["retired"]:
        out += ["> [!warning] You no longer hold this to be true.", ""]
    out += [_own(x["text"])]
    if x["next_time"]:
        out += ["", "**Next time**", "", _own(x["next_time"])]
    if x["entry"]:
        out += ["", f"Learned from {_to_entry(x['entry'], link)}."]
    for n in x["notes"]:
        out += ["", f"**Added {day_of(n['written_at'])}**", "", _own(n["text"])]
    return "\n".join(out)


def lessons_note(rows: list[dict], link) -> Note:
    blocks = {"about": "> [!summary] What your own decisions taught you, in your own words.\n\n"
                       "Locked in Almanac. If one stops being true, say so there."}  # fmt: skip
    for x in sorted(rows, key=lambda x: x["id"]):
        blocks[f"lesson-{x['id']}-{_stamp(x['written_at'])}"] = _lesson(x, link)
    today = date.today().isoformat()
    return Note("Lessons learned", {
        "id": "almanac-lessons", "title": "Lessons learned", "note_type": "lessons",
        "created": today, "updated": today, "generated_by": "user", "tags": ["journal"],
    }, _dollars(blocks))  # fmt: skip
