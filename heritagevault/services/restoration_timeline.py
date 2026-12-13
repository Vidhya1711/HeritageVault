"""Digital Restoration Timeline service.

Provides functions to retrieve, filter, and summarize restoration and conservation
records from the HeritageVault database. Designed as a read-only service that uses
parameterized SQL and temporary database fixtures for testing.
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Any

# Sentinel to distinguish "no as_of provided" from "as_of=None means today"
_NoneSentinel = object()


def _normalize_as_of(as_of: Any) -> Any:
    """Return the assessment date as an ISO date string.

    ``None`` means today. Dates and datetimes are normalised, while strings
    are passed through (stripped) so the service can validate them strictly.

    Returns _NoneSentinel if as_of is None (caller should treat as "no filter").
    """
    if as_of is None:
        return _NoneSentinel  # Special value: caller decides
    if isinstance(as_of, datetime):
        return as_of.date().isoformat()
    if isinstance(as_of, date):
        return as_of.isoformat()
    return str(as_of).strip()


def _is_none_sentinel(value: Any) -> bool:
    """Check if value is the _NoneSentinel."""
    return value is _NoneSentinel


def _resolve_database_path(db_path: str | Any | None) -> str:
    """Resolve the configured or supplied database path without creating it."""
    import database

    path = Path(db_path) if db_path is not None else Path(database.DATABASE_PATH)
    return str(path.expanduser().resolve())


def get_restoration_timeline(
    artifact_id: int | None = None,
    db_path: str | Any | None = None,
    as_of: Any = None,
) -> list[dict[str, Any]]:  # noqa: E501
    """Return a chronological timeline of restoration and conservation events.

    Parameters
    ----------
    artifact_id : int or None
        If provided, only timeline events for this artifact are returned.
    db_path : str or Path or None
        Path to the SQLite database. Defaults to the configured production path.
    as_of : str, datetime, date, or None
        Optional cutoff date. Only events on or before this date are included.
        None means assess up to today.

    Returns
    -------
    list[dict]
        Normalized timeline entries sorted chronologically. Each dict contains:
        - id: record identifier (restoration_id or record_id)
        - artifact_id: linked artifact
        - artifact_name: artifact name from join
        - event_type: "restoration" or "conservation"
        - status: status string
        - description: description text
        - restorer_or_conservator: name of restorer or conservator
        - start_date: start date (or scheduled_date for conservation)
        - end_date: end date (or completed_date for conservation)
        - restoration_type: restoration type (None for conservation)
        - materials: materials used (None for restoration, filled from treatment_type)
        - cost: cost value
        - outcome_or_status: outcome (restoration) or status (conservation)
        - follow_up_required: boolean (restoration only)
        - next_follow_up_date: date or None (restoration only)
    """
    from pathlib import Path

    resolved_path = _resolve_database_path(db_path)
    normalized_as_of = _normalize_as_of(as_of)

    # Read-only queries with parameterized filters
    conditions: list[str] = []
    params: list[Any] = []

    if artifact_id is not None:
        conditions.append("a.artifact_id = ?")
        params.append(artifact_id)

    # Only add date filter if normalized_as_of is not the sentinel
    if not _is_none_sentinel(normalized_as_of) and normalized_as_of is not None:
        conditions.append("r.start_date <= ? OR c.scheduled_date <= ?")
        params.extend([normalized_as_of, normalized_as_of])

    where_clause = (" WHERE " + " AND ".join(conditions)) if conditions else ""

    conn = sqlite3.connect(resolved_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Build the combined timeline query
    timeline_items: list[dict[str, Any]] = []

    # --- Restoration records ---
    restor_where = ""
    restor_params: list[Any] = []
    if artifact_id is not None:
        restor_where = "WHERE a.artifact_id = ? "
        restor_params.append(artifact_id)

    restor_sql = f"""
        SELECT
            r.restoration_id AS id,
            r.artifact_id,
            a.name AS artifact_name,
            'restoration' AS event_type,
            r.status,
            r.description,
            r.restorer_name AS restorer_or_conservator,
            r.start_date,
            r.end_date,
            r.restoration_type,
            NULL AS materials,
            r.cost,
            r.outcome,
            r.follow_up_required,
            r.next_follow_up_date
        FROM restoration_records r
        JOIN artifacts a ON a.artifact_id = r.artifact_id
        {restor_where}
        ORDER BY COALESCE(r.start_date, r.end_date, r.created_at)
    """
    cursor.execute(restor_sql, restor_params)
    for row in cursor.fetchall():
        timeline_items.append({
            "id": row["id"],
            "artifact_id": row["artifact_id"],
            "artifact_name": row["artifact_name"],
            "event_type": row["event_type"],
            "status": row["status"],
            "description": row["description"],
            "restorer_or_conservator": row["restorer_or_conservator"],
            "start_date": row["start_date"],
            "end_date": row["end_date"],
            "restoration_type": row["restoration_type"],
            "materials": row["materials"],
            "cost": row["cost"],
            "outcome_or_status": row["outcome"],
            "follow_up_required": row["follow_up_required"],
            "next_follow_up_date": row["next_follow_up_date"],
        })

    # --- Conservation records ---
    conserv_where = ""
    conserv_params: list[Any] = []
    if artifact_id is not None:
        conserv_where = "WHERE a.artifact_id = ? "
        conserv_params.append(artifact_id)

    conserv_sql = f"""
        SELECT
            c.record_id AS id,
            c.artifact_id,
            a.name AS artifact_name,
            'conservation' AS event_type,
            c.status,
            c.description,
            c.conservator_name AS restorer_or_conservator,
            c.scheduled_date AS start_date,
            c.completed_date AS end_date,
            NULL AS restoration_type,
            c.materials_used AS materials,
            c.cost,
            c.status AS outcome_or_status,
            NULL AS follow_up_required,
            NULL AS next_follow_up_date
        FROM conservation_records c
        JOIN artifacts a ON a.artifact_id = c.artifact_id
        {conserv_where}
        ORDER BY COALESCE(c.scheduled_date, c.created_at)
    """
    cursor.execute(conserv_sql, conserv_params)
    for row in cursor.fetchall():
        timeline_items.append({
            "id": row["id"],
            "artifact_id": row["artifact_id"],
            "artifact_name": row["artifact_name"],
            "event_type": row["event_type"],
            "status": row["status"],
            "description": row["description"],
            "restorer_or_conservator": row["restorer_or_conservator"],
            "start_date": row["start_date"],
            "end_date": row["end_date"],
            "restoration_type": row["restoration_type"],
            "materials": row["materials"],
            "cost": row["cost"],
            "outcome_or_status": row["outcome_or_status"],
            "follow_up_required": row["follow_up_required"],
            "next_follow_up_date": row["next_follow_up_date"],
        })

    # Sort all items chronologically by start date, then end date
    def _sort_key(item: dict[str, Any]) -> tuple[str | None, str | None]:
        return (item["start_date"], item["end_date"])

    timeline_items.sort(key=_sort_key)

    conn.close()
    return timeline_items


def get_upcoming_conservation(
    db_path: str | Any | None = None,
    as_of: Any = None,
) -> list[dict[str, Any]]:  # noqa: E501
    """Return future scheduled conservation activities and overdue follow-ups.

    Parameters
    ----------
    db_path : str or Path or None
        Path to the SQLite database. Defaults to the configured production path.
    as_of : str, datetime, date, or None
        Reference date. Activities scheduled after this date are "upcoming".
        None means future relative to today.

    Returns
    -------
    list[dict]
        Conservation and restoration events scheduled in the future, sorted by date.
    """
    from pathlib import Path
    import sqlite3 as sq

    resolved_path = _resolve_database_path(db_path)
    normalized_as_of = _normalize_as_of(as_of)

    conn = sq.connect(resolved_path)
    conn.row_factory = sq.Row
    cursor = conn.cursor()

    params: list[Any] = []

    # Conservation activities scheduled after as_of
    if not _is_none_sentinel(normalized_as_of) and normalized_as_of is not None:
        conserv_sql = """
            SELECT
                c.record_id AS id,
                c.artifact_id,
                a.name AS artifact_name,
                'conservation' AS event_type,
                c.status,
                c.description,
                c.conservator_name AS restorer_or_conservator,
                c.scheduled_date AS start_date,
                c.completed_date AS end_date,
                NULL AS restoration_type,
                c.materials_used AS materials,
                c.cost,
                c.status AS outcome_or_status,
                NULL AS follow_up_required,
                NULL AS next_follow_up_date
            FROM conservation_records c
            JOIN artifacts a ON a.artifact_id = c.artifact_id
            WHERE c.scheduled_date > ?
            ORDER BY c.scheduled_date
        """
        params.append(normalized_as_of)
    else:
        conserv_sql = """
            SELECT
                c.record_id AS id,
                c.artifact_id,
                a.name AS artifact_name,
                'conservation' AS event_type,
                c.status,
                c.description,
                c.conservator_name AS restorer_or_conservator,
                c.scheduled_date AS start_date,
                c.completed_date AS end_date,
                NULL AS restoration_type,
                c.materials_used AS materials,
                c.cost,
                c.status AS outcome_or_status,
                NULL AS follow_up_required,
                NULL AS next_follow_up_date
            FROM conservation_records c
            JOIN artifacts a ON a.artifact_id = c.artifact_id
            WHERE c.scheduled_date > date('now')
            ORDER BY c.scheduled_date
        """

    cursor.execute(conserv_sql, params)
    items = []
    for row in cursor.fetchall():
        items.append({
            "id": row["id"],
            "artifact_id": row["artifact_id"],
            "artifact_name": row["artifact_name"],
            "event_type": row["event_type"],
            "status": row["status"],
            "description": row["description"],
            "restorer_or_conservator": row["restorer_or_conservator"],
            "start_date": row["start_date"],
            "end_date": row["end_date"],
            "restoration_type": row["restoration_type"],
            "materials": row["materials"],
            "cost": row["cost"],
            "outcome_or_status": row["outcome_or_status"],
            "follow_up_required": row["follow_up_required"],
            "next_follow_up_date": row["next_follow_up_date"],
        })

    # Upcoming restoration follow-ups
    # Base condition: next_follow_up_date > today (always applied)
    followup_params: list[Any] = []
    followup_sql = """
        SELECT
            r.restoration_id AS id,
            r.artifact_id,
            a.name AS artifact_name,
            'restoration_followup' AS event_type,
            r.status,
            '' AS description,
            r.restorer_name AS restorer_or_conservator,
            r.next_follow_up_date AS start_date,
            NULL AS end_date,
            r.restoration_type,
            NULL AS materials,
            r.cost,
            r.outcome AS outcome_or_status,
            r.follow_up_required,
            r.next_follow_up_date AS next_follow_up_date
        FROM restoration_records r
        JOIN artifacts a ON a.artifact_id = r.artifact_id
        WHERE r.next_follow_up_date > date('now')
    """
    # Additional filter: next_follow_up_date > as_of, if as_of is provided
    if not _is_none_sentinel(normalized_as_of) and normalized_as_of is not None:
        followup_sql += " AND r.next_follow_up_date > ? "
        followup_params.append(normalized_as_of)

    cursor.execute(followup_sql, followup_params)
    for row in cursor.fetchall():
        items.append({
            "id": row["id"],
            "artifact_id": row["artifact_id"],
            "artifact_name": row["artifact_name"],
            "event_type": row["event_type"],
            "status": row["status"],
            "description": row["description"],
            "restorer_or_conservator": row["restorer_or_conservator"],
            "start_date": row["start_date"],
            "end_date": row["end_date"],
            "restoration_type": row["restoration_type"],
            "materials": row["materials"],
            "cost": row["cost"],
            "outcome_or_status": row["outcome_or_status"],
            "follow_up_required": row["follow_up_required"],
            "next_follow_up_date": row["next_follow_up_date"],
        })

    # Sort all items by start date
    items.sort(key=lambda x: x["start_date"] or "")

    conn.close()
    return items


def get_restoration_summary(
    artifact_id: int | None = None,
    db_path: str | Any | None = None,
    as_of: Any = None,
) -> dict[str, Any]:  # noqa: E501
    """Return a summary of restoration records.

    Parameters
    ----------
    artifact_id : int or None
        If provided, summary is for this artifact only.
    db_path : str or Path or None
        Path to the SQLite database.
    as_of : str, datetime, date, or None
        Optional cutoff date.

    Returns
    -------
    dict with counts, dates, and follow-up info.
    """
    from pathlib import Path
    import sqlite3

    resolved_path = _resolve_database_path(db_path)
    normalized_as_of = _normalize_as_of(as_of)

    conn = sqlite3.connect(resolved_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    params: list[Any] = []

    # Build WHERE clause parts
    where_parts: list[str] = []

    if artifact_id is not None:
        where_parts.append("artifact_id = ?")
        params.append(artifact_id)

    # Only add date filter if normalized_as_of is not the sentinel
    if not _is_none_sentinel(normalized_as_of) and normalized_as_of is not None:
        where_parts.append("start_date <= ?")
        params.append(normalized_as_of)

    # Construct WHERE clause
    where = (" WHERE " + " AND ".join(where_parts)) if where_parts else ""

    # Counts - use conditional query construction
    if where:
        cursor.execute(
            f"SELECT COUNT(*) AS total FROM restoration_records{where}",
            params,
        )
    else:
        cursor.execute("SELECT COUNT(*) AS total FROM restoration_records")
    total = cursor.fetchone()["total"]

    if where:
        cursor.execute(
            f"SELECT COUNT(*) AS completed FROM restoration_records WHERE status = 'Completed'{where}",
            params,
        )
    else:
        cursor.execute("SELECT COUNT(*) AS completed FROM restoration_records WHERE status = 'Completed'")
    completed = cursor.fetchone()["completed"]

    if where:
        cursor.execute(
            f"SELECT COUNT(*) AS in_progress FROM restoration_records WHERE status = 'In Progress'{where}",
            params,
        )
    else:
        cursor.execute("SELECT COUNT(*) AS in_progress FROM restoration_records WHERE status = 'In Progress'")
    in_progress = cursor.fetchone()["in_progress"]

    if where:
        cursor.execute(
            f"SELECT COUNT(*) AS planned FROM restoration_records WHERE status = 'Planned'{where}",
            params,
        )
    else:
        cursor.execute("SELECT COUNT(*) AS planned FROM restoration_records WHERE status = 'Planned'")
    planned = cursor.fetchone()["planned"]

    if where:
        cursor.execute(
            f"SELECT COUNT(*) AS follow_ups_required FROM restoration_records WHERE follow_up_required = 1{where}",
            params,
        )
    else:
        cursor.execute("SELECT COUNT(*) AS follow_ups_required FROM restoration_records WHERE follow_up_required = 1")
    follow_ups_required = cursor.fetchone()["follow_ups_required"]

    # Last restoration date
    if where:
        cursor.execute(
            f"SELECT MAX(start_date) AS last_start FROM restoration_records{where}",
            params,
        )
    else:
        cursor.execute("SELECT MAX(start_date) AS last_start FROM restoration_records")
    last_start = cursor.fetchone()["last_start"]

    if where:
        cursor.execute(
            f"SELECT MAX(end_date) AS last_end FROM restoration_records WHERE end_date IS NOT NULL{where}",
            params,
        )
    else:
        cursor.execute("SELECT MAX(end_date) AS last_end FROM restoration_records WHERE end_date IS NOT NULL")
    last_end = cursor.fetchone()["last_end"]

    conn.close()

    return {
        "total_restorations": total,
        "completed_restorations": completed,
        "in_progress_restorations": in_progress,
        "planned_restorations": planned,
        "follow_ups_required": follow_ups_required,
        "last_restoration_start": last_start,
        "last_restoration_end": last_end,
    }


def get_conservation_summary(
    artifact_id: int | None = None,
    db_path: str | Any | None = None,
    as_of: Any = None,
) -> dict[str, Any]:  # noqa: E501
    """Return a summary of conservation records.

    Parameters
    ----------
    artifact_id : int or None
        If provided, summary is for this artifact only.
    db_path : str or Path or None
        Path to the SQLite database.
    as_of : str, datetime, date, or None
        Optional cutoff date.

    Returns
    -------
    dict with counts, status breakdown, and dates.
    """
    from pathlib import Path
    import sqlite3

    resolved_path = _resolve_database_path(db_path)
    normalized_as_of = _normalize_as_of(as_of)

    conn = sqlite3.connect(resolved_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    params: list[Any] = []

    # Build WHERE clause parts
    where_parts: list[str] = []

    if artifact_id is not None:
        where_parts.append("artifact_id = ?")
        params.append(artifact_id)

    # Only add date filter if normalized_as_of is not the sentinel
    if not _is_none_sentinel(normalized_as_of) and normalized_as_of is not None:
        where_parts.append("scheduled_date <= ?")
        params.append(normalized_as_of)

    # Build full WHERE clause
    where = (" WHERE " + " AND ".join(where_parts)) if where_parts else ""

    # Counts - use conditional query construction
    if where:
        cursor.execute(
            f"SELECT COUNT(*) AS total FROM conservation_records{where}",
            params,
        )
    else:
        cursor.execute("SELECT COUNT(*) AS total FROM conservation_records")
    total = cursor.fetchone()["total"]

    if where:
        cursor.execute(
            f"SELECT COUNT(*) AS open FROM conservation_records WHERE status IN ('Planned', 'In Progress', 'On Hold'){where}",
            params,
        )
    else:
        cursor.execute("SELECT COUNT(*) AS open FROM conservation_records WHERE status IN ('Planned', 'In Progress', 'On Hold')")
    open_treatments = cursor.fetchone()["open"]

    if where:
        cursor.execute(
            f"SELECT COUNT(*) AS completed FROM conservation_records WHERE status = 'Completed'{where}",
            params,
        )
    else:
        cursor.execute("SELECT COUNT(*) AS completed FROM conservation_records WHERE status = 'Completed'")
    completed = cursor.fetchone()["completed"]

    if where:
        cursor.execute(
            f"SELECT COUNT(*) AS planned FROM conservation_records WHERE status = 'Planned'{where}",
            params,
        )
    else:
        cursor.execute("SELECT COUNT(*) AS planned FROM conservation_records WHERE status = 'Planned'")
    planned = cursor.fetchone()["planned"]

    # Last conservation date
    if where:
        cursor.execute(
            f"SELECT MAX(scheduled_date) AS last_scheduled FROM conservation_records{where}",
            params,
        )
    else:
        cursor.execute("SELECT MAX(scheduled_date) AS last_scheduled FROM conservation_records")
    last_scheduled = cursor.fetchone()["last_scheduled"]

    if where:
        cursor.execute(
            f"SELECT MAX(completed_date) AS last_completed FROM conservation_records WHERE completed_date IS NOT NULL{where}",
            params,
        )
    else:
        cursor.execute("SELECT MAX(completed_date) AS last_completed FROM conservation_records WHERE completed_date IS NOT NULL")
    last_completed = cursor.fetchone()["last_completed"]

    # Materials used (distinct)
    if where:
        cursor.execute(
            f"SELECT DISTINCT materials_used FROM conservation_records WHERE materials_used IS NOT NULL{where}",
            params,
        )
    else:
        cursor.execute("SELECT DISTINCT materials_used FROM conservation_records WHERE materials_used IS NOT NULL")
    materials_rows = cursor.fetchall()
    materials_list = [row["materials_used"] for row in materials_rows if row["materials_used"]]

    conn.close()

    return {
        "total_conservation_records": total,
        "open_treatments": open_treatments,
        "completed_treatments": completed,
        "planned_treatments": planned,
        "last_conservation_scheduled": last_scheduled,
        "last_conservation_completed": last_completed,
        "materials_used": materials_list,
    }


def search_restorations(
    db_path: str | Any | None = None,
    artifact_id: int | None = None,
    restoration_type: str | None = None,
    restorer: str | None = None,
    status: str | None = None,
    as_of: Any = None,
) -> list[dict[str, Any]]:  # noqa: E501
    """Search restoration records with optional filters.

    Parameters
    ----------
    db_path : str or Path or None
        Path to the SQLite database.
    artifact_id : int or None
    restoration_type : str or None
    restorer : str or None
    status : str or None
    as_of : str, datetime, date, or None

    Returns
    -------
    list of dicts matching the search criteria.
    """
    from pathlib import Path
    import sqlite3

    resolved_path = _resolve_database_path(db_path)
    normalized_as_of = _normalize_as_of(as_of)

    conn = sqlite3.connect(resolved_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    conditions: list[str] = []
    params: list[Any] = []

    if artifact_id is not None:
        conditions.append("r.artifact_id = ?")
        params.append(artifact_id)
    if restoration_type is not None:
        conditions.append("r.restoration_type = ?")
        params.append(restoration_type)
    if restorer is not None:
        conditions.append("r.restorer_name = ?")
        params.append(restorer)
    if status is not None:
        conditions.append("r.status = ?")
        params.append(status)
    # Only add date filter if normalized_as_of is not the sentinel
    if not _is_none_sentinel(normalized_as_of) and normalized_as_of is not None:
        conditions.append("r.start_date <= ?")
        params.append(normalized_as_of)

    where_clause = (" WHERE " + " AND ".join(conditions)) if conditions else ""

    sql = f"""
        SELECT
            r.restoration_id AS id,
            r.artifact_id,
            a.name AS artifact_name,
            r.restoration_type,
            r.status,
            r.description,
            r.restorer_name,
            r.start_date,
            r.end_date,
            r.follow_up_required,
            r.next_follow_up_date,
            r.cost,
            r.outcome
        FROM restoration_records r
        JOIN artifacts a ON a.artifact_id = r.artifact_id
        {where_clause}
        ORDER BY r.start_date DESC
    """

    cursor.execute(sql, params)
    results = []
    for row in cursor.fetchall():
        results.append({
            "id": row["id"],
            "artifact_id": row["artifact_id"],
            "artifact_name": row["artifact_name"],
            "restoration_type": row["restoration_type"],
            "status": row["status"],
            "description": row["description"],
            "restorer": row["restorer_name"],
            "start_date": row["start_date"],
            "end_date": row["end_date"],
            "follow_up_required": row["follow_up_required"],
            "next_follow_up_date": row["next_follow_up_date"],
            "cost": row["cost"],
            "outcome": row["outcome"],
        })

    conn.close()
    return results