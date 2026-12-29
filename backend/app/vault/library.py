"""Notes that are not about one company: Learn, App Guide, Development and the start page."""

import re
from datetime import date
from pathlib import Path

from ..explain import ENTRIES
from .blocks import FRONT, Note, split_properties
from .guide import FEATURES

# One note per subject rather than one per term: a hundred tiny notes would bury everything else.
SUBJECTS = {
    "income": ("Income statement", "What came in, what it cost, and what was left."),
    "balance": ("Balance sheet", "What the company owns and owes on one day."),
    "cash_flow": ("Cash flow", "The money that really moved, which can differ from profit."),
    "metric": ("Key ratios", "One figure divided by another, so companies can be compared."),
    "idea": ("Valuation and price ideas", "How Almanac turns figures into estimates and ratings."),
    "warning": ("Warning signs", "When a good-looking figure deserves a second look."),
}
PARTS = {
    "use": "How to use it", "data": "Where the data comes from", "how": "How it works",
    "updated": "How often it changes", "read": "How to read it",
    "limits": "Limits, and when it misleads",
}  # fmt: skip
BY_ID = {e.id: e for e in ENTRIES}


def _link_text(heading: str) -> str:
    """Obsidian leaves these characters out of links to headings."""
    return " ".join(re.sub(r"[#|^:%\[\]\\]", " ", heading).split())


def learn_link(link, entry_id: str, label: str, table: bool = False) -> str:
    entry = BY_ID.get(entry_id)
    if entry is None:
        return label
    return link(f"almanac-learn-{entry.category.replace('_', '-')}", label,
                _link_text(entry.title), table)  # fmt: skip


def _properties(note_id: str, title: str, kind: str, tag: str, **more: str) -> dict:
    today = date.today().isoformat()
    return {"id": note_id, "title": title, "note_type": kind, "created": today, "updated": today,
            **more, "generated_by": "template", "tags": [tag]}  # fmt: skip


def learn(category: str, link) -> Note:
    title, takeaway = SUBJECTS[category]
    entries = [e for e in ENTRIES if e.category == category]
    first = "\n".join(f"- {e.title}: {e.what}" for e in entries[:4])
    blocks = {"takeaway": f"> [!summary] {takeaway}\n\n{first}\n\nThe question marks in Almanac "
                          "show the same text."}  # fmt: skip
    for e in entries:
        lines = [f"## {e.title}", "", e.what, "", f"- **Why it matters:** {e.why}",
                 f"- **Watch out:** {e.watch_out}"]  # fmt: skip
        if e.formula:
            lines.append(f"- **How it is worked out:** {e.formula}")
        near = [learn_link(link, r, BY_ID[r].title) for r in e.related if r in BY_ID]
        if near:
            lines.append(f"- **Related:** {', '.join(near)}")
        blocks[e.id.replace("_", "-")] = "\n".join(lines).replace("$", "\\$")
    return Note(title, _properties(f"almanac-learn-{category.replace('_', '-')}", title, "learn",
                                   "learn"), blocks)  # fmt: skip


def guide(feature: dict, link) -> Note:
    out = [f"> [!summary] {feature['what']}", "",
           *(f"- {x}" for x in feature["brief"]), ""]  # fmt: skip
    for key, title in PARTS.items():
        out += [f"## {title}", "", feature[key], ""]
    terms = [learn_link(link, x, BY_ID[x].title) for x in feature["learn"]]
    if terms:
        out += [f"**Learn more:** {', '.join(terms)}", ""]
    out.append(f"**In the code:** {feature['code']}")
    title = feature["title"]
    text = "\n".join(out).replace("$", "\\$")
    return Note(title, _properties(f"almanac-guide-{feature['id']}", title, "app_guide",
                                   "app-guide"), {"guide": text})  # fmt: skip


def doc_id(name: str) -> str:
    return f"almanac-doc-{Path(name).stem.lower().replace('_', '-')}"


