"""Keeps the app inside its storage budget and protects free disk space."""

import os
import shutil
import sqlite3
from contextlib import closing
from dataclasses import asdict, dataclass
from pathlib import Path

from .config import Config


class StorageLimitError(RuntimeError):
    """A download was refused to protect disk space."""


@dataclass(frozen=True)
class StorageReport:
    app_bytes: int
    app_limit_bytes: int
    data_bytes: int
    free_bytes: int
    min_free_bytes: int
    downloads_allowed: bool
    message: str

    def as_dict(self) -> dict:
        return asdict(self)


def directory_size(root: Path) -> int:
    """Disk space used, without following links or failing on vanished files."""
    total = 0
    stack = [root]
    while stack:
        try:
            with os.scandir(stack.pop()) as entries:
                for entry in entries:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                        else:
                            total += entry.stat(follow_symlinks=False).st_blocks * 512
                    except OSError:
                        continue
        except OSError:
            continue
    return total


def vault_bytes(config: Config) -> int:
    """Notes sit outside the project, but count towards the same limit."""
    if not config.db_path.exists():
        return 0
    try:
        with closing(sqlite3.connect(config.db_path, timeout=2)) as conn:
            return conn.execute("SELECT coalesce(sum(bytes), 0) FROM vault_notes").fetchone()[0]
    except sqlite3.Error:
        return 0


def report(config: Config, incoming_bytes: int = 0) -> StorageReport:
    data = directory_size(config.data_dir)
    app = directory_size(config.project_root) + vault_bytes(config)
    if not config.data_dir.resolve().is_relative_to(config.project_root.resolve()):
        app += data
    free = shutil.disk_usage(config.data_dir).free
    if free - incoming_bytes < config.min_free_bytes:
        allowed, message = False, "Downloads are paused because your Mac is low on free space."
    elif app + incoming_bytes > config.app_limit_bytes:
        allowed, message = False, "Downloads are paused because Almanac reached its storage limit."
    else:
        allowed, message = True, "Storage is healthy."
    return StorageReport(
        app, config.app_limit_bytes, data, free, config.min_free_bytes, allowed, message
    )


def require_space(config: Config, incoming_bytes: int = 0) -> None:
    """Every downloader must call this first."""
    result = report(config, incoming_bytes)
    if not result.downloads_allowed:
        raise StorageLimitError(result.message)
