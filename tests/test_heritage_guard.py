"""Tests for the HeritageGuard explainable risk service.

Every test builds its own isolated temporary SQLite database and passes a fixed
``AS_OF`` date, so scores are fully deterministic.

Factor maximums: condition 35, inspection 25, restoration 25, open conservation
10, damage 5 (total 100).
"""

from __future__ import annotations

from datetime import date, datetime

import pytest

import database
import seed_data
from heritagevault.services.heritage_guard import (
    _condition_factor,
    _inspection_factor,
    _restoration_record_risk,
    calculate_artifact_risk,
    evaluate_all_artifacts,
    get_artifact_risk_details,
    get_risk_summary,
)

# Fixed evaluation date used throughout so results never depend on "today".
AS_OF = date(2026, 6, 30)

FACTOR_MAXIMUMS = {
    "condition_risk": 35,
    "inspection_risk": 25,
    "restoration_risk": 25,
    "open_conservation_risk": 10,
    "damage_risk": 5,
}


# ---------------------------------------------------------------------------
# Fixtures and helpers
# ---------------------------------------------------------------------------
@pytest.fixture()
def db_path(tmp_path):
    """Create a fresh, empty database with the real schema."""
    path = tmp_path / "heritageguard_test.db"
    database.init_database(path)
    return path


def _add_artifact(
    db_path,
    *,
    accession="HV-TEST-0001",
    name="Test Artifact",
    category="Sculpture",
    material="Stone",
    storage_location="Vault",
    condition_status="Good",
    condition_notes=None,
    last_inspection_date="2026-06-01",
    inspection_interval_days=180,
):
    """Insert one artifact and return its new id."""
    with database.get_connection(db_path) as conn:
        cursor = conn.execute(
            "INSERT INTO artifacts ("
            "accession_number, name, category, material, storage_location, "
            "condition_status, condition_notes, last_inspection_date, "
            "inspection_interval_days) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                accession,
                name,
                category,
                material,
                storage_location,
                condition_status,
                condition_notes,
                last_inspection_date,
                inspection_interval_days,
            ),
        )
        return int(cursor.lastrowid)


def _add_conservation(db_path, artifact_id, *, status="In Progress"):
    """Insert one conservation record."""
    with database.get_connection(db_path) as conn:
        conn.execute(
            "INSERT INTO conservation_records "
            "(artifact_id, conservator_name, treatment_type, status) "
            "VALUES (?, ?, ?, ?)",
            (artifact_id, "Test Conservator", "Test Treatment", status),
        )


def _add_restoration(
    db_path,
    artifact_id,
    *,
    status="Completed",
    follow_up_required=0,
    next_follow_up_date=None,
    damage_assessment=None,
):
    """Insert one restoration record."""
    with database.get_connection(db_path) as conn:
        conn.execute(
            "INSERT INTO restoration_records "
            "(artifact_id, restoration_type, restorer_name, status, "
            "follow_up_required, next_follow_up_date, damage_assessment) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                artifact_id,
                "Test Restoration",
                "Test Restorer",
                status,
                follow_up_required,
                next_follow_up_date,
                damage_assessment,
            ),
        )


def _assert_risk(
    result,
    *,
    cond,
    insp,
    rest,
    open_cons,
    damage,
    total,
    category,
):
    """Assert every factor, the total, the category, and explanations."""
    factors = result["factors"]
    assert factors == {
        "condition_risk": cond,
        "inspection_risk": insp,
        "restoration_risk": rest,
        "open_conservation_risk": open_cons,
        "damage_risk": damage,
    }
    assert result["score"] == total
    assert result["score"] == sum(factors.values())
    assert 0 <= result["score"] <= 100
    assert result["category"] == category
    assert result["recommended_action"]

    # Exactly one explanation for every nonzero factor.
    nonzero = sum(1 for value in factors.values() if value > 0)
    assert len(result["explanations"]) == nonzero


