#!/usr/bin/env python
"""Smoke test for the HeritageGuard service against the seeded database.

Run with:

    python scripts/heritage_guard_smoke.py

This intentionally uses the real configured database (read-only) and checks the
core invariants. It is not part of the pytest suite; see
``tests/test_heritage_guard.py`` for the deterministic unit tests.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config  # noqa: E402
from heritagevault.services.heritage_guard import (  # noqa: E402
    calculate_artifact_risk,
    evaluate_all_artifacts,
    get_artifact_risk_details,
    get_risk_summary,
)


def _require(condition: bool, message: str) -> None:
    """Fail loudly even when Python runs with assertions disabled (``-O``)."""
    if not condition:
        raise SystemExit(f"FAIL: {message}")


def main() -> int:
    db_path = config.DATABASE_PATH
    print(f"HeritageGuard smoke test against: {db_path}")

    results = evaluate_all_artifacts(db_path=db_path)
    if not results:
        print("FAIL: no artifacts found in the database.")
        return 1

    for result in results:
        _require("error" not in result, f"unexpected error result: {result}")
        _require(
            0 <= result["score"] <= 100,
            f"score out of range: {result['score']}",
        )
        _require(
            result["score"] == sum(result["factors"].values()),
            f"factor sum mismatch: {result}",
        )
        _require(
            result["category"] in {"Low", "Moderate", "High", "Critical"},
            f"unknown category: {result['category']}",
        )
        _require(
            bool(result["recommended_action"]),
            f"missing recommended action: {result['artifact_id']}",
        )
    print(f"PASS: evaluated {len(results)} artifacts within [0, 100].")

    summary = get_risk_summary(db_path=db_path)
    print(
        "Summary: total={total}, categories={cats}, average_score={avg}".format(
            total=summary["total_artifacts"],
            cats=summary["category_counts"],
            avg=summary["average_score"],
        )
    )

    first_id = results[0]["artifact_id"]
    details = get_artifact_risk_details(first_id, db_path=db_path)
    _require(
        details["artifact_id"] == first_id,
        f"details returned artifact {details['artifact_id']} instead of {first_id}",
    )
    print(
        "Details: {acc} - {name} -> {score} ({cat})".format(
            acc=details["accession_number"],
            name=details["artifact_name"],
            score=details["score"],
            cat=details["category"],
        )
    )

    missing = calculate_artifact_risk(999999, db_path=db_path)
    _require("error" in missing, "unknown artifact id did not return an error")
    print("PASS: unknown artifact id returns an error dict.")

    print("RESULT: HERITAGE_GUARD SMOKE TEST PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
