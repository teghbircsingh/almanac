"""The safe writer. Every vault here is temporary; no test looks at a real one."""

import errno
import os
import random
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from app import db
from app.vault import sync as vault
from app.vault.blocks import BEGIN, Note, merge, render

DAY = "2026-12-27"


def note(facts="Sales were $5.", extra=None, link="", fresh="2026-01-01"):
    return Note(
        "Alpha", {"id": "almanac-a", "title": "Alpha", "created": DAY, "updated": DAY,
                  "data_freshness": fresh, "related": ["[[Beta|Beta]]"], "tags": ["company"]},
        {"summary": "## Summary\n\nA company.", "facts": f"## Facts\n\n{facts}{link}",
         **(extra or {})},
    )  # fmt: skip


def plan_of(*notes):
    def plan(conn, config):
        return [vault.Spec(n.properties["id"], "company", "1", "02 Companies", (n.heading,),
                           lambda link, n=n: n) for n in notes]  # fmt: skip

    return plan


@pytest.fixture
def root(config, tmp_path):
    db.migrate(config)
    # The test project is tmp_path itself, so the vault sits beside it.
    path = tmp_path.parent / f"{tmp_path.name} vault"
    vault.connect(config, str(path))
    return path


def run(config, *notes, **more):
    return vault.sync(config, plan_of(*(notes or [note()])), DAY, **more)


def rows(config, table):
    with db.session(config.db_path) as conn:
        return [dict(r) for r in conn.execute(f"SELECT * FROM {table}")]


def files(root):
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())


ALPHA = "02 Companies/Alpha.md"


# --- everyday use ---


def test_create_update_and_leave_alone(config, root):
    assert run(config)["created"] == 1
    first = (root / ALPHA).stat()
    assert run(config)["unchanged"] == 1
    assert (root / ALPHA).stat().st_mtime_ns == first.st_mtime_ns  # not even touched
    assert run(config, note("Sales were $6."))["updated"] == 1
    text = (root / ALPHA).read_text()
    assert "$6" in text and "$5" not in text
    assert files(root) == [vault.IDENTITY, ALPHA]


def test_personal_text_survives_100_random_rounds(config, root):
    dice = random.Random(7)
    run(config)
    path, mine = root / ALPHA, []
    for turn in range(100):
        text = path.read_text()
        words = f"my thought {turn} ☕ %% hidden %% {dice.choice(['# H', '- x', '```', '[[B]]'])}"
        spots = [text.index("# Alpha\n") + 8, len(text)]
        spots += [m.start() for m in BEGIN.finditer(text)]
        at = dice.choice(spots)
        path.write_text(f"{text[:at]}\n{words}\n{text[at:]}")
        mine.append(words)
        outside = _outside(path.read_text())
        run(config, note(f"Sales were ${dice.randint(1, 9)}.", fresh=f"2026-01-{turn % 28 + 1:02}"))
        after = path.read_text()
        assert _outside(after) == outside
        assert all(after.count(f"\n{w}\n") == 1 for w in mine)
    assert not rows(config, "vault_conflicts")
    assert files(root) == [vault.IDENTITY, ALPHA]


def _outside(text):
    """Everything below the properties that is not between our markers."""
    kept, inside = [], False
    for line in text.split("---\n", 2)[2].splitlines():
        if line.startswith("%% almanac:begin"):
            inside = True
        elif line.startswith("%% almanac:end"):
            inside = False
        elif not inside and not line.startswith("%% almanac:properties"):
            kept.append(line)
    return kept


# --- edits to generated text ---


def edit(root, old, new):
    path = root / ALPHA
    text = path.read_text()
    assert text.count(old) == 1
    path.write_text(text.replace(old, new))


def test_an_edited_section_is_kept_and_flagged(config, root):
    run(config)
    edit(root, "Sales were $5.", "I doubt this.")
    run(config, note("Sales were $6."))
    assert "I doubt this." in (root / ALPHA).read_text()
    [conflict] = rows(config, "vault_conflicts")
    assert "I doubt this." in conflict["yours"] and "$6" in conflict["almanac"]
    run(config, note("Sales were $7."))
    [conflict] = rows(config, "vault_conflicts")  # the same one, brought up to date
    assert "$7" in conflict["almanac"]


