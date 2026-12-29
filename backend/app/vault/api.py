"""Routes for the Obsidian vault panel in Settings, and the automatic sync."""

import json
import logging
import threading
from pathlib import Path
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from .. import db
from ..config import Config
from . import sync as vault
from .blocks import render
from .plan import plan
from .sync import VaultError

log = logging.getLogger("almanac")
SUGGESTED = "~/Almanac Vault"
SAMPLES = ("company", "learn", "guide", "development")


class Folder(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str = Field(max_length=1000)
    accept_cloud: bool = False


class Paused(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paused: bool


class Amounts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    include: bool


class Keep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    keep: Literal["yours", "almanac"]


def sync_soon(config: Config) -> threading.Thread | None:
    """Sync in the background, so starting and downloading never wait for the vault."""
    with db.session(config.db_path) as conn:
        found = vault.connected(conn)
    if found is None or found["paused"]:
        return None

    def work() -> None:
        try:
            vault.sync(config, plan)
        except VaultError as error:  # also saved, and shown in Settings
            log.warning("Vault sync stopped: %s", error)
        except Exception:
            log.exception("Vault sync failed")

    thread = threading.Thread(target=work, daemon=True, name="vault-sync")
    thread.start()
    return thread


def _open_link(root: str, path: str) -> str:
    return f"obsidian://open?path={quote(str(Path(root) / path), safe='')}"


def status(config: Config) -> dict:
    with db.session(config.db_path) as conn:
        found = vault.connected(conn)
        if found is None:
            return {"connected": False, "suggested": SUGGESTED}
        rows = [dict(r) for r in conn.execute(
            "SELECT id, type, path, status, problem, bytes, created_at, updated_at "
            "FROM vault_notes WHERE vault_id = ? ORDER BY updated_at DESC, path", (found["id"],),
        )]  # fmt: skip
        conflicts = [dict(r) for r in conn.execute(
            "SELECT c.id, c.block, c.yours, c.almanac, c.found_at, n.path FROM vault_conflicts c "
            "JOIN vault_notes n ON (n.vault_id, n.id) = (c.vault_id, c.note_id) "
            "WHERE c.vault_id = ? AND c.settled_at IS NULL ORDER BY c.id", (found["id"],),
        )]  # fmt: skip

    def short(row: dict) -> dict:
        return {"id": row["id"], "name": Path(row["path"]).stem, "type": row["type"],
                "problem": row["problem"], "updated_at": row["updated_at"],
                "url": _open_link(found["path"], row["path"])}  # fmt: skip

    written = [r for r in rows if r["status"] == "written"]
    home = next((r for r in written if r["type"] == "home"), None)
    return {
        "connected": True, "path": found["path"], "paused": bool(found["paused"]),
        "amounts": bool(found["amounts"]),
        "last_sync_at": found["last_sync_at"], "last_error": found["last_error"],
        "last_result": json.loads(found["last_result"]) if found["last_result"] else None,
        "notes": len(written), "bytes": sum(r["bytes"] for r in written),
        "recent": [short(r) for r in written[:5]],
        "deleted": [short(r) for r in rows if r["status"] == "deleted"],
        "held": [short(r) for r in rows if r["status"] == "held"],
        "conflicts": [{**c, "name": Path(c.pop("path")).stem} for c in conflicts],
        "home_url": _open_link(found["path"], home["path"]) if home else None,
    }  # fmt: skip


def preview(config: Config, given: str) -> dict:
    """What connecting would do. Makes no folder and writes no file."""
    found = vault.check_folder(config, given)
    if found["problem"]:
        return {**found, "folders": [], "samples": []}
    with db.session(config.db_path) as conn:
        specs = plan(conn, config)
        folders: dict[str, int] = {}
        for spec in specs:
            folders[spec.folder] = folders.get(spec.folder, 0) + 1
        where = {s.id: f"{s.folder}/{s.names[0]}" for s in specs}

        def link(note_id: str, label: str, heading: str = "", table: bool = False) -> str:
            return f"[[{label}]]" if note_id in where else label

        samples = []
        for kind in SAMPLES:
            if spec := next((s for s in specs if s.type == kind), None):
                samples.append({"path": f"{where[spec.id]}.md", "text": render(spec.build(link))})
    return {**found, "folders": [{"name": k, "notes": v} for k, v in sorted(folders.items())],
            "samples": samples}  # fmt: skip


def routes(config: Config) -> APIRouter:
    router = APIRouter(prefix="/api/vault")

    @router.get("")
    def get_status() -> dict:
        return status(config)

    @router.post("/preview")
    def see(folder: Folder) -> dict:
        return preview(config, folder.path)

    @router.post("/connect")
    def connect(folder: Folder) -> dict:
        vault.connect(config, folder.path, folder.accept_cloud)
        vault.sync(config, plan)
        return status(config)

    @router.post("/disconnect")
    def disconnect() -> dict:
        vault.disconnect(config)
        return status(config)

    @router.post("/sync")
    def sync_now() -> dict:
        with db.session(config.db_path) as conn:
            found = vault.connected(conn)
        if found and found["paused"]:
            raise VaultError("Syncing is paused. Resume it first.")
        vault.sync(config, plan)
        return status(config)

    @router.put("/paused")
    def pause(wanted: Paused) -> dict:
        vault.pause(config, wanted.paused)
        return status(config)

    @router.put("/amounts")
    def amounts(wanted: Amounts) -> dict:
        """Dollar amounts of journal entries. Off unless the user switches it on."""
        with db.session(config.db_path) as conn:
            conn.execute("UPDATE vaults SET amounts = ? WHERE connected = 1", (wanted.include,))
        sync_soon(config)
        return status(config)

    @router.post("/notes/{note_id}/recreate")
    def recreate(note_id: str) -> dict:
        vault.recreate(config, note_id)
        vault.sync(config, plan)
        return status(config)

    @router.post("/conflicts/{conflict_id}")
    def settle(conflict_id: int, choice: Keep) -> dict:
        vault.settle(config, plan, conflict_id, choice.keep)
        return status(config)

    return router
