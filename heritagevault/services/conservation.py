"""Service layer for Conservation Management.

Reads and records conservation treatments using the existing HeritageVault
SQLite database. The module never invents records: it reports what is stored
and only writes when a user submits a scheduling/update action.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import database

OPEN_STATUSES = ("Planned", "In Progress", "On Hold")
ALL_STATUSES = ("Planned", "In Progress", "On Hold", "Completed", "Cancelled")


def _resolve_db_path(db_path: str | Path | None = None) -> str:
    path = Path(db_path) if db_path is not None else Path(database.DATABASE_PATH)
    return str(path.expanduser().resolve())


def _normalize_date(value: Any, field_name: str) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, date):
        return value.isoformat()
    text = str(value).strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10]).isoformat()
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a valid ISO date (YYYY-MM-DD).") from exc


def _clean_text(value: Any) -> str:
    return str(value or "").strip()


def get_summary(db_path: str | Path | None = None) -> dict[str, Any]:
    """Return dashboard summary counts from actual records."""
    resolved = _resolve_db_path(db_path)
    with database.get_connection(resolved) as conn:
        total_requiring = conn.execute(
            """
            SELECT COUNT(DISTINCT a.artifact_id)
            FROM artifacts a
            LEFT JOIN conservation_records c
              ON c.artifact_id = a.artifact_id
             AND c.status IN ('Planned', 'In Progress', 'On Hold')
            WHERE c.record_id IS NOT NULL
               OR a.condition_status IN ('Poor', 'Critical')
            """
        ).fetchone()[0]

        status_rows = conn.execute(
            """
            SELECT status, COUNT(*) AS count
            FROM conservation_records
            GROUP BY status
            """
        ).fetchall()
        status_counts = {str(row["status"]): int(row["count"]) for row in status_rows}

        high_priority = conn.execute(
            """
            SELECT COUNT(DISTINCT c.record_id)
            FROM conservation_records c
            JOIN artifacts a ON a.artifact_id = c.artifact_id
            WHERE c.status IN ('Planned', 'In Progress', 'On Hold')
              AND (
                    a.condition_status IN ('Poor', 'Critical')
                    OR (c.scheduled_date IS NOT NULL AND date(c.scheduled_date) < date('now'))
              )
            """
        ).fetchone()[0]

    return {
        "total_requiring_conservation": int(total_requiring or 0),
        "pending_treatments": int(status_counts.get("Planned", 0)),
        "in_progress_treatments": int(status_counts.get("In Progress", 0)),
        "completed_treatments": int(status_counts.get("Completed", 0)),
        "on_hold_treatments": int(status_counts.get("On Hold", 0)),
        "cancelled_treatments": int(status_counts.get("Cancelled", 0)),
        "high_priority_cases": int(high_priority or 0),
    }


def list_treatments(
    db_path: str | Path | None = None,
    *,
    status: str | None = None,
    artifact_id: int | None = None,
) -> list[dict[str, Any]]:
    """Return conservation treatments joined with artifact details."""
    resolved = _resolve_db_path(db_path)
    conditions: list[str] = []
    params: list[Any] = []
    if status:
        conditions.append("c.status = ?")
        params.append(status)
    if artifact_id is not None:
        conditions.append("c.artifact_id = ?")
        params.append(int(artifact_id))
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    sql = f"""
        SELECT
            c.record_id,
            c.artifact_id,
            c.conservator_name,
            c.treatment_type,
            c.description,
            c.status,
            c.scheduled_date,
            c.completed_date,
            c.materials_used,
            c.cost,
            c.notes,
            c.created_at,
            a.accession_number,
            a.name AS artifact_name,
            a.category,
            a.condition_status,
            a.storage_location,
            CASE
                WHEN c.status IN ('Planned','In Progress','On Hold')
                     AND (a.condition_status IN ('Poor','Critical')
                          OR (c.scheduled_date IS NOT NULL AND date(c.scheduled_date) < date('now')))
                THEN 'High'
                WHEN c.status IN ('Planned','In Progress','On Hold')
                     AND a.condition_status = 'Fair'
                THEN 'Medium'
                WHEN c.status IN ('Planned','In Progress','On Hold')
                THEN 'Normal'
                ELSE 'Closed'
            END AS conservation_priority
        FROM conservation_records c
        JOIN artifacts a ON a.artifact_id = c.artifact_id
        {where}
        ORDER BY
            CASE c.status
                WHEN 'In Progress' THEN 1
                WHEN 'Planned' THEN 2
                WHEN 'On Hold' THEN 3
                WHEN 'Completed' THEN 4
                WHEN 'Cancelled' THEN 5
                ELSE 6
            END,
            CASE WHEN c.scheduled_date IS NULL THEN 1 ELSE 0 END,
            c.scheduled_date ASC,
            c.record_id DESC
    """
    with database.get_connection(resolved) as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(row) for row in rows]


def list_artifact_options(db_path: str | Path | None = None) -> list[dict[str, Any]]:
    """Return artifacts for selection controls."""
    resolved = _resolve_db_path(db_path)
    with database.get_connection(resolved) as conn:
        rows = conn.execute(
            """
            SELECT artifact_id, accession_number, name, category, condition_status
            FROM artifacts
            ORDER BY name ASC, accession_number ASC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def get_artifact_detail(
    artifact_id: int,
    db_path: str | Path | None = None,
) -> dict[str, Any] | None:
    """Return artifact conservation detail including treatment and restoration history."""
    resolved = _resolve_db_path(db_path)
    with database.get_connection(resolved) as conn:
        artifact = conn.execute(
            """
            SELECT artifact_id, accession_number, name, category, material,
                   condition_status, condition_notes, storage_location,
                   last_inspection_date, inspection_interval_days
            FROM artifacts
            WHERE artifact_id = ?
            """,
            (int(artifact_id),),
        ).fetchone()
        if artifact is None:
            return None

        treatments = conn.execute(
            """
            SELECT record_id, artifact_id, conservator_name, treatment_type, description,
                   status, scheduled_date, completed_date, materials_used, cost, notes, created_at
            FROM conservation_records
            WHERE artifact_id = ?
            ORDER BY
                CASE WHEN scheduled_date IS NULL THEN 1 ELSE 0 END,
                scheduled_date DESC,
                record_id DESC
            """,
            (int(artifact_id),),
        ).fetchall()
        restorations = conn.execute(
            """
            SELECT restoration_id, artifact_id, conservation_record_id, restoration_type,
                   description, restorer_name, start_date, end_date, status,
                   follow_up_required, next_follow_up_date, damage_assessment, cost, outcome
            FROM restoration_records
            WHERE artifact_id = ?
            ORDER BY
                CASE WHEN start_date IS NULL THEN 1 ELSE 0 END,
                start_date DESC,
                restoration_id DESC
            """,
            (int(artifact_id),),
        ).fetchall()

    return {
        "artifact": dict(artifact),
        "treatments": [dict(row) for row in treatments],
        "restorations": [dict(row) for row in restorations],
    }