def test_settling_a_conflict_never_loses_the_edit(config, root):
    run(config)
    edit(root, "Sales were $5.", "I doubt this.")
    run(config)
    plan = plan_of(note("Sales were $6."))
    vault.settle(config, plan, 1, "almanac")
    text = (root / ALPHA).read_text()
    assert "Sales were $6." in text and "I doubt this." in text.split("## Kept from your edit")[1]
    edit(root, "Sales were $6.", "Still mine.")
    run(config, note("Sales were $6."))
    vault.settle(config, plan, 2, "yours")
    run(config, note("Sales were $8."))
    assert "Still mine." in (root / ALPHA).read_text()
    outcomes = [c["outcome"] for c in rows(config, "vault_conflicts")]
    assert outcomes == ["used_almanac", "kept_yours"]
    with pytest.raises(vault.VaultError, match="already settled"):
        vault.settle(config, plan, 2, "yours")


def test_undoing_an_edit_clears_the_conflict(config, root):
    run(config)
    edit(root, "Sales were $5.", "x")
    run(config)
    edit(root, "\nx\n", "\nSales were $5.\n")
    run(config)
    assert rows(config, "vault_conflicts")[0]["outcome"] == "went_away"


def test_links_changed_by_obsidian_are_not_edits():
    before = render(note(link=" See [[Folder/Beta|Beta]]."))
    renamed = before.replace("[[Folder/Beta|", "[[Beta Inc|").replace("[[Beta|", "[[Beta Inc|")
    after = merge(renamed, note("New.", link=" See [[Folder/Beta Inc|Beta]]."))
    assert not after.conflicts and "New. See [[Folder/Beta Inc|Beta]]" in after.text


def test_a_removed_section_stays_removed_and_a_new_one_is_added(config, root):
    run(config)
    path = root / ALPHA
    text = path.read_text()
    start = text.index("%% almanac:begin facts")
    end = text.index("%% almanac:end facts %%\n") + 24
    path.write_text(text[:start] + text[end:])
    run(config, note("Sales were $9.", {"risks": "## Risks\n\nMany."}))
    text = path.read_text()
    assert "$9" not in text and text.index("A company.") < text.index("Many.")
    assert text.index("Many.") < text.index("## My Personal Notes")


@pytest.mark.parametrize("damage", ["%% almanac:end facts %%\n", "almanac:begin summary"])
def test_damaged_markers(config, root, damage):
    run(config)
    replacement = "almanac:begin facts" if "begin" in damage else ""
    edit(root, damage, replacement)
    before = (root / ALPHA).read_bytes()
    result = run(config, note("Sales were $6."))
    assert (root / ALPHA).read_bytes() == before
    assert "markers are damaged" in result["problems"][0]


def test_properties_the_user_changes_stay(config, root):
    run(config)
    edit(root, "  - company\n", "  - company\n  - favorite\nrating: 5\n")
    edit(root, 'related:\n  - "[[Beta|Beta]]"\n', "related:\n  - '[[Beta|Beta]]'\n  - Mine\n")
    run(config, note("New.", fresh="2026-02-02"))
    text = (root / ALPHA).read_text()
    assert "  - favorite\nrating: 5\n" in text and "  - Mine\n" in text
    assert "data_freshness: 2026-02-02\n" in text


def test_text_that_looks_like_a_marker_cannot_break_a_note(config, root):
    evil = "x\n%% almanac:end facts %%\n%% almanac:begin summary 000000000000 %%"
    run(config, note(evil))
    assert run(config, note(evil))["unchanged"] == 1
    assert run(config, note("Fine."))["updated"] == 1
    assert "x\n" not in (root / ALPHA).read_text()


# --- moved, deleted, copied ---


def test_renamed_and_moved_notes_are_followed(config, root):
    run(config)
    (root / "My folder").mkdir()
    (root / ALPHA).rename(root / "My folder" / "Renamed.md")
    assert run(config, note("Sales were $6."))["updated"] == 1
    assert files(root) == [vault.IDENTITY, "My folder/Renamed.md"]


def test_a_deleted_note_returns_only_when_asked(config, root):
    run(config)
    (root / ALPHA).unlink()
    run(config)
    assert files(root) == [vault.IDENTITY]
    assert rows(config, "vault_notes")[0]["status"] == "deleted"
    vault.recreate(config, "almanac-a")
    assert run(config)["created"] == 1
    with pytest.raises(vault.VaultError):
        vault.recreate(config, "almanac-a")


