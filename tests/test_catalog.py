"""Catalog service tests for HeritageVault.

Uses isolated temporary SQLite databases to avoid affecting the seeded database.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

import database
import config
import seed_data
from heritagevault.services.catalog import (
    get_artifact,
    get_artifact_counts,
    list_artifacts,
    search_artifacts,
)


@pytest.fixture()
def db_path(tmp_path):
    """Create a fresh database with sample data for each test."""
    path = tmp_path / "heritagevatalog_test.db"
    database.init_database(path)
    seed_data.seed_database(path)
    return path


@pytest.fixture()
def db_path_seeded():
    """Use the actual seeded database (for integration-type checks only)."""
    path = config.DATABASE_PATH
    return path


@pytest.fixture()
def db_path_tmp_no_create(tmp_path):
    """Provide a temporary path that does NOT have a database file created.

    The returned path exists as a directory entry but has no SQLite file behind it.
    """
    return tmp_path / "missing_test.db"


@pytest.fixture()
def sample_artifact_id(db_path):
    """Get the first artifact ID from the seeded database."""
    with database.get_connection(db_path) as conn:
        row = conn.execute("SELECT artifact_id FROM artifacts LIMIT 1;").fetchone()
        return row["artifact_id"] if row else None


# ---------------------------------------------------------------------------
# 1. Retrieve all artifacts
# ---------------------------------------------------------------------------
def test_retrieve_all_artifacts(db_path):
    """list_artifacts returns all 28 artifacts from the seeded database."""
    results = list_artifacts(db_path=db_path)
    assert len(results) == 28


# ---------------------------------------------------------------------------
# 2. Search by artifact name
# ---------------------------------------------------------------------------
def test_search_by_artifact_name(db_path):
    """search_artifacts finds artifacts by name keyword."""
    results = search_artifacts({"keyword": "Hadrian"}, db_path=db_path)
    assert len(results) >= 1
    assert any("Emperor Hadrian" in r["name"] for r in results)


# 3. Search by accession number
def test_search_by_accession_number(db_path):
    """search_artifacts finds artifacts by accession number."""
    results = search_artifacts({"keyword": "HV-0001"}, db_path=db_path)
    assert len(results) >= 1
    assert any(r["accession_number"] == "HV-0001" for r in results)


# 4. Search by description
def test_search_by_description(db_path):
    """search_artifacts finds artifacts by description keyword."""
    results = search_artifacts({"keyword": "bronze"}, db_path=db_path)
    assert len(results) >= 1


# 5. Filter by category
def test_filter_by_category(db_path):
    """search_artifacts filters by category."""
    results = search_artifacts({"category": "Sculpture"}, db_path=db_path)
    assert len(results) >= 1
    assert all(r["category"] == "Sculpture" for r in results)


# 6. Filter by condition
def test_filter_by_condition(db_path):
    """search_artifacts filters by condition status."""
    results = search_artifacts({"condition": "Critical"}, db_path=db_path)
    assert len(results) >= 1
    assert all(r["condition_status"] == "Critical" for r in results)


# 7. Filter by display status
def test_filter_by_display_status(db_path):
    """search_artifacts filters by on_display status."""
    results = search_artifacts({"is_on_display": 1}, db_path=db_path)
    assert len(results) >= 1
    assert all(r["is_on_display"] == 1 for r in results)

    results = search_artifacts({"is_on_display": 0}, db_path=db_path)
    assert len(results) >= 1
    assert all(r["is_on_display"] == 0 for r in results)


# 8. Filter by estimated value
def test_filter_by_estimated_value(db_path):
    """search_artifacts filters by estimated value range."""
    results = search_artifacts({"min_estimated_value": 100000}, db_path=db_path)
    assert len(results) >= 1
    assert all(r["estimated_value"] >= 100000 for r in results)

    results = search_artifacts({"max_estimated_value": 50000}, db_path=db_path)
    assert len(results) >= 1
    assert all(r["estimated_value"] <= 50000 for r in results)


# 8. Combine multiple filters
def test_combine_multiple_filters(db_path):
    """search_artifacts combines category and condition filters."""
    results = search_artifacts(
        {"category": "Ceramics", "condition": "Good", "min_estimated_value": 20000},
        db_path=db_path,
    )
    assert len(results) >= 1
    assert all(
        r["category"] == "Ceramics" and r["condition_status"] == "Good"
        and r["estimated_value"] >= 20000
        for r in results
    )


# 10. Retrieve an existing artifact by ID
def test_retrieve_existing_artifact(db_path, sample_artifact_id):
    """get_artifact returns the correct artifact record."""
    if sample_artifact_id is None:
        pytest.skip("No artifacts in database")
    artifact = get_artifact(sample_artifact_id, db_path=db_path)
    assert artifact is not None
    assert "artifact_id" in artifact
    assert "accession_number" in artifact


# 11. Handle a nonexistent artifact ID
def test_nonexistent_artifact_id(db_path):
    """get_artifact returns None for a non-existent ID."""
    artifact = get_artifact(99999, db_path=db_path)
    assert artifact is None


# 12. Handle empty search results
def test_empty_search_results(db_path):
    """search_artifacts returns empty list for unrelated keyword."""
    results = search_artifacts({"keyword": "NonexistentArtifactXYZ"}, db_path=db_path)
    assert len(results) == 0


# 13. Test pagination
def test_pagination(db_path):
    """list_artifacts respects LIMIT and OFFSET."""
    # First page
    page1 = list_artifacts(limit=10, db_path=db_path)
    assert len(page1) == 10

    # Second page
    page2 = list_artifacts(limit=10, offset=10, db_path=db_path)
    assert len(page2) == 10

    # Third page (remaining)
    page3 = list_artifacts(limit=10, offset=20, db_path=db_path)
    assert len(page3) == 8  # 28 - 20 = 8


# 14. Test invalid filter values
def test_invalid_filter_values(db_path):
    """search_artifacts raises DatabaseError for invalid category."""
    with pytest.raises(database.DatabaseError):
        search_artifacts({"category": "InvalidCategory"}, db_path=db_path)

    with pytest.raises(database.DatabaseError):
        search_artifacts({"is_on_display": 5}, db_path=db_path)

    with pytest.raises(database.DatabaseError):
        search_artifacts({"max_estimated_value": -1}, db_path=db_path)

    with pytest.raises(database.DatabaseError):
        search_artifacts({"min_estimated_value": "not_a_number"}, db_path=db_path)


# ---------------------------------------------------------------------------
# Integration checks with the actual seeded database
# ---------------------------------------------------------------------------
def test_integration_artifact_counts(db_path_seeded):
    """get_artifact_counts returns correct totals from the seeded database."""
    counts = get_artifact_counts(db_path=db_path_seeded)
    assert counts["total"] == 28
    assert counts["on_display"] > 0
    assert counts["in_storage"] >= 0
    # All 10 categories should have counts
    for cat in ["Archaeological", "Ceramics", "Furniture", "Jewelry",
                "Manuscript", "Metalwork", "Painting", "Photograph",
                "Sculpture", "Textile"]:
        assert f"category_{cat.lower().replace(' ', '_')}" in counts


def test_integration_artifact_retrieval(db_path_seeded):
    """get_artifact retrieves a real artifact from the seeded database."""
    with database.get_connection(db_path_seeded) as conn:
        row = conn.execute("SELECT artifact_id FROM artifacts LIMIT 1;").fetchone()
        if row:
            artifact_id = row["artifact_id"]
            artifact = get_artifact(artifact_id, db_path=db_path_seeded)
            assert artifact is not None
            assert artifact["artifact_id"] == artifact_id


def test_integration_search_keyword(db_path_seeded):
    """search_artifacts works with the real seeded database."""
    results = search_artifacts({"keyword": "Hadrian"}, db_path=db_path_seeded)
    assert len(results) >= 1


# ---------------------------------------------------------------------------
# Database read-safety
# ---------------------------------------------------------------------------

def test_catalog_reads_raise_when_database_missing(db_path_tmp_no_create):
    """Catalog read functions raise DatabaseError when the database file is missing.

    Ensures that read operations do not silently create an empty database.
    """
    # Use a path that does not exist (tmp_path without .db suffix or a random path)
    nonexistent = db_path_tmp_no_create / "nonexistent.db"
    with pytest.raises(database.DatabaseError):
        list_artifacts(db_path=str(nonexistent))
    with pytest.raises(database.DatabaseError):
        search_artifacts({"keyword": "test"}, db_path=str(nonexistent))
    with pytest.raises(database.DatabaseError):
        get_artifact(1, db_path=str(nonexistent))
    with pytest.raises(database.DatabaseError):
        get_artifact_counts(db_path=str(nonexistent))


def test_catalog_reads_do_not_create_database(db_path_tmp_no_create):
    """Catalog read functions must not create a database file when the path is missing.

    Verifies that calling read functions with a nonexistent DB path leaves no file behind.
    """
    import os

    nonexistent = db_path_tmp_no_create / "should_not_exist.db"
    assert not nonexistent.exists()

    # These calls must raise, not create
    with pytest.raises(database.DatabaseError):
        list_artifacts(db_path=str(nonexistent))
    with pytest.raises(database.DatabaseError):
        search_artifacts({"keyword": "test"}, db_path=str(nonexistent))

    # After the calls, the file must still not exist
    assert not nonexistent.exists()


# ---------------------------------------------------------------------------
# Catalog UI security regressions
# ---------------------------------------------------------------------------
SCRIPT_PAYLOAD = "<script>alert(1)</script>"
IMAGE_PAYLOAD = "<img src=x onerror=alert(1)>"


def _render_catalog_app(monkeypatch, db_path):
    """Run app.py against an isolated database with Gemini disabled."""
    from streamlit.testing.v1 import AppTest

    monkeypatch.setattr(config, "DATABASE_PATH", db_path)
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(app_path, default_timeout=60)
    app.run()
    return app


def _markdown_text(app) -> str:
    return "\n".join(str(node.value) for node in app.markdown)


def _insert_malicious_artifact(db_path) -> int:
    """Insert a real row with untrusted free-text values into the temp database."""
    with database.get_connection(db_path) as conn:
        cursor = conn.execute(
            "INSERT INTO artifacts "
            "(accession_number, name, category, material, storage_location) "
            "VALUES (?, ?, 'Sculpture', 'Bronze', 'Test Store')",
            (SCRIPT_PAYLOAD, IMAGE_PAYLOAD),
        )
        return int(cursor.lastrowid)


def test_catalog_cards_escape_untrusted_database_values(monkeypatch, db_path):
    """Malicious database values render as escaped text, never executable HTML."""
    with database.get_connection(db_path) as conn:
        normal_name = conn.execute(
            "SELECT name FROM artifacts ORDER BY artifact_id LIMIT 1"
        ).fetchone()["name"]

    _insert_malicious_artifact(db_path)

    app = _render_catalog_app(monkeypatch, db_path)
    assert not app.exception

    rendered = _markdown_text(app)
    assert SCRIPT_PAYLOAD not in rendered
    assert IMAGE_PAYLOAD not in rendered
    assert "<script" not in rendered.lower()
    assert "<img" not in rendered.lower()

    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in rendered
    assert "&lt;img src=x onerror=alert(1)&gt;" in rendered
    assert normal_name in rendered
    assert "Artifact Results" in rendered


def test_catalog_cards_escape_untrusted_category_and_condition_values(
    monkeypatch, db_path
):
    """Category and condition values are escaped at the card rendering boundary."""
    from streamlit.testing.v1 import AppTest

    malicious_row = {
        "artifact_id": 999,
        "accession_number": SCRIPT_PAYLOAD,
        "name": IMAGE_PAYLOAD,
        "category": SCRIPT_PAYLOAD,
        "condition_status": IMAGE_PAYLOAD,
    }

    monkeypatch.setattr(config, "DATABASE_PATH", db_path)
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(app_path, default_timeout=60)
    # The schema rejects these category/condition values, so a malformed
    # external database is simulated by seeding the catalog's session state
    # directly rather than violating the production CHECK constraints.
    app.session_state["search_results"] = [malicious_row]
    app.session_state["selected_artifact_id"] = None
    app.run()
    assert not app.exception

    rendered = _markdown_text(app)
    assert SCRIPT_PAYLOAD not in rendered
    assert IMAGE_PAYLOAD not in rendered
    # Accession number and category each produce one escaped script payload.
    assert rendered.count("&lt;script&gt;alert(1)&lt;/script&gt;") == 2
    # Name and condition each produce one escaped image payload.
    assert rendered.count("&lt;img src=x onerror=alert(1)&gt;") == 2


def test_catalog_detail_view_remains_functional(monkeypatch, db_path):
    """The detail view still opens and escapes its database-derived values."""
    artifact_id = _insert_malicious_artifact(db_path)

    app = _render_catalog_app(monkeypatch, db_path)
    assert not app.exception

    button = next(
        item for item in app.button if item.key == f"view_{artifact_id}"
    )
    button.click().run()

    assert not app.exception
    rendered = _markdown_text(app)
    assert "Detail:" in rendered
    assert "Full artifact record" in rendered
    assert "Accession number" in rendered
    assert SCRIPT_PAYLOAD not in rendered
    assert IMAGE_PAYLOAD not in rendered
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in rendered
    assert "&lt;img src=x onerror=alert(1)&gt;" in rendered

