import sqlite3
import stat
from dataclasses import replace

import pytest

from app import db


def test_migrating_twice_changes_nothing(config):
    assert db.migrate(config) == db.migrate(config) == len(db.available_migrations())


def test_failed_migration_leaves_database_untouched(config, tmp_path):
    folder = tmp_path / "migrations"
    folder.mkdir()
    (folder / "0001_a.sql").write_text("CREATE TABLE a (x);")
    db.migrate(config, folder)
    (folder / "0002_b.sql").write_text("CREATE TABLE b (x); CREATE TABLE a (x);")
    with pytest.raises(db.DatabaseError, match="0002_b"):
        db.migrate(config, folder)
    with db.session(config.db_path) as conn:
        names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master")}
        assert names == {"a"} and db.schema_version(conn) == 1
    assert [p.name.split("-")[-1] for p in db.list_backups(config)] == ["migration.db"]


def test_newer_database_is_refused(config):
    db.migrate(config)
    with db.session(config.db_path) as conn:
        conn.execute("PRAGMA user_version = 999")
    with pytest.raises(db.DatabaseError, match="newer"):
        db.migrate(config)


def test_database_files_are_private_to_the_user(config):
    db.migrate(config)
    assert stat.S_IMODE(config.db_path.stat().st_mode) == 0o600
    assert stat.S_IMODE(config.data_dir.stat().st_mode) == 0o700
    assert stat.S_IMODE(db.backup(config).stat().st_mode) == 0o600


def _set_name(config, value):
    with db.session(config.db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('display_name', ?)", (value,)
        )


def _name(path):
    with db.session(path) as conn:
        return conn.execute("SELECT value FROM settings").fetchone()[0]


def test_restore_brings_back_old_data_and_keeps_a_safety_copy(config):
    db.migrate(config)
    _set_name(config, "before")
    saved = db.backup(config)
    _set_name(config, "after")
    safety = db.restore(config, saved)
    assert _name(config.db_path) == "before"
    assert _name(safety) == "after"


def test_damaged_backup_is_refused_and_live_data_survives(config, tmp_path):
    db.migrate(config)
    _set_name(config, "safe")
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"not a database" * 500)
    with pytest.raises(db.DatabaseError, match="damaged"):
        db.restore(config, bad)
    assert _name(config.db_path) == "safe"


def test_missing_backup_is_named(config, tmp_path):
    db.migrate(config)
    with pytest.raises(db.DatabaseError, match="no backup at"):
        db.restore(config, tmp_path / "gone.db")


def test_damaged_live_database_can_be_restored_and_is_kept(config):
    db.migrate(config)
    _set_name(config, "good")
    saved = db.backup(config)
    config.db_path.write_bytes(b"garbage" * 1000)
    assert db.restore(config, saved) is None
    assert _name(config.db_path) == "good"
    assert config.db_path.with_suffix(".damaged").exists()


def test_old_backups_are_pruned(config):
    config = replace(config, backups_to_keep=3)
    db.migrate(config)
    made = [db.backup(config) for _ in range(5)]
    assert db.list_backups(config) == made[:1:-1]


def test_daily_backup_runs_once(config):
    db.migrate(config)
    assert db.backup_if_due(config) is not None
    assert db.backup_if_due(config) is None


# --- rules the schema itself must enforce ---


@pytest.fixture
def seeded(conn):
    conn.executescript("""
        INSERT INTO companies (id, cik, name) VALUES (1, 1, 'Example Co');
        INSERT INTO securities (id, company_id, kind, name) VALUES (1, 1, 'stock', 'Example');
        INSERT INTO theses (id, security_id) VALUES (1, 1);
        INSERT INTO thesis_versions (thesis_id, version, author, classification, body_json)
            VALUES (1, 1, 'user', 'watchlist', '{}');
        INSERT INTO predictions (id, statement, resolves_on, resolution_rule, baseline)
            VALUES (1, 's', '2027-01-01', 'r', 'b');
        INSERT INTO prediction_outcomes (prediction_id, outcome) VALUES (1, 'true');
        INSERT INTO portfolios (id, name, kind) VALUES (1, 'Mine', 'actual');
        INSERT INTO concepts (id, taxonomy, tag, unit) VALUES (1, 'us-gaap', 'EPS', 'USD/shares');
        INSERT INTO filings (id, company_id, accession, form, filed_on) VALUES
            (1, 1, 'a', '10-K', '2018-11-05'), (2, 1, 'b', '10-K', '2020-10-30');
        INSERT INTO facts VALUES (1, 1, '2017-10-01', '2018-09-29', 1, 11.91),
                                 (1, 1, '2017-10-01', '2018-09-29', 2, 2.98);
    """)
    return conn


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE thesis_versions SET classification = 'x'",
        "DELETE FROM thesis_versions",
        "UPDATE predictions SET statement = 'x'",
        "DELETE FROM predictions",
        "UPDATE prediction_outcomes SET outcome = 'false'",
        "DELETE FROM prediction_outcomes",
        "UPDATE portfolios SET kind = 'hypothetical'",
        "INSERT INTO transactions (portfolio_id, kind, occurred_on, amount) "
        "VALUES (99, 'buy', '2026-01-01', '1')",
    ],
)
def test_protected_history_and_links(seeded, sql):
    with pytest.raises(sqlite3.IntegrityError):
        seeded.execute(sql)


def test_restated_values_are_kept_and_queryable_as_of_a_date(seeded):
    query = """SELECT value FROM facts JOIN filings ON filings.id = filing_id
               WHERE filed_on <= ? ORDER BY filed_on DESC LIMIT 1"""
    assert seeded.execute(query, ("2019-01-01",)).fetchone()[0] == 11.91
    assert seeded.execute(query, ("2021-01-01",)).fetchone()[0] == 2.98


def test_same_import_row_is_rejected_twice(seeded):
    sql = (
        "INSERT INTO transactions (portfolio_id, kind, occurred_on, amount, import_key) "
        "VALUES (1, 'deposit', '2026-01-01', '100.10', 'k')"
    )
    seeded.execute(sql)
    with pytest.raises(sqlite3.IntegrityError):
        seeded.execute(sql)