def test_a_copy_is_left_alone(config, root):
    run(config)
    copy = root / "Copy.md"
    copy.write_bytes((root / ALPHA).read_bytes())
    run(config, note("Sales were $6."))
    assert "$5" in copy.read_text() and "$6" in (root / ALPHA).read_text()
    (root / ALPHA).rename(root / "Other.md")  # now nobody can say which is the original
    assert "Two copies" in run(config, note("Sales were $7."))["problems"][0]
    assert "$7" not in copy.read_text() + (root / "Other.md").read_text()


def test_a_users_file_with_the_same_name_is_never_replaced(config, root):
    (root / "02 Companies").mkdir()
    (root / "02 Companies/alpha.md").write_text("mine")
    run(config)
    assert (root / "02 Companies/alpha.md").read_text() == "mine"
    assert (root / "02 Companies/Alpha 2.md").exists()


def test_the_personal_folder_is_never_written(config, root):
    run(config)
    (root / "09 Personal").mkdir()
    (root / ALPHA).rename(root / "09 Personal/Alpha.md")
    run(config, note("Sales were $6."))
    assert "$5" in (root / "09 Personal/Alpha.md").read_text()


def test_a_link_out_of_the_vault_is_not_followed(config, root, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "02 Companies").symlink_to(outside)
    assert "outside the vault" in run(config)["problems"][0]
    assert not list(outside.iterdir())


# --- things going wrong ---


def test_missing_or_swapped_vault(config, root):
    run(config)
    moved = root.with_name(root.name + " moved")
    root.rename(moved)
    with pytest.raises(vault.VaultError, match="not at"):
        run(config)
    assert not root.exists()  # it is not quietly made again
    root.mkdir()
    with pytest.raises(vault.VaultError, match="not the vault"):
        run(config)
    assert rows(config, "vault_notes")[0]["status"] == "written"
    vault.connect(config, str(moved))  # its new place
    assert run(config)["unchanged"] == 1


def test_read_only_folder_and_note(config, root):
    run(config)
    (root / ALPHA).chmod(0o400)
    assert "could not be written" in run(config, note("New."))["problems"][0]
    (root / ALPHA).chmod(0o600)
    root.chmod(0o500)
    try:
        with pytest.raises(vault.VaultError, match="may not write"):
            run(config, note("New."))
    finally:
        root.chmod(0o700)
    assert "$5" in (root / ALPHA).read_text()


def test_full_disk(config, root, monkeypatch):
    run(config)
    before = (root / ALPHA).read_bytes()

    def full(_):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(vault.os, "fsync", full)
    with pytest.raises(vault.VaultError, match="disk is full"):
        run(config, note("New."))
    assert (root / ALPHA).read_bytes() == before and files(root) == [vault.IDENTITY, ALPHA]
    assert "full" in rows(config, "vaults")[0]["last_error"]


def test_a_note_being_edited_is_left_for_later(config, root, monkeypatch):
    run(config)
    real = vault._temporary

    def typing(target, content):
        with open(target, "a") as file:
            file.write("typed just now")
        return real(target, content)

    monkeypatch.setattr(vault, "_temporary", typing)
    assert "editing" in run(config, note("New."))["problems"][0]
    assert (root / ALPHA).read_text().endswith("typed just now")


def test_older_database_restored(config, root):
    run(config)
    saved = db.backup(config)
    run(config, note("Sales were $6."))
    db.restore(config, saved)
    assert run(config, note("Sales were $7."))["updated"] == 1
    assert not rows(config, "vault_conflicts")


def test_one_bad_note_does_not_stop_the_rest(config, root):
    def plan(conn, config):
        bad = vault.Spec("almanac-b", "company", "2", "02 Companies", ("Bad",), lambda link: 1 / 0)
        return [bad, *plan_of(note())(conn, config)]

    result = vault.sync(config, plan, DAY)
    assert result["created"] == 1 and "Bad" in result["problems"][0]


