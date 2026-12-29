"""Which notes should exist. New kinds of notes are added here."""

import sqlite3
from functools import cache

from .. import outlook
from ..config import Config
from ..connections.notes import file_name
from ..journal import decisions, lessons
from ..journal.diary import day_of
from ..journal.thesis import view as thesis_view
from . import company, library, reasoning
from .guide import FEATURES
from .sync import Spec


def plan(conn: sqlite3.Connection, config: Config) -> list[Spec]:
    found = conn.execute("SELECT * FROM companies ORDER BY name").fetchall()
    tickers = {r["company_id"]: r["ticker"] for r in conn.execute(
        "SELECT company_id, ticker FROM ticker_history JOIN securities ON securities.id = "
        "security_id WHERE valid_to IS NULL")}  # fmt: skip
    specs, people, seen = [], [], {}
    of_company: dict[int, list[int]] = {}
    for r in conn.execute("SELECT t.id, company_id FROM theses t JOIN securities s "
                          "ON s.id = security_id ORDER BY t.id"):  # fmt: skip
        of_company.setdefault(r["company_id"], []).append(r["id"])
    names: dict[int, str] = {}
    thesis = cache(lambda i: thesis_view(conn, i))

    def theses(company_id: int) -> list[dict]:
        return [thesis(i) for i in of_company.get(company_id, ())]

    for row in found:
        name = company.display_name(conn, row)
        people.append((row["id"], company.note_id(row), name))
        names[row["id"]] = name
        other = f"{name} ({file_name(tickers.get(row['id']) or str(row['cik']))})"
        specs.append(Spec(
            company.note_id(row), "company", str(row["id"]), "02 Companies", (name, other),
            lambda link, i=row["id"]: company.build(conn, i, link, seen, theses(i)),
        ))  # fmt: skip
    for company_id, ids in of_company.items():
        for i in ids:
            made, name = thesis(i)["created_at"], names[company_id]
            title = f"{name} thesis {day_of(made)}"
            specs.append(Spec(
                reasoning.thesis_id(i, made), "thesis", str(i), "03 Theses", (title,),
                lambda link, i=i, t=title: reasoning.thesis_note(thesis(i), t, conn, link),
            ))  # fmt: skip
    shown = conn.execute("SELECT amounts FROM vaults WHERE connected = 1").fetchone()
    written, everything = decisions.reviews(conn), {}
    for year, entries in reasoning.by_year(conn, bool(shown and shown["amounts"])).items():
        everything |= {e["id"]: e for e in entries}
        specs.append(Spec(
            f"almanac-journal-{year}", "journal", year, "05 Portfolio and Journal",
            (f"Journal {year}",),
            lambda link, y=year, e=entries: reasoning.journal_note(y, e, conn, link, written),
        ))  # fmt: skip
    for year, rows in reasoning.reviews_by_year(written).items():
        specs.append(Spec(
            f"almanac-reviews-{year}", "reviews", year, "05 Portfolio and Journal",
            (f"Decision reviews {year}",),
            lambda link, y=year, r=rows: reasoning.reviews_note(y, r, everything, link),
        ))  # fmt: skip
    if learned := lessons.listing(conn):
        specs.append(Spec(
            "almanac-lessons", "lessons", "lessons", "05 Portfolio and Journal",
            ("Lessons learned",), lambda link: reasoning.lessons_note(learned, link),
        ))  # fmt: skip
    for category, (title, _) in library.SUBJECTS.items():
        specs.append(Spec(
            f"almanac-learn-{category.replace('_', '-')}", "learn", category, "06 Learn", (title,),
            lambda link, c=category: library.learn(c, link),
        ))  # fmt: skip
    for feature in FEATURES:
        specs.append(Spec(
            f"almanac-guide-{feature['id']}", "guide", feature["id"], "07 App Guide",
            (feature["title"],), lambda link, f=feature: library.guide(f, link),
        ))  # fmt: skip
    docs = []
    # The three long requirement files in docs/specs stay in the project.
    for path in sorted((config.project_root / "docs").glob("*.md")):
        title = library.doc_properties(path.read_text(encoding="utf-8")).get("title", path.stem)
        docs.append((library.doc_id(path.name), title))
        specs.append(Spec(
            library.doc_id(path.name), "development", path.name, "08 Development",
            (file_name(title),), lambda link, p=path: library.development(p, link),
        ))  # fmt: skip

    def start(link):
        rated = []
        for company_id, note_id, name in people:
            view = seen.get(company_id) or outlook.outlook(conn, company_id)
            long, short = company.ratings(view)
            rated.append({"id": note_id, "name": name, "long": long, "short": short,
                          "price_on": view["price_on"]})  # fmt: skip
        mine = [thesis(i) for ids in of_company.values() for i in ids]
        return library.start(rated, docs, link, mine)

    specs.append(Spec("almanac-home-start", "home", "start", "00 Home", ("Start Here",), start))
    return specs
