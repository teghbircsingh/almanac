"""Keeps the vault up to date. The only code that writes to it.

Rules: write only inside the connected folder, never delete a note, never overwrite a file that is
not ours, and replace files in one step so that a crash leaves the old version or the new one.
"""

import errno
import json
import logging
import os
import re
import secrets
import shutil
import sqlite3
import threading
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from .. import db
from ..config import Config
from .blocks import Note, merge, read_id, render

IDENTITY = ".almanac-vault.json"
TEMPORARY = ".almanac-writing-"
PERSONAL_FOLDER = "09 Personal"
BUDGET_BYTES = 100 * 1024**2
SPARE_BYTES = 50 * 1024**2  # notes are tiny, but a full disk harms the whole Mac
TEMPLATES = "1"
_one_at_a_time = threading.Lock()
log = logging.getLogger("almanac")

Link = Callable[..., str]


class VaultError(RuntimeError):
    """The vault cannot be used; the message is safe to show to the user."""


class Busy(Exception):
    """The note changed while we were working on it. The next sync will try again."""


@dataclass(frozen=True)
class Spec:
    """A note that should exist. `build` gets a function that makes links to other notes."""

    id: str
    type: str
    record: str
    folder: str
    names: tuple[str, ...]  # the first free one is used
    build: Callable[[Link], Note]


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


# --- choosing a folder ---


def _in_cloud(path: Path) -> str | None:
    home, text = Path.home(), str(path).lower()
    icloud = home / "Library" / "Mobile Documents"
    if path.is_relative_to(icloud):
        return "This folder is in iCloud Drive, so your notes would leave this Mac."
    for name, words in {"Dropbox": "dropbox", "OneDrive": "onedrive",
                        "Google Drive": "google ?drive|googledrive"}.items():  # fmt: skip
        if re.search(words, text):
            return f"This folder looks like it is in {name}, so your notes would leave this Mac."
    if path.is_relative_to(home / "Library" / "CloudStorage"):
        return "This folder belongs to a cloud storage app, so your notes would leave this Mac."
    if any(path.is_relative_to(home / x) for x in ("Desktop", "Documents")):
        return ("iCloud can copy your Desktop and Documents folders. If that is switched on, your "
                "notes would leave this Mac.")  # fmt: skip
    return None


def _identity(root: Path) -> str | None:
    try:
        key = json.loads((root / IDENTITY).read_text())["key"]
        return key if isinstance(key, str) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def check_folder(config: Config, given: str) -> dict:
    """Look, without changing anything. Only a new, empty folder or an Almanac vault is accepted."""
    typed = Path(given.strip()).expanduser()

    def answer(problem: str | None, path: Path = typed, known: bool = False) -> dict:
        return {"path": str(path), "problem": problem, "known": known,
                "cloud": _in_cloud(path) if problem is None else None}  # fmt: skip

    if not given.strip() or not typed.is_absolute():
        return answer("Enter the full path of a folder, such as ~/Almanac Vault.")
    try:
        path = typed.resolve()
        project = config.project_root.resolve()
        if path.is_relative_to(project) or path.is_relative_to(config.data_dir.resolve()):
            return answer("Choose a folder outside the Almanac project.", path)
        for parent in path.parents:
            if (parent / ".obsidian").exists() or (parent / IDENTITY).exists():
                return answer("That is inside another vault. Choose a separate folder.", path)
        if not path.exists():
            if not path.parent.is_dir():
                return answer(f"The folder {path.parent} does not exist.", path)
            writable = os.access(path.parent, os.W_OK)
            return answer(None if writable else "Almanac may not create a folder there.", path)
        if not path.is_dir():
            return answer("That is a file, not a folder.", path)
        if not os.access(path, os.W_OK | os.X_OK):
            return answer("Almanac may not write in that folder.", path)
        if _identity(path):
            return answer(None, path, known=True)
        if any(x.name != ".DS_Store" for x in path.iterdir()):
            return answer("That folder is not empty. Almanac only uses a new, empty folder, so "
                          "your existing notes and vaults stay untouched.", path)  # fmt: skip
        return answer(None, path)
    except OSError:
        return answer("Almanac may not read that folder.")