WORKER = """
import sys
from dataclasses import replace
from pathlib import Path
sys.path[:0] = [{backend!r}, {tests!r}]
from app.config import Config
from test_vault_sync import note, plan_of, vault
config = Config(Path({project!r}), Path({data!r}), Path({project!r}), min_free_bytes=0)
turn = {start}
print("ready", flush=True)
while True:
    turn += 1
    notes = []
    for i in range(8):
        n = note(f"Turn {{turn}}. " * 3000)
        notes.append(replace(n, heading=f"N{{i}}-{{turn % 40}}",
                             properties=n.properties | {{"id": f"almanac-{{i}}-{{turn % 40}}"}}))
    vault.sync(config, plan_of(*notes), "2026-12-27")
"""


def test_killed_while_writing(config, root):
    """Real kills, at random moments, while notes are being created and updated."""
    here, dice = Path(__file__).parent, random.Random(3)
    for start in range(0, 120, 10):
        code = WORKER.format(
            backend=str(here.parent), tests=str(here), start=start,
            project=str(config.project_root), data=str(config.data_dir),
        )  # fmt: skip
        process = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE)
        process.stdout.readline()
        time.sleep(dice.uniform(0.01, 0.15))
        assert process.poll() is None
        process.send_signal(signal.SIGKILL)
        process.communicate()
        ids = []
        for path in root.rglob("*.md"):
            text = path.read_text()
            ids.append(vault.read_id(text))
            assert text.endswith("## My Personal Notes\n\n")
            assert not merge(text, note()).problem and not merge(text, note()).conflicts
        assert len(ids) == len(set(ids)) and None not in ids
    assert len(ids) > 20
    run(config)
    assert not [f for f in files(root) if vault.TEMPORARY in f]
    assert not rows(config, "vault_conflicts")


@pytest.mark.parametrize("step", ["link", "replace"])
def test_stopped_at_each_step(config, root, monkeypatch, step):
    class Power(BaseException):
        pass

    if step == "replace":
        run(config)
    real = getattr(os, step)

    def then_stop(*args):
        real(*args)
        raise Power

    monkeypatch.setattr(vault.os, step, then_stop)
    with pytest.raises(Power):
        run(config, note("Sales were $6."))
    monkeypatch.undo()
    result = run(config, note("Sales were $7."))  # the file is newer than the database knows
    assert result["updated"] == 1 and files(root) == [vault.IDENTITY, ALPHA]
    assert not rows(config, "vault_conflicts")


# --- choosing a folder ---


def test_only_new_empty_folders_are_accepted(config, tmp_path, monkeypatch):
    db.migrate(config)
    home = tmp_path.parent / f"{tmp_path.name} home"
    for folder in ("old vault/.obsidian", "old vault/notes", "full", "empty", "Dropbox",
                   "Library/Mobile Documents/x", "Documents"):  # fmt: skip
        (home / folder).mkdir(parents=True)
    (home / "full/a.txt").write_text("mine")
    monkeypatch.setattr(Path, "home", lambda: home)

    def check(path):
        return vault.check_folder(config, str(path))

    for bad in ("", "relative", tmp_path / "v", config.data_dir, home / "old vault",
                home / "old vault/notes", home / "old vault/new", home / "full", home,
                home / "full/a.txt", home / "none/v"):  # fmt: skip
        assert check(bad)["problem"], bad
        with pytest.raises(vault.VaultError):
            vault.connect(config, str(bad), accept_cloud=True)
    assert (home / "full/a.txt").read_text() == "mine"
    assert check(home / "empty") == {"path": str((home / "empty").resolve()), "problem": None,
                                     "known": False, "cloud": None}  # fmt: skip
    for cloud in ("Dropbox/v", "Library/Mobile Documents/x/v", "Documents/v"):
        assert "leave this Mac" in check(home / cloud)["cloud"]
        with pytest.raises(vault.VaultError, match="Confirm"):
            vault.connect(config, str(home / cloud))
    vault.connect(config, str(home / "Dropbox/v"), accept_cloud=True)
    assert "another vault" in check(home / "Dropbox/v/deeper")["problem"]


def test_disconnecting_keeps_every_note(config, root):
    run(config)
    vault.disconnect(config)
    with pytest.raises(vault.VaultError, match="No vault"):
        run(config)
    assert (root / ALPHA).exists()
    vault.connect(config, str(root))
    assert run(config)["unchanged"] == 1
