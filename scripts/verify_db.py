#!/usr/bin/env python
"""Verify the HeritageVault database end to end.

Checks performed
----------------
1. All six required tables exist.
2. SQLite foreign-key enforcement is active for new connections.
3. SQLite integrity check passes and there are no foreign-key violations.
4. Every sample table contains data.
5. Explicit orphan checks across all relationships.
6. Sample data covers categories, conditions, exhibition assignments and
   restoration follow-ups.
7. Seeding is idempotent (a second seed call is skipped).

Exit code is 0 only when every check passes.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config  # noqa: E402
import database  # noqa: E402
import seed_data  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Relations that must never contain an orphaned row.
RELATION_CHECKS: tuple[tuple[str, str], ...] = (
    (
        "conservation_records.artifact_id -> artifacts",
        """
        SELECT COUNT(*) FROM conservation_records c
         LEFT JOIN artifacts a ON a.artifact_id = c.artifact_id
         WHERE a.artifact_id IS NULL
        """,
    ),
    (
        "exhibition_artifacts.exhibition_id -> exhibitions",
        """
        SELECT COUNT(*) FROM exhibition_artifacts ea
         LEFT JOIN exhibitions e ON e.exhibition_id = ea.exhibition_id
         WHERE e.exhibition_id IS NULL
        """,
    ),
    (
        "exhibition_artifacts.artifact_id -> artifacts",
        """
        SELECT COUNT(*) FROM exhibition_artifacts ea
         LEFT JOIN artifacts a ON a.artifact_id = ea.artifact_id
         WHERE a.artifact_id IS NULL
        """,
    ),
    (
        "visitors.exhibition_id -> exhibitions (nullable)",
        """
        SELECT COUNT(*) FROM visitors v
         LEFT JOIN exhibitions e ON e.exhibition_id = v.exhibition_id
         WHERE v.exhibition_id IS NOT NULL AND e.exhibition_id IS NULL
        """,
    ),
    (
        "restoration_records.artifact_id -> artifacts",
        """
        SELECT COUNT(*) FROM restoration_records r
         LEFT JOIN artifacts a ON a.artifact_id = r.artifact_id
         WHERE a.artifact_id IS NULL
        """,
    ),
    (
        "restoration_records.conservation_record_id -> conservation_records (nullable)",
        """
        SELECT COUNT(*) FROM restoration_records r
         LEFT JOIN conservation_records c ON c.record_id = r.conservation_record_id
         WHERE r.conservation_record_id IS NOT NULL AND c.record_id IS NULL
        """,
    ),
)


def _check(label: str, passed: bool, detail: str = "") -> bool:
    status = "PASS" if passed else "FAIL"
    line = f"[{status}] {label}"
    if detail:
        line += f" - {detail}"
    print(line)
    return passed


def main() -> int:
    config.ensure_directories()
    path = Path(config.DATABASE_PATH)
    print(f"Verifying {path}\n")

    validation = database.validate_database(path)
    if not validation["exists"]:
        print("[FAIL] Database file is missing. Run: python scripts/init_db.py")
        return 1

    all_ok = True
    all_ok &= _check("Database file exists", True, f"{path.stat().st_size / 1024:.1f} KB")

    tables = validation["tables"]
    for table in database.REQUIRED_TABLES:
        all_ok &= _check(f"Table '{table}' exists", table in tables)

    with database.get_connection(path) as conn:
        fk_enabled = conn.execute("PRAGMA foreign_keys;").fetchone()[0] == 1
        all_ok &= _check("PRAGMA foreign_keys is ON", fk_enabled)

        integrity = conn.execute("PRAGMA integrity_check;").fetchone()[0]
        all_ok &= _check("SQLite integrity_check", integrity == "ok", str(integrity))

        violations = conn.execute("PRAGMA foreign_key_check;").fetchall()
        all_ok &= _check(
            "PRAGMA foreign_key_check",
            not violations,
            f"{len(violations)} violation(s)" if violations else "clean",
        )

        print("\nRow counts")
        for table in database.REQUIRED_TABLES:
            count = conn.execute(f'SELECT COUNT(*) FROM "{table}";').fetchone()[0]
            all_ok &= _check(f"  {table} has data", count > 0, f"{count} rows")

        print("\nRelationship checks (orphan scan)")
        for label, sql in RELATION_CHECKS:
            orphans = conn.execute(sql).fetchone()[0]
            all_ok &= _check(label, orphans == 0, f"{orphans} orphan(s)")

        print("\nSample data coverage")
        categories = conn.execute(
            "SELECT COUNT(DISTINCT category) FROM artifacts;"
        ).fetchone()[0]
        conditions = conn.execute(
            "SELECT COUNT(DISTINCT condition_status) FROM artifacts;"
        ).fetchone()[0]
        assigned = conn.execute(
            "SELECT COUNT(DISTINCT artifact_id) FROM exhibition_artifacts;"
        ).fetchone()[0]
        follow_ups = conn.execute(
            """
            SELECT COUNT(*) FROM restoration_records
             WHERE follow_up_required = 1 AND next_follow_up_date IS NOT NULL
            """
        ).fetchone()[0]
        linked_visits = conn.execute(
            "SELECT COUNT(*) FROM visitors WHERE exhibition_id IS NOT NULL;"
        ).fetchone()[0]

        all_ok &= _check("Artifact categories", categories >= 8, f"{categories} distinct")
        all_ok &= _check("Artifact condition levels", conditions == 5, f"{conditions} of 5")
        all_ok &= _check("Artifacts assigned to exhibitions", assigned > 0, f"{assigned}")
        all_ok &= _check("Restoration follow-up dates", follow_ups > 0, f"{follow_ups}")
        all_ok &= _check("Visits linked to exhibitions", linked_visits > 0, f"{linked_visits}")

        print("\nSample relationship sample")
        sample = conn.execute(
            """
            SELECT a.accession_number, a.name, e.title,
                   COUNT(c.record_id) AS conservation_count
              FROM artifacts a
              JOIN exhibition_artifacts ea ON ea.artifact_id = a.artifact_id
              JOIN exhibitions e ON e.exhibition_id = ea.exhibition_id
              LEFT JOIN conservation_records c ON c.artifact_id = a.artifact_id
             GROUP BY a.artifact_id
             ORDER BY a.accession_number
             LIMIT 3
            """
        ).fetchall()
        for row in sample:
            print(
                f"  {row['accession_number']} | {row['name']} | "
                f"exhibition: {row['title']} | conservation records: {row['conservation_count']}"
            )

    # Idempotence check: seeding again must not duplicate anything.
    print("\nIdempotence check")
    report = seed_data.seed_database(path)
    all_ok &= _check(
        "Second seed attempt is skipped",
        not report.seeded and report.skipped,
        report.message,
    )

    validation = database.validate_database(path)
    all_ok &= _check(
        "Final database validation",
        validation["ok"],
        "clean" if validation["ok"] else "; ".join(validation["problems"]),
    )

    print("\nRESULT:", "ALL CHECKS PASSED" if all_ok else "CHECKS FAILED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
