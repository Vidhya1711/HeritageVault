"""Tests for the standalone HeritageGuard Streamlit view.

Every test uses an isolated temporary SQLite database. The pure helpers are
exercised directly, while the rendering tests drive the view through
``streamlit.testing.v1.AppTest`` with a fixed assessment date.
"""

from __future__ import annotations

from datetime import date

import pytest

import database
import seed_data
from heritagevault.services.heritage_guard import (
    evaluate_all_artifacts,
    get_risk_summary,
)
from heritagevault.views.heritage_guard import (
    CATEGORY_ORDER,
    FACTOR_LABELS,
    filter_risk_artifacts,
    summarize_risk_results,
    top_risk_artifacts,
)

AS_OF = date(2026, 6, 30)
AS_OF_STR = "2026-06-30"


def _run_view(db_path: str, as_of: str) -> None:
    """Self-contained AppTest script for the HeritageGuard view."""
    from heritagevault.views.heritage_guard import render_heritage_guard

    render_heritage_guard(db_path=db_path, as_of=as_of)


@pytest.fixture()
def db_path(tmp_path):
    """Create a fresh, fully seeded database for each test."""
    path = tmp_path / "heritageguard_view.db"
    database.init_database(path)
    seed_data.seed_database(path)
    return path


@pytest.fixture()
def empty_db_path(tmp_path):
    """Create a schema-only database with no artifacts."""
    path = tmp_path / "heritageguard_view_empty.db"
    database.init_database(path)
    return path


@pytest.fixture()
def results(db_path):
    """Return the seeded assessments for the fixed test date."""
    return evaluate_all_artifacts(db_path=db_path, as_of=AS_OF)


def _markdown_text(at) -> str:
    """Join every rendered Markdown value for simple content assertions."""
    return "\n".join(str(node.value) for node in at.markdown)


def _fake_result(
    artifact_id: int,
    name: str,
    accession: str,
    score: int,
    category: str = "Low",
) -> dict:
    """Build the minimal result shape used by the explorer helpers."""
    return {
        "artifact_id": artifact_id,
        "artifact_name": name,
        "accession_number": accession,
        "score": score,
        "category": category,
        "factors": {key: 0 for key in FACTOR_LABELS},
    }


# ---------------------------------------------------------------------------
# Summary parity
# ---------------------------------------------------------------------------
def test_summary_matches_service(db_path):
    """The derived summary must equal the service summary exactly."""
    results = evaluate_all_artifacts(db_path=db_path, as_of=AS_OF)
    assert summarize_risk_results(results) == get_risk_summary(
        db_path=db_path, as_of=AS_OF
    )


def test_summary_matches_service_for_empty_database(empty_db_path):
    """An empty artifact table yields identical zeroed summaries."""
    results = evaluate_all_artifacts(db_path=empty_db_path, as_of=AS_OF)
    summary = summarize_risk_results(results)
    assert summary == get_risk_summary(db_path=empty_db_path, as_of=AS_OF)
    assert summary["total_artifacts"] == 0
    assert summary["average_score"] == 0.0
    assert summary["category_counts"] == {category: 0 for category in CATEGORY_ORDER}


def test_summary_skips_error_entries(results):
    """Error entries are ignored, exactly like the service implementation."""
    with_error = list(results) + [
        {"artifact_id": 99999, "error": "Artifact ID 99999 not found."}
    ]
    assert summarize_risk_results(with_error) == summarize_risk_results(results)


# ---------------------------------------------------------------------------
# Ranking and tie-breaking
# ---------------------------------------------------------------------------
def test_top_risk_artifacts_returns_five_in_deterministic_order(results):
    """Top five are ordered by score, name and accession."""
    top = top_risk_artifacts(results, limit=5)
    expected = sorted(
        [result for result in results if "error" not in result],
        key=lambda result: (
            -int(result["score"]),
            str(result["artifact_name"]).lower(),
            str(result["accession_number"]),
        ),
    )[:5]
    assert len(top) == 5
    assert [result["artifact_id"] for result in top] == [
        result["artifact_id"] for result in expected
    ]
    assert [result["score"] for result in top] == sorted(
        [result["score"] for result in top], reverse=True
    )


def test_top_risk_artifacts_respects_limit(results):
    assert len(top_risk_artifacts(results, limit=2)) == 2
    assert top_risk_artifacts(results, limit=0) == []


def test_top_risk_artifacts_tie_breaks_by_name_then_accession():
    """Equal scores are ordered case-insensitively by name, then accession."""
    synthetic = [
        _fake_result(3, "Beta", "HV-0003", 40),
        _fake_result(1, "alpha", "HV-0002", 40),
        _fake_result(2, "Alpha", "HV-0001", 40),
    ]
    top = top_risk_artifacts(synthetic, limit=3)
    assert [result["artifact_id"] for result in top] == [2, 1, 3]


# ---------------------------------------------------------------------------
# Explorer search, filter and sort
# ---------------------------------------------------------------------------
def test_search_matches_name_and_accession(results):
    target = results[0]
    name_fragment = str(target["artifact_name"])[:5].lower()
    by_name = filter_risk_artifacts(
        results, name_fragment, CATEGORY_ORDER, "score_desc"
    )
    assert target["artifact_id"] in {
        result["artifact_id"] for result in by_name
    }

    by_accession = filter_risk_artifacts(
        results, str(target["accession_number"]).lower(), CATEGORY_ORDER, "score_desc"
    )
    assert [result["artifact_id"] for result in by_accession] == [
        target["artifact_id"]
    ]


