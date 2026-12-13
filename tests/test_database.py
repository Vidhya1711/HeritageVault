"""Foundation tests for the HeritageVault database layer.

Run with:  python -m pytest
"""

from __future__ import annotations

import sqlite3

import pytest

import database
import seed_data


@pytest.fixture()
def db_path(tmp_path):
    path = tmp_path / "heritagevault_test.db"
    database.init_database(path)
    return path


def test_all_six_tables_exist(db_path):
    tables = set(database.list_tables(db_path))
    assert tables == set(database.REQUIRED_TABLES)


def test_foreign_keys_enforced(db_path):
    with database.get_connection(db_path) as conn:
        assert conn.execute("PRAGMA foreign_keys;").fetchone()[0] == 1
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO conservation_records
                    (artifact_id, conservator_name, treatment_type)
                VALUES (99999, 'Test Conservator', 'Testing')
                """
            )


def test_invalid_condition_is_rejected(db_path):
    with database.get_connection(db_path) as conn:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO artifacts
                    (accession_number, name, category, material,
                     storage_location, condition_status)
                VALUES ('TEST-1', 'Test Object', 'Sculpture', 'Stone',
                        'Test Store', 'Mint')
                """
            )


def test_seed_loads_once(db_path):
    first = seed_data.seed_database(db_path)
    assert first.seeded is True
    assert first.counts["artifacts"] == 28
    assert first.counts["exhibitions"] == 6
    assert first.counts["exhibition_artifacts"] == 26
    assert first.counts["conservation_records"] == 17
    assert first.counts["restoration_records"] == 15
    assert first.counts["visitors"] > 500

    second = seed_data.seed_database(db_path)
    assert second.seeded is False
    assert second.skipped is True
    assert second.counts["artifacts"] == 28


def test_seed_creates_valid_relationships(db_path):
    seed_data.seed_database(db_path)
    validation = database.validate_database(db_path)
    assert validation["ok"] is True
    assert validation["foreign_key_violations"] == []


def test_force_reseed_does_not_duplicate(db_path):
    seed_data.seed_database(db_path)
    seed_data.seed_database(db_path, force=True)
    with database.get_connection(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM artifacts;").fetchone()[0] == 28
        assert conn.execute("SELECT COUNT(*) FROM visitors;").fetchone()[0] > 500


def test_reset_rebuilds_schema(tmp_path):
    path = tmp_path / "reset.db"
    database.init_database(path)
    seed_data.seed_database(path)
    result = database.init_database(path, reset=True)
    assert result["reset"] is True
    assert database.count_rows("artifacts", path) == 0
    assert set(database.list_tables(path)) == set(database.REQUIRED_TABLES)
