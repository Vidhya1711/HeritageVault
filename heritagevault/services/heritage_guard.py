"""HeritageGuard - Explainable Artifact Risk Intelligence.

This module produces a deterministic, explainable risk score between 0 and 100
for a museum artifact. The score is the sum of five independent factors:

1. Condition risk      (0-35) - how bad the recorded physical condition is.
2. Inspection risk     (0-25) - how overdue the scheduled inspection is.
3. Restoration risk     (0-25) - status + follow-up obligations of restoration.
4. Open conservation   (0-10) - whether a conservation treatment is still open.
5. Damage risk          (0-5) - documented damage keywords in free-text fields.

The factor maximums sum to exactly 100, so the total is always in range.

This is a transparent heuristic designed to help prioritise curatorial review.
It is NOT a scientifically validated conservation assessment.

The module contains no Streamlit code. It only reads the database through the
existing helpers in ``database.py`` and returns plain dictionaries, which a UI
layer can render later.

Date contract
-------------
All public functions accept an optional ``as_of`` value (``date``, ``datetime``,
or an ISO date/datetime string). Invalid values raise ``ValueError``.

Performance note
----------------
Scoring currently issues a few queries per artifact (an N+1 pattern). Bulk
loading is a documented future optimization; the public behaviour is unchanged.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

import database


# ---------------------------------------------------------------------------
# Factor maximums (these must add up to 100)
# ---------------------------------------------------------------------------
CONDITION_MAX = 35
INSPECTION_MAX = 25
RESTORATION_MAX = 25
OPEN_CONSERVATION_MAX = 10
DAMAGE_MAX = 5

# Condition points by recorded condition status.  Higher = worse condition.
CONDITION_POINTS: Dict[str, int] = {
    "Critical": 35,
    "Poor": 25,
    "Fair": 15,
    "Good": 10,
    "Excellent": 0,
}
DEFAULT_CONDITION = "Good"
DEFAULT_CONDITION_POINTS = CONDITION_POINTS[DEFAULT_CONDITION]

# Base restoration points by restoration status (before follow-up points).
RESTORATION_BASE_POINTS: Dict[str, int] = {
    "Completed": 0,
    "Planned": 8,
    "In Progress": 12,
    "On Hold": 15,
    "Cancelled": 0,
}
DEFAULT_RESTORATION_BASE = 8

# Follow-up point schedule (see the approved design).
FOLLOW_UP_FUTURE_POINTS = 3
FOLLOW_UP_MISSING_DATE_POINTS = 6
FOLLOW_UP_DUE_TODAY_POINTS = 8
FOLLOW_UP_OVERDUE_BASE = 8
FOLLOW_UP_OVERDUE_CAP = 15
FOLLOW_UP_OVERDUE_STEP_DAYS = 30

# Default inspection interval when the column is missing or invalid.
DEFAULT_INSPECTION_INTERVAL_DAYS = 180

# Damage keywords. ``embrittl`` intentionally matches "embrittled"/"embrittlement".
DAMAGE_KEYWORDS = frozenset(
    {"active", "critical", "corrosion", "flaking", "crack", "tear", "embrittl"}
)

# Match each keyword at the start of a word so that embedded substrings such as
# "inactive" (inside "active") or "noncritical" (inside "critical") do not count
# as damage. The prefix form still matches legitimate variants such as
# "cracked" and "embrittled".
DAMAGE_PATTERNS = {
    keyword: re.compile(rf"\b{re.escape(keyword)}")
    for keyword in DAMAGE_KEYWORDS
}

# Risk bands: (minimum score, category, recommended action).
_RISK_BANDS: Tuple[Tuple[int, str, str], ...] = (
    (80, "Critical", "Immediate conservator review; prioritize display removal or restoration."),
    (60, "High", "Priority conservator review; reassess the conservation schedule."),
    (30, "Moderate", "Schedule a conservator review within six months."),
    (0, "Low", "Routine monitoring during the next scheduled inspection."),
)

# The five factor keys, in a fixed order, used for summaries and validation.
FACTOR_KEYS: Tuple[str, ...] = (
    "condition_risk",
    "inspection_risk",
    "restoration_risk",
    "open_conservation_risk",
    "damage_risk",
)


# ---------------------------------------------------------------------------
# Date helpers
# ---------------------------------------------------------------------------
_DATE_ONLY_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_DATETIME_PREFIX_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}[T ]")


def _parse_date(value: Any) -> Optional[date]:
    """Return a ``date`` from a stored value, or ``None`` if unusable.

    Accepts ``date``/``datetime`` objects, exact ``YYYY-MM-DD`` strings, and
    valid ISO datetime strings such as ``"2026-06-30T12:00:00"``. Malformed
    values, including strings with trailing junk, return ``None`` rather than a
    partially parsed date. Never invents a date.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    try:
        if _DATE_ONLY_PATTERN.fullmatch(text):
            return date.fromisoformat(text)
        if not _DATETIME_PREFIX_PATTERN.match(text):
            return None
        return datetime.fromisoformat(text).date()
    except (ValueError, TypeError):
        return None