def connect(config: Config, given: str, accept_cloud: bool = False) -> None:
    found = check_folder(config, given)
    if found["problem"]:
        raise VaultError(found["problem"])
    if found["cloud"] and not accept_cloud:
        raise VaultError(f"{found['cloud']} Confirm that you accept this first.")
    root = Path(found["path"])
    with _one_at_a_time, db.session(config.db_path) as conn:
        try:
            root.mkdir(exist_ok=True)
            key = _identity(root)
            if key is None:
                key = secrets.token_hex(8)
                note = "Almanac uses this file to recognize its vault. Please leave it here."
                _write_new(root / IDENTITY, json.dumps({"key": key, "about": note}).encode())
        except OSError as error:
            raise _explain(error) from error
        conn.execute("UPDATE vaults SET connected = 0")
        conn.execute(
            "INSERT INTO vaults (key, path) VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET "
            "path = excluded.path, connected = 1, paused = 0, last_error = NULL",
            (key, str(root)),
        )


def disconnect(config: Config) -> None:
    """Stop writing. Every note stays where it is."""
    with _one_at_a_time, db.session(config.db_path) as conn:
        conn.execute("UPDATE vaults SET connected = 0")


def connected(conn: sqlite3.Connection) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM vaults WHERE connected = 1").fetchone()


def pause(config: Config, paused: bool) -> None:
    with db.session(config.db_path) as conn:
        conn.execute("UPDATE vaults SET paused = ? WHERE connected = 1", (int(paused),))


# --- files ---


def _explain(error: OSError) -> VaultError:
    if error.errno in (errno.ENOSPC, errno.EDQUOT):
        return VaultError("The disk is full. Your notes are unchanged. Free some space, then sync.")
    if error.errno in (errno.EACCES, errno.EPERM, errno.EROFS):
        return VaultError("Almanac may not write in the vault folder. Your notes are unchanged.")
    return VaultError(f"The vault could not be used: {error.strerror}.")


def _temporary(target: Path, content: bytes) -> Path:
    """The full text in a hidden file beside the target, safely on disk."""
    path = target.parent / f"{TEMPORARY}{secrets.token_hex(6)}"
    try:
        with open(path, "xb") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return path


