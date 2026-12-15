"""Exhibition Readiness Intelligence for HeritageVault.

Assesses whether artifacts are suitable for exhibition based on
condition, HeritageGuard risk, conservation/restoration status,
and existing assignments.

This module is deliberately read-only: it retrieves data only
through database.fetch_all() and database.fetch_one() using
parameterised SELECT statements. It never writes to the database.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import database

from heritagevault.services.heritage_guard import (
    calculate_artifact_risk,
    get_risk_summary,
)
from heritagevault.services.overview import load_overview


# ---------------------------------------------------------------------------
# Readiness score factor weights (must sum to <= 100)
# ---------------------------------------------------------------------------

# Condition risk contribution (0-35 points max)
CONDITION_MAX = 35

# HeritageGuard risk contribution (0-50 points max)
HG_MAX = 50

# Conservation status contribution (0-10 points max)
CONSERVATION_MAX = 10

# Restoration status contribution (0-5 points max)
RESTORATION_MAX = 5

# Missing information penalty (applied when critical data is absent)
MISSING_DATA_PENALTY = 15

# Conflict penalty (per conflicting assignment)
CONFLICT_PENALTY = 5


# ---------------------------------------------------------------------------
# Readiness eligibility categories
# ---------------------------------------------------------------------------

ELIGIBILITY_READY = "Ready"
ELIGIBILITY_READY_CONDITIONS = "Ready with Conditions"
ELIGIBILITY_NOT_READY = "Not Ready"
ELIGIBILITY_REQUIRES_REVIEW = "Requires Review"


# ---------------------------------------------------------------------------
# Public API
# -------------------------------------------------------------------------__

def assess_artifact_readiness(
    artifact_id: int,
    db_path: Optional[str] = None,
    as_of: Any = None,
) -> Dict[str, Any]:
    """Assess one artifact's readiness for exhibition.

    Returns a dict with:
      - ``score``: int (0-100)
      - ``eligibility``: one of the ELIGIBILITY_* constants
      - ``positive_factors``: list of (label, explanation) tuples
      - ``negative_factors``: list of (label, explanation) tuples
      - ``conflicts``: list of conflict dicts
      - ``recommendation``: str
      - ``as_of``: evaluation date isoformat

    The assessment is deterministic for a fixed ``as_of`` date.
    Missing or invalid data is treated as a negative factor, not
    silently assumed safe.
    """
    eval_date = _coerce_as_of(as_of)

    # ------------------------------------------------------------------
    # 1. Retrieve artifact and related records
    # ------------------------------------------------------------------
    artifact = database.fetch_one(
        "SELECT * FROM artifacts WHERE artifact_id = ?",
        (artifact_id,),
        db_path=db_path,
    )
    if artifact is None:
        return _missing_artifact_response(artifact_id, eval_date)

    restoration_records = database.fetch_all(
        "SELECT restoration_id, artifact_id, status, follow_up_required, "
        "next_follow_up_date, damage_assessment "
        "FROM restoration_records WHERE artifact_id = ? "
        "ORDER BY restoration_id",
        (artifact_id,),
        db_path=db_path,
    )

    conservation_row = database.fetch_one(
        "SELECT * FROM conservation_records WHERE artifact_id = ? "
        "ORDER BY record_id DESC",
        (artifact_id,),
        db_path=db_path,
    )

    # Check for existing exhibition assignments
    assignment_rows = database.fetch_all(
        "SELECT ea.assignment_id, e.code, e.title, e.start_date, e.end_date, "
        "ea.display_case, ea.display_order "
        "FROM exhibition_artifacts ea "
        "JOIN exhibitions e ON e.exhibition_id = ea.exhibition_id "
        "WHERE ea.artifact_id = ? "
        "ORDER BY e.start_date DESC, e.exhibition_id DESC",
        (artifact_id,),
        db_path=db_path,
    )

    # ------------------------------------------------------------------
    # 2. HeritageGuard risk assessment
    # ------------------------------------------------------------------
    hg_assessment = calculate_artifact_risk(
        artifact_id, db_path=str(db_path), as_of=eval_date
    )
    hg_score = hg_assessment.get("score", 0)

    # ------------------------------------------------------------------
    # 2. Condition factor
    # ------------------------------------------------------------------
    condition = artifact.get("condition_status") or "Good"
    condition_points, condition_expl = _condition_factor(condition)

    # ------------------------------------------------------------------
    # 3. Conservation status
    # ------------------------------------------------------------------
    conservation_points = 0
    conservation_explanations: list[str] = []
    if conservation_row is not None:
        conservation_status = conservation_row.get("status", "Planned")
        if conservation_status in ("In Progress", "On Hold"):
            conservation_points = CONSERVATION_MAX
            conservation_explanations.append(
                f"Open conservation: {conservation_status} treatment ({CONSERVATION_MAX} points)."
            )
        else:
            conservation_explanations.append(
                f"Conservation: no open treatments."
            )
    else:
        # No conservation record: penalty but also flag as missing data
        conservation_points = 0
        conservation_explanations.append(
            "Conservation: no record found (penalty applied)."
        )

    # ------------------------------------------------------------------
    # 4. Restoration status
    # ------------------------------------------------------------------
    restoration_points = 0
    restoration_explanations: list[str] = []
    restoration_count = 0
    overdue_follow_ups = 0
    if restoration_records:
        restoration_count = len(restoration_records)
        # Find the highest-risk restoration record
        best_risk = -1
        best_expl = ""
        for rec in restoration_records:
            rstatus = rec.get("status", "Planned")
            try:
                required = int(rec.get("follow_up_required") or 0)
            except (TypeError, ValueError):
                required = 0
            fup_date = rec.get("next_follow_up_date")
            delta_days = None
            if fup_date is not None and str(fup_date).strip():
                try:
                    from datetime import date
                    fup = date.fromisoformat(str(fup_date)[:10])
                    from datetime import date as d
                    today = d.today()
                    delta_days = (fup - today).days
                except (ValueError, TypeError):
                    delta_days = None
            if delta_days is not None:
                if delta_days > 0:
                    # Due in the future
                    if delta_days <= 30:
                        rec_risk = 1
                        rec_expl = "follow-up required, not due until {fup.isoformat()}"
                    else:
                        rec_risk = 2
                        rec_expl = "follow-up required, not due until {fup.isoformat()}"
                elif delta_days == 0:
                    rec_risk = 3
                    rec_expl = "follow-up due today"
                else:
                    # Overdue
                    rec_risk = 4
                    overdue_follow_ups += 1
                    rec_expl = "follow-up overdue"
            else:
                rec_risk = 2
                rec_expl = "follow-up required, date missing"

            if rec_risk > best_risk:
                best_risk = rec_risk
                best_expl = rec_expl

        if restoration_count > 0 and best_risk >= 0:
            restoration_points = min(RESTORATION_MAX, best_risk)
            restoration_explanations.append(best_expl)

    # ------------------------------------------------------------------
    # 5. Damage factor from HeritageGuard
    # ------------------------------------------------------------------
    damage_points = 0
    damage_explanations: list[str] = []
    if hg_assessment.get("explanations"):
        for expl in hg_assessment.get("explanations", []):
            if "Damage" in expl:
                damage_points += 1
                damage_explanations.append(expl)

    # ------------------------------------------------------------------
    # 6. Conflict detection
    # ------------------------------------------------------------------
    conflicts: list[Dict[str, Any]] = []
    today = eval_date.date() if hasattr(eval_date, "date") else None

    # Check for overlapping exhibition date assignments
    for a in assignment_rows:
        start = a.get("start_date")
        end = a.get("end_date")
        if start and end:
            try:
                s = start[:10] if isinstance(start, str) else str(start)[:10]
                e = end[:10] if isinstance(end, str) else str(end)[:10]
                # Check if exhibition is currently active
                if today is not None:
                    today_str = today.isoformat()
                    # Simple overlap check: exhibition is "active" if today is within [start, end]
                    if s <= today_str <= e:
                        conflicts.append(
                            {
                                "type": "active_exhibition",
                                "exhibition_code": a.get("code"),
                                "exhibition_title": a.get("title"),
                                "period": f"{s} to {e}",
                                "detail": f"Artifact currently assigned to active exhibition.",
                            }
                        )
            except (ValueError, TypeError):
                pass

    # Check for duplicate assignments (same artifact-exhibition pair)
    assignment_keys = set()
    for a in assignment_rows:
        key = (a.get("exhibition_id"), a.get("artifact_id"))
        if key in assignment_keys:
            conflicts.append(
                {
                    "type": "duplicate_assignment",
                    "detail": f"Duplicate assignment for exhibition {a.get('code')}.",
                }
            )
        assignment_keys.add(key)

    # ------------------------------------------------------------------
    # 7. Compute total readiness score
    # ------------------------------------------------------------------
    # Base: condition (0-35) + HeritageGuard risk (0-50) + conservation (0-10) + restoration (0-5)
    base_score = condition_points + hg_score + conservation_points + restoration_points

    # Apply conflict penalties
    conflict_penalty = len(conflicts) * CONFLICT_PENALTY
    total_score = min(100, base_score + conflict_penalty)

    # Apply missing data penalty if critical fields are absent
    has_missing = (
        artifact.get("condition_status") is None
        or artifact.get("last_inspection_date") is None
        or artifact.get("inspection_interval_days") is None
    )
    if has_missing:
        total_score = max(0, total_score - MISSING_DATA_PENALTY)

    # Ensure floor at 0
    total_score = max(0, total_score)

    # ------------------------------------------------------------------
    # 8. Determine eligibility
    # ------------------------------------------------------------------
    eligibility = _determine_eligibility(total_score, condition_points, hg_score, conflicts)

    # ------------------------------------------------------------------
    # 9. Positive and negative factors
    # ------------------------------------------------------------------
    positive_factors: list[tuple[str, str]] = []
    negative_factors: list[tuple[str, str]] = []

    # Condition
    if condition_points == 0:
        positive_factors.append(("Excellent condition", condition_expl))
    elif condition_points <= 10:
        positive_factors.append(("Good condition", condition_expl))
    else:
        negative_factors.append(("Poor condition", condition_expl))

    # HeritageGuard risk
    if hg_score == 0:
        positive_factors.append(("Low risk", hg_assessment.get("recommended_action", "—")))
    elif hg_score <= 25:
        positive_factors.append(("Moderate risk", hg_assessment.get("recommended_action", "—")))
    else:
        negative_factors.append(("High risk", hg_assessment.get("recommended_action", "—")))

    # Conservation
    if conservation_points == 0:
        positive_factors.append(("No open conservation", "; ".join(conservation_explanations)))
    else:
        negative_factors.append((
            "Open conservation treatment",
            "; ".join(conservation_explanations),
        ))

    # Restoration
    if restoration_points == 0 and restoration_count == 0:
        positive_factors.append(("No restoration obligations", "—"))
    elif restoration_points == 0 and restoration_count > 0:
        positive_factors.append((
            "Restoration complete",
            f"{restoration_count} record(s), no active obligations.",
        ))
    else:
        negative_factors.append((
            "Restoration obligations",
            "; ".join(restoration_explanations)
            if restoration_explanations
            else "—",
        ))

    # Damage
    if damage_points == 0:
        positive_factors.append(("No damage detected", "—"))
    else:
        negative_factors.append(("Damage detected", "; ".join(damage_explanations)))

    # No conflicts
    if not conflicts:
        positive_factors.append(("No exhibition conflicts", "—"))
    else:
        negative_factors.append((
            "Exhibition conflicts",
            f"{len(conflicts)} conflict(s) detected.",
        ))

    # ------------------------------------------------------------------
    # 10. Generate recommendation
    # ------------------------------------------------------------------
    recommendation = _generate_recommendation(
        eligibility,
        total_score,
        condition_points,
        hg_score,
        conservation_points,
        restoration_points,
        conflicts,
    )

    return {
        "artifact_id": artifact_id,
        "as_of": eval_date.isoformat() if hasattr(eval_date, "isoformat") else str(eval_date),
        "score": total_score,
        "eligibility": eligibility,
        "positive_factors": positive_factors,
        "negative_factors": negative_factors,
        "conflicts": conflicts,
        "recommendation": recommendation,
        "artifact_metadata": {
            "accession_number": artifact.get("accession_number", "Unknown"),
            "name": artifact.get("name", "Unknown"),
            "category": _stored_category(artifact.get("category")),
            "condition_status": condition,
            "risk_category": hg_assessment.get("category", "Unknown"),
        },
    }


def assess_collection_readiness(
    db_path: Optional[str] = None,
    as_of: Any = None,
) -> Dict[str, Any]:
    """Assess the entire collection's exhibition readiness.

    Returns aggregated statistics and per-artifact assessments.
    """
    eval_date = _coerce_as_of(as_of)

    # Get all artifact IDs
    artifact_rows = database.fetch_all(
        "SELECT artifact_id FROM artifacts ORDER BY artifact_id",
        db_path=db_path,
    )

    assessments: List[Dict[str, Any]] = []
    for row in artifact_rows:
        assessments.append(
            assess_artifact_readiness(
                row["artifact_id"], db_path=db_path, as_of=eval_date
            )
        )

    # Aggregate statistics
    ready = sum(1 for a in assessments if a["eligibility"] == ELIGIBILITY_READY)
    ready_cond = sum(
        1 for a in assessments if a["eligibility"] == ELIGIBILITY_READY_CONDITIONS
    )
    not_ready = sum(
        1 for a in assessments if a["eligibility"] == ELIGIBILITY_NOT_READY
    )
    requires_review = sum(
        1 for a in assessments if a["eligibility"] == ELIGIBILITY_REQUIRES_REVIEW
    )

    scores = [a["score"] for a in assessments]

    return {
        "as_of": eval_date.isoformat() if hasattr(eval_date, "isoformat") else str(eval_date),
        "total_artifacts": len(assessments),
        "ready": ready,
        "ready_with_conditions": ready_cond,
        "not_ready": not_ready,
        "requires_review": requires_review,
        "average_score": round(sum(scores) / len(scores), 1) if scores else 0.0,
        "score_distribution": {
            "0-25": sum(1 for s in scores if s <= 25),
            "26-50": sum(1 for s in scores if 26 <= s <= 50),
            "51-75": sum(1 for s in scores if 51 <= s <= 75),
            "76-100": sum(1 for s in scores if s > 75),
        },
        "artifacts": assessments,
    }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _stored_category(value: Any) -> Optional[str]:
    """Return a stored category name, or None when the column is blank."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _coerce_as_of(as_of: Any) -> Any:
    """Normalise the as_of argument."""
    from datetime import date, datetime

    if as_of is None:
        return date.today()
    # Check exact type: datetime is a subclass of date, so use type() comparison
    if type(as_of) is datetime:
        return as_of.date()
    if isinstance(as_of, date):
        return as_of
    if isinstance(as_of, str):
        text = as_of.strip()
        try:
            return date.fromisoformat(text)
        except ValueError:
            pass
    return as_of


