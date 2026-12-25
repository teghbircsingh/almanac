"""SQLite access: connections, migrations, backup and restore."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path

from .config import Config

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


class DatabaseError(RuntimeError):
    """The database is unusable; the message is safe to show to the user."""


def connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def session(path: Path) -> Iterator[sqlite3.Connection]:
    """Commit on success, roll back on error, always close."""
    with closing(connect(path)) as conn, conn:
        yield conn


def schema_version(conn: sqlite3.Connection) -> int:
    return conn.execute("PRAGMA user_version").fetchone()[0]


def available_migrations(directory: Path = MIGRATIONS_DIR) -> list[tuple[int, Path]]:
    found = sorted((int(p.name.split("_")[0]), p) for p in directory.glob("*.sql"))
    if [n for n, _ in found] != list(range(1, len(found) + 1)):
        raise DatabaseError("Migration files must be numbered 1, 2, 3… with no gaps.")
    return found


def migrate(config: Config, directory: Path = MIGRATIONS_DIR) -> int:
    """Apply missing migrations. Each one either fully applies or changes nothing."""
    config.ensure_dirs()
    migrations = available_migrations(directory)
    with closing(connect(config.db_path)) as conn:
        config.db_path.chmod(0o600)
        current = schema_version(conn)
        if current > len(migrations):
            raise DatabaseError(
                f"This database (version {current}) was made by a newer copy of Almanac."
            )
        pending = migrations[current:]
        if pending and current > 0:
            backup(config, reason="pre-migration")
        for number, path in pending:
            try:
                finish = f"PRAGMA user_version = {number};\nCOMMIT;"
                conn.executescript(f"BEGIN IMMEDIATE;\n{path.read_text()}\n{finish}")
            except sqlite3.Error as error:
                if conn.in_transaction:
                    conn.rollback()
                raise DatabaseError(f"Migration {path.name} failed: {error}") from error
        return schema_version(conn)


def check_integrity(path: Path) -> bool:
    """True when the file is a healthy SQLite database."""
    try:
        with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)) as conn:
            return conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    except sqlite3.Error:
        return False


def _copy(source: Path, target: Path) -> None:
    with closing(sqlite3.connect(source)) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst)
        # A single self-contained file: no side files needed to restore it.
        dst.execute("PRAGMA journal_mode = DELETE")
    target.chmod(0o600)


def list_backups(config: Config) -> list[Path]:
    """Newest first."""
    return sorted(config.backup_dir.glob("almanac-*.db"), reverse=True)


def backup(config: Config, reason: str = "manual") -> Path:
    """Write a verified backup, then drop the oldest beyond the retention limit."""
    config.ensure_dirs()
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    final = config.backup_dir / f"almanac-{stamp}-{reason}.db"
    partial = final.with_suffix(".partial")
    try:
        _copy(config.db_path, partial)
        if not check_integrity(partial):
            raise DatabaseError("The new backup failed its integrity check and was discarded.")
        os.replace(partial, final)
    finally:
        partial.unlink(missing_ok=True)
    for old in list_backups(config)[config.backups_to_keep :]:
        old.unlink()
    return final


def backup_if_due(config: Config, max_age_hours: float = 24) -> Path | None:
    newest = next(iter(list_backups(config)), None)
    if newest is not None:
        age = datetime.now(UTC).timestamp() - newest.stat().st_mtime
        if age < max_age_hours * 3600:
            return None
    return backup(config, reason="daily")


def restore(config: Config, source: Path) -> Path | None:
    """Replace the live database. Run only while the app is stopped.

    Returns the safety copy of the database that was replaced, if it was readable.
    """
    if not source.is_file():
        raise DatabaseError(f"There is no backup at {source}; nothing was changed.")
    if not check_integrity(source):
        raise DatabaseError("That backup is damaged or is not a database; nothing was changed.")
    incoming = config.db_path.with_suffix(".incoming")
    try:
        _copy(source, incoming)
        safety = None
        if config.db_path.exists():
            if check_integrity(config.db_path):
                safety = backup(config, reason="pre-restore")
            else:
                config.db_path.rename(config.db_path.with_suffix(".damaged"))
        for side in ("-wal", "-shm"):
            Path(f"{config.db_path}{side}").unlink(missing_ok=True)
        os.replace(incoming, config.db_path)
        return safety
    finally:
        incoming.unlink(missing_ok=True)