def _write_new(target: Path, content: bytes) -> None:
    """Appears complete or not at all, and never replaces a file that is already there."""
    temporary = _temporary(target, content)
    try:
        try:
            os.link(temporary, target)
        except OSError as error:
            if error.errno not in (errno.ENOTSUP, errno.EPERM):
                raise
            if target.exists():  # a disk without hard links, such as exFAT
                raise FileExistsError(errno.EEXIST, "exists", str(target)) from error
            os.rename(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def _read(path: Path) -> tuple[bytes, tuple[int, int]]:
    with open(path, "rb") as file:
        seen = os.fstat(file.fileno())
        return file.read(), (seen.st_mtime_ns, seen.st_size)


def _replace(target: Path, content: bytes, seen: tuple[int, int]) -> None:
    if not os.access(target, os.W_OK):  # a locked note is the user's wish
        raise PermissionError(errno.EACCES, "read only", str(target))
    temporary = _temporary(target, content)
    try:
        shutil.copymode(target, temporary)
        latest = target.stat()
        if (latest.st_mtime_ns, latest.st_size) != seen:
            raise Busy
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def _scan(root: Path) -> dict[str, list[str]]:
    """Where every Almanac note is now, by its permanent id. Also clears our unfinished files."""
    found: dict[str, list[str]] = {}
    for folder, folders, files in os.walk(root, followlinks=False, onerror=_stop):
        folders[:] = [f for f in folders if not f.startswith(".")]
        for name in files:
            path = Path(folder) / name
            if name.startswith(TEMPORARY):
                path.unlink(missing_ok=True)
            elif name.endswith(".md") and not path.is_symlink():
                try:
                    with open(path, encoding="utf-8", newline="") as file:
                        key = read_id(file.read(64 * 1024))
                except (OSError, UnicodeDecodeError):
                    continue
                if key and key.startswith("almanac-"):
                    found.setdefault(key, []).append(str(path.relative_to(root)))
    return found


def _stop(error: OSError) -> None:
    raise error


# --- syncing ---


def _open(conn: sqlite3.Connection) -> tuple[sqlite3.Row, Path]:
    vault = connected(conn)
    if vault is None:
        raise VaultError("No vault is connected.")
    root = Path(vault["path"])
    if not root.is_dir():
        raise VaultError(f"The vault is not at {root}. If you moved it, connect it at its new "
                         "place. Nothing was changed.")  # fmt: skip
    if _identity(root) != vault["key"]:
        raise VaultError(f"The folder at {root} is not the vault you connected. Nothing was "
                         "changed.")  # fmt: skip
    if not os.access(root, os.W_OK | os.X_OK):
        raise VaultError("Almanac may not write in the vault folder. Your notes are unchanged.")
    return vault, root


class _Run:
    def __init__(self, conn: sqlite3.Connection, vault: sqlite3.Row, root: Path, specs: list[Spec]):
        self.conn, self.vault, self.root, self.specs = conn, vault["id"], root, specs
        self.found = _scan(root)
        self.rows = {r["id"]: r for r in conn.execute(
            "SELECT * FROM vault_notes WHERE vault_id = ?", (self.vault,))}  # fmt: skip
        self.result = {"created": 0, "updated": 0, "unchanged": 0, "problems": []}
        self.where: dict[str, str] = {}  # id -> path, for notes that exist or are about to
        self.twice: set[str] = set()
        self._locate()

    def _locate(self) -> None:
        taken = {p.lower() for paths in self.found.values() for p in paths}
        for spec in self.specs:
            paths, row = self.found.get(spec.id, []), self.rows.get(spec.id)
            if len(paths) > 1 and (row is None or row["path"] not in paths):
                self.twice.add(spec.id)
                self.where[spec.id] = sorted(paths)[0]
            elif paths:
                last = row["path"] if row else None
                self.where[spec.id] = last if last in paths else paths[0]
            elif row is None:
                options = [*spec.names, *(f"{spec.names[-1]} {n}" for n in range(2, 100))]
                path = next(p for n in options if (p := f"{spec.folder}/{n}.md").lower()
                            not in taken and not os.path.lexists(self.root / p))  # fmt: skip
                taken.add(path.lower())
                self.where[spec.id] = path

    def link(self, note_id: str, label: str, heading: str = "", table: bool = False) -> str:
        """A link when the note exists, otherwise just the words."""
        label = re.sub(r"[\[\]|\n]", " ", label)
        if (path := self.where.get(note_id)) is None:
            return label
        part = f"#{heading}" if heading else ""
        return f"[[{path.removesuffix('.md')}{part}{chr(92) if table else ''}|{label}]]"

    def one(self, spec: Spec, today: str, take_ours: str | None = None) -> None:
        path, row = self.where.get(spec.id), self.rows.get(spec.id)
        if path is None:  # it was written once and is gone
            self._save(spec, row["path"], "deleted", None, row["bytes"])
            return
        if spec.id in self.twice:
            self._hold(spec, path, "Two copies of this note have the same id, so Almanac changed "
                                   "neither. Remove the id property from one.")  # fmt: skip
            return
        if Path(path).parts[0] == PERSONAL_FOLDER:
            self._hold(spec, path, f"It is in {PERSONAL_FOLDER}, where Almanac never writes.")
            return
        target = self.root / path
        if not target.parent.resolve().is_relative_to(self.root.resolve()):
            self._hold(spec, path, "Its folder leads outside the vault.")
            return
        note = spec.build(self.link)
        if spec.id not in self.found:
            content = render(note).encode()
            target.parent.mkdir(exist_ok=True)
            _write_new(target, content)
            self._save(spec, path, "written", None, len(content))
            self._remember(spec, note)
            self.result["created"] += 1
            return
        raw, seen = _read(target)
        blocks = list(self.conn.execute(
            "SELECT block, owner FROM vault_blocks WHERE vault_id = ? AND note_id = ?",
            (self.vault, spec.id)))  # fmt: skip
        merged = merge(
            raw.decode("utf-8"), note, {b["block"] for b in blocks},
            {b["block"] for b in blocks if b["owner"] == "user"},
            (take_ours, today) if take_ours else None,
        )  # fmt: skip
        if merged.problem:
            self._hold(spec, path, merged.problem)
            return
        content = merged.text.encode()
        changed = content != raw
        if changed:
            _replace(target, content, seen)
        self.result["updated" if changed else "unchanged"] += 1
        self._save(spec, path, "written", None, len(content), changed)
        self._remember(spec, note)
        self._conflicts(spec, merged.conflicts)

    def _save(self, spec, path, status, problem, size, changed=True) -> None:
        moment = now()
        self.conn.execute(
            "INSERT INTO vault_notes (vault_id, id, type, record, path, status, problem, bytes, "
            "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT (vault_id, id) DO UPDATE SET path = excluded.path, "
            "status = excluded.status, problem = excluded.problem, bytes = excluded.bytes, "
            "updated_at = CASE WHEN ? THEN excluded.updated_at ELSE updated_at END",
            (self.vault, spec.id, spec.type, spec.record, path, status, problem, size, moment,
             moment, changed and status == "written"),
        )  # fmt: skip

    def _hold(self, spec: Spec, path: str, problem: str) -> None:
        row = self.rows.get(spec.id)
        self._save(spec, path, "held", problem, row["bytes"] if row else 0)
        self.result["problems"].append(f"{Path(path).stem}: {problem}")

    def _remember(self, spec: Spec, note: Note) -> None:
        self.conn.executemany(
            "INSERT INTO vault_blocks (vault_id, note_id, block, template) VALUES (?, ?, ?, ?) "
            "ON CONFLICT DO UPDATE SET template = excluded.template",
            [(self.vault, spec.id, b, TEMPLATES) for b in note.blocks],
        )

    def _conflicts(self, spec: Spec, conflicts: list) -> None:
        names = [c.block for c in conflicts]
        self.conn.execute(
            "UPDATE vault_conflicts SET settled_at = ?, outcome = 'went_away' "
            "WHERE vault_id = ? AND note_id = ? AND settled_at IS NULL "
            f"AND block NOT IN ({', '.join('?' * len(names))})",
            (now(), self.vault, spec.id, *names),
        )
        self.conn.executemany(
            "INSERT INTO vault_conflicts (vault_id, note_id, block, yours, almanac) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT (vault_id, note_id, block) "
            "WHERE settled_at IS NULL "
            "DO UPDATE SET yours = excluded.yours, almanac = excluded.almanac",
            [(self.vault, spec.id, c.block, c.yours, c.almanac) for c in conflicts],
        )


def sync(
    config: Config,
    plan: Callable[[sqlite3.Connection, Config], list[Spec]],
    today: str | None = None,
    take_ours: tuple[str, str] | None = None,
) -> dict:
    """Write what is missing or out of date. One note's problem does not stop the others."""
    today = today or date.today().isoformat()
    with _one_at_a_time, closing(db.connect(config.db_path)) as conn:
        try:
            vault, root = _open(conn)
            used = conn.execute(
                "SELECT coalesce(sum(bytes), 0) FROM vault_notes WHERE vault_id = ?", (vault["id"],)
            ).fetchone()[0]
            if used > BUDGET_BYTES:
                raise VaultError("The notes reached their 100 MB limit, so nothing was written.")
            if shutil.disk_usage(root).free < SPARE_BYTES:
                raise OSError(errno.ENOSPC, "full")
            run = _Run(conn, vault, root, plan(conn, config))
            for spec in run.specs:
                try:
                    with conn:  # each note is saved on its own, so a crash loses at most one
                        ours = take_ours[1] if take_ours and take_ours[0] == spec.id else None
                        run.one(spec, today, ours)
                except Busy:
                    run.result["problems"].append(
                        f"{spec.names[0]}: you were editing it. Almanac will try again later."
                    )
                except OSError as error:
                    if error.errno in (errno.ENOSPC, errno.EDQUOT, errno.EROFS):
                        raise
                    run.result["problems"].append(f"{spec.names[0]}: it could not be written.")
                except sqlite3.Error:
                    raise
                except Exception:
                    log.exception("Note %s failed", spec.id)
                    run.result["problems"].append(f"{spec.names[0]}: Almanac could not make it.")
        except (OSError, VaultError) as error:
            problem = error if isinstance(error, VaultError) else _explain(error)
            with conn:
                conn.execute(
                    "UPDATE vaults SET last_error = ? WHERE connected = 1", (str(problem),)
                )
            raise problem from error
        with conn:
            conn.execute(
                "UPDATE vaults SET last_sync_at = ?, last_result = ?, last_error = NULL "
                "WHERE id = ?", (now(), json.dumps(run.result), run.vault),
            )  # fmt: skip
        return run.result


def recreate(config: Config, note_id: str) -> None:
    """Forget that a deleted note was ever written, so the next sync makes it again."""
    with _one_at_a_time, db.session(config.db_path) as conn:
        vault = connected(conn)
        found = vault and conn.execute(
            "SELECT 1 FROM vault_notes WHERE vault_id = ? AND id = ? AND status = 'deleted'",
            (vault["id"], note_id)).fetchone()  # fmt: skip
        if not found:
            raise VaultError("That note is not marked as deleted.")
        for table in ("vault_conflicts", "vault_blocks"):
            conn.execute(
                f"DELETE FROM {table} WHERE vault_id = ? AND note_id = ?", (vault["id"], note_id)
            )
        conn.execute(
            "DELETE FROM vault_notes WHERE vault_id = ? AND id = ?", (vault["id"], note_id)
        )


def settle(config: Config, plan: Callable, conflict_id: int, keep: str) -> None:
    """Keep the user's section for good, or go back to ours and move the edit to the note's end."""
    with db.session(config.db_path) as conn:
        vault = connected(conn)
        row = vault and conn.execute(
            "SELECT * FROM vault_conflicts WHERE id = ? AND vault_id = ? AND settled_at IS NULL",
            (conflict_id, vault["id"])).fetchone()  # fmt: skip
        if not row:
            raise VaultError("That conflict is already settled.")
        if keep == "yours":
            conn.execute(
                "UPDATE vault_blocks SET owner = 'user' "
                "WHERE vault_id = ? AND note_id = ? AND block = ?",
                (vault["id"], row["note_id"], row["block"]),
            )
    if keep == "almanac":
        sync(config, plan, take_ours=(row["note_id"], row["block"]))
        with db.session(config.db_path) as conn:
            still = conn.execute(
                "SELECT settled_at FROM vault_conflicts WHERE id = ?", (conflict_id,)
            ).fetchone()
            if still["settled_at"] is None:
                raise VaultError("The note was in use. Close it in Obsidian, then try again.")
    with db.session(config.db_path) as conn:
        conn.execute(
            "UPDATE vault_conflicts SET settled_at = coalesce(settled_at, ?), outcome = ? "
            "WHERE id = ?",
            (now(), "kept_yours" if keep == "yours" else "used_almanac", conflict_id),
        )