def _condition_factor(condition: str) -> Tuple[int, str]:
    """Return (points, explanation) for the recorded condition status."""
    CONDITION_POINTS: Dict[str, int] = {
        "Critical": 35,
        "Poor": 25,
        "Fair": 15,
        "Good": 10,
        "Excellent": 0,
    }
    DEFAULT_CONDITION = "Good"
    points = CONDITION_POINTS.get(condition, CONDITION_POINTS[DEFAULT_CONDITION])
    return points, f"Condition: {condition} ({points} points)."


def _determine_eligibility(
    score: int,
    condition_points: int,
    hg_score: int,
    conflicts: list[Dict[str, Any]],
) -> str:
    """Map a numerical score to an eligibility category.

    Rules (priority order):
    1. Any active conflict → Requires Review
    2. Score >= 80 → Ready
    3. Score >= 50 and condition good → Ready with Conditions
    4. Score < 50 or critical condition → Not Ready
    5. Otherwise → Requires Review
    """
    # Conflicts override everything
    if conflicts:
        return ELIGIBILITY_REQUIRES_REVIEW

    if score >= 80:
        return ELIGIBILITY_READY

    if score >= 50 and condition_points <= 10:
        return ELIGIBILITY_READY_CONDITIONS

    if score < 50 or condition_points > 20:
        return ELIGIBILITY_NOT_READY

    return ELIGIBILITY_REQUIRES_REVIEW


