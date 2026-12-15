"""Streamlit view for the HeritageGuard explainable risk module.

The view is intentionally standalone: it does not configure the page, apply the
theme, or touch the sidebar. The hosting page owns the application shell and can
call :func:`render_heritage_guard` when the module is wired in.

All database access goes through the existing ``heritage_guard`` service and the
``database`` helpers it uses. The view never issues SQL itself.
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Any, Sequence

import plotly.graph_objects as go
import streamlit as st

import config
import database
from heritagevault import components as ui
from heritagevault.scrolling import render_anchor, request_scroll, scroll_if_requested
from heritagevault.services.heritage_guard import (
    CONDITION_MAX,
    DAMAGE_MAX,
    FACTOR_KEYS,
    INSPECTION_MAX,
    OPEN_CONSERVATION_MAX,
    RESTORATION_MAX,
    evaluate_all_artifacts,
    get_artifact_risk_details,
)
from heritagevault.theme import COLORS

CATEGORY_ORDER: tuple[str, ...] = ("Low", "Moderate", "High", "Critical")

# Tones accepted by the shared chip and key/value components.
CATEGORY_TONES: dict[str, str] = {
    "Low": "ok",
    "Moderate": "gold",
    "High": "danger",
    "Critical": "danger",
}

# Metric cards support only "", "warn" and "danger".
CATEGORY_METRIC_TONES: dict[str, str] = {
    "Low": "",
    "Moderate": "warn",
    "High": "danger",
    "Critical": "danger",
}

CHART_COLORS: dict[str, str] = {
    "Low": COLORS["success"],
    "Moderate": COLORS["gold"],
    "High": COLORS["warning"],
    "Critical": COLORS["danger"],
}

FACTOR_LABELS: dict[str, str] = {
    "condition_risk": "Condition risk",
    "inspection_risk": "Inspection risk",
    "restoration_risk": "Restoration risk",
    "open_conservation_risk": "Open conservation risk",
    "damage_risk": "Damage risk",
}

FACTOR_MAXIMUMS: dict[str, int] = {
    "condition_risk": CONDITION_MAX,
    "inspection_risk": INSPECTION_MAX,
    "restoration_risk": RESTORATION_MAX,
    "open_conservation_risk": OPEN_CONSERVATION_MAX,
    "damage_risk": DAMAGE_MAX,
}

# Human-readable sort labels mapped to the internal sort keys.
SORT_OPTIONS: dict[str, str] = {
    "Risk score · high to low": "score_desc",
    "Risk score · low to high": "score_asc",
    "Artifact name · A to Z": "name",
    "Accession number · A to Z": "accession",
}

# Session-state keys used by the view.
_SELECTED_KEY = "hg_selected_artifact_id"
_SCROLL_KEY = "hg_scroll_anchor"
_DETAIL_ANCHOR = "hv-heritageguard-detail"


# ---------------------------------------------------------------------------
# Pure helpers (independently testable; no Streamlit calls)
# ---------------------------------------------------------------------------
def summarize_risk_results(results: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate assessment results exactly like ``get_risk_summary``.

    Error entries are skipped, all four category keys are always present, and
    averages use the same one-decimal rounding as the service. The returned
    dictionary therefore compares equal to ``get_risk_summary()`` for the same
    database and assessment date.
    """
    category_counts: dict[str, int] = {category: 0 for category in CATEGORY_ORDER}
    factor_sums: dict[str, int] = {key: 0 for key in FACTOR_KEYS}
    total_score = 0
    evaluated = 0

    for result in results:
        if "error" in result:
            continue
        category_counts[result["category"]] = (
            category_counts.get(result["category"], 0) + 1
        )
        total_score += int(result["score"])
        for key in FACTOR_KEYS:
            factor_sums[key] += int(result["factors"][key])
        evaluated += 1

    return {
        "total_artifacts": evaluated,
        "category_counts": category_counts,
        "average_score": round(total_score / evaluated, 1) if evaluated else 0.0,
        "factor_averages": {
            key: round(value / evaluated, 1) if evaluated else 0.0
            for key, value in factor_sums.items()
        },
    }


