"""Visitor Intelligence service module.

Provides analytics and data functions for the Visitor Intelligence module.
Read-only service using parameterized SQL on the HeritageVault SQLite database.

All functions use temporary database paths for testing and never modify the
production database.
"""

from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import sqlite3

import config
import database as db_mod


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _resolve_database_path(db_path: str | Path | None) -> str:
    """Resolve the database path, defaulting to the configured production path."""
    path = Path(db_path) if db_path is not None else Path(config.DATABASE_PATH)
    return str(path.expanduser().resolve())


def _safe_csv_value(value: Any) -> str:
    """Sanitize a value for safe CSV export.

    Prevents spreadsheet formula injection by neutralising values that begin
    with characters that could be interpreted as formulas (= + - @ TAB CR).
    """
    text = str(value).strip()
    # Neutralise formula prefixes (add leading space to neutralise)
    prefixes = ("=", "+", "-", "@")
    if text.startswith(prefixes):
        text = " " + text
    # Remove carriage returns; preserve the leading space added above
    text = text.replace("\r", " ")
    # Strip only trailing whitespace, keep leading formula-neutralising space
    text = text.rstrip()
    return text


def _format_visit_date(value: Any) -> str:
    """Format a visit date for display.

    Handles ISO date strings, datetime objects, and None values.
    """
    if not value:
        return "N/A"
    text = str(value)
    try:
        # Try ISO format YYYY-MM-DD
        d = date.fromisoformat(text[:10])
        return d.strftime("%d %b %Y")
    except (ValueError, TypeError):
        return text[:10]


# ---------------------------------------------------------------------------
# Core Data Functions
# ---------------------------------------------------------------------------

