"""Which notes should exist. New kinds of notes are added here."""

import sqlite3

from .. import outlook
from ..config import Config
from ..connections.notes import file_name
from . import company, library
from .guide import FEATURES
from .sync import Spec


def plan(conn: sqlite3.Connection, config: Config) -> list[Spec]:
    found = conn.execute("SELECT * FROM companies ORDER BY name").fetchall()
    tickers = {r["company_id"]: r["ticker"] for r in conn.execute(
        "SELECT company_id, ticker FROM ticker_history JOIN securities ON securities.id = "
        "security_id WHERE valid_to IS NULL")}  # fmt: skip
    specs, people, seen = [], [], {}
    for row in found:
        name = company.display_name(conn, row)
        people.append((row["id"], company.note_id(row), name))
        other = f"{name} ({file_name(tickers.get(row['id']) or str(row['cik']))})"
        specs.append(Spec(
            company.note_id(row), "company", str(row["id"]), "02 Companies", (name, other),
            lambda link, i=row["id"]: company.build(conn, i, link, seen),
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
        return library.start(rated, docs, link)

    specs.append(Spec("almanac-home-start", "home", "start", "00 Home", ("Start Here",), start))
    return specs
