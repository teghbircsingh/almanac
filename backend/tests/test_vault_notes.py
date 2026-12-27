"""What the notes say: right figures, valid properties, working links, nothing private."""

import json
import re
from pathlib import Path

import pytest
import yaml
from test_twelve_companies import COMPANIES

from app import connections, db, outlook
from app.explain import ENTRIES
from app.research import money
from app.vault import sync as vault
from app.vault.blocks import split_properties
from app.vault.guide import FEATURES
from app.vault.plan import plan

ROOT = Path(__file__).parents[2]
FOLDERS = {"00 Home", "02 Companies", "06 Learn", "07 App Guide", "08 Development"}


def load_twelve(conn):
    connections.sync(conn)
    for number, company in enumerate(COMPANIES, 1):
        conn.execute("INSERT INTO companies (id, cik, name, industry) VALUES (?, ?, ?, ?)",
                     (number, 1000 + number, company["company"], "Made: a | b"))  # fmt: skip
        for taxonomy, tag, unit, start, end, value, form, filed in company["facts"]:
            conn.execute("INSERT OR IGNORE INTO concepts (taxonomy, tag, unit) VALUES (?, ?, ?)",
                         (taxonomy, tag, unit))  # fmt: skip
            accession = f"{number}-{filed}{form}"
            conn.execute(
                "INSERT OR IGNORE INTO filings (company_id, accession, form, filed_on, url) "
                "VALUES (?, ?, ?, ?, 'https://www.sec.gov/x')", (number, accession, form, filed),
            )  # fmt: skip
            conn.execute(
                "INSERT OR IGNORE INTO facts SELECT ?, c.id, ?, ?, f.id, ? FROM concepts c, "
                "filings f WHERE (taxonomy, tag, unit) = (?, ?, ?) AND accession = ?",
                (number, start, end, value, taxonomy, tag, unit, accession),
            )


@pytest.fixture
def root(config, tmp_path):
    (tmp_path / "docs").symlink_to(ROOT / "docs")
    db.migrate(config)
    with db.session(config.db_path) as conn:
        load_twelve(conn)
        conn.execute("INSERT INTO settings (key, value) VALUES ('sec_contact_email', "
                     "'private@example.com'), ('display_name', 'Zebediah')")  # fmt: skip
    path = tmp_path.parent / f"{tmp_path.name} vault"
    vault.connect(config, str(path))
    result = vault.sync(config, plan)
    assert result["problems"] == []
    return path


def notes(root):
    return {p.relative_to(root).as_posix(): p.read_text() for p in root.rglob("*.md")}


def test_twelve_profiles_match_the_printed_reports(config, root):
    found = [t for p, t in notes(root).items() if p.startswith("02 Companies/")]
    assert len(found) == 12
    names = {"revenue": "Revenue", "net_income": "Net income", "operating_income":
             "Operating income", "cash": "Cash and equivalents"}  # fmt: skip
    checked = 0
    for number, company in enumerate(COMPANIES, 1):
        [text] = [t for t in found if f"id: almanac-company-{1000 + number}\n" in t]
        for line, name in names.items():
            if line in company["printed"]:
                wanted = money(company["printed"][line], company["currency"]).replace("$", "\\$")
                [row] = [r for r in text.splitlines() if f"\\|{name}]] |" in r]
                assert f"| {wanted} |" in row or f"| {wanted} (calculated) |" in row
                assert re.search(r"filed \d{4}-\d\d-\d\d\]\(https://", row)
                checked += 1
    assert checked > 35
    assert vault.sync(config, plan)["unchanged"] == len(notes(root))


def test_a_new_filing_updates_the_note(config, root):
    with db.session(config.db_path) as conn:
        conn.execute("UPDATE companies SET industry = 'Something new' WHERE id = 1")
    assert vault.sync(config, plan)["updated"] == 1


