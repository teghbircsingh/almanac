"""The text of a note: which parts are Almanac's, which are the user's, and how to update safely.

Nothing here touches a file. Each generated section sits between hidden markers. The first marker
carries a fingerprint of the text Almanac wrote, so an edit by the user is always noticed, even
after an older database is restored. Properties at the top have their fingerprints on one hidden
line below them.
"""

import json
import re
from dataclasses import dataclass, field
from hashlib import sha256

BEGIN = re.compile(r"^%% almanac:begin ([a-z][a-z0-9-]*) ([0-9a-f]{12}) %%[ \t]*\r?\n", re.M)
KEPT = re.compile(r"^%% almanac:properties ?(.*?) ?%%[ \t]*\r?$", re.M)
FRONT = re.compile(r"\A\ufeff?---[ \t]*\r?\n(.*?)^---[ \t]*\r?(?:\n|\Z)", re.M | re.S)
KEY = re.compile(r"([A-Za-z_][\w-]*):(.*)", re.S)
# Written once. After that they belong to the user, who may want to retitle or add tags.
ONCE = ("id", "title", "created", "tags")
QUESTIONS, PERSONAL = "## Questions I Still Have\n\n\n", "## My Personal Notes\n\n"

Value = str | list[str]


@dataclass(frozen=True)
class Note:
    heading: str
    properties: dict[str, Value]  # includes `id`
    blocks: dict[str, str]  # in the order they appear
    questions: bool = False  # also leave space for the user's open questions


@dataclass(frozen=True)
class Conflict:
    block: str
    yours: str
    almanac: str


@dataclass
class Merged:
    text: str
    conflicts: list[Conflict] = field(default_factory=list)
    problem: str | None = None


# --- fingerprints ---


def _plain(text: str) -> str:
    """Ignore what Obsidian changes by itself: link targets after a rename, and line endings."""
    text = text.replace("\r\n", "\n").strip("\n")
    return re.sub(r"\[\[[^\]|\n]*", "[[", text)


def fingerprint(text: str) -> str:
    return sha256(_plain(text).encode()).hexdigest()[:12]


def safe(text: str) -> str:
    """Text from filings or documents must never look like one of our markers."""
    return text.replace("%% almanac:", "% % almanac:").replace("\r\n", "\n").strip("\n")


def _wrap(name: str, text: str) -> str:
    return (f"%% almanac:begin {name} {fingerprint(text)} %%\n{text}\n"
            f"%% almanac:end {name} %%\n")  # fmt: skip


# --- properties ---


def _scalar(value: str) -> str:
    plain = re.fullmatch(r"[A-Za-z0-9][\w./-]*( [\w./()-]+)*", value)
    reserved = value.lower() in ("true", "false", "null", "yes", "no", "on", "off")
    number = re.fullmatch(r"[\d._eExXoO+-]+", value) and not re.fullmatch(r"\d{4}-\d\d-\d\d", value)
    return value if plain and not reserved and not number else json.dumps(value, ensure_ascii=False)


def _property(key: str, value: Value) -> str:
    if isinstance(value, str):
        return f"{key}: {_scalar(value)}\n"
    return f"{key}:\n" + "".join(f"  - {_scalar(v)}\n" for v in value)


def _bare(raw: str) -> str:
    """Obsidian may change quotes and spacing when any property is edited; that is not an edit."""
    lines = [x.strip().removeprefix("- ").strip().strip("\"'") for x in raw.splitlines()]
    return "\n".join(x for x in lines if x)


def _property_print(raw: str) -> str:
    return fingerprint(_bare(raw))[:8]


def split_properties(front: str) -> dict[str, str]:
    """Each property's own lines, untouched. Lines before the first property get the key ''."""
    found: dict[str, str] = {}
    key = ""
    for line in front.splitlines(keepends=True):
        if match := KEY.match(line):
            key = match[1]
        found[key] = found.get(key, "") + line
    return found


def read_id(text: str) -> str | None:
    front = FRONT.match(text)
    raw = split_properties(front[1]).get("id") if front else None
    return raw.split(":", 1)[1].strip().strip("\"'") or None if raw else None


# --- sections ---


@dataclass(frozen=True)
class Found:
    start: int  # of the first marker
    end: int  # after the last marker's line
    text: str
    written: str