def _ranking_key(result: dict[str, Any]) -> tuple[int, str, str]:
    """Return the deterministic priority key for a risk result."""
    return (
        -int(result["score"]),
        str(result["artifact_name"]).lower(),
        str(result["accession_number"]),
    )


def top_risk_artifacts(
    results: Sequence[dict[str, Any]],
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Return the highest-risk artifacts using a deterministic tie-break."""
    valid = [result for result in results if "error" not in result]
    return sorted(valid, key=_ranking_key)[: max(0, limit)]


def filter_risk_artifacts(
    results: Sequence[dict[str, Any]],
    query: str,
    categories: Sequence[str],
    sort_key: str,
) -> list[dict[str, Any]]:
    """Search, filter and sort assessment results for the explorer.

    ``query`` matches the artifact name or accession number case-insensitively.
    An empty ``categories`` selection means no category restriction. Unknown
    sort keys fall back to score descending.
    """
    needle = (query or "").strip().lower()
    allowed = {category for category in categories if category in CATEGORY_ORDER}

    filtered = []
    for result in results:
        if "error" in result:
            continue
        name = str(result.get("artifact_name", ""))
        accession = str(result.get("accession_number", ""))
        if needle and needle not in name.lower() and needle not in accession.lower():
            continue
        if allowed and result.get("category") not in allowed:
            continue
        filtered.append(result)

    if sort_key == "score_asc":
        filtered.sort(
            key=lambda item: (
                int(item["score"]),
                str(item["artifact_name"]).lower(),
                str(item["accession_number"]),
            )
        )
    elif sort_key == "name":
        filtered.sort(
            key=lambda item: (
                str(item["artifact_name"]).lower(),
                str(item["accession_number"]),
            )
        )
    elif sort_key == "accession":
        filtered.sort(
            key=lambda item: (
                str(item["accession_number"]).lower(),
                str(item["artifact_name"]).lower(),
            )
        )
    else:
        filtered.sort(key=_ranking_key)
    return filtered


def _normalise_as_of(as_of: Any) -> str:
    """Return the assessment date as an ISO string.

    ``None`` means today. Dates and datetimes are normalised, while strings are
    passed through (stripped) so the service can validate them strictly.
    """
    if as_of is None:
        return date.today().isoformat()
    if isinstance(as_of, datetime):
        return as_of.date().isoformat()
    if isinstance(as_of, date):
        return as_of.isoformat()
    return str(as_of).strip()


def _resolve_database_path(db_path: str | Path | None) -> Path:
    """Resolve the configured or supplied database path without creating it."""
    path = Path(db_path) if db_path is not None else Path(config.DATABASE_PATH)
    return path.expanduser().resolve()


def _database_signature(db_path: Path) -> tuple[int, int, int, int]:
    """Return modification metadata used to invalidate cached assessments.

    The signature covers the main database file and its SQLite WAL sidecar, if
    present, so edits are picked up without waiting for the TTL to expire.
    """

    def _stat(path: Path) -> tuple[int, int]:
        try:
            info = path.stat()
        except OSError:
            return 0, 0
        return int(info.st_mtime_ns), int(info.st_size)

    main_mtime, main_size = _stat(db_path)
    wal_mtime, wal_size = _stat(Path(f"{db_path}-wal"))
    return main_mtime, main_size, wal_mtime, wal_size


def _format_date(value: object) -> str:
    """Format a stored ISO date for display, tolerating missing values."""
    if not value:
        return "N/A"
    text = str(value)
    try:
        return date.fromisoformat(text[:10]).strftime("%d %b %Y")
    except ValueError:
        return text


def _format_money(value: object) -> str:
    """Format a stored cost for display, tolerating missing values."""
    try:
        return f"${float(value):,.0f}"
    except (TypeError, ValueError):
        return "N/A"


def _percent(count: int, total: int) -> str:
    """Return a one-decimal percentage, safe when the total is zero."""
    if total <= 0:
        return "0.0%"
    return f"{count / total * 100:.1f}%"


def _status_tone(status: object) -> str:
    """Return a key/value tone for a conservation or restoration status."""
    return {
        "Planned": "gold",
        "In Progress": "gold",
        "On Hold": "danger",
    }.get(str(status or ""), "")


def _risk_distribution_figure(summary: dict[str, Any]) -> go.Figure:
    """Build the horizontal risk-category distribution chart."""
    counts = summary["category_counts"]
    figure = go.Figure(
        go.Bar(
            x=[counts[category] for category in CATEGORY_ORDER],
            y=list(CATEGORY_ORDER),
            orientation="h",
            marker_color=[
                CHART_COLORS[category] for category in CATEGORY_ORDER
            ],
            text=[counts[category] for category in CATEGORY_ORDER],
            textposition="outside",
            textfont={"color": COLORS["beige"], "size": 12},
            hovertemplate="%{y}: %{x} artifact(s)<extra></extra>",
        )
    )
    figure.update_layout(
        height=270,
        margin={"l": 8, "r": 28, "t": 8, "b": 8},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={
            "family": "Inter, Segoe UI, sans-serif",
            "color": COLORS["muted"],
            "size": 11,
        },
        xaxis={
            "showgrid": True,
            "gridcolor": "rgba(255,255,255,0.06)",
            "zeroline": False,
            "title": None,
            "dtick": 2,
        },
        yaxis={"autorange": "reversed", "showgrid": False, "title": None},
        bargap=0.46,
        showlegend=False,
    )
    return figure


# ---------------------------------------------------------------------------
# Cached loaders
# ---------------------------------------------------------------------------
@st.cache_data(ttl=300, max_entries=8, show_spinner=False)
def _load_assessments(
    db_path: str,
    signature: tuple[int, int, int, int],
    as_of_key: str,
) -> list[dict[str, Any]]:
    """Load all assessments, cached by database metadata and assessment date.

    ``signature`` participates in the cache key only; it is not read here.
    """
    del signature
    return evaluate_all_artifacts(db_path=db_path, as_of=as_of_key)


@st.cache_data(ttl=300, max_entries=32, show_spinner=False)
def _load_details(
    db_path: str,
    signature: tuple[int, int, int, int],
    artifact_id: int,
    as_of_key: str,
) -> dict[str, Any]:
    """Load one artifact's risk detail, cached per artifact and date."""
    del signature
    return get_artifact_risk_details(
        artifact_id,
        db_path=db_path,
        as_of=as_of_key,
    )


# ---------------------------------------------------------------------------
# Section renderers
# ---------------------------------------------------------------------------
def _render_overview(summary: dict[str, Any], as_of_key: str) -> None:
    """Render the headline risk metrics."""
    total = int(summary["total_artifacts"])
    counts = summary["category_counts"]
    average = float(summary["average_score"])

    st.markdown(
        ui.section_header(
            "HeritageGuard",
            "Explainable artifact risk",
            f"Assessment as of {as_of_key}. Scores combine five weighted factors "
            "for a total out of 100.",
        ),
        unsafe_allow_html=True,
    )

    cards = [
        {
            "label": "Artifacts evaluated",
            "value": f"{total:,}",
            "hint": "Objects in the current assessment",
        }
    ]
    for category in CATEGORY_ORDER:
        cards.append(
            {
                "label": f"{category} risk",
                "value": f"{counts[category]:,}",
                "hint": _percent(counts[category], total),
                "tone": CATEGORY_METRIC_TONES[category],
            }
        )
    cards.append(
        {
            "label": "Average risk score",
            "value": f"{average:.1f}",
            "hint": "Mean score out of 100",
        }
    )
    st.markdown(ui.metric_grid(cards), unsafe_allow_html=True)


def _render_top_risk(results: Sequence[dict[str, Any]]) -> None:
    """Render the five highest-risk artifacts."""
    top = top_risk_artifacts(results, limit=5)
    if top:
        rows = [
            (
                f"{result['artifact_name']} · {result['accession_number']}",
                f"{int(result['score'])} / 100 · {result['category']}",
                CATEGORY_TONES.get(result["category"], ""),
            )
            for result in top
        ]
        body = ui.kv_rows(rows)
    else:
        body = ui.note("No artifacts are available to rank.")

    st.markdown(
        ui.section_header(
            "Priority review",
            "Highest-risk artifacts",
            "Ranked by score, then name and accession for stable ordering.",
        ),
        unsafe_allow_html=True,
    )
    st.markdown(ui.panel("Top five", body), unsafe_allow_html=True)


def _render_distribution(summary: dict[str, Any]) -> None:
    """Render the risk-category distribution chart."""
    st.markdown(
        ui.section_header(
            "Distribution",
            "Artifacts by risk category",
            "Counts across the four HeritageGuard risk bands.",
        ),
        unsafe_allow_html=True,
    )
    st.plotly_chart(
        _risk_distribution_figure(summary),
        width="stretch",
        config={"displayModeBar": False},
    )


def _render_explorer(results: Sequence[dict[str, Any]]) -> None:
    """Render the searchable, filterable artifact risk explorer."""
    st.markdown(
        ui.section_header(
            "Explorer",
            "Artifact risk explorer",
            "Search, filter and sort every assessed artifact.",
        ),
        unsafe_allow_html=True,
    )

    search_col, category_col, sort_col = st.columns([1.5, 1.3, 1.2], gap="medium")
    with search_col:
        query = st.text_input(
            "Search by name or accession",
            key="hg_search",
            placeholder="e.g. Codex or HV-0003",
        )
    with category_col:
        categories = st.multiselect(
            "Risk category",
            list(CATEGORY_ORDER),
            default=list(CATEGORY_ORDER),
            key="hg_risk_filter",
        )
    with sort_col:
        sort_label = st.selectbox(
            "Sort by",
            list(SORT_OPTIONS),
            key="hg_sort",
        )

    filtered = filter_risk_artifacts(
        results,
        query=query,
        categories=categories,
        sort_key=SORT_OPTIONS[sort_label],
    )

    st.caption(f"Showing {len(filtered):,} of {len(results):,} artifacts")
    if not filtered:
        st.info("No artifacts match the selected criteria.")
        return

    for result in filtered:
        artifact_id = int(result["artifact_id"])
        with st.container(border=True):
            name_col, score_col, category_col, action_col = st.columns(
                [3.4, 1.1, 1.2, 1.0],
                gap="small",
            )
            with name_col:
                st.markdown(f"**{ui.esc(result['artifact_name'])}**")
                st.caption(f"Accession {ui.esc(result['accession_number'])}")
            with score_col:
                st.markdown(f"**{int(result['score'])}** / 100")
            with category_col:
                st.markdown(
                    ui.chip(
                        result["category"],
                        CATEGORY_TONES.get(result["category"], ""),
                    ),
                    unsafe_allow_html=True,
                )
            with action_col:
                if st.button(
                    "Inspect",
                    key=f"hg_inspect_{artifact_id}",
                    use_container_width=True,
                ):
                    st.session_state[_SELECTED_KEY] = artifact_id
                    request_scroll(_SCROLL_KEY, _DETAIL_ANCHOR)
                    st.rerun()


def _conservation_record_rows(record: dict[str, Any]) -> list[tuple[str, str, str]]:
    """Return display rows for one conservation record."""
    return [
        ("Treatment", str(record.get("treatment_type") or "N/A"), ""),
        ("Status", str(record.get("status") or "N/A"), _status_tone(record.get("status"))),
        ("Conservator", str(record.get("conservator_name") or "N/A"), ""),
        ("Description", str(record.get("description") or "N/A"), ""),
        ("Scheduled", _format_date(record.get("scheduled_date")), ""),
        ("Completed", _format_date(record.get("completed_date")), ""),
        ("Materials", str(record.get("materials_used") or "N/A"), ""),
        ("Cost", _format_money(record.get("cost")), ""),
        ("Notes", str(record.get("notes") or "N/A"), ""),
    ]


def _restoration_record_rows(record: dict[str, Any]) -> list[tuple[str, str, str]]:
    """Return display rows for one restoration record."""
    follow_up = bool(record.get("follow_up_required"))
    return [
        ("Restoration type", str(record.get("restoration_type") or "N/A"), ""),
        ("Status", str(record.get("status") or "N/A"), _status_tone(record.get("status"))),
        ("Restorer", str(record.get("restorer_name") or "N/A"), ""),
        ("Description", str(record.get("description") or "N/A"), ""),
        ("Start", _format_date(record.get("start_date")), ""),
        ("End", _format_date(record.get("end_date")), ""),
        ("Follow-up required", "Yes" if follow_up else "No", "gold" if follow_up else ""),
        ("Next follow-up", _format_date(record.get("next_follow_up_date")), ""),
        ("Damage assessment", str(record.get("damage_assessment") or "N/A"), ""),
        ("Outcome", str(record.get("outcome") or "N/A"), ""),
        ("Cost", _format_money(record.get("cost")), ""),
    ]


def _render_detail(details: dict[str, Any], as_of_key: str) -> None:
    """Render the full risk explanation and treatment history for one artifact."""
    st.markdown(
        ui.section_header(
            "Artifact risk detail",
            str(details["artifact_name"]),
            f"{details['accession_number']} · condition "
            f"{details['condition_status']} · assessed {as_of_key}",
        ),
        unsafe_allow_html=True,
    )

    score = int(details["score"])
    category = str(details["category"])
    st.markdown(
        ui.metric_grid(
            [
                {
                    "label": "Risk score",
                    "value": f"{score} / 100",
                    "hint": "Sum of the five weighted factors",
                    "tone": CATEGORY_METRIC_TONES.get(category, ""),
                },
                {
                    "label": "Risk category",
                    "value": category,
                    "hint": "HeritageGuard risk band",
                    "tone": CATEGORY_METRIC_TONES.get(category, ""),
                },
                {
                    "label": "Condition",
                    "value": str(details["condition_status"]),
                    "hint": "Recorded artifact condition",
                },
                {
                    "label": "Restoration records",
                    "value": str(int(details.get("restoration_record_count", 0))),
                    "hint": "Linked restoration history",
                },
            ]
        ),
        unsafe_allow_html=True,
    )

    info_rows = [
        ("Artifact", str(details["artifact_name"]), ""),
        ("Accession number", str(details["accession_number"]), ""),
        ("Condition status", str(details["condition_status"]), ""),
        ("Assessment date", as_of_key, ""),
    ]

    factors = details["factors"]
    factor_rows = []
    for key in FACTOR_KEYS:
        points = int(factors[key])
        maximum = FACTOR_MAXIMUMS[key]
        if points >= maximum:
            tone = "danger"
        elif points <= 0:
            tone = "ok"
        else:
            tone = "gold"
        factor_rows.append(
            (FACTOR_LABELS[key], f"{points} / {maximum}", tone)
        )

    left, right = st.columns([1, 1.2], gap="large")
    with left:
        st.markdown(
            ui.panel("Artifact information", ui.kv_rows(info_rows)),
            unsafe_allow_html=True,
        )
    with right:
        st.markdown(
            ui.panel("Risk factors", ui.kv_rows(factor_rows)),
            unsafe_allow_html=True,
        )

    explanations = details.get("explanations") or []
    factor_explanations = details.get("factor_explanations") or {}
    explanation_rows = [
        (
            FACTOR_LABELS[key],
            str(factor_explanations.get(key) or "N/A"),
            "",
        )
        for key in FACTOR_KEYS
    ]

    left, right = st.columns([1.2, 1], gap="large")
    with left:
        st.markdown(
            ui.panel("Factor explanations", ui.kv_rows(explanation_rows)),
            unsafe_allow_html=True,
        )
    with right:
        if explanations:
            body = "".join(
                f"<div>{ui.esc(explanation)}</div>"
                for explanation in explanations
            )
        else:
            body = "No risk factors contributed to this score."
        st.markdown(
            ui.panel("Overall explanations", ui.note(body)),
            unsafe_allow_html=True,
        )
        st.markdown(
            ui.panel(
                "Recommended conservation action",
                ui.note(ui.esc(details.get("recommended_action") or "N/A")),
            ),
            unsafe_allow_html=True,
        )

    conservation = details.get("conservation_records") or []
    restoration = details.get("restoration_records") or []
    left, right = st.columns(2, gap="large")

    with left:
        st.markdown("#### Conservation history")
        if conservation:
            for index, record in enumerate(conservation, start=1):
                title = f"Treatment {index} · {record.get('treatment_type') or 'Record'}"
                st.markdown(
                    ui.panel(title, ui.kv_rows(_conservation_record_rows(record))),
                    unsafe_allow_html=True,
                )
        else:
            st.caption("No conservation records.")

    with right:
        st.markdown("#### Restoration history")
        if restoration:
            for index, record in enumerate(restoration, start=1):
                title = f"Restoration {index} · {record.get('restoration_type') or 'Record'}"
                st.markdown(
                    ui.panel(title, ui.kv_rows(_restoration_record_rows(record))),
                    unsafe_allow_html=True,
                )
        else:
            st.caption("No restoration records.")

    if st.button("Close detail", key="hg_close_detail", use_container_width=True):
        st.session_state.pop(_SELECTED_KEY, None)
        st.rerun()


def _render_selected_detail(
    db_path: str,
    signature: tuple[int, int, int, int],
    as_of_key: str,
) -> None:
    """Validate the current selection and render its detail view."""
    selected = st.session_state.get(_SELECTED_KEY)
    if selected is None:
        return
    render_anchor(_DETAIL_ANCHOR)
    try:
        artifact_id = int(selected)
    except (TypeError, ValueError):
        st.session_state.pop(_SELECTED_KEY, None)
        st.warning("The selected artifact is invalid. Please choose another artifact.")
        scroll_if_requested(_SCROLL_KEY, _DETAIL_ANCHOR)
        return

    try:
        details = _load_details(db_path, signature, artifact_id, as_of_key)
    except ValueError as exc:
        st.error(f"Invalid assessment date: {exc}")
        scroll_if_requested(_SCROLL_KEY, _DETAIL_ANCHOR)
        return
    except (database.DatabaseError, sqlite3.Error) as exc:
        st.error(f"HeritageGuard could not load the artifact detail: {exc}")
        scroll_if_requested(_SCROLL_KEY, _DETAIL_ANCHOR)
        return

    if "error" in details:
        st.warning(str(details["error"]))
        if st.button(
            "Clear invalid selection",
            key="hg_clear_selection",
            use_container_width=True,
        ):
            st.session_state.pop(_SELECTED_KEY, None)
            st.rerun()
        scroll_if_requested(_SCROLL_KEY, _DETAIL_ANCHOR)
        return

    _render_detail(details, as_of_key)
    scroll_if_requested(_SCROLL_KEY, _DETAIL_ANCHOR)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def render_heritage_guard(
    db_path: str | Path | None = None,
    as_of: Any = None,
) -> None:
    """Render the HeritageGuard risk view.

    Parameters
    ----------
    db_path:
        Optional SQLite database path. Defaults to ``config.DATABASE_PATH``.
    as_of:
        Optional assessment date (``date``, ``datetime`` or ISO string). Defaults
        to today. The view never creates a database; a missing file is reported
        without invoking the service.
    """
    as_of_key = _normalise_as_of(as_of)
    database_path = _resolve_database_path(db_path)

    if not database_path.is_file():
        st.warning(
            "No HeritageVault database was found at "
            f"`{database_path}`. Initialize the database before using HeritageGuard."
        )
        return

    signature = _database_signature(database_path)
    db_path_key = str(database_path)

    try:
        results = _load_assessments(db_path_key, signature, as_of_key)
    except ValueError as exc:
        st.error(f"Invalid assessment date: {exc}")
        return
    except (database.DatabaseError, sqlite3.Error) as exc:
        st.error(f"HeritageGuard could not read the database: {exc}")
        return

    summary = summarize_risk_results(results)
    _render_overview(summary, as_of_key)

    if not results:
        st.info("No artifacts are available to assess.")
        return

    left, right = st.columns([1.1, 1], gap="large")
    with left:
        _render_top_risk(results)
    with right:
        _render_distribution(summary)

    _render_explorer(results)
    _render_selected_detail(db_path_key, signature, as_of_key)