def test_search_with_no_matches_returns_empty(results):
    assert filter_risk_artifacts(results, "no-such-artifact-xyz", CATEGORY_ORDER, "score_desc") == []


def test_category_filter_limits_results(results):
    for category in CATEGORY_ORDER:
        filtered = filter_risk_artifacts(results, "", [category], "score_desc")
        assert all(result["category"] == category for result in filtered)
        expected = sum(
            1 for result in results if result["category"] == category
        )
        assert len(filtered) == expected


def test_empty_category_selection_means_no_restriction(results):
    filtered = filter_risk_artifacts(results, "", [], "score_desc")
    assert len(filtered) == len(results)


def test_sorting_variants(results):
    descending = filter_risk_artifacts(results, "", CATEGORY_ORDER, "score_desc")
    ascending = filter_risk_artifacts(results, "", CATEGORY_ORDER, "score_asc")
    by_name = filter_risk_artifacts(results, "", CATEGORY_ORDER, "name")
    by_accession = filter_risk_artifacts(results, "", CATEGORY_ORDER, "accession")

    descending_scores = [int(result["score"]) for result in descending]
    ascending_scores = [int(result["score"]) for result in ascending]
    assert descending_scores == sorted(descending_scores, reverse=True)
    assert ascending_scores == sorted(ascending_scores)
    assert [str(result["artifact_name"]).lower() for result in by_name] == sorted(
        str(result["artifact_name"]).lower() for result in by_name
    )
    assert [
        str(result["accession_number"]).lower() for result in by_accession
    ] == sorted(
        str(result["accession_number"]).lower() for result in by_accession
    )
    assert len(descending) == len(ascending) == len(results)


def test_name_and_accession_tie_breaks_are_stable():
    """Name sort falls back to accession; score sort falls back to name."""
    synthetic = [
        _fake_result(4, "Same", "HV-0002", 50),
        _fake_result(2, "Same", "HV-0001", 50),
        _fake_result(1, "Alpha", "HV-0009", 50),
    ]
    by_name = filter_risk_artifacts(synthetic, "", [], "name")
    assert [result["artifact_id"] for result in by_name] == [1, 2, 4]

    by_score = filter_risk_artifacts(synthetic, "", [], "score_desc")
    assert [result["artifact_id"] for result in by_score] == [1, 2, 4]


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------
def test_view_smoke_renders_core_sections(db_path):
    """The view renders its overview, ranking, chart and explorer controls."""
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_function(
        _run_view,
        kwargs={"db_path": str(db_path), "as_of": AS_OF_STR},
        default_timeout=30,
    )
    app.run()

    assert not app.exception
    rendered = _markdown_text(app)
    assert "Explainable artifact risk" in rendered
    assert "Highest-risk artifacts" in rendered
    assert "Artifacts by risk category" in rendered
    assert "Artifact risk explorer" in rendered

    assert len(app.text_input) == 1
    assert app.text_input[0].key == "hg_search"
    assert len(app.multiselect) == 1
    assert app.multiselect[0].key == "hg_risk_filter"
    assert len(app.selectbox) == 1
    assert app.selectbox[0].key == "hg_sort"

    inspect_buttons = [
        button
        for button in app.button
        if button.key and button.key.startswith("hg_inspect_")
    ]
    assert inspect_buttons


def test_artifact_selection_renders_detail(db_path):
    """Clicking Inspect loads and renders that artifact's detail section."""
    from streamlit.testing.v1 import AppTest

    results = evaluate_all_artifacts(db_path=db_path, as_of=AS_OF)
    target = top_risk_artifacts(results, limit=1)[0]

    app = AppTest.from_function(
        _run_view,
        kwargs={"db_path": str(db_path), "as_of": AS_OF_STR},
        default_timeout=30,
    )
    app.run()
    assert not app.exception

    button = next(
        item
        for item in app.button
        if item.key == f"hg_inspect_{target['artifact_id']}"
    )
    button.click().run()

    assert not app.exception
    assert app.session_state["hg_selected_artifact_id"] == target["artifact_id"]

    rendered = _markdown_text(app)
    assert "Artifact risk detail" in rendered
    assert str(target["artifact_name"]) in rendered
    assert "Risk factors" in rendered
    assert "Recommended conservation action" in rendered
    for label in FACTOR_LABELS.values():
        assert label in rendered


def test_empty_database_shows_empty_state(empty_db_path):
    """A schema-only database renders zeroed metrics and a clear message."""
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_function(
        _run_view,
        kwargs={"db_path": str(empty_db_path), "as_of": AS_OF_STR},
        default_timeout=30,
    )
    app.run()

    assert not app.exception
    assert "Explainable artifact risk" in _markdown_text(app)
    assert any(
        "No artifacts are available to assess." in str(info.value)
        for info in app.info
    )


def test_invalid_assessment_date_is_reported(db_path):
    """A malformed date is surfaced without crashing the page."""
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_function(
        _run_view,
        kwargs={"db_path": str(db_path), "as_of": "not-a-date"},
        default_timeout=30,
    )
    app.run()

    assert not app.exception
    assert any("Invalid assessment date" in str(error.value) for error in app.error)


def test_missing_database_is_not_created(tmp_path):
    """A missing database is reported and is not created as a side effect."""
    from streamlit.testing.v1 import AppTest

    missing = tmp_path / "does_not_exist.db"
    app = AppTest.from_function(
        _run_view,
        kwargs={"db_path": str(missing), "as_of": AS_OF_STR},
        default_timeout=30,
    )
    app.run()

    assert not app.exception
    assert not missing.exists()
    assert any(
        "No HeritageVault database was found" in str(warning.value)
        for warning in app.warning
    )