def _coerce_as_of(as_of: Any) -> date:
    """Normalise the optional ``as_of`` argument to a concrete ``date``.

    Accepts ``date``, ``datetime``, or an ISO date/datetime string. ``None``
    means today. Raises ``ValueError`` for anything that cannot be parsed
    strictly, so malformed dates never silently change the assessment date.
    """
    if as_of is None:
        return date.today()
    if isinstance(as_of, datetime):
        return as_of.date()
    if isinstance(as_of, date):
        return as_of
    parsed = _parse_date(as_of)
    if parsed is None:
        raise ValueError(f"Invalid as_of date: {as_of!r}")
    return parsed


def _categorize(score: int) -> Tuple[str, str]:
    """Map a total score to (category, recommended action)."""
    for minimum, category, action in _RISK_BANDS:
        if score >= minimum:
            return category, action
    # The lowest band starts at 0, so this is unreachable, but kept safe.
    return "Low", _RISK_BANDS[-1][2]


# ---------------------------------------------------------------------------
# Factor 1: condition (0-35)
# ---------------------------------------------------------------------------
def _condition_factor(condition: Optional[str]) -> Tuple[int, str]:
    """Return (points, explanation) for the recorded condition status."""
    if condition in CONDITION_POINTS:
        points = CONDITION_POINTS[condition]
        return points, f"Condition: {condition} ({points} points)."

    # Unknown or missing condition: use the documented Good fallback.
    return (
        DEFAULT_CONDITION_POINTS,
        f"Condition: unrecognised value {condition!r}; using Good fallback "
        f"({DEFAULT_CONDITION_POINTS} points).",
    )


# ---------------------------------------------------------------------------
# Factor 2: inspection overdue (0-25)
# ---------------------------------------------------------------------------
def _inspection_factor(
    last_inspection: Any,
    interval_days: Any,
    as_of: date,
) -> Tuple[int, str]:
    """Return (points, explanation) for inspection overdue risk.

    The scale is linear against the artifact's own inspection interval and uses
    integer floor division, so results are deterministic:

        points = min(25, (overdue_days * 25) // interval_days)

    A missing or unparseable inspection date yields the maximum 25 points. We do
    not invent a date; we simply record that no valid date exists.
    """
    interval = interval_days
    if (
        interval is None
        or isinstance(interval, bool)
        or not isinstance(interval, (int, float))
    ):
        interval = DEFAULT_INSPECTION_INTERVAL_DAYS
    try:
        interval = max(1, int(interval))
    except (TypeError, ValueError, OverflowError):
        interval = DEFAULT_INSPECTION_INTERVAL_DAYS

    inspected = _parse_date(last_inspection)
    if inspected is None:
        return (
            INSPECTION_MAX,
            f"Inspection: no valid inspection date on record "
            f"({INSPECTION_MAX} points).",
        )

    days_since = (as_of - inspected).days
    if days_since <= interval:
        return (
            0,
            f"Inspection: up to date ({days_since} days since last inspection, "
            f"interval {interval} days).",
        )

    overdue_days = days_since - interval
    raw_points = (overdue_days * INSPECTION_MAX) // interval
    points = min(INSPECTION_MAX, raw_points)
    return (
        points,
        f"Inspection: {overdue_days} day(s) overdue "
        f"(interval {interval} days, {points} points).",
    )