def test_company_notes_hold_the_outlook_and_its_past_results(root):
    text = next(t for p, t in notes(root).items() if p.startswith("02 Companies/"))
    assert "## Current Research Outlook" in text and "Not proven." in text
    assert "The short-term rating predicted nothing" in text
    for row in outlook.TESTED["long"] + outlook.TESTED["short"]:
        assert f"{row['count']:,}" in text
    assert "+19.6 points, ahead 4 of 7 times" in text
    assert "(this company now)" in text


def test_properties_are_valid_and_flat(root):
    ids = []
    for path, text in notes(root).items():
        front = text.split("---\n")[1]
        found = yaml.safe_load(front)  # an independent reader
        ids.append(found["id"])
        assert list(found) == list(split_properties(front)), path
        for value in found.values():
            assert not isinstance(value, dict)
            assert not isinstance(value, list) or all(isinstance(x, str) for x in value)
        assert {"title", "note_type", "created", "updated", "generated_by", "tags"} <= set(found)
        assert found["generated_by"] == "template"
    assert len(ids) == len(set(ids))


def _headings(text):
    return {" ".join(re.sub(r"[#|^:%\[\]\\]", " ", h).split())
            for h in re.findall(r"^#+ (.+)$", text, re.M)}  # fmt: skip


def test_every_link_leads_somewhere(root):
    all_notes = notes(root)
    count = 0
    for path, text in all_notes.items():
        text = re.sub(r"^```.*?^```|`[^`\n]+`", "", text, flags=re.M | re.S)
        for target in re.findall(r"\[\[([^\]]+)\]\]", text):
            where, _, heading = target.split("|")[0].rstrip("\\").partition("#")
            assert f"{where}.md" in all_notes, (path, target)
            assert not heading or heading in _headings(all_notes[f"{where}.md"]), (path, target)
            count += 1
        for target in re.findall(r"\]\(([^)]+)\)", text):
            assert target.startswith(("https://", "http://127.0.0.1:8765")), (path, target)
    assert count > 300


def test_links_follow_a_renamed_note(config, root):
    with db.session(config.db_path) as conn:
        a, b = conn.execute("SELECT id FROM entities WHERE key IN ('nvda', 'amd')").fetchall()
        ciks = [r[0] for r in conn.execute("SELECT cik FROM companies ORDER BY id LIMIT 2")]
        for (entity,), cik in zip((a, b), ciks, strict=True):
            conn.execute("UPDATE entities SET cik = ? WHERE id = ?", (cik, entity))
    vault.sync(config, plan)
    linked = [p for p, t in notes(root).items() if re.search(r"^  - .\[\[02 Comp", t, re.M)]
    assert len(linked) == 2
    (root / linked[0]).rename(root / "Renamed.md")
    vault.sync(config, plan)
    assert '  - "[[Renamed|' in (root / linked[1]).read_text().split("---\n")[1]
    test_every_link_leads_somewhere(root)


def test_markdown_shape(root):
    for path, text in notes(root).items():
        assert text.count("\n```") % 2 == 0, path
        assert "\n\n\n\n" not in text and "None |" not in text.replace("| None |", ""), path
        assert text.endswith("## My Personal Notes\n\n")
        rows = [x.removeprefix("> ") for x in text.splitlines()]
        for above, line in zip(rows, rows[1:], strict=False):
            if re.fullmatch(r"\|( ?-+ ?\|)+", line):
                columns = len(re.findall(r"(?<!\\)\|", line))
            if above.startswith("|") and line.startswith("|"):
                assert len(re.findall(r"(?<!\\)\|", line)) == columns, (path, line)
        assert Path(path).parts[0] in FOLDERS
        assert not re.search(r"[#|^:%\[\]\\]", path)


def test_nothing_private_reaches_a_note(config, root):
    with db.session(config.db_path) as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        private = {
            "portfolios", "transactions", "portfolio_imports", "own_prices",
            "watchlist", "settings",
        }  # fmt: skip
        assert private <= tables
        asked = []
        conn.set_trace_callback(asked.append)
        for spec in plan(conn, config):
            spec.build(lambda note_id, label, *_, **__: label)
        conn.set_trace_callback(None)
    assert len(asked) > 100
    for query in asked:
        assert not any(re.search(rf"\b{name}\b", query) for name in private), query
    everything = "\n".join(notes(root).values())
    assert "private@example.com" not in everything and "Zebediah" not in everything
    source = "".join(p.read_text() for p in (ROOT / "backend/app/vault").glob("*.py"))
    assert "import keychain" not in source


