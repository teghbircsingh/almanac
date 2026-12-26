"""Project docs must stay readable in Obsidian: valid properties and working links."""

import re
from datetime import date
from pathlib import Path
from urllib.parse import unquote

import pytest

ROOT = Path(__file__).parents[2]
DOCS = sorted((ROOT / "docs").rglob("*.md"))
SCALAR = re.compile(r"([a-z_]+): ([^\s\[\]{}#&*!|>'\"%@`][^:#]*)")


def properties(text: str) -> dict[str, str | list[str]]:
    """A deliberately strict subset of YAML: plain text, and one level of lists."""
    assert text.startswith("---\n"), "properties must be the first thing in the note"
    result: dict[str, str | list[str]] = {}
    key = ""
    for line in text[4 : text.index("\n---\n", 4)].splitlines():
        if match := SCALAR.fullmatch(line):
            key = match[1]
            assert key not in result, f"{key} appears twice"
            result[key] = match[2]
        elif match := re.fullmatch(r"([a-z_]+):", line):
            key = match[1]
            result[key] = []
        else:
            item = re.fullmatch(r"  - ([\w-]+)", line)
            assert item and isinstance(result.get(key), list), f"unsupported line: {line}"
            result[key].append(item[1])
    return result


@pytest.mark.parametrize("path", DOCS, ids=lambda p: p.stem)
def test_properties(path):
    found = properties(path.read_text())
    assert {"title", "note_type", "status", "created", "updated", "tags"} <= found.keys()
    assert date.fromisoformat(found["created"]) <= date.fromisoformat(found["updated"])


@pytest.mark.parametrize(
    "path", [ROOT / "AGENTS.md", ROOT / "README.md", *DOCS], ids=lambda p: p.stem
)
def test_links_and_code_blocks(path):
    text = path.read_text()
    assert text.count("\n```") % 2 == 0, "a code block is not closed"
    if path.parent.name == "specs":
        return  # the user's own requirements
    prose = re.sub(r"```.*?```", "", text, flags=re.S)
    for target in re.findall(r"\]\(([^)]+)\)", prose):
        if not target.startswith(("http://", "https://")):
            assert (path.parent / unquote(target.split("#")[0])).is_file(), target


def test_every_doc_is_reachable_from_the_command_center():
    hub = ROOT / "docs" / "PROJECT_STATUS.md"
    linked = {
        (hub.parent / t).resolve() for t in re.findall(r"\]\(([^):]+\.md)\)", hub.read_text())
    }
    assert {p.resolve() for p in DOCS} - {hub.resolve()} <= linked
