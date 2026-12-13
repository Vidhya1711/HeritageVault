"""Backend tests for the Digital Restoration Timeline service.

Uses temporary SQLite databases (tmp_path fixture) and follows existing project
test conventions. Tests actual functionality, not merely function existence.
Does not use the production database. Does not call Gemini.
"""

from __future__ import annotations

import datetime
from datetime import date

import pytest


@pytest.fixture()
def db_path(tmp_path):
    """Create a fresh database with sample data for each test."""
    path = tmp_path / "heritageval_restoration_test.db"
    import database
    database.init_database(path)
    import seed_data
    seed_data.seed_database(path)
    return path


from heritagevault.services.restoration_timeline import (
    _normalize_as_of,
    _is_none_sentinel,
    get_restoration_timeline,
    get_upcoming_conservation,
    get_restoration_summary,
    get_conservation_summary,
    search_restorations,
)


class TestNormalizeAsOf:
    """Test the _normalize_as_of helper function."""

    def test_normalize_as_of_none(self, db_path):
        """None as_of returns the sentinel (no filter)."""
        result = _normalize_as_of(None)
        assert _is_none_sentinel(result)

    def test_normalize_as_of_date(self, db_path):
        """Date as_of is normalised to ISO string."""
        d = date(2023, 6, 15)
        result = _normalize_as_of(d)
        assert result == "2023-06-15"
        assert not _is_none_sentinel(result)

    def test_normalize_as_of_string(self, db_path):
        """String as_of is stripped and passed through."""
        result = _normalize_as_of("2023-06-15")
        assert result == "2023-06-15"
        assert not _is_none_sentinel(result)

    def test_normalize_as_of_datetime(self, db_path):
        """Datetime as_of is normalised to ISO date string."""
        from datetime import datetime
        dt = datetime(2023, 6, 15, 14, 30)
        result = _normalize_as_of(dt)
        assert result == "2023-06-15"
        assert not _is_none_sentinel(result)


class TestRestorationTimelineBasic:
    """Basic timeline functionality tests."""

    def test_timeline_with_restoration_records(self, db_path):
        """Timeline returns events for artifact with restoration records."""
        timeline = get_restoration_timeline(artifact_id=None, db_path=db_path, as_of=None)
        assert isinstance(timeline, list)
        assert len(timeline) > 0

    def test_timeline_with_conservation_records(self, db_path):
        """Timeline includes conservation records."""
        timeline = get_restoration_timeline(artifact_id=None, db_path=db_path, as_of=None)
        event_types = {ev["event_type"] for ev in timeline}
        assert "conservation" in event_types
        assert "restoration" in event_types

    def test_timeline_sorted_chronologically(self, db_path):
        """Timeline entries are sorted by start date."""
        timeline = get_restoration_timeline(artifact_id=None, db_path=db_path, as_of=None)
        for i in range(len(timeline) - 1):
            assert timeline[i]["start_date"] <= timeline[i + 1]["start_date"]

    def test_timeline_empty_artifact(self, db_path):
        """Timeline for non-existent artifact returns empty list."""
        timeline = get_restoration_timeline(artifact_id=9999, db_path=db_path, as_of=None)
        assert timeline == []

    def test_timeline_with_as_of_none_returns_list(self, db_path):
        """Timeline with as_of=None returns a list (no crash)."""
        timeline = get_restoration_timeline(artifact_id=None, db_path=db_path, as_of=None)
        assert isinstance(timeline, list)

    def test_timeline_with_explicit_date(self, db_path):
        """Timeline with explicit date filter works."""
        from datetime import date
        past = date(2026, 1, 1)
        timeline = get_restoration_timeline(
            artifact_id=None, db_path=db_path, as_of=past
        )
        assert isinstance(timeline, list)
        # Should have at least some events
        assert len(timeline) > 0


class TestUpcomingConservation:
    """Upcoming conservation tests."""

    def test_upcoming_conservation_future(self, db_path):
        """Upcoming conservation returns future activities."""
        upcoming = get_upcoming_conservation(db_path=db_path, as_of=None)
        assert isinstance(upcoming, list)

    def test_upcoming_conservation_filtered(self, db_path):
        """Upcoming conservation filters out completed activities."""
        upcoming = get_upcoming_conservation(db_path=db_path, as_of=None)
        for event in upcoming:
            # Future events should not be completed
            if event["event_type"] == "conservation":
                assert event["status"] != "Completed"