def _artifact_count(db_path):
    """Return the number of artifacts in the test database (avoids magic 28)."""
    row = database.fetch_one(
        "SELECT COUNT(*) AS count FROM artifacts", (), db_path=db_path
    )
    return int(row["count"])


# ---------------------------------------------------------------------------
# T1-T10: the approved core scenarios
# ---------------------------------------------------------------------------
def test_t1_excellent_recent_inspection_no_restoration(db_path):
    artifact_id = _add_artifact(db_path, condition_status="Excellent")
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result, cond=0, insp=0, rest=0, open_cons=0, damage=0, total=0, category="Low"
    )


def test_t2_critical_condition_with_active_damage(db_path):
    artifact_id = _add_artifact(
        db_path,
        condition_status="Critical",
        condition_notes="Active corrosion and flaking observed",
    )
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result, cond=35, insp=0, rest=0, open_cons=0, damage=3, total=38,
        category="Moderate",
    )


def test_t3_overdue_inspection(db_path):
    artifact_id = _add_artifact(
        db_path, condition_status="Good", last_inspection_date="2025-10-03"
    )
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result, cond=10, insp=12, rest=0, open_cons=0, damage=0, total=22,
        category="Low",
    )


def test_t4_completed_restoration_future_follow_up(db_path):
    artifact_id = _add_artifact(db_path, condition_status="Good")
    _add_restoration(
        db_path,
        artifact_id,
        status="Completed",
        follow_up_required=1,
        next_follow_up_date="2026-12-31",
    )
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result, cond=10, insp=0, rest=3, open_cons=0, damage=0, total=13,
        category="Low",
    )


def test_t5_completed_restoration_overdue_follow_up(db_path):
    artifact_id = _add_artifact(db_path, condition_status="Fair")
    _add_restoration(
        db_path,
        artifact_id,
        status="Completed",
        follow_up_required=1,
        next_follow_up_date="2025-06-30",
    )
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result, cond=15, insp=0, rest=15, open_cons=0, damage=0, total=30,
        category="Moderate",
    )


def test_t6_in_progress_restoration(db_path):
    artifact_id = _add_artifact(db_path, condition_status="Good")
    _add_restoration(
        db_path, artifact_id, status="In Progress", follow_up_required=0
    )
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result, cond=10, insp=0, rest=12, open_cons=0, damage=0, total=22,
        category="Low",
    )


def test_t7_open_conservation_treatment(db_path):
    artifact_id = _add_artifact(db_path, condition_status="Good")
    _add_conservation(db_path, artifact_id, status="In Progress")
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result, cond=10, insp=0, rest=0, open_cons=10, damage=0, total=20,
        category="Low",
    )


def test_t8_missing_restoration_history(db_path):
    artifact_id = _add_artifact(db_path, condition_status="Poor")
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result, cond=25, insp=0, rest=0, open_cons=0, damage=0, total=25,
        category="Low",
    )
    assert result["restoration_record_count"] == 0


def test_t9_combined_risk_factors(db_path):
    artifact_id = _add_artifact(
        db_path,
        condition_status="Fair",
        condition_notes="Hairline crack near base",
        last_inspection_date="2025-11-17",
    )
    _add_restoration(
        db_path,
        artifact_id,
        status="Planned",
        follow_up_required=1,
        next_follow_up_date="2026-05-31",
    )
    _add_conservation(db_path, artifact_id, status="In Progress")
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result, cond=15, insp=6, rest=17, open_cons=10, damage=1, total=49,
        category="Moderate",
    )


def test_t10_maximum_possible_score_is_exactly_100(db_path):
    artifact_id = _add_artifact(
        db_path,
        condition_status="Critical",
        condition_notes="Active corrosion, critical flaking, crack, tear",
        last_inspection_date=None,
    )
    _add_restoration(
        db_path,
        artifact_id,
        status="On Hold",
        follow_up_required=1,
        next_follow_up_date="2025-06-30",
        damage_assessment="embrittled surface",
    )
    _add_conservation(db_path, artifact_id, status="In Progress")
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result, cond=35, insp=25, rest=25, open_cons=10, damage=5, total=100,
        category="Critical",
    )