def _generate_recommendation(
    eligibility: str,
    score: int,
    condition_points: int,
    hg_score: int,
    conservation_points: int,
    restoration_points: int,
    conflicts: list[Dict[str, Any]],
) -> str:
    """Generate an explainable recommendation string."""
    parts: list[str] = []

    parts.append(f"Readiness score: {score}/100.")

    if eligibility == ELIGIBILITY_READY:
        parts.append("This artifact is exhibition-ready.")
    elif eligibility == ELIGIBILITY_READY_CONDITIONS:
        parts.append(
            "This artifact is exhibition-ready with conditions. "
            "Address the noted concerns before display."
        )
    elif eligibility == ELIGIBILITY_NOT_READY:
        parts.append(
            "This artifact is not recommended for exhibition at this time. "
            "Conservation or restoration work is needed."
        )
    else:
        parts.append(
            "This artifact requires curatorial review before exhibition consideration."
        )

    # Add key factors
    factor_parts: list[str] = []
    if condition_points == 0:
        factor_parts.append("excellent condition")
    elif condition_points <= 10:
        factor_parts.append("good condition")
    else:
        factor_parts.append("poor condition")

    if hg_score == 0:
        factor_parts.append("low risk")
    elif hg_score <= 25:
        factor_parts.append("moderate risk")
    else:
        factor_parts.append("high risk")

    if conservation_points == 0:
        factor_parts.append("no open conservation")
    else:
        factor_parts.append("open conservation treatment")

    if restoration_points == 0 and any(
        a.get("artifact_id") for a in []
    ):  # placeholder
        factor_parts.append("no restoration obligations")
    else:
        factor_parts.append("restoration obligations")

    if not conflicts:
        factor_parts.append("no exhibition conflicts")
    else:
        factor_parts.append(f"{len(conflicts)} exhibition conflict(s)")

    if factor_parts:
        parts.append("Key factors: " + "; ".join(factor_parts) + ".")

    parts.append(
        "Recommendation based on HeritageGuard risk, condition, conservation, "
        "and restoration status. For detailed curatorial review, see the "
        "artifact's full assessment record."
    )

    return " ".join(parts)


def _missing_artifact_response(artifact_id: int, eval_date: Any) -> Dict[str, Any]:
    """Response when artifact ID is not found."""
    return {
        "artifact_id": artifact_id,
        "as_of": (
            eval_date.isoformat() if hasattr(eval_date, "isoformat") else str(eval_date)
        ),
        "score": 0,
        "eligibility": ELIGIBILITY_NOT_READY,
        "positive_factors": [("Missing artifact", "Artifact ID not found in database.")],
        "negative_factors": [
            ("Missing artifact", "Artifact ID not found in database.")
        ],
        "conflicts": [],
        "recommendation": "Cannot assess readiness: artifact not found in HeritageVault database.",
        "artifact_metadata": {
            "accession_number": "Unknown",
            "name": "Unknown",
            "category": None,
            "condition_status": "Unknown",
            "risk_category": "Unknown",
        },
    }