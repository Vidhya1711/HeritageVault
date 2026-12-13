"""SQLite persistence layer for HeritageVault.

Responsibilities
----------------
* Create SQLite connections with foreign-key enforcement enabled.
* Own the database schema for the six core tables.
* Initialize / validate the database and expose small query helpers.

Every connection gets ``PRAGMA foreign_keys = ON`` because SQLite disables
foreign-key checks by default on each new connection.
"""

from __future__ import annotations

import logging
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Sequence

import config

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 1

#: Tables the application cannot run without, in dependency-safe order.
REQUIRED_TABLES: tuple[str, ...] = (
    "artifacts",
    "conservation_records",
    "exhibitions",
    "exhibition_artifacts",
    "visitors",
    "restoration_records",
)

SCHEMA_SQL = """
-- ---------------------------------------------------------------------------
-- 1. artifacts: the permanent collection
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS artifacts (
    artifact_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    accession_number         TEXT    NOT NULL UNIQUE,
    name                     TEXT    NOT NULL,
    category                 TEXT    NOT NULL CHECK (category IN (
                                 'Archaeological', 'Ceramics', 'Furniture', 'Jewelry',
                                 'Manuscript', 'Metalwork', 'Painting', 'Photograph',
                                 'Sculpture', 'Textile')),
    material                 TEXT    NOT NULL,
    origin                   TEXT,
    period                   TEXT,
    year_created             TEXT,
    creator                  TEXT,
    description              TEXT,
    dimensions               TEXT,
    acquisition_date         TEXT,
    acquisition_source       TEXT,
    storage_location         TEXT    NOT NULL,
    condition_status         TEXT    NOT NULL DEFAULT 'Good' CHECK (condition_status IN (
                                 'Excellent', 'Good', 'Fair', 'Poor', 'Critical')),
    condition_notes          TEXT,
    last_inspection_date     TEXT,
    inspection_interval_days INTEGER NOT NULL DEFAULT 180
                                 CHECK (inspection_interval_days BETWEEN 7 AND 1095),
    estimated_value          REAL    NOT NULL DEFAULT 0 CHECK (estimated_value >= 0),
    insurance_value          REAL             CHECK (insurance_value IS NULL OR insurance_value >= 0),
    is_on_display            INTEGER NOT NULL DEFAULT 0 CHECK (is_on_display IN (0, 1)),
    image_filename           TEXT,
    created_at               TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at               TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ---------------------------------------------------------------------------
-- 2. conservation_records: planned and completed treatments
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS conservation_records (
    record_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    artifact_id        INTEGER NOT NULL,
    conservator_name   TEXT    NOT NULL,
    treatment_type     TEXT    NOT NULL,
    description        TEXT,
    status             TEXT    NOT NULL DEFAULT 'Planned' CHECK (status IN (
                           'Planned', 'In Progress', 'Completed', 'On Hold', 'Cancelled')),
    scheduled_date     TEXT,
    completed_date     TEXT,
    materials_used     TEXT,
    cost               REAL    NOT NULL DEFAULT 0 CHECK (cost >= 0),
    notes              TEXT,
    created_at         TEXT    NOT NULL DEFAULT (datetime('now')),
    CONSTRAINT fk_conservation_artifact
        FOREIGN KEY (artifact_id) REFERENCES artifacts (artifact_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_conservation_dates
        CHECK (completed_date IS NULL OR scheduled_date IS NULL
               OR completed_date >= scheduled_date)
);

-- ---------------------------------------------------------------------------
-- 3. exhibitions: public programming
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS exhibitions (
    exhibition_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    code              TEXT    NOT NULL UNIQUE,
    title             TEXT    NOT NULL,
    theme             TEXT,
    description       TEXT,
    gallery           TEXT    NOT NULL,
    start_date        TEXT    NOT NULL,
    end_date          TEXT    NOT NULL,
    curator           TEXT    NOT NULL,
    status            TEXT    NOT NULL DEFAULT 'Draft' CHECK (status IN (
                          'Draft', 'Scheduled', 'Active', 'Completed', 'Cancelled')),
    expected_visitors INTEGER NOT NULL DEFAULT 0 CHECK (expected_visitors >= 0),
    ticket_price      REAL    NOT NULL DEFAULT 0 CHECK (ticket_price >= 0),
    created_at        TEXT    NOT NULL DEFAULT (datetime('now')),
    CONSTRAINT chk_exhibition_dates CHECK (end_date >= start_date)
);

-- ---------------------------------------------------------------------------
-- 4. exhibition_artifacts: many-to-many assignment table
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS exhibition_artifacts (
    assignment_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    exhibition_id  INTEGER NOT NULL,
    artifact_id    INTEGER NOT NULL,
    display_case   TEXT,
    display_order  INTEGER CHECK (display_order IS NULL OR display_order > 0),
    added_date     TEXT    NOT NULL DEFAULT (date('now')),
    notes          TEXT,
    CONSTRAINT uq_exhibition_artifact UNIQUE (exhibition_id, artifact_id),
    CONSTRAINT fk_assignment_exhibition
        FOREIGN KEY (exhibition_id) REFERENCES exhibitions (exhibition_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_assignment_artifact
        FOREIGN KEY (artifact_id) REFERENCES artifacts (artifact_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

-- ---------------------------------------------------------------------------
-- 5. visitors: anonymised visit-level analytics
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS visitors (
    visitor_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    visit_date       TEXT    NOT NULL,
    visitor_name     TEXT,
    visitor_type     TEXT    NOT NULL DEFAULT 'Individual' CHECK (visitor_type IN (
                         'Individual', 'Family', 'Student', 'Senior', 'Group',
                         'Member', 'Tourist')),
    group_size       INTEGER NOT NULL DEFAULT 1 CHECK (group_size BETWEEN 1 AND 500),
    country          TEXT,
    age_group        TEXT    CHECK (age_group IS NULL OR age_group IN (
                         'Under 18', '18-24', '25-34', '35-44', '45-54',
                         '55-64', '65+')),
    ticket_type      TEXT    NOT NULL DEFAULT 'General Admission' CHECK (ticket_type IN (
                         'General Admission', 'Guided Tour', 'Special Exhibition',
                         'Member', 'Student Group', 'Evening Event')),
    exhibition_id    INTEGER,
    satisfaction_rating INTEGER CHECK (satisfaction_rating IS NULL
                         OR satisfaction_rating BETWEEN 1 AND 5),
    revenue          REAL    NOT NULL DEFAULT 0 CHECK (revenue >= 0),
    created_at       TEXT    NOT NULL DEFAULT (datetime('now')),
    CONSTRAINT fk_visitor_exhibition
        FOREIGN KEY (exhibition_id) REFERENCES exhibitions (exhibition_id)
        ON UPDATE CASCADE ON DELETE SET NULL
);

-- ---------------------------------------------------------------------------
-- 6. restoration_records: restoration history and follow-up obligations
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS restoration_records (
    restoration_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    artifact_id            INTEGER NOT NULL,
    conservation_record_id INTEGER,
    restoration_type       TEXT    NOT NULL,
    description            TEXT,
    restorer_name          TEXT    NOT NULL,
    start_date             TEXT,
    end_date               TEXT,
    status                 TEXT    NOT NULL DEFAULT 'Planned' CHECK (status IN (
                               'Planned', 'In Progress', 'Completed', 'On Hold', 'Cancelled')),
    follow_up_required     INTEGER NOT NULL DEFAULT 0 CHECK (follow_up_required IN (0, 1)),
    next_follow_up_date    TEXT,
    damage_assessment      TEXT,
    cost                   REAL    NOT NULL DEFAULT 0 CHECK (cost >= 0),
    outcome                TEXT,
    created_at             TEXT    NOT NULL DEFAULT (datetime('now')),
    CONSTRAINT fk_restoration_artifact
        FOREIGN KEY (artifact_id) REFERENCES artifacts (artifact_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_restoration_conservation
        FOREIGN KEY (conservation_record_id) REFERENCES conservation_records (record_id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_restoration_dates
        CHECK (end_date IS NULL OR start_date IS NULL OR end_date >= start_date)
);

-- ---------------------------------------------------------------------------
-- Indexes for the queries the application will run most often
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_artifacts_category        ON artifacts (category);
CREATE INDEX IF NOT EXISTS idx_artifacts_condition       ON artifacts (condition_status);
CREATE INDEX IF NOT EXISTS idx_artifacts_inspection      ON artifacts (last_inspection_date);
CREATE INDEX IF NOT EXISTS idx_conservation_artifact     ON conservation_records (artifact_id);
CREATE INDEX IF NOT EXISTS idx_conservation_status       ON conservation_records (status);
CREATE INDEX IF NOT EXISTS idx_assignments_exhibition    ON exhibition_artifacts (exhibition_id);
CREATE INDEX IF NOT EXISTS idx_assignments_artifact      ON exhibition_artifacts (artifact_id);
CREATE INDEX IF NOT EXISTS idx_visitors_date             ON visitors (visit_date);
CREATE INDEX IF NOT EXISTS idx_visitors_exhibition       ON visitors (exhibition_id);
CREATE INDEX IF NOT EXISTS idx_restoration_artifact      ON restoration_records (artifact_id);
CREATE INDEX IF NOT EXISTS idx_restoration_follow_up     ON restoration_records (follow_up_required, next_follow_up_date);

-- ---------------------------------------------------------------------------
-- Keep artifacts.updated_at accurate automatically
-- ---------------------------------------------------------------------------
CREATE TRIGGER IF NOT EXISTS trg_artifacts_updated_at
AFTER UPDATE ON artifacts
FOR EACH ROW
WHEN NEW.updated_at = OLD.updated_at
BEGIN
    UPDATE artifacts
       SET updated_at = datetime('now')
     WHERE artifact_id = OLD.artifact_id;
END;
"""