def find_blocks(text: str) -> dict[str, Found] | None:
    """The generated sections, or None when the markers are damaged and guessing is unsafe."""
    starts = list(BEGIN.finditer(text))
    found: dict[str, Found] = {}
    for i, begin in enumerate(starts):
        limit = starts[i + 1].start() if i + 1 < len(starts) else len(text)
        ending = re.compile(rf"^%% almanac:end {re.escape(begin[1])} %%[ \t]*\r?(?:\n|\Z)", re.M)
        end = ending.search(text, begin.end(), limit)
        if end is None or begin[1] in found:
            return None
        found[begin[1]] = Found(begin.start(), end.end(), text[begin.end() : end.start()], begin[2])
    return found


def render(note: Note) -> str:
    """A new note, with empty space for the user at the end."""
    front = "".join(_property(k, v) for k, v in note.properties.items() if v)
    kept = _kept_line({k: _property_print(_property(k, v))
                       for k, v in note.properties.items() if v and k not in ONCE})  # fmt: skip
    body = "\n".join(_wrap(name, safe(text)) for name, text in note.blocks.items())
    space = (QUESTIONS if note.questions else "") + PERSONAL
    return f"---\n{front}---\n{kept}\n# {note.heading}\n\n{body}\n{space}"


def _kept_line(prints: dict[str, str]) -> str:
    return "%% almanac:properties " + "".join(f"{k}={v} " for k, v in prints.items()) + "%%"


def merge(
    text: str,
    note: Note,
    known: frozenset[str] | set[str] = frozenset(),
    users: frozenset[str] | set[str] = frozenset(),
    take_ours: tuple[str, str] | None = None,
) -> Merged:
    """Bring a note up to date, changing only text that Almanac wrote and nobody edited.

    `known`: sections this note was given before. One that is gone was removed by the user.
    `users`: sections the user chose to keep as their own.
    `take_ours`: (section, date). Replace that edited section, keeping the edit at the end.
    """
    front = FRONT.match(text)
    found = find_blocks(text)
    if front is None or found is None:
        return Merged(text, problem="Its hidden markers are damaged, so Almanac left it alone.")
    conflicts: list[Conflict] = []
    changed, kept_edit = False, ""
    pieces: list[tuple[int, int, str]] = []  # replacements, by position
    after = None  # where a new section goes: below the one that comes before it
    for name, raw in note.blocks.items():
        wanted = safe(raw)
        here = found.get(name)
        if here is None:
            if name not in known and after is not None:
                pieces.append((after, after, "\n" + _wrap(name, wanted)))
                changed = True
            continue
        after = here.end
        if name in users:
            continue
        current = here.text.replace("\r\n", "\n").rstrip("\n")
        same = fingerprint(current) == fingerprint(wanted)
        if fingerprint(current) != here.written and not same:
            if take_ours is None or take_ours[0] != name:
                conflicts.append(Conflict(name, current, wanted))
                continue
            kept_edit = f"\n\n## Kept from your edit of {take_ours[1]}\n\n{current}\n"
        if current != wanted or fingerprint(current) != here.written:
            pieces.append((here.start, here.end, _wrap(name, wanted)))
            changed = True
    result = text
    for start, end, new in sorted(pieces, reverse=True):
        result = result[:start] + new + result[end:]
    result += kept_edit
    result = _merge_properties(result, note, changed)
    return Merged(result, conflicts)


def _merge_properties(text: str, note: Note, changed: bool) -> str:
    front = FRONT.match(text)
    line = KEPT.search(text, front.end())
    if line is None:
        return text  # the hidden line was removed, so every property is the user's now
    prints = dict(x.split("=", 1) for x in line[1].split() if "=" in x)
    have = split_properties(front[1])
    before = dict(have)
    later = {k: v for k, v in note.properties.items() if k not in ONCE and k != "updated"}
    for key, value in later.items():
        ours = key in have and prints.get(key) == _property_print(have[key])
        if value and (ours or (key not in have and key not in prints)):
            new = _property(key, value)
            if key not in have or _bare(new) != _bare(have[key]):
                have[key] = new
            prints[key] = _property_print(new)
        elif not value and ours:
            del have[key], prints[key]
    if (changed or have != before) and prints.get("updated") == _property_print(
        have.get("updated", "")
    ):
        have["updated"] = _property("updated", note.properties["updated"])
        prints["updated"] = _property_print(have["updated"])
    if have == before:
        return text
    body = text[: line.start()] + _kept_line(prints) + text[line.end() :]
    return body[: front.start(1)] + "".join(have.values()) + body[front.end(1) :]
