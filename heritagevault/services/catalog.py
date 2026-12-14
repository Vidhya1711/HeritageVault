"""Smart Artifact Catalog service layer for HeritageVault.

Provides search, filter, and lookup operations on the artifacts table using
parameterized SQL queries through the existing database.py helpers.

All filter values are validated against actual database CHECK constraints.
SQL is never constructed using untrusted user input directly.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import database


# ---------------------------------------------------------------------------
# Whitelisted values from the artifacts table CHECK constraints
# ---------------------------------------------------------------------------
VALID_CATEGORIES: tuple[str, ...] = (
    "Archaeological",
    "Ceramics",
    "Furniture",
    "Jewelry",
    "Manuscript",
    "Metalwork",
    "Painting",
    "Photograph",
    "Sculpture",
    "Textile",
)

VALID_CONDITIONS: tuple[str, ...] = ("Excellent", "Good", "Fair", "Poor", "Critical")


# ---------------------------------------------------------------------------
# Helper: build a safe WHERE clause from validated filters
# ---------------------------------------------------------------------------
def _build_where_clause(filters: Dict[str, Any]) -> Tuple[str, Tuple[Any, ...]]:
    """Build a WHERE clause and parameter tuple from validated filters.

    Returns ``(where_sql, params)`` suitable for appending to a base SELECT
    query.  Every value is validated against known constraints before being
    incorporated into the query, preventing SQL injection.
    """
    conditions: list[str] = []
    params: list[Any] = []

    # Keyword search on name or accession_number or description
    keyword = filters.get("keyword")
    if keyword:
        like = f"%{keyword}%"
        conditions.append(
            "(accession_number LIKE ? OR name LIKE ? OR description LIKE ?)"
        )
        params.extend([like, like, like])

    # Category filter (single category).
    category = filters.get("category")
    if category:
        if category not in VALID_CATEGORIES:
            raise database.DatabaseError(
                f"Invalid category: {category}. Must be one of {VALID_CATEGORIES}"
            )
        conditions.append("category = ?")
        params.append(category)

    # Multi-category OR filter: category = A OR category = B ...
    # Support a '_category_or' key containing a pipe-separated list,
    # e.g. "Archaeological OR Ceramics". Each value is validated against
    # VALID_CATEGORIES and incorporated into the WHERE clause as
    # independent category = ? conditions joined by OR.
    category_or = filters.get("_category_or")
    if category_or:
        or_parts: list[str] = []
        for cat in [c.strip() for c in category_or.split(" OR ")]:
            if cat not in VALID_CATEGORIES:
                raise database.DatabaseError(
                    f"Invalid category: {cat}. Must be one of {VALID_CATEGORIES}"
                )
            or_parts.append(f"category = ?")
            params.append(cat)
        if or_parts:
            # Remove the previous single "category = ?" condition if present,
            # then add the OR-parts as ONE grouped condition so they are not
            # combined with the surrounding AND filters.
            conditions = [c for c in conditions if not c.startswith("category =")]
            conditions.append("(" + " OR ".join(or_parts) + ")")

    # Condition filter
    condition = filters.get("condition")
    if condition:
        if condition not in VALID_CONDITIONS:
            raise database.DatabaseError(
                f"Invalid condition: {condition}. Must be one of {VALID_CONDITIONS}"
            )
        conditions.append("condition_status = ?")
        params.append(condition)

    # Display status filter
    is_on_display = filters.get("is_on_display")
    if is_on_display is not None:
        if not isinstance(is_on_display, int) or is_on_display not in (0, 1):
            raise database.DatabaseError(
                "is_on_display must be 0 or 1"
            )
        conditions.append("is_on_display = ?")
        params.append(is_on_display)

    # Storage location filter
    storage_location = filters.get("storage_location")
    if storage_location:
        conditions.append("storage_location LIKE ?")
        params.append(f"%{storage_location}%")

    # Estimated value range
    min_value = filters.get("min_estimated_value")
    if min_value is not None:
        try:
            min_val = float(min_value)
        except (TypeError, ValueError):
            raise database.DatabaseError("min_estimated_value must be numeric")
        if min_val < 0:
            raise database.DatabaseError("min_estimated_value must be >= 0")
        conditions.append("estimated_value >= ?")
        params.append(min_val)

    max_value = filters.get("max_estimated_value")
    if max_value is not None:
        try:
            max_val = float(max_value)
        except (TypeError, ValueError):
            raise database.DatabaseError("max_estimated_value must be numeric")
        if max_val < 0:
            raise database.DatabaseError("max_estimated_value must be >= 0")
        if min_value is not None and max_val < min_val:
            raise database.DatabaseError("max_estimated_value must be >= min_estimated_value")
        conditions.append("estimated_value <= ?")
        params.append(max_value)

    if not conditions:
        return "", ()

    where_sql = " WHERE " + " AND ".join(conditions)
    return where_sql, tuple(params)


# ---------------------------------------------------------------------------
# 1. search_artifacts()
# ---------------------------------------------------------------------------
def search_artifacts(
    filters: Optional[Dict[str, Any]] = None,
    db_path: str | Path | None = None,
) -> List[dict[str, Any]]:
    """Search artifacts with optional keyword and filter parameters.

    Parameters
    ----------
    filters : dict or None
        Optional mapping of search/filter keys. Recognized keys:
        * ``keyword``   — search in name, accession_number, description
        * ``category``  — must be one of the 10 valid categories
        * ``condition`` — must be one of Excellent | Good | Fair | Poor | Critical
        * ``is_on_display`` — 0 or 1
        * ``storage_location`` — partial match via LIKE
        * ``min_estimated_value`` — numeric lower bound
        * ``max_estimated_value`` — numeric upper bound

    db_path : path or None
        Optional database path. Defaults to config.DATABASE_PATH.

    Returns
    -------
    list[dict]
        Matching artifact rows as dictionaries.  Empty list if nothing matches.

    Raises
    ------
    database.DatabaseError
        If any filter value fails validation.
    """
    where_sql, params = _build_where_clause(filters or {})
    sql = f'SELECT * FROM artifacts{where_sql} ORDER BY name ASC'
    return database.fetch_all(sql, params, db_path)


# ---------------------------------------------------------------------------
# 2. get_artifact()
# ---------------------------------------------------------------------------
def get_artifact(
    artifact_id: int,
    db_path: str | Path | None = None,
) -> Optional[dict[str, Any]]:
    """Retrieve a single artifact by its auto-increment ID.

    Parameters
    ----------
    artifact_id : int
        The artifact's internal auto-increment primary key (not the accession number).
    db_path : path or None
        Optional database path. Defaults to config.DATABASE_PATH.

    Returns
    -------
    dict or None
        Full artifact record as a dictionary, or ``None`` if no artifact exists
        with the given ID.
    """
    sql = 'SELECT * FROM artifacts WHERE artifact_id = ?'
    rows = database.fetch_all(sql, (artifact_id,), db_path)
    return rows[0] if rows else None


# ---------------------------------------------------------------------------
# 3. get_artifact_counts()
# ---------------------------------------------------------------------------
def get_artifact_counts(db_path: str | Path | None = None) -> Dict[str, int]:
    """Return aggregate counts for the artifact collection.

    Parameters
    ----------
    db_path : path or None
        Optional database path. Defaults to config.DATABASE_PATH.

    Returns
    -------
    dict
        Keys: ``total``, ``on_display``, ``in_storage``,
        plus one key per condition level and one per category.
    """
    with database.get_connection(db_path) as conn:
        total = int(
            conn.execute("SELECT COUNT(*) FROM artifacts;").fetchone()[0]
        )
        on_display = int(
            conn.execute(
                "SELECT COUNT(*) FROM artifacts WHERE is_on_display = 1;"
            ).fetchone()[0]
        )
        in_storage = total - on_display

        condition_counts: dict[str, int] = {}
        for cond in VALID_CONDITIONS:
            row = conn.execute(
                "SELECT COUNT(*) FROM artifacts WHERE condition_status = ?;",
                (cond,),
            ).fetchone()
            condition_counts[cond] = int(row[0])

        category_counts: dict[str, int] = {}
        for cat in VALID_CATEGORIES:
            row = conn.execute(
                "SELECT COUNT(*) FROM artifacts WHERE category = ?;",
                (cat,),
            ).fetchone()
            category_counts[cat] = int(row[0])

    return {
        "total": total,
        "on_display": on_display,
        "in_storage": in_storage,
        **{f"condition_{c.lower()}": condition_counts[c] for c in VALID_CONDITIONS},
        **{f"category_{c.lower().replace(' ', '_')}": category_counts[c] for c in VALID_CATEGORIES},
    }


# ---------------------------------------------------------------------------
# 4. list_artifacts()
# ---------------------------------------------------------------------------
def list_artifacts(
    limit: int = 50,
    offset: int = 0,
    db_path: str | Path | None = None,
) -> List[dict[str, Any]]:
    """List artifacts with optional pagination.

    Parameters
    ----------
    limit : int
        Maximum number of rows to return. Default 50.
    offset : int
        Number of rows to skip. Default 0.
    db_path : path or None
        Optional database path. Defaults to config.DATABASE_PATH.

    Returns
    -------
    list[dict]
        Artifact rows as dictionaries, ordered by name ASC.

    Raises
    ------
    database.DatabaseError
        If ``limit`` or ``offset`` are negative.
    """
    if limit < 0:
        raise database.DatabaseError("limit must be non-negative")
    if offset < 0:
        raise database.DatabaseError("offset must be non-negative")

    sql = (
        "SELECT * FROM artifacts "
        "ORDER BY name ASC "
        "LIMIT ? OFFSET ?"
    )
    return database.fetch_all(sql, (limit, offset), db_path)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
__all__ = [
    "search_artifacts",
    "get_artifact",
    "get_artifact_counts",
    "list_artifacts",
]