# ---------------------------------------------------------------------------
# Factor 3: restoration status + follow-up (0-25)
# ---------------------------------------------------------------------------
def _follow_up_factor(record: Dict[str, Any], as_of: date) -> Tuple[int, str]:
    """Return (points, explanation) for one record's follow-up obligation."""
    required = record.get("follow_up_required")
    try:
        required = int(required or 0)
    except (TypeError, ValueError):
        required = 0

    if required == 0:
        return 0, "follow-up not required"

    raw_date = record.get("next_follow_up_date")
    if raw_date is None or not str(raw_date).strip():
        return FOLLOW_UP_MISSING_DATE_POINTS, "follow-up required, date missing"

    next_date = _parse_date(raw_date)
    if next_date is None:
        return FOLLOW_UP_MISSING_DATE_POINTS, "follow-up required, date unparseable"

    delta_days = (next_date - as_of).days
    if delta_days > 0:
        return (
            FOLLOW_UP_FUTURE_POINTS,
            f"follow-up required, not due until {next_date.isoformat()}",
        )
    if delta_days == 0:
        return FOLLOW_UP_DUE_TODAY_POINTS, "follow-up due today"

    overdue_days = -delta_days
    points = min(
        FOLLOW_UP_OVERDUE_CAP,
        FOLLOW_UP_OVERDUE_BASE + overdue_days // FOLLOW_UP_OVERDUE_STEP_DAYS,
    )
    return points, f"follow-up overdue by {overdue_days} day(s)"


def _restoration_record_risk(record: Dict[str, Any], as_of: date) -> Tuple[int, str]:
    """Return (risk, explanation) for a single restoration record."""
    status = record.get("status") or "Planned"

    # A cancelled restoration is not an open obligation: it contributes no risk
    # and its follow-up fields are deliberately ignored.
    if status == "Cancelled":
        return 0, "status Cancelled (0 points; follow-up ignored)"

    base = RESTORATION_BASE_POINTS.get(status, DEFAULT_RESTORATION_BASE)
    follow_up_points, follow_up_reason = _follow_up_factor(record, as_of)
    record_risk = min(RESTORATION_MAX, base + follow_up_points)
    explanation = (
        f"status {status} ({base} points) + {follow_up_reason} "
        f"({follow_up_points} points) = {record_risk} points"
    )
    return record_risk, explanation


def _restoration_factor(
    records: List[Dict[str, Any]],
    as_of: date,
) -> Tuple[int, str, int]:
    """Return (points, explanation, record_count) for all restoration records.

    Multiple records are combined by taking the single highest per-record risk,
    never by summing. This deliberately avoids double-counting history: an old
    completed record with no follow-up contributes 0 and cannot inflate the
    score.
    """
    if not records:
        return 0, "Restoration: no restoration records.", 0

    evaluated = [_restoration_record_risk(record, as_of) for record in records]
    points, explanation = max(evaluated, key=lambda item: item[0])
    points = min(RESTORATION_MAX, points)
    summary = (
        f"Restoration: highest of {len(records)} record(s) - {explanation}."
    )
    return points, summary, len(records)


# ---------------------------------------------------------------------------
# Factor 4: open conservation treatments (0-10)
# ---------------------------------------------------------------------------
def _open_conservation_factor(
    artifact_id: int,
    db_path: Optional[str] = None,
) -> Tuple[int, str]:
    """Return (points, explanation) based on whether any treatment is open."""
    row = database.fetch_one(
        "SELECT COUNT(*) AS open_count FROM conservation_records "
        "WHERE artifact_id = ? AND status IN ('Planned', 'In Progress', 'On Hold')",
        (artifact_id,),
        db_path=db_path,
    )
    count = int(row["open_count"]) if row and row.get("open_count") is not None else 0
    if count > 0:
        return (
            OPEN_CONSERVATION_MAX,
            f"Open conservation: {count} treatment(s) still open "
            f"({OPEN_CONSERVATION_MAX} points).",
        )
    return 0, "Open conservation: no open treatments."