def list_conservator_assignments(db_path: str | Path | None = None) -> list[dict[str, Any]]:
    """Return conservator workload summaries from actual conservation records."""
    resolved = _resolve_db_path(db_path)
    with database.get_connection(resolved) as conn:
        rows = conn.execute(
            """
            SELECT
                conservator_name,
                COUNT(*) AS total_treatments,
                SUM(CASE WHEN status = 'Planned' THEN 1 ELSE 0 END) AS planned,
                SUM(CASE WHEN status = 'In Progress' THEN 1 ELSE 0 END) AS in_progress,
                SUM(CASE WHEN status = 'On Hold' THEN 1 ELSE 0 END) AS on_hold,
                SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END) AS completed,
                SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END) AS cancelled,
                MIN(CASE WHEN status IN ('Planned','In Progress','On Hold') THEN scheduled_date END) AS next_scheduled_date
            FROM conservation_records
            WHERE TRIM(conservator_name) <> ''
            GROUP BY conservator_name
            ORDER BY
                (SUM(CASE WHEN status IN ('Planned','In Progress','On Hold') THEN 1 ELSE 0 END)) DESC,
                conservator_name ASC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def list_material_cost_rows(db_path: str | Path | None = None) -> list[dict[str, Any]]:
    """Return material/cost rows from actual conservation records."""
    resolved = _resolve_db_path(db_path)
    with database.get_connection(resolved) as conn:
        rows = conn.execute(
            """
            SELECT
                c.record_id,
                c.artifact_id,
                a.accession_number,
                a.name AS artifact_name,
                c.conservator_name,
                c.treatment_type,
                c.status,
                c.scheduled_date,
                c.completed_date,
                c.materials_used,
                c.cost
            FROM conservation_records c
            JOIN artifacts a ON a.artifact_id = c.artifact_id
            ORDER BY
                CASE WHEN c.scheduled_date IS NULL THEN 1 ELSE 0 END,
                c.scheduled_date DESC,
                c.record_id DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def schedule_treatment(
    *,
    artifact_id: int,
    conservator_name: str,
    treatment_type: str,
    description: str = "",
    status: str = "Planned",
    scheduled_date: Any = None,
    completed_date: Any = None,
    materials_used: str = "",
    cost: float | int | str | None = 0,
    notes: str = "",
    db_path: str | Path | None = None,
) -> int:
    """Insert a conservation treatment record. Returns new record_id."""
    resolved = _resolve_db_path(db_path)
    conservator = _clean_text(conservator_name)
    treatment = _clean_text(treatment_type)
    desc = _clean_text(description)
    materials = _clean_text(materials_used)
    note_text = _clean_text(notes)
    clean_status = _clean_text(status) or "Planned"
    if clean_status not in ALL_STATUSES:
        raise ValueError("Status must be one of: " + ", ".join(ALL_STATUSES))
    if not conservator:
        raise ValueError("Conservator name is required.")
    if not treatment:
        raise ValueError("Treatment type is required.")
    try:
        artifact_id_int = int(artifact_id)
    except (TypeError, ValueError) as exc:
        raise ValueError("A valid artifact must be selected.") from exc

    scheduled = _normalize_date(scheduled_date, "Scheduled date")
    completed = _normalize_date(completed_date, "Completed date")
    if clean_status == "Completed" and completed is None and scheduled is not None:
        completed = scheduled
    if completed and scheduled and completed < scheduled:
        raise ValueError("Completed date cannot be earlier than scheduled date.")

    try:
        cost_value = float(cost) if cost not in (None, "") else 0.0
    except (TypeError, ValueError) as exc:
        raise ValueError("Cost must be a valid number.") from exc
    if cost_value < 0:
        raise ValueError("Cost cannot be negative.")

    with database.get_connection(resolved) as conn:
        exists = conn.execute(
            "SELECT 1 FROM artifacts WHERE artifact_id = ?",
            (artifact_id_int,),
        ).fetchone()
        if exists is None:
            raise ValueError("Selected artifact was not found.")

        cur = conn.execute(
            """
            INSERT INTO conservation_records (
                artifact_id, conservator_name, treatment_type, description, status,
                scheduled_date, completed_date, materials_used, cost, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                artifact_id_int,
                conservator,
                treatment,
                desc or None,
                clean_status,
                scheduled,
                completed,
                materials or None,
                cost_value,
                note_text or None,
            ),
        )
        return int(cur.lastrowid)


def update_treatment_status(
    *,
    record_id: int,
    status: str,
    scheduled_date: Any = None,
    completed_date: Any = None,
    notes: str | None = None,
    db_path: str | Path | None = None,
) -> None:
    """Update an existing conservation treatment's status/dates/notes."""
    resolved = _resolve_db_path(db_path)
    clean_status = _clean_text(status)
    if clean_status not in ALL_STATUSES:
        raise ValueError("Status must be one of: " + ", ".join(ALL_STATUSES))

    scheduled = _normalize_date(scheduled_date, "Scheduled date")
    completed = _normalize_date(completed_date, "Completed date")
    if clean_status == "Completed" and completed is None:
        completed = date.today().isoformat()
    if completed and scheduled and completed < scheduled:
        raise ValueError("Completed date cannot be earlier than scheduled date.")

    with database.get_connection(resolved) as conn:
        row = conn.execute(
            "SELECT scheduled_date, notes FROM conservation_records WHERE record_id = ?",
            (int(record_id),),
        ).fetchone()
        if row is None:
            raise ValueError("Conservation record was not found.")
        final_scheduled = scheduled if scheduled is not None else row["scheduled_date"]
        final_notes = row["notes"] if notes is None else (_clean_text(notes) or None)
        conn.execute(
            """
            UPDATE conservation_records
               SET status = ?,
                   scheduled_date = ?,
                   completed_date = ?,
                   notes = ?
             WHERE record_id = ?
            """,
            (clean_status, final_scheduled, completed, final_notes, int(record_id)),
        )