def doc_properties(text: str) -> dict[str, str]:
    front = FRONT.match(text)
    return {k: v.split(":", 1)[1].strip() for k, v in split_properties(front[1]).items()
            if ":" in v} if front else {}  # fmt: skip


def development(path: Path, link) -> Note:
    """A copy of one project document. Links between documents become links between notes."""
    text = path.read_text(encoding="utf-8")
    about = doc_properties(text)
    body = re.sub(r"\A\s*# .*\n", "", FRONT.sub("", text, count=1))

    def swap(match: re.Match) -> str:
        label, target = match[1], match[2]
        if re.match(r"[a-z]+:", target):
            return match[0]
        line = body[body.rfind("\n", 0, match.start()) + 1 : match.start()]
        in_table = line.lstrip().startswith("|")
        return link(doc_id(target.split("#")[0]), label, "", in_table)

    # Code samples stay as they are.
    parts = re.split(r"(^```.*?^```[^\n]*$|`[^`\n]+`)", body, flags=re.M | re.S)
    position, out = 0, []
    for part in parts:
        if not part.startswith("`"):
            start = position
            part_out = re.sub(r"\[([^\]\n]+)\]\(([^)\s]+)\)",
                              lambda m, s=start: swap(_Shifted(m, s)), part)  # fmt: skip
            out.append(part_out)
        else:
            out.append(part)
        position += len(part)
    title = about.get("title", path.stem)
    note = f"*A copy of `docs/{path.name}`. Edit the original, not this copy.*\n\n"
    return Note(title, _properties(doc_id(path.name), title, "development", "development",
                                   source_timestamp=about.get("updated", "")),
                {"document": note + "".join(out).strip()})  # fmt: skip


class _Shifted:
    """A match whose position counts from the start of the whole document."""

    def __init__(self, match: re.Match, shift: int):
        self.match, self.shift = match, shift

    def __getitem__(self, group: int) -> str:
        return self.match[group]

    def start(self) -> int:
        return self.match.start() + self.shift


def start(rated: list[dict], docs: list[tuple[str, str]], link, theses=()) -> Note:
    """The front page until the full command center arrives in M7."""
    from .company import cell, table
    from .reasoning import thesis_lines

    welcome = """> [!summary] Almanac writes research here. Your own writing stays yours.

- Write under **My Personal Notes** in any note, or anywhere outside Almanac's sections.
- If you edit a section Almanac wrote, it keeps your version and asks you in Settings.
- Rename or move notes freely. A note you delete stays deleted until you ask for it again.
- The folder `09 Personal` is yours alone. Make it when you want it.
- Dollar amounts are left out unless you switch them on in Settings."""
    companies = "## Companies\n\n" + (table(
        ["Company", "Long term", "Short term", "Price day"],
        [[link(r["id"], r["name"], "", True), cell(r["long"]), cell(r["short"]),
          r["price_on"] or "Unavailable"] for r in rated],
    ) + "\n\nFixed rules give these ratings. In our test on past data they were not proven to "
        "work." if rated else "None yet. Download one in Almanac to get its note.")  # fmt: skip
    learned = "## Learn\n\n" + "\n".join(
        f"- {link('almanac-learn-' + k.replace('_', '-'), t)}: {about}"
        for k, (t, about) in SUBJECTS.items()
    )
    guides = "## App Guide\n\n" + "\n".join(
        f"- {link('almanac-guide-' + f['id'], f['title'])}: {f['what']}" for f in FEATURES
    )
    blocks = {"welcome": welcome, "companies": companies}
    if theses:
        blocks["theses"] = "## Your Theses\n\n" + thesis_lines(theses, link)
    blocks |= {"learn": learned, "guide": guides}
    if docs:
        blocks["development"] = "## Development\n\n" + "\n".join(
            f"- {link(i, title)}" for i, title in docs
        )
    return Note("Start Here", _properties("almanac-home-start", "Start Here", "home", "home"),
                blocks)  # fmt: skip