# ---------------------------------------------------------------------------
# Every restoration status (follow-up not required, to isolate base points)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "status,expected_rest,total",
    [
        ("Completed", 0, 10),
        ("Planned", 8, 18),
        ("In Progress", 12, 22),
        ("On Hold", 15, 25),
    ],
)
def test_restoration_status_base_points(db_path, status, expected_rest, total):
    artifact_id = _add_artifact(db_path, condition_status="Good")
    _add_restoration(db_path, artifact_id, status=status, follow_up_required=0)
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result,
        cond=10,
        insp=0,
        rest=expected_rest,
        open_cons=0,
        damage=0,
        total=total,
        category="Low",
    )


# ---------------------------------------------------------------------------
# Every follow-up state (status Completed = base 0, to isolate follow-up)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "required,next_date,expected_rest,total",
    [
        (0, None, 0, 10),              # not required
        (1, "2026-12-31", 3, 13),      # future
        (1, None, 6, 16),             # required, date missing
        (1, "2026-06-30", 8, 18),      # due today
        (1, "2026-04-01", 11, 21),     # overdue by 90 days
    ],
)
def test_follow_up_states(db_path, required, next_date, expected_rest, total):
    artifact_id = _add_artifact(db_path, condition_status="Good")
    _add_restoration(
        db_path,
        artifact_id,
        status="Completed",
        follow_up_required=required,
        next_follow_up_date=next_date,
    )
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result,
        cond=10,
        insp=0,
        rest=expected_rest,
        open_cons=0,
        damage=0,
        total=total,
        category="Low",
    )


# ---------------------------------------------------------------------------
# Multiple restoration records: take the maximum, never the sum
# ---------------------------------------------------------------------------
def test_multiple_restoration_records_uses_max_not_sum(db_path):
    artifact_id = _add_artifact(db_path, condition_status="Good")
    _add_restoration(
        db_path, artifact_id, status="In Progress", follow_up_required=0
    )  # 12
    _add_restoration(
        db_path,
        artifact_id,
        status="Completed",
        follow_up_required=1,
        next_follow_up_date="2025-06-30",
    )  # 15
    _add_restoration(
        db_path,
        artifact_id,
        status="Planned",
        follow_up_required=1,
        next_follow_up_date="2026-12-31",
    )  # 11
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result, cond=10, insp=0, rest=15, open_cons=0, damage=0, total=25,
        category="Low",
    )
    assert result["restoration_record_count"] == 3
    # A naive sum would have been 38; prove the max was used instead.
    assert result["factors"]["restoration_risk"] == 15


# ---------------------------------------------------------------------------
# Cancelled restoration records are inactive, even with follow-up fields set
# ---------------------------------------------------------------------------
def test_cancelled_restoration_is_zero_risk_even_with_overdue_follow_up(db_path):
    artifact_id = _add_artifact(db_path, condition_status="Good")
    _add_restoration(
        db_path,
        artifact_id,
        status="Cancelled",
        follow_up_required=1,
        next_follow_up_date="2020-01-01",
    )
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result,
        cond=10,
        insp=0,
        rest=0,
        open_cons=0,
        damage=0,
        total=10,
        category="Low",
    )


# ---------------------------------------------------------------------------
# Invalid and missing dates
# ---------------------------------------------------------------------------
def test_invalid_date_strings_are_handled_safely(db_path):
    artifact_id = _add_artifact(
        db_path, condition_status="Excellent", last_inspection_date="not-a-date"
    )
    _add_restoration(
        db_path,
        artifact_id,
        status="Completed",
        follow_up_required=1,
        next_follow_up_date="garbage",
    )
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result, cond=0, insp=25, rest=6, open_cons=0, damage=0, total=31,
        category="Moderate",
    )