# ---------------------------------------------------------------------------
# Factor 5: documented damage keywords (0-5)
# ---------------------------------------------------------------------------
def _damage_factor(
    condition_notes: Optional[str],
    restoration_records: List[Dict[str, Any]],
) -> Tuple[int, str]:
    """Return (points, explanation) from combined damage free-text fields.

    Both ``artifacts.condition_notes`` and every restoration record's
    ``damage_assessment`` are scanned. A *set* of distinct keywords is used, so a
    keyword repeated across fields or records is counted only once.
    """
    parts: List[str] = []
    if condition_notes and str(condition_notes).strip():
        parts.append(str(condition_notes))
    for record in restoration_records:
        assessment = record.get("damage_assessment")
        if assessment and str(assessment).strip():
            parts.append(str(assessment))

    combined = " ".join(parts).lower()
    found = sorted(
        keyword
        for keyword, pattern in DAMAGE_PATTERNS.items()
        if pattern.search(combined)
    )
    points = min(DAMAGE_MAX, len(found))

    if points:
        return (
            points,
            f"Damage: keywords detected ({', '.join(found)}) "
            f"({points} points).",
        )
    return 0, "Damage: no damage keywords detected."


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def calculate_artifact_risk(
    artifact_id: int,
    db_path: Optional[str] = None,
    as_of: Any = None,
) -> Dict[str, Any]:
    """Calculate the HeritageGuard risk assessment for one artifact.

    Parameters
    ----------
    artifact_id:
        Primary key of the artifact to evaluate.
    db_path:
        Optional path to a SQLite database. Defaults to the configured database.
    as_of:
        Optional evaluation date (``date``/``datetime``/ISO string). Defaults to
        today. Supplying a fixed date makes the result fully deterministic.

    Raises
    ------
    ValueError
        If ``as_of`` is supplied but cannot be parsed strictly.

    Returns
    -------
    dict
        On success: ``score``, ``category``, ``recommended_action``, numeric
        ``factors``, per-factor ``factor_explanations``, a nonzero-only
        ``explanations`` list, and artifact metadata. On failure (unknown ID):
        a dict containing an ``error`` key.
    """
    eval_date = _coerce_as_of(as_of)

    artifact = database.fetch_one(
        "SELECT * FROM artifacts WHERE artifact_id = ?",
        (artifact_id,),
        db_path=db_path,
    )
    if artifact is None:
        return {
            "artifact_id": artifact_id,
            "error": f"Artifact ID {artifact_id} not found.",
        }

    restoration_records = database.fetch_all(
        "SELECT restoration_id, artifact_id, status, follow_up_required, "
        "next_follow_up_date, damage_assessment "
        "FROM restoration_records WHERE artifact_id = ? "
        "ORDER BY restoration_id",
        (artifact_id,),
        db_path=db_path,
    )

    condition = artifact.get("condition_status") or DEFAULT_CONDITION
    condition_points, condition_expl = _condition_factor(condition)

    inspection_points, inspection_expl = _inspection_factor(
        artifact.get("last_inspection_date"),
        artifact.get("inspection_interval_days"),
        eval_date,
    )

    restoration_points, restoration_expl, restoration_count = _restoration_factor(
        restoration_records, eval_date
    )

    open_points, open_expl = _open_conservation_factor(artifact_id, db_path)

    damage_points, damage_expl = _damage_factor(
        artifact.get("condition_notes"), restoration_records
    )

    factors: Dict[str, int] = {
        "condition_risk": condition_points,
        "inspection_risk": inspection_points,
        "restoration_risk": restoration_points,
        "open_conservation_risk": open_points,
        "damage_risk": damage_points,
    }

    factor_explanations: Dict[str, str] = {
        "condition_risk": condition_expl,
        "inspection_risk": inspection_expl,
        "restoration_risk": restoration_expl,
        "open_conservation_risk": open_expl,
        "damage_risk": damage_expl,
    }

    total = min(100, max(0, sum(factors.values())))
    category, action = _categorize(total)

    # Provide a human-readable reason for every nonzero contribution only.
    explanations = [
        factor_explanations[key] for key in FACTOR_KEYS if factors[key] > 0
    ]

    return {
        "artifact_id": artifact_id,
        "accession_number": artifact.get("accession_number", "Unknown"),
        "artifact_name": artifact.get("name", "Unknown"),
        "condition_status": condition,
        "as_of": eval_date.isoformat(),
        "score": total,
        "category": category,
        "recommended_action": action,
        "factors": factors,
        "factor_explanations": factor_explanations,
        "explanations": explanations,
        "restoration_record_count": restoration_count,
    }