def test_every_explanation_and_feature_has_its_place(root):
    learned = "".join(t for p, t in notes(root).items() if p.startswith("06 Learn/"))
    for entry in ENTRIES:
        assert f"\n## {entry.title}\n" in learned
    known = {e.id for e in ENTRIES}
    for feature in FEATURES:
        assert (root / "07 App Guide" / f"{feature['title']}.md").exists()
        assert set(feature["learn"]) <= known
        for code in re.findall(r"`(backend/[^`]+)`", feature["code"]):
            assert (ROOT / code).exists(), code


def test_development_notes_are_faithful_copies(root):
    docs = list((ROOT / "docs").glob("*.md"))
    copies = [t for p, t in notes(root).items() if p.startswith("08 Development/")]
    assert len(copies) == len(docs)
    [text] = [t for t in copies if "id: almanac-doc-issues\n" in t]
    original = (ROOT / "docs/ISSUES.md").read_text()
    assert original.splitlines()[-1] in text


# --- the panel ---


def test_vault_routes(client, config, tmp_path):
    folder = str(tmp_path.parent / f"{tmp_path.name} panel")
    assert client.get("/api/vault").json()["connected"] is False
    seen = client.post("/api/vault/preview", json={"path": folder}).json()
    assert seen["problem"] is None and not Path(folder).exists()
    assert "## My Personal Notes" in seen["samples"][0]["text"]
    status = client.post("/api/vault/connect", json={"path": folder}).json()
    assert status["connected"] and status["notes"] == len(notes(Path(folder)))
    assert status["home_url"].startswith("obsidian://open?path=%2F")
    assert status["last_result"]["created"] == status["notes"]
    assert client.get("/api/status").status_code == 200

    path = Path(folder) / "06 Learn/Key ratios.md"
    path.write_text(path.read_text().replace("## Gross margin\n", "## Gross margin!\n"))
    [conflict] = client.post("/api/vault/sync").json()["conflicts"]
    assert conflict["name"] == "Key ratios" and conflict["block"] == "gross-margin"
    settled = client.post(f"/api/vault/conflicts/{conflict['id']}", json={"keep": "almanac"})
    assert settled.json()["conflicts"] == [] and "## Gross margin!" in path.read_text()

    path.unlink()
    [gone] = client.post("/api/vault/sync").json()["deleted"]
    assert client.post(f"/api/vault/notes/{gone['id']}/recreate").json()["deleted"] == []
    assert path.exists()

    assert client.put("/api/vault/paused", json={"paused": True}).json()["paused"]
    assert client.post("/api/vault/sync").status_code == 409
    assert client.post("/api/vault/disconnect").json()["connected"] is False
    assert path.exists()
    refused = client.post("/api/vault/connect", json={"path": str(config.data_dir)})
    assert refused.status_code == 409 and "outside" in refused.json()["detail"]


def test_it_syncs_by_itself_unless_paused(config, root):
    from app.vault.api import sync_soon

    note = root / "00 Home/Start Here.md"
    note.write_text(note.read_text().replace("## Learn\n", "## Learn?\n"))
    sync_soon(config).join(30)
    with db.session(config.db_path) as conn:
        assert conn.execute("SELECT count(*) FROM vault_conflicts").fetchone()[0] == 1
        assert json.loads(vault.connected(conn)["last_result"])["unchanged"] > 20
    vault.pause(config, True)
    assert sync_soon(config) is None


def test_notes_count_towards_the_storage_limit(config, root):
    from app import storage

    assert storage.vault_bytes(config) == sum(p.stat().st_size for p in root.rglob("*.md"))