def test_missing_inspection_date_yields_max_inspection_risk(db_path):
    artifact_id = _add_artifact(
        db_path, condition_status="Excellent", last_inspection_date=None
    )
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result, cond=0, insp=25, rest=0, open_cons=0, damage=0, total=25,
        category="Low",
    )


def test_missing_follow_up_date(db_path):
    artifact_id = _add_artifact(db_path, condition_status="Excellent")
    _add_restoration(
        db_path,
        artifact_id,
        status="Completed",
        follow_up_required=1,
        next_follow_up_date=None,
    )
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result, cond=0, insp=0, rest=6, open_cons=0, damage=0, total=6,
        category="Low",
    )


# ---------------------------------------------------------------------------
# Damage keyword matching: both sources, de-duplication, and false positives
# ---------------------------------------------------------------------------
def test_duplicate_damage_keyword_counted_once_across_sources(db_path):
    artifact_id = _add_artifact(
        db_path,
        condition_status="Excellent",
        condition_notes="crack in the base",
    )
    _add_restoration(
        db_path,
        artifact_id,
        status="Completed",
        damage_assessment="cracked surface",
    )
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    assert result["factors"]["damage_risk"] == 1
    assert result["score"] == 1


def test_damage_keyword_from_assessment_only(db_path):
    artifact_id = _add_artifact(
        db_path, condition_status="Excellent", condition_notes=None
    )
    _add_restoration(
        db_path,
        artifact_id,
        status="Completed",
        damage_assessment="corrosion on the edge",
    )
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    assert result["factors"]["damage_risk"] == 1
    assert "corrosion" in result["factor_explanations"]["damage_risk"]


@pytest.mark.parametrize(
    "notes",
    [
        "inactive varnish",
        "noncritical display label",
        "INACTIVE and NONCRITICAL",
    ],
)
def test_damage_keywords_do_not_match_inside_words(db_path, notes):
    artifact_id = _add_artifact(
        db_path, condition_status="Excellent", condition_notes=notes
    )
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    assert result["factors"]["damage_risk"] == 0


def test_damage_keywords_still_match_word_prefix_variants(db_path):
    artifact_id = _add_artifact(
        db_path,
        condition_status="Excellent",
        condition_notes="cracked and embrittled surface",
    )
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    assert result["factors"]["damage_risk"] == 2
    explanation = result["factor_explanations"]["damage_risk"]
    assert "crack" in explanation
    assert "embrittl" in explanation


# ---------------------------------------------------------------------------
# Inspection formula: exact values for 0, 45, 90, 180 and 210 overdue days
# (interval 180, AS_OF 2026-06-30 -> dates below give the stated overdue days)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "last_inspection,expected_insp,total,category",
    [
        ("2026-01-01", 0, 10, "Low"),     # 0 overdue
        ("2025-11-17", 6, 16, "Low"),     # 45 overdue
        ("2025-10-03", 12, 22, "Low"),    # 90 overdue
        ("2025-07-05", 25, 35, "Moderate"),  # 180 overdue
        ("2025-06-05", 25, 35, "Moderate"),  # 210 overdue -> capped at 25
    ],
)
def test_inspection_scaling_and_cap(
    db_path, last_inspection, expected_insp, total, category
):
    artifact_id = _add_artifact(
        db_path, condition_status="Good", last_inspection_date=last_inspection
    )
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result,
        cond=10,
        insp=expected_insp,
        rest=0,
        open_cons=0,
        damage=0,
        total=total,
        category=category,
    )