def evaluate_all_artifacts(
    db_path: Optional[str] = None,
    as_of: Any = None,
) -> List[Dict[str, Any]]:
    """Evaluate every artifact, ordered by ``artifact_id`` for determinism.

    Raises ``ValueError`` when ``as_of`` cannot be parsed strictly.
    """
    eval_date = _coerce_as_of(as_of)
    rows = database.fetch_all(
        "SELECT artifact_id FROM artifacts ORDER BY artifact_id",
        (),
        db_path=db_path,
    )
    # Performance note: each artifact is scored with its own small queries
    # (N+1). Bulk-loading is a documented future optimization; behaviour is
    # intentionally unchanged for now.
    return [
        calculate_artifact_risk(int(row["artifact_id"]), db_path, eval_date)
        for row in rows
    ]


def get_risk_summary(
    db_path: Optional[str] = None,
    as_of: Any = None,
) -> Dict[str, Any]:
    """Return an aggregated risk summary across all artifacts.

    Raises ``ValueError`` when ``as_of`` cannot be parsed strictly.
    """
    results = evaluate_all_artifacts(db_path, as_of)

    category_counts: Dict[str, int] = {
        "Low": 0,
        "Moderate": 0,
        "High": 0,
        "Critical": 0,
    }
    factor_sums: Dict[str, int] = {key: 0 for key in FACTOR_KEYS}
    total_score = 0
    evaluated = 0

    for result in results:
        if "error" in result:
            continue
        category_counts[result["category"]] = (
            category_counts.get(result["category"], 0) + 1
        )
        total_score += int(result["score"])
        for key in FACTOR_KEYS:
            factor_sums[key] += int(result["factors"][key])
        evaluated += 1

    return {
        "total_artifacts": evaluated,
        "category_counts": category_counts,
        "average_score": round(total_score / evaluated, 1) if evaluated else 0.0,
        "factor_averages": {
            key: round(value / evaluated, 1) if evaluated else 0.0
            for key, value in factor_sums.items()
        },
    }


def get_artifact_risk_details(
    artifact_id: int,
    db_path: Optional[str] = None,
    as_of: Any = None,
) -> Dict[str, Any]:
    """Return the risk assessment plus the artifact's full treatment context.

    Raises ``ValueError`` when ``as_of`` cannot be parsed strictly.
    """
    assessment = calculate_artifact_risk(artifact_id, db_path, as_of)
    if "error" in assessment:
        return assessment

    conservation_records = database.fetch_all(
        "SELECT * FROM conservation_records WHERE artifact_id = ? "
        "ORDER BY record_id",
        (artifact_id,),
        db_path=db_path,
    )
    restoration_records = database.fetch_all(
        "SELECT * FROM restoration_records WHERE artifact_id = ? "
        "ORDER BY restoration_id",
        (artifact_id,),
        db_path=db_path,
    )

    assessment["conservation_records"] = conservation_records
    assessment["restoration_records"] = restoration_records
    return assessment