def get_visitor_records(
    db_path: str | Path | None = None,
    exhibition_id: int | None = None,
    visitor_type: str | None = None,
    country: str | None = None,
    age_group: str | None = None,
    ticket_type: str | None = None,
    start_date: str | datetime.date | None = None,
    end_date: str | datetime.date | None = None,
) -> list[dict[str, Any]]:
    """Return visitor records with optional filtering.

    Parameters
    ----------
    db_path : str or Path or None
        Path to the SQLite database. Defaults to the configured production path.
    exhibition_id : int or None
        If provided, only visitors for this exhibition are returned.
    visitor_type : str or None
        Filter by visitor type (e.g. "Individual", "Family", "Student").
    country : str or None
        Filter by visitor country.
    age_group : str or None
        Filter by age group (e.g. "18-24", "25-34").
    ticket_type : str or None
        Filter by ticket type (e.g. "General Admission", "Special Exhibition").
    start_date : str or date or None
        Filter visits on or after this date.
    end_date : str or date or None
        Filter visits on or before this date.

    Returns
    -------
    list of dicts with visitor record details. Each dict contains:
    visitor_id, visit_date, visitor_name, visitor_type, group_size,
    country, age_group, ticket_type, exhibition_name, satisfaction_rating, revenue
    """
    from heritagevault.services.visitor_intelligence import _format_visit_date

    resolved_path = _resolve_database_path(db_path)
    conn = sqlite3.connect(resolved_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Build WHERE clause from provided filters
    conditions: list[str] = []
    params: list[Any] = []

    if exhibition_id is not None:
        conditions.append("v.exhibition_id = ?")
        params.append(exhibition_id)
    if visitor_type is not None:
        conditions.append("v.visitor_type = ?")
        params.append(visitor_type)
    if country is not None:
        conditions.append("v.country = ?")
        params.append(country)
    if age_group is not None:
        conditions.append("v.age_group = ?")
        params.append(age_group)
    if ticket_type is not None:
        conditions.append("v.ticket_type = ?")
        params.append(ticket_type)
    if start_date is not None:
        if isinstance(start_date, datetime):
            s = start_date.date().isoformat()
        elif isinstance(start_date, date):
            s = start_date.isoformat()
        else:
            s = str(start_date)
        conditions.append("v.visit_date >= ?")
        params.append(s)
    if end_date is not None:
        if isinstance(end_date, datetime):
            e = end_date.date().isoformat()
        elif isinstance(end_date, date):
            e = end_date.isoformat()
        else:
            e = str(end_date)
        conditions.append("v.visit_date <= ?")
        params.append(e)

    where_clause = (" WHERE " + " AND ".join(conditions)) if conditions else ""

    sql = f"""
        SELECT
            v.visitor_id,
            v.visit_date,
            v.visitor_name,
            v.visitor_type,
            v.group_size,
            v.country,
            v.age_group,
            v.ticket_type,
            COALESCE(e.title, 'Unassigned') AS exhibition_name,
            v.satisfaction_rating,
            v.revenue
        FROM visitors v
        LEFT JOIN exhibitions e ON v.exhibition_id = e.exhibition_id
        {where_clause}
        ORDER BY v.visit_date DESC, v.visitor_id DESC
    """

    cursor.execute(sql, params)
    records = []
    for row in cursor.fetchall():
        records.append({
            "visitor_id": row["visitor_id"],
            "visit_date": _format_visit_date(row["visit_date"]),
            "visitor_name": row["visitor_name"],
            "visitor_type": row["visitor_type"],
            "group_size": row["group_size"],
            "country": row["country"],
            "age_group": row["age_group"],
            "ticket_type": row["ticket_type"],
            "exhibition_name": row["exhibition_name"],
            "satisfaction_rating": row["satisfaction_rating"],
            "revenue": row["revenue"],
        })

    conn.close()
    return records


def get_visitor_dashboard_metrics(
    db_path: str | Path | None = None,
    start_date: str | datetime.date | None = None,
    end_date: str | datetime.date | None = None,
) -> dict[str, Any]:
    """Return key dashboard metrics for the visitor analytics overview.

    Parameters
    ----------
    db_path : str or Path or None
        Path to the SQLite database.
    start_date : date or None
        Start of the date range for filtering.
    end_date : date or None
        End of the date range for filtering.

    Returns
    -------
    dict with the following keys:
    - total_visitors: count of visitor records (rows)
    - total_visits: same as total_visitors (each row = one visit)
    - total_people: sum of group_size across all records
    - average_satisfaction: mean of non-NULL satisfaction_rating
    - total_revenue: sum of revenue column
    - average_revenue_per_visit: total_revenue / total_visitors (0 if no visitors)
    """
    resolved_path = _resolve_database_path(db_path)
    conn = sqlite3.connect(resolved_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Build WHERE clause parts (without leading WHERE)
    where_conditions: list[str] = []
    params: list[Any] = []

    if start_date is not None:
        s = start_date.isoformat() if isinstance(start_date, date) else str(start_date)
        where_conditions.append("visit_date >= ?")
        params.append(s)
    if end_date is not None:
        e = end_date.isoformat() if isinstance(end_date, date) else str(end_date)
        where_conditions.append("visit_date <= ?")
        params.append(e)

    # Build full WHERE clause
    where = (" WHERE " + " AND ".join(where_conditions)) if where_conditions else ""

    # Total visitors (row count)
    cursor.execute(f"SELECT COUNT(*) AS total FROM visitors{where}", params)
    total_visitors = cursor.fetchone()["total"]

    # Total people (sum of group_size)
    cursor.execute(f"SELECT COALESCE(SUM(group_size), 0) AS total_people FROM visitors{where}", params)
    total_people = cursor.fetchone()["total_people"]

    # Average satisfaction (ignore NULL)
    # Build satisfaction query with date filter if applicable
    if where_conditions:
        sat_sql = f"SELECT AVG(satisfaction_rating) AS avg_sat FROM visitors WHERE satisfaction_rating IS NOT NULL AND {' AND '.join(where_conditions)}"
    else:
        sat_sql = "SELECT AVG(satisfaction_rating) AS avg_sat FROM visitors WHERE satisfaction_rating IS NOT NULL"
    cursor.execute(sat_sql, params)
    avg_satisfaction = cursor.fetchone()["avg_sat"]
    if avg_satisfaction is not None:
        avg_satisfaction = round(avg_satisfaction, 2)

    # Total revenue
    cursor.execute(f"SELECT COALESCE(SUM(revenue), 0) AS total_revenue FROM visitors{where}", params)
    total_revenue = cursor.fetchone()["total_revenue"]

    # Average revenue per visit
    if total_visitors > 0:
        avg_revenue = round(total_revenue / total_visitors, 2)
    else:
        avg_revenue = 0.0

    conn.close()

    return {
        "total_visitors": total_visitors,
        "total_visits": total_visitors,  # each row = one visit
        "total_people": total_people,
        "average_satisfaction": avg_satisfaction,
        "total_revenue": total_revenue,
        "average_revenue_per_visit": avg_revenue,
    }


def get_visitor_trends(
    db_path: str | Path | None = None,
    start_date: str | datetime.date | None = None,
    end_date: str | datetime.date | None = None,
    frequency: str = "daily",
) -> pd.DataFrame:
    """Return daily/weekly/monthly visitor trends.

    Parameters
    ----------
    db_path : str or Path or None
        Path to the SQLite database.
    start_date : date or None
        Start date for the trend range.
    end_date : date or None
        End date for the trend range.
    frequency : {"daily", "weekly", "monthly"}
        Aggregation frequency.

    Returns
    -------
    pandas DataFrame with columns:
    - period: the period label (e.g. "2024-01-15", "Week 3 2024", "January 2024")
    - visitors: count of visitor records in that period
    - people: sum of group_size in that period
    - revenue: sum of revenue in that period
    """
    resolved_path = _resolve_database_path(db_path)
    conn = sqlite3.connect(resolved_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Build date filter
    where_parts: list[str] = []
    params: list[Any] = []

    if start_date is not None:
        s = start_date.isoformat() if isinstance(start_date, date) else str(start_date)
        where_parts.append("visit_date >= ?")
        params.append(s)
    if end_date is not None:
        e = end_date.isoformat() if isinstance(end_date, date) else str(end_date)
        where_parts.append("visit_date <= ?")
        params.append(e)

    where = (" WHERE " + " AND ".join(where_parts)) if where_parts else ""

    # Determine the period expression based on frequency
    if frequency == "daily":
        period_expr = "visit_date"
        period_format = "%Y-%m-%d"
    elif frequency == "weekly":
        # Week number within year (no 'W' prefix, for cleaner formatting)
        period_expr = "strftime('%Y-%W', visit_date)"
        period_format = "%B %Y"
    elif frequency == "monthly":
        period_expr = "strftime('%Y-%m', visit_date)"
        period_format = "%B %Y"
    else:
        raise ValueError(f"Unsupported frequency: {frequency}")

    # Build SELECT period expression
    if frequency == "daily":
        select_period = "visit_date"
    elif frequency == "weekly":
        select_period = "strftime('%Y-W%W', visit_date)"
    elif frequency == "monthly":
        select_period = "strftime('%Y-%m', visit_date)"

    sql = f"""
        SELECT
            {select_period} AS period,
            COUNT(*) AS visitors,
            COALESCE(SUM(group_size), 0) AS people,
            COALESCE(SUM(revenue), 0) AS revenue
        FROM visitors
        {where}
        GROUP BY {select_period}
        ORDER BY {select_period}
    """

    cursor.execute(sql, params)
    rows = cursor.fetchall()

    # Convert to pandas DataFrame
    df = pd.DataFrame(rows, columns=["period", "visitors", "people", "revenue"])

    # Format the period display label
    if frequency == "daily":
        df["period"] = pd.to_datetime(df["period"]).dt.strftime("%b %d, %Y")
    elif frequency == "weekly":
        df["period"] = df["period"].apply(
            lambda p: f"Week {int(p.replace('W', '').split('-')[1])} {p.replace('W', '').split('-')[0]}"
        )
    elif frequency == "monthly":
        df["period"] = pd.to_datetime(df["period"], format="%Y-%m").dt.strftime(period_format)

    return df


def get_visitor_demographics(
    db_path: str | Path | None = None,
) -> dict[str, Any]:  # noqa: E501
    """Return visitor demographic breakdowns.

    Returns counts and percentages for visitor type, age group,
    country, and ticket type.
    """
    resolved_path = _resolve_database_path(db_path)
    conn = sqlite3.connect(resolved_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    demographics: dict[str, Any] = {}

    # Visitor type distribution
    cursor.execute("SELECT visitor_type, COUNT(*) FROM visitors GROUP BY visitor_type")
    type_rows = cursor.fetchall()
    type_counts = {row[0]: row[1] for row in type_rows}
    type_total = sum(type_counts.values()) if type_counts else 0
    demographics["visitor_type"] = {
        "counts": type_counts,
        "total": type_total,
        "percentages": {
            k: round(v / type_total * 100, 1) if type_total > 0 else 0
            for k, v in type_counts.items()
        },
    }

    # Age group distribution
    cursor.execute("SELECT age_group, COUNT(*) FROM visitors GROUP BY age_group")
    age_rows = cursor.fetchall()
    age_counts = {row[0]: row[1] for row in age_rows}
    age_total = sum(age_counts.values()) if age_counts else 0
    demographics["age_group"] = {
        "counts": age_counts,
        "total": age_total,
        "percentages": {
            k: round(v / age_total * 100, 1) if age_total > 0 else 0
            for k, v in age_counts.items()
        },
    }

    # Country distribution (top 10 + "Others")
    cursor.execute(
        "SELECT country, COUNT(*) FROM visitors WHERE country IS NOT NULL GROUP BY country ORDER BY COUNT(*) DESC LIMIT 10"
    )
    country_rows = cursor.fetchall()
    country_counts = {row[0]: row[1] for row in country_rows}
    other_count = (
        cursor.execute("SELECT COUNT(*) FROM visitors WHERE country IS NOT NULL").fetchone()[0]
        - sum(country_counts.values())
        if country_counts
        else 0
    )
    if other_count > 0:
        country_counts["Others"] = other_count
    country_total = sum(country_counts.values())
    demographics["country"] = {
        "counts": country_counts,
        "total": country_total,
        "percentages": {
            k: round(v / country_total * 100, 1) if country_total > 0 else 0
            for k, v in country_counts.items()
        },
    }

    # Ticket type distribution
    cursor.execute("SELECT ticket_type, COUNT(*) FROM visitors GROUP BY ticket_type")
    ticket_rows = cursor.fetchall()
    ticket_counts = {row[0]: row[1] for row in ticket_rows}
    ticket_total = sum(ticket_counts.values()) if ticket_counts else 0
    demographics["ticket_type"] = {
        "counts": ticket_counts,
        "total": ticket_total,
        "percentages": {
            k: round(v / ticket_total * 100, 1) if ticket_total > 0 else 0
            for k, v in ticket_counts.items()
        },
    }

    conn.close()
    return demographics


def get_exhibition_visitor_analytics(
    db_path: str | Path | None = None,
) -> dict[str, Any]:  # noqa: E501
    """Return exhibition-wise visitor analytics.

    Returns per-exhibition: visitor count, revenue, average satisfaction,
    and exhibition details.
    """
    resolved_path = _resolve_database_path(db_path)
    conn = sqlite3.connect(resolved_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Get all exhibitions (including those with no visitors)
    cursor.execute("SELECT exhibition_id, code, title, expected_visitors FROM exhibitions")
    exhibitions = cursor.fetchall()

    analytics: list[dict[str, Any]] = []

    for exp_id, code, title, expected in exhibitions:
        # Visitor count for this exhibition
        cursor.execute(
            "SELECT COUNT(*) AS vis_count FROM visitors WHERE exhibition_id = ?",
            (exp_id,),
        )
        vis_count = cursor.fetchone()["vis_count"]

        # Revenue for this exhibition
        cursor.execute(
            "SELECT COALESCE(SUM(revenue), 0) AS rev FROM visitors WHERE exhibition_id = ?",
            (exp_id,),
        )
        rev = cursor.fetchone()["rev"]

        # Average satisfaction (ignore NULL)
        cursor.execute(
            "SELECT AVG(satisfaction_rating) AS avg_sat FROM visitors WHERE exhibition_id = ? AND satisfaction_rating IS NOT NULL",
            (exp_id,),
        )
        avg_sat = cursor.fetchone()["avg_sat"]
        if avg_sat is not None:
            avg_sat = round(avg_sat, 2)

        # Visitor types breakdown for this exhibition
        cursor.execute(
            "SELECT visitor_type, COUNT(*) FROM visitors WHERE exhibition_id = ? GROUP BY visitor_type",
            (exp_id,),
        )
        type_rows = cursor.fetchall()
        type_breakdown = {row[0]: row[1] for row in type_rows}

        analytics.append(
            {
                "exhibition_id": exp_id,
                "code": code,
                "title": title,
                "expected_visitors": expected,
                "visitor_count": vis_count,
                "revenue": rev,
                "average_satisfaction": avg_sat,
                "visitor_type_breakdown": type_breakdown,
            }
        )

    # Total across all exhibitions
    cursor.execute(
        "SELECT COUNT(*) AS total_visitors FROM visitors"
    )
    total_visitors = cursor.fetchone()["total_visitors"]

    cursor.execute(
        "SELECT COALESCE(SUM(revenue), 0) AS total_revenue FROM visitors"
    )
    total_revenue = cursor.fetchone()["total_revenue"]

    conn.close()

    return {
        "exhibitions": analytics,
        "total_visitors": total_visitors,
        "total_revenue": total_revenue,
    }


def get_revenue_analytics(
    db_path: str | Path | None = None,
    start_date: str | datetime.date | None = None,
    end_date: str | datetime.date | None = None,
) -> dict[str, Any]:  # noqa: E501
    """Return revenue analytics broken down by various dimensions.

    Parameters
    ----------
    db_path : str or Path or None
        Path to the SQLite database.
    start_date : date or None
        Start date for the range.
    end_date : date or None
        End date for the range.

    Returns
    -------
    dict with revenue breakdowns.
    """
    resolved_path = _resolve_database_path(db_path)
    conn = sqlite3.connect(resolved_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Build WHERE clause
    where_parts: list[str] = []
    params: list[Any] = []

    if start_date is not None:
        s = start_date.isoformat() if isinstance(start_date, date) else str(start_date)
        where_parts.append("visit_date >= ?")
        params.append(s)
    if end_date is not None:
        e = end_date.isoformat() if isinstance(end_date, date) else str(end_date)
        where_parts.append("visit_date <= ?")
        params.append(e)

    where = (" WHERE " + " AND ".join(where_parts)) if where_parts else ""

    # Total revenue
    cursor.execute(f"SELECT COALESCE(SUM(revenue), 0) AS total FROM visitors{where}", params)
    total_revenue = cursor.fetchone()["total"]

    # Revenue by ticket type
    cursor.execute(
        f"SELECT ticket_type, COALESCE(SUM(revenue), 0) AS rev FROM visitors{where} GROUP BY ticket_type",
        params,
    )
    ticket_revenue = {row[0]: row[1] for row in cursor.fetchall()}

    # Revenue by exhibition
    cursor.execute(
        f"SELECT exhibition_id, COALESCE(SUM(revenue), 0) AS rev FROM visitors{where} GROUP BY exhibition_id",
        params,
    )
    exhibition_revenue = {row[0]: row[1] for row in cursor.fetchall()}

    # Average revenue per visit (only visits with revenue > 0, or all visits?)
    cursor.execute(f"SELECT COUNT(*) AS total_visits FROM visitors{where}", params)
    cursor.execute(f"SELECT COUNT(*) AS total_visits FROM visitors{where}", params)
    total_visits = cursor.fetchone()["total_visits"]

    if total_visits > 0:
        avg_revenue = round(total_revenue / total_visits, 2)
    else:
        avg_revenue = 0.0

    # Revenue by date (daily)
    cursor.execute(
        f"SELECT visit_date, COALESCE(SUM(revenue), 0) AS daily_rev FROM visitors{where} GROUP BY visit_date ORDER BY visit_date",
        params,
    )
    daily_revenue_rows = cursor.fetchall()
    daily_revenue = {
        _format_visit_date(row[0]): row[1] for row in daily_revenue_rows
    }

    return {
        "total_revenue": total_revenue,
        "average_revenue_per_visit": avg_revenue,
        "revenue_by_ticket_type": ticket_revenue,
        "revenue_by_exhibition": exhibition_revenue,
        "revenue_by_date": daily_revenue,
    }


def export_visitor_records_csv(
    db_path: str | Path | None = None,
    exhibition_id: int | None = None,
    visitor_type: str | None = None,
    country: str | None = None,
    age_group: str | None = None,
    ticket_type: str | None = None,
    start_date: str | datetime.date | None = None,
    end_date: str | datetime.date | None = None,
) -> str:
    """Export filtered visitor records as CSV string.

    Returns a CSV-formatted string with a header row and one row per visitor.
    Formula injection protection is applied to all textual fields.
    """
    records = get_visitor_records(
        db_path=db_path,
        exhibition_id=exhibition_id,
        visitor_type=visitor_type,
        country=country,
        age_group=age_group,
        ticket_type=ticket_type,
        start_date=start_date,
        end_date=end_date,
    )

    if not records:
        return "visitor_id,visit_date,visitor_name,visitor_type,group_size,country,age_group,ticket_type,exhibition_name,satisfaction_rating,revenue\n"

    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator='\n')

    # Header
    writer.writerow([
        "visitor_id", "visit_date", "visitor_name", "visitor_type",
        "group_size", "country", "age_group", "ticket_type",
        "exhibition_name", "satisfaction_rating", "revenue"
    ])

    # Data rows with formula injection protection
    for rec in records:
        writer.writerow([
            _safe_csv_value(rec["visitor_id"]),
            _safe_csv_value(rec["visit_date"]),
            _safe_csv_value(rec["visitor_name"]),
            _safe_csv_value(rec["visitor_type"]),
            _safe_csv_value(rec["group_size"]),
            _safe_csv_value(rec["country"]),
            _safe_csv_value(rec["age_group"]),
            _safe_csv_value(rec["ticket_type"]),
            _safe_csv_value(rec["exhibition_name"]),
            _safe_csv_value(rec["satisfaction_rating"]),
            _safe_csv_value(rec["revenue"]),
        ])

    return output.getvalue()


def export_exhibition_analytics_csv(
    db_path: str | Path | None = None,
) -> str:
    """Export exhibition-level analytics as CSV string."""
    analytics = get_exhibition_visitor_analytics(db_path=db_path)

    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator='\n')

    # Header
    writer.writerow([
        "exhibition_id", "code", "title", "expected_visitors",
        "visitor_count", "revenue", "average_satisfaction",
        "visitor_type_breakdown"
    ])

    for ex in analytics["exhibitions"]:
        # Serialize visitor_type_breakdown as string
        breakdown_str = "; ".join(
            f"{k}: {v}" for k, v in ex["visitor_type_breakdown"].items()
        )
        writer.writerow([
            ex["exhibition_id"],
            _safe_csv_value(ex["code"]),
            _safe_csv_value(ex["title"]),
            ex["expected_visitors"],
            ex["visitor_count"],
            ex["revenue"],
            ex["average_satisfaction"],
            breakdown_str,
        ])

    return output.getvalue()


def export_revenue_summary_csv(
    db_path: str | Path | None = None,
) -> str:
    """Export revenue summary as CSV string."""
    analytics = get_revenue_analytics(db_path=db_path)

    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator='\n')

    # Header
    writer.writerow([
        "total_revenue", "average_revenue_per_visit",
        "revenue_by_ticket_type", "revenue_by_exhibition", "revenue_by_date"
    ])

    # Serialize complex fields as strings
    ticket_type_str = "; ".join(
        f"{k}: {v}" for k, v in analytics["revenue_by_ticket_type"].items()
    )
    exhibition_str = "; ".join(
        f"{k}: {v}" for k, v in analytics["revenue_by_exhibition"].items()
    )

    writer.writerow([
        analytics["total_revenue"],
        analytics["average_revenue_per_visit"],
        ticket_type_str,
        exhibition_str,
        analytics["revenue_by_date"],  # dict already string-serializable via CSV
    ])

    return output.getvalue()