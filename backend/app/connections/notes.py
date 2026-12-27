"""Writes a company's connections as Markdown, for its note in the Obsidian vault.

This only returns text. It never touches a file.
"""

import re
import sqlite3
from collections.abc import Callable

from .guide import KINDS
from .walk import surroundings


def file_name(name: str) -> str:
    """Obsidian forbids some characters in links and file names."""
    return " ".join(re.sub(r"[#|^:%\[\]/\\]", " ", name).split())


def _link(entity: dict) -> str:
    # An unnamed company gets no page, so it gets no link.
    if entity["kind"] == "undisclosed":
        return entity["name"]
    return f"[[{file_name(entity['name'])}]]"


def note(conn: sqlite3.Connection, key: str) -> str | None:
    found = surroundings(conn, key, most=1000)
    if found is None:
        return None
    people = {n["key"]: n for n in found["nodes"]}
    me = people[key]
    named = [n for n in found["nodes"] if n["key"] != key and n["kind"] != "undisclosed"]
    checked = max((x["last_checked"] for x in found["links"]), default="")
    lines = ["---", f'title: "{file_name(me["name"])} connections"', "note_type: connections"]
    if me["ticker"]:
        lines.append(f'ticker: "{me["ticker"]}"')
    if named:
        lines += ["related:", *(f'  - "{_link(n)}"' for n in named)]
    lines += [
        "generated_by: template",
        *([f"data_freshness: {checked}"] if checked else []),
        "---",
        f"# {file_name(me['name'])}: who it depends on",
        "",
    ]
    lines += body(found, key)
    return "\n".join(lines).rstrip() + "\n"


def body(found: dict, key: str, link: Callable[[dict], str] = _link) -> list[str]:
    """One bullet per connection, grouped by type, each with the document that supports it."""
    people = {n["key"]: n for n in found["nodes"]}
    me, lines = people[key], []
    if not found["links"]:
        lines.append("No defensible connection found.")
    for active, heading in ((True, None), (False, "Ended")):
        for kind in KINDS.values():
            links = [x for x in found["links"] if x["type"] == kind.id and x["active"] == active]
            if not links:
                continue
            lines += [f"## {kind.label}" + (f" ({heading.lower()})" if heading else ""), ""]
            for x in links:
                other = people[x["to"] if x["from"] == key else x["from"]]
                role = kind.out if x["from"] == key else kind.into
                proof = x["evidence"][0]
                lines.append(
                    f"- {link(other)}: {role.lower()}. {x['summary']} ({x['confidence']}, "
                    f"[{proof['document']}, filed {proof['filed_on']}]({proof['url']}))"
                )
            lines.append("")
    if me["note"]:
        lines += ["> [!note] Gaps", f"> {me['note']}", ""]
    return lines
