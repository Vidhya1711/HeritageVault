"""Read-only service layer for the platform overview.

Later modules (catalog, HeritageGuard, conservation, exhibitions, visitors,
restoration and the AI assistant) will add their own service modules alongside
this one. Keeping SQL here means the UI never talks to SQLite directly.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import database

CONDITION_ORDER = ("Excellent", "Good", "Fair", "Poor", "Critical")


def _scalar(conn, sql: str, params: tuple[Any, ...] = ()) -> Any:
    row = conn.execute(sql, params).fetchone()
    return row[0] if row is not None else None


def load_overview(db_path: str | Path | None = None) -> dict[str, Any]:
    """Return database health, headline metrics and chart-ready series."""
    health = database.get_database_status(db_path)
    overview: dict[str, Any] = {
        "health": health,
        "ready": bool(health["ok"] and health["seeded"]),
        "metrics": {},
        "conditions": [],
        "categories": [],
        "follow_ups": [],
    }

    if not overview["ready"]:
        return overview

    with database.get_connection(db_path) as conn:
        metrics = {
            "artifacts": _scalar(conn, "SELECT COUNT(*) FROM artifacts;"),
            "on_display": _scalar(
                conn, "SELECT COUNT(*) FROM artifacts WHERE is_on_display = 1;"
            ),
            "critical": _scalar(
                conn,
                "SELECT COUNT(*) FROM artifacts WHERE condition_status = 'Critical';",
            ),
            "overdue_inspections": _scalar(
                conn,
                """
                SELECT COUNT(*) FROM artifacts
                 WHERE last_inspection_date IS NULL
                    OR date(last_inspection_date,
                            '+' || inspection_interval_days || ' days')
                       < date('now');
                """,
            ),
            "open_conservation": _scalar(
                conn,
                """
                SELECT COUNT(*) FROM conservation_records
                 WHERE status IN ('Planned', 'In Progress', 'On Hold');
                """,
            ),
            "follow_ups_overdue": _scalar(
                conn,
                """
                SELECT COUNT(*) FROM restoration_records
                 WHERE follow_up_required = 1
                   AND next_follow_up_date IS NOT NULL
                   AND date(next_follow_up_date) <= date('now');
                """,
            ),
            "active_exhibitions": _scalar(
                conn,
                """
                SELECT COUNT(*) FROM exhibitions
                 WHERE status = 'Active'
                   AND date('now') BETWEEN date(start_date) AND date(end_date);
                """,
            ),
            "upcoming_exhibitions": _scalar(
                conn,
                """
                SELECT COUNT(*) FROM exhibitions
                 WHERE status IN ('Draft', 'Scheduled')
                   AND date(start_date) > date('now');
                """,
            ),
            "visits_30d": _scalar(
                conn,
                """
                SELECT COALESCE(SUM(group_size), 0) FROM visitors
                 WHERE date(visit_date) >= date('now', '-30 days');
                """,
            ),
            "revenue_30d": _scalar(
                conn,
                """
                SELECT COALESCE(SUM(revenue), 0) FROM visitors
                 WHERE date(visit_date) >= date('now', '-30 days');
                """,
            ),
            "avg_rating": _scalar(
                conn,
                """
                SELECT ROUND(AVG(satisfaction_rating), 2) FROM visitors
                 WHERE satisfaction_rating IS NOT NULL;
                """,
            ),
            "latest_visit": _scalar(conn, "SELECT MAX(visit_date) FROM visitors;"),
        }
        overview["metrics"] = {key: value for key, value in metrics.items()}

        condition_rows = conn.execute(
            """
            SELECT condition_status AS condition, COUNT(*) AS count
              FROM artifacts
             GROUP BY condition_status;
            """
        ).fetchall()
        counts = {row["condition"]: row["count"] for row in condition_rows}
        overview["conditions"] = [
            {"condition": condition, "count": counts.get(condition, 0)}
            for condition in CONDITION_ORDER
        ]

        category_rows = conn.execute(
            """
            SELECT category, COUNT(*) AS count
              FROM artifacts
             GROUP BY category
             ORDER BY count DESC, category ASC;
            """
        ).fetchall()
        overview["categories"] = [dict(row) for row in category_rows]

        follow_up_rows = conn.execute(
            """
            SELECT r.next_follow_up_date,
                   r.restoration_type,
                   r.status,
                   a.accession_number,
                   a.name
              FROM restoration_records r
              JOIN artifacts a ON a.artifact_id = r.artifact_id
             WHERE r.follow_up_required = 1
               AND r.next_follow_up_date IS NOT NULL
             ORDER BY date(r.next_follow_up_date) ASC
             LIMIT 5;
            """
        ).fetchall()
        overview["follow_ups"] = [dict(row) for row in follow_up_rows]

    return overview