class DatabaseError(RuntimeError):
    """Raised when a database operation cannot be completed safely."""


class SchemaValidationError(DatabaseError):
    """Raised when the database schema is missing tables or is corrupted."""


def _resolve_path(db_path: str | Path | None = None) -> Path:
    """Return an absolute database path, using the configured default if needed."""
    path = Path(db_path) if db_path is not None else Path(config.DATABASE_PATH)
    return path.expanduser().resolve()


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    """Open a connection with foreign keys enforced and dict-like rows."""
    path = _resolve_path(db_path)
    if not path.exists():
        raise DatabaseError(
            f"Database file not found at {path}. "
            "Initialize the database before running queries. "
            "Use 'python scripts/init_db.py' or the app's onboarding flow."
        )
    try:
        conn = sqlite3.connect(str(path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        enabled = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        if enabled != 1:
            conn.close()
            raise DatabaseError("SQLite foreign key enforcement could not be enabled.")
        return conn
    except sqlite3.Error as exc:  # pragma: no cover - environment specific
        raise DatabaseError(f"Could not open database at {path}: {exc}") from exc


@contextmanager
def get_connection(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    """Context manager that commits on success and rolls back on failure."""
    conn = connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_database(
    db_path: str | Path | None = None,
    *,
    reset: bool = False,
) -> dict[str, Any]:
    """Create the schema (or recreate it when ``reset`` is true).

    Returns a small report describing the initialized database.
    """
    path = _resolve_path(db_path)
    config.ensure_directories()

    if reset:
        for suffix in ("", "-wal", "-shm"):
            candidate = Path(f"{path}{suffix}")
            if candidate.exists():
                try:
                    candidate.unlink()
                except OSError as exc:
                    raise DatabaseError(
                        f"Could not reset database because {candidate} is in use: {exc}"
                    ) from exc
        logger.info("Existing database removed: %s", path)

    # Ensure the database file exists so that connect() does not raise.
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        sqlite3.connect(str(path))

    try:
        with get_connection(path) as conn:
            conn.executescript(SCHEMA_SQL)
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION};")
    except sqlite3.Error as exc:
        raise DatabaseError(f"Schema initialization failed: {exc}") from exc

    validation = validate_database(path)
    if not validation["ok"]:
        raise SchemaValidationError(
            "Schema initialization finished but validation failed: "
            f"{validation['problems']}"
        )

    logger.info("Database initialized at %s", path)
    return {
        "database_path": str(path),
        "tables": validation["tables"],
        "schema_version": validation["schema_version"],
        "reset": reset,
    }


def list_tables(db_path: str | Path | None = None) -> list[str]:
    """Return user-defined table names in the database."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
            "ORDER BY name;"
        ).fetchall()
    return [row["name"] for row in rows]


def table_exists(table: str, db_path: str | Path | None = None) -> bool:
    """Return ``True`` if ``table`` exists (whitelisted against the schema)."""
    if table not in REQUIRED_TABLES:
        raise ValueError(f"Unknown table: {table}")
    return table in list_tables(db_path)


def count_rows(table: str, db_path: str | Path | None = None) -> int:
    """Count rows in a whitelisted table."""
    if table not in REQUIRED_TABLES:
        raise ValueError(f"Refusing to count unknown table: {table}")
    with get_connection(db_path) as conn:
        return int(conn.execute(f'SELECT COUNT(*) FROM "{table}";').fetchone()[0])


def get_schema_version(db_path: str | Path | None = None) -> int:
    """Read the schema version stored in SQLite's ``user_version`` pragma."""
    with get_connection(db_path) as conn:
        return int(conn.execute("PRAGMA user_version;").fetchone()[0])


def foreign_key_violations(db_path: str | Path | None = None) -> list[dict[str, Any]]:
    """Return every row that violates a foreign-key constraint."""
    with get_connection(db_path) as conn:
        rows = conn.execute("PRAGMA foreign_key_check;").fetchall()
    return [dict(row) for row in rows]


def validate_database(db_path: str | Path | None = None) -> dict[str, Any]:
    """Validate tables, SQLite integrity and referential integrity.

    The returned dictionary is safe to log or display in the UI.
    """
    path = _resolve_path(db_path)
    report: dict[str, Any] = {
        "ok": False,
        "database_path": str(path),
        "exists": path.exists(),
        "tables": [],
        "missing_tables": list(REQUIRED_TABLES),
        "schema_version": None,
        "integrity": None,
        "foreign_key_violations": [],
        "counts": {},
        "problems": [],
    }

    if not path.exists():
        report["problems"].append("Database file does not exist.")
        return report

    try:
        with get_connection(path) as conn:
            report["tables"] = [
                row["name"]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
                    "ORDER BY name;"
                ).fetchall()
            ]
            report["missing_tables"] = [
                table for table in REQUIRED_TABLES if table not in report["tables"]
            ]
            report["schema_version"] = int(
                conn.execute("PRAGMA user_version;").fetchone()[0]
            )
            report["integrity"] = conn.execute("PRAGMA integrity_check;").fetchone()[0]
            report["foreign_key_violations"] = [
                dict(row) for row in conn.execute("PRAGMA foreign_key_check;").fetchall()
            ]
            if not report["missing_tables"]:
                report["counts"] = {
                    table: int(
                        conn.execute(f'SELECT COUNT(*) FROM "{table}";').fetchone()[0]
                    )
                    for table in REQUIRED_TABLES
                }
    except (sqlite3.Error, DatabaseError) as exc:
        report["problems"].append(f"Database could not be read: {exc}")
        return report

    if report["missing_tables"]:
        report["problems"].append(
            "Missing tables: " + ", ".join(report["missing_tables"])
        )
    if report["integrity"] != "ok":
        report["problems"].append(f"Integrity check failed: {report['integrity']}")
    if report["foreign_key_violations"]:
        report["problems"].append(
            f"{len(report['foreign_key_violations'])} foreign key violation(s) found."
        )
    if report["schema_version"] != SCHEMA_VERSION:
        report["problems"].append(
            f"Schema version {report['schema_version']} does not match expected "
            f"{SCHEMA_VERSION}."
        )

    report["ok"] = not report["problems"]
    return report


def get_database_status(db_path: str | Path | None = None) -> dict[str, Any]:
    """Return health information plus file size for the UI sidebar."""
    path = _resolve_path(db_path)
    status = validate_database(path)
    status["size_kb"] = (
        round(path.stat().st_size / 1024, 1) if path.exists() else 0.0
    )
    status["seeded"] = bool(status["counts"].get("artifacts"))
    return status


# ---------------------------------------------------------------------------
# Small read helpers used by service modules
# ---------------------------------------------------------------------------
def fetch_all(
    sql: str,
    params: Sequence[Any] | None = None,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Run a SELECT statement and return a list of plain dictionaries."""
    with get_connection(db_path) as conn:
        rows = conn.execute(sql, tuple(params or ())).fetchall()
    return [dict(row) for row in rows]


def fetch_one(
    sql: str,
    params: Sequence[Any] | None = None,
    db_path: str | Path | None = None,
) -> dict[str, Any] | None:
    """Run a SELECT statement and return the first row as a dictionary."""
    with get_connection(db_path) as conn:
        row = conn.execute(sql, tuple(params or ())).fetchone()
    return dict(row) if row is not None else None