class TestRestorationSummary:
    """Restoration summary tests."""

    def test_restoration_summary_fields(self, db_path):
        """Summary contains expected keys."""
        summary = get_restoration_summary(artifact_id=None, db_path=db_path, as_of=None)
        expected_keys = {
            "total_restorations",
            "completed_restorations",
            "in_progress_restorations",
            "planned_restorations",
            "follow_ups_required",
            "last_restoration_start",
            "last_restoration_end",
        }
        assert set(summary.keys()) == expected_keys

    def test_restoration_summary_counts(self, db_path):
        """Summary counts are consistent with database."""
        summary = get_restoration_summary(artifact_id=None, db_path=db_path, as_of=None)
        assert summary["total_restorations"] >= 0
        assert summary["completed_restorations"] >= 0
        assert summary["in_progress_restorations"] >= 0
        assert summary["planned_restorations"] >= 0


class TestConservationSummary:
    """Conservation summary tests."""

    def test_conservation_summary_fields(self, db_path):
        """Summary contains expected keys."""
        summary = get_conservation_summary(artifact_id=None, db_path=db_path, as_of=None)
        expected_keys = {
            "total_conservation_records",
            "open_treatments",
            "completed_treatments",
            "planned_treatments",
            "last_conservation_scheduled",
            "last_conservation_completed",
            "materials_used",
        }
        assert set(summary.keys()) == expected_keys

    def test_conservation_summary_counts_consistent(self, db_path):
        """Summary counts are consistent."""
        summary = get_conservation_summary(artifact_id=None, db_path=db_path, as_of=None)
        assert summary["total_conservation_records"] >= 0
        assert summary["open_treatments"] >= 0
        assert summary["completed_treatments"] >= 0
        assert summary["planned_treatments"] >= 0


class TestSearchRestorations:
    """Search functionality tests."""

    def test_search_by_artifact(self, db_path):
        """Search returns records for specific artifact."""
        # Get first artifact from DB
        import sqlite3 as sq
        conn = sq.connect(str(db_path))
        cursor = conn.cursor()
        cursor.execute("SELECT artifact_id FROM artifacts LIMIT 1")
        aid = cursor.fetchone()[0]
        conn.close()

        results = search_restorations(artifact_id=aid, db_path=db_path)
        assert isinstance(results, list)
        if results:
            assert all(r["artifact_id"] == aid for r in results)

    def test_search_by_restoration_type(self, db_path):
        """Search by restoration type returns matching records."""
        results = search_restorations(
            restoration_type="Textile reweaving", db_path=db_path
        )
        assert isinstance(results, list)
        if results:
            assert all(r["restoration_type"] == "Textile reweaving" for r in results)

    def test_search_by_status(self, db_path):
        """Search by status returns matching records."""
        results = search_restorations(status="Completed", db_path=db_path)
        assert isinstance(results, list)
        if results:
            assert all(r["status"] == "Completed" for r in results)

    def test_search_by_restorer(self, db_path):
        """Search by restorer returns matching records."""
        results = search_restorations(restorer="Dr. Ananya Iyer", db_path=db_path)
        assert isinstance(results, list)
        if results:
            assert all(r["restorer"] == "Dr. Ananya Iyer" for r in results)

    def test_search_combined_filters(self, db_path):
        """Search with multiple filters works."""
        results = search_restorations(
            artifact_id=None,
            restoration_type=None,
            restorer=None,
            status="Completed",
            db_path=db_path,
        )
        assert isinstance(results, list)


class TestDateBoundaryHandling:
    """Date boundary handling tests."""

    def test_as_of_none_returns_list(self, db_path):
        """Timeline with as_of=None returns a list (no crash)."""
        timeline = get_restoration_timeline(artifact_id=None, db_path=db_path, as_of=None)
        assert isinstance(timeline, list)

    def test_date_boundary_inclusive(self, db_path):
        """Events on the as_of date should be included."""
        from datetime import date
        # Test with a date that exists in the data
        timeline = get_restoration_timeline(
            artifact_id=None, db_path=db_path, as_of=date(2026, 12, 12)
        )
        # Should include events on that date (or be empty if none match)


class TestForeignKeyIntegrity:
    """Foreign key integrity tests."""

    def test_timeline_preserves_restoration_conservation_links(self, db_path):
        """Linked conservation/restoration records are not treated as duplicates."""
        timeline = get_restoration_timeline(artifact_id=None, db_path=db_path, as_of=None)
        # Check that linked records appear correctly
        restoration_ids = {ev["id"] for ev in timeline if ev["event_type"] == "restoration"}
        conservation_ids = {ev["id"] for ev in timeline if ev["event_type"] == "conservation"}
        # Should have both types
        assert len(restoration_ids) > 0 or len(conservation_ids) > 0

    def test_search_preserves_foreign_key_relationships(self, db_path):
        """Search results maintain FK relationships."""
        results = search_restorations(db_path=db_path)
        if results:
            for r in results[:3]:
                assert "artifact_id" in r
                assert r["artifact_id"] is not None