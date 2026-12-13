#!/usr/bin/env python
"""Initialize the HeritageVault database and load sample museum records.

Usage
-----
    python scripts/init_db.py              # create schema + seed if empty
    python scripts/init_db.py --skip-seed  # schema only
    python scripts/init_db.py --reset --yes  # rebuild and reseed everything
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config  # noqa: E402
import database  # noqa: E402
import seed_data  # noqa: E402


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create the HeritageVault SQLite schema and sample data."
    )
    parser.add_argument(
        "--db",
        metavar="PATH",
        default=None,
        help="Optional database file path (defaults to config.DATABASE_PATH).",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete and recreate the database before seeding.",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Confirm destructive reset when the database already contains data.",
    )
    parser.add_argument(
        "--skip-seed",
        action="store_true",
        help="Create the schema without inserting sample records.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)-8s %(message)s")

    try:
        config.ensure_directories()
        target = Path(args.db).expanduser().resolve() if args.db else Path(config.DATABASE_PATH)

        if args.reset:
            status = database.get_database_status(target)
            if status["exists"] and status.get("seeded") and not args.yes:
                print(
                    "Refusing to reset: the database already contains sample data.\n"
                    "Re-run with --reset --yes if you really want to rebuild it."
                )
                return 1

        print(f"Database: {target}")
        result = database.init_database(target, reset=args.reset)
        print(f"Schema ready (version {result['schema_version']}).")
        print("Tables: " + ", ".join(result["tables"]))

        if not args.skip_seed:
            report = seed_data.seed_database(target)
            print(report.message)
            if report.seeded:
                for table in database.REQUIRED_TABLES:
                    print(f"  {table:<22} {report.counts.get(table, 0):>6} rows")
            else:
                print("  (Seeding is idempotent - existing records were kept.)")
        else:
            print("Sample data skipped (--skip-seed).")

        validation = database.validate_database(target)
        if not validation["ok"]:
            print("\nValidation failed:")
            for problem in validation["problems"]:
                print(f"  - {problem}")
            return 1

        print("\nValidation: OK (schema, integrity and foreign keys are clean).")
        return 0
    except (database.DatabaseError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