@pytest.mark.parametrize(
    "interval,last_inspection,expected_insp,total",
    [
        (90, "2026-02-15", 12, 22),   # 45 days overdue
        (365, "2025-04-18", 5, 15),   # 73 days overdue
    ],
)
def test_inspection_uses_artifact_interval(
    db_path, interval, last_inspection, expected_insp, total
):
    artifact_id = _add_artifact(
        db_path,
        condition_status="Good",
        last_inspection_date=last_inspection,
        inspection_interval_days=interval,
    )
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result,
        cond=10,
        insp=expected_insp,
        rest=0,
        open_cons=0,
        damage=0,
        total=total,
        category="Low",
    )


def test_non_positive_inspection_interval_is_clamped_to_one():
    # The schema forbids intervals below 7, so exercise the defensive clamp
    # directly on the helper.
    points, explanation = _inspection_factor("2026-06-29", 0, AS_OF)
    assert points == 0
    assert "interval 1 days" in explanation


def test_non_numeric_inspection_interval_falls_back_to_180():
    points, explanation = _inspection_factor("2025-12-31", "not-a-number", AS_OF)
    assert points == 0
    assert "interval 180 days" in explanation


# ---------------------------------------------------------------------------
# Category boundaries and condition-vs-category independence
# ---------------------------------------------------------------------------
def test_high_band_from_combined_factors(db_path):
    artifact_id = _add_artifact(
        db_path,
        condition_status="Poor",
        condition_notes="crack and tear",
        last_inspection_date="2025-10-03",
    )
    _add_restoration(
        db_path, artifact_id, status="In Progress", follow_up_required=0
    )
    _add_conservation(db_path, artifact_id, status="In Progress")
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result, cond=25, insp=12, rest=12, open_cons=10, damage=2, total=61,
        category="High",
    )


def test_critical_condition_is_not_automatically_critical_category(db_path):
    artifact_id = _add_artifact(db_path, condition_status="Critical")
    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    _assert_risk(
        result, cond=35, insp=0, rest=0, open_cons=0, damage=0, total=35,
        category="Moderate",
    )


@pytest.mark.parametrize(
    "condition,notes,last_inspection,restoration_status,has_open_conservation,"
    "expected_total,expected_category",
    [
        ("Fair", None, "2025-11-17", "Planned", False, 29, "Low"),
        ("Fair", None, "2026-06-01", "On Hold", False, 30, "Moderate"),
        ("Poor", None, "2025-10-03", "In Progress", True, 59, "Moderate"),
        ("Critical", None, "2026-06-01", "On Hold", True, 60, "High"),
        ("Critical", "crack", None, "Planned", True, 79, "High"),
        (
            "Critical",
            "active corrosion flaking crack tear",
            None,
            "On Hold",
            False,
            80,
            "Critical",
        ),
    ],
)
def test_risk_category_boundaries(
    db_path,
    condition,
    notes,
    last_inspection,
    restoration_status,
    has_open_conservation,
    expected_total,
    expected_category,
):
    artifact_id = _add_artifact(
        db_path,
        condition_status=condition,
        condition_notes=notes,
        last_inspection_date=last_inspection,
    )
    if restoration_status:
        _add_restoration(
            db_path, artifact_id, status=restoration_status, follow_up_required=0
        )
    if has_open_conservation:
        _add_conservation(db_path, artifact_id, status="In Progress")

    result = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    assert result["score"] == expected_total
    assert result["score"] == sum(result["factors"].values())
    assert result["category"] == expected_category


# ---------------------------------------------------------------------------
# API behaviour: invalid ids, determinism, details, summary, invariants
# ---------------------------------------------------------------------------
def test_invalid_artifact_id_returns_error(db_path):
    result = calculate_artifact_risk(99999, db_path=db_path, as_of=AS_OF)
    assert "error" in result
    assert "score" not in result


def test_scoring_is_deterministic_with_fixed_as_of(db_path):
    artifact_id = _add_artifact(
        db_path, condition_status="Fair", last_inspection_date="2025-11-17"
    )
    _add_restoration(
        db_path,
        artifact_id,
        status="Planned",
        follow_up_required=1,
        next_follow_up_date="2026-05-31",
    )
    first = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    second = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    assert first == second


@pytest.mark.parametrize(
    "as_of_value",
    [
        date(2026, 6, 30),
        datetime(2026, 6, 30, 23, 59, 59),
        "2026-06-30",
        "2026-06-30T23:59:59",
        "2026-06-30T23:59:59+00:00",
    ],
)
def test_as_of_accepts_supported_input_types(db_path, as_of_value):
    artifact_id = _add_artifact(
        db_path, condition_status="Good", last_inspection_date="2025-11-17"
    )
    expected = calculate_artifact_risk(artifact_id, db_path=db_path, as_of=AS_OF)
    result = calculate_artifact_risk(
        artifact_id, db_path=db_path, as_of=as_of_value
    )
    assert result == expected
    assert result["as_of"] == "2026-06-30"


@pytest.mark.parametrize(
    "bad_as_of",
    [
        "",
        "not-a-date",
        "2026-06-30junk",
        "2026-13-01",
        "2026-02-30",
        "20260630",
        "2026-06",
    ],
)
def test_invalid_as_of_raises_value_error(db_path, bad_as_of):
    artifact_id = _add_artifact(db_path)
    with pytest.raises(ValueError):
        calculate_artifact_risk(artifact_id, db_path=db_path, as_of=bad_as_of)


def test_invalid_as_of_raises_for_bulk_evaluation(db_path):
    with pytest.raises(ValueError):
        evaluate_all_artifacts(db_path=db_path, as_of="not-a-date")


# The schema CHECK constraints prevent storing unknown statuses, so the
# documented fallback branches are exercised directly on the helpers.
def test_unknown_condition_falls_back_to_good_points():
    points, explanation = _condition_factor("Unknown")
    assert points == 10
    assert "fallback" in explanation.lower()


@pytest.mark.parametrize("status", ["Unknown", "Restored"])
def test_unknown_restoration_status_falls_back_to_eight(status):
    risk, explanation = _restoration_record_risk(
        {"status": status, "follow_up_required": 0}, AS_OF
    )
    assert risk == 8
    assert "8 points" in explanation


def test_get_artifact_risk_details_includes_records(db_path):
    artifact_id = _add_artifact(db_path, condition_status="Good")
    _add_conservation(db_path, artifact_id, status="Completed")
    _add_restoration(
        db_path, artifact_id, status="Completed", follow_up_required=0
    )
    details = get_artifact_risk_details(
        artifact_id, db_path=db_path, as_of=AS_OF
    )
    assert details["artifact_id"] == artifact_id
    assert len(details["conservation_records"]) == 1
    assert len(details["restoration_records"]) == 1
    assert 0 <= details["score"] <= 100


def test_all_seeded_artifacts_respect_invariants(db_path):
    seed_data.seed_database(db_path)
    expected_count = _artifact_count(db_path)
    results = evaluate_all_artifacts(db_path=db_path, as_of=AS_OF)
    assert len(results) == expected_count

    for result in results:
        assert "error" not in result
        assert 0 <= result["score"] <= 100
        assert result["score"] == sum(result["factors"].values())
        assert result["category"] in {"Low", "Moderate", "High", "Critical"}
        assert result["recommended_action"]
        for key, maximum in FACTOR_MAXIMUMS.items():
            assert 0 <= result["factors"][key] <= maximum

    # Ordered by artifact_id for determinism.
    ids = [result["artifact_id"] for result in results]
    assert ids == sorted(ids)


def test_risk_summary_counts_all_artifacts(db_path):
    seed_data.seed_database(db_path)
    expected_count = _artifact_count(db_path)
    summary = get_risk_summary(db_path=db_path, as_of=AS_OF)
    assert summary["total_artifacts"] == expected_count
    assert sum(summary["category_counts"].values()) == expected_count
    assert set(summary["factor_averages"]) == set(FACTOR_MAXIMUMS)
    assert 0 <= summary["average_score"] <= 100
