"""Streamlit view for the Exhibition Readiness Intelligence module.

The view is intentionally standalone: it does not configure the page,
apply the theme, or touch the sidebar. The hosting page owns the
application shell and can call :func:`render_exhibition_readiness`
when the module is wired in.

All database access goes through the existing
``heritagevault.services.exhibition_readiness`` service. The view
never issues SQL itself.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

from heritagevault import components as ui
from heritagevault.scrolling import render_anchor, request_scroll, scroll_if_requested
from heritagevault.services.exhibition_readiness import (
    assess_artifact_readiness,
    assess_collection_readiness,
    ELIGIBILITY_READY,
    ELIGIBILITY_READY_CONDITIONS,
    ELIGIBILITY_NOT_READY,
    ELIGIBILITY_REQUIRES_REVIEW,
)

# ---------------------------------------------------------------------------
# Eligibility constants (mirrored from the service for display)
# ---------------------------------------------------------------------------

ELIGIBILITY_CHOICES = [
    ELIGIBILITY_READY,
    ELIGIBILITY_READY_CONDITIONS,
    ELIGIBILITY_NOT_READY,
    ELIGIBILITY_REQUIRES_REVIEW,
]

ELIGIBILITY_TONES: dict[str, str] = {
    ELIGIBILITY_READY: "ok",
    ELIGIBILITY_READY_CONDITIONS: "gold",
    ELIGIBILITY_NOT_READY: "danger",
    ELIGIBILITY_REQUIRES_REVIEW: "warning",
}

ELIGIBILITY_METRIC_TONES: dict[str, str] = {
    ELIGIBILITY_READY: "",
    ELIGIBILITY_READY_CONDITIONS: "warn",
    ELIGIBILITY_NOT_READY: "danger",
    ELIGIBILITY_REQUIRES_REVIEW: "warn",
}

ALL_CATEGORIES_LABEL = "All Categories"
NO_CATEGORY_LABEL = "No category"

# ---------------------------------------------------------------------------
# Filters state initialisation (runs before any widget is created)
# ---------------------------------------------------------------------------

def _init_session_state() -> None:
    """Initialise the filter state keys used by this view's widgets."""
    if "er_category_filter" not in st.session_state:
        st.session_state.er_category_filter = []

    if "er_eligibility_filter" not in st.session_state:
        st.session_state.er_eligibility_filter = "All"


# ---------------------------------------------------------------------------
# Pure helpers (independently testable; no Streamlit calls)
# ---------------------------------------------------------------------------

def _normalize_as_of(as_of: Any) -> str:
    """Return the assessment date as an ISO string.

    ``None`` means today. Dates and datetimes are normalised, while strings
    are passed through (stripped) so the service can validate them strictly.
    """
    from datetime import date, datetime

    if as_of is None:
        return date.today().isoformat()
    if isinstance(as_of, datetime):
        return as_of.date().isoformat()
    if isinstance(as_of, date):
        return as_of.isoformat()
    return str(as_of).strip()


def _resolve_database_path(db_path: str | Path | None) -> str:
    """Resolve the configured or supplied database path without creating it."""
    from pathlib import Path
    import database
    path = Path(db_path) if db_path is not None else Path(database.DATABASE_PATH)
    return str(path.expanduser().resolve())


def _database_signature(db_path: str) -> tuple[int, int, int, int]:
    """Return modification metadata used to invalidate cached assessments."""

    def _stat(path: str) -> tuple[int, int]:
        import os
        try:
            info = os.stat(path)
            return int(info.st_mtime_ns), int(info.st_size)
        except OSError:
            return 0, 0

    main_mtime, main_size = _stat(db_path)
    wal_path = f"{db_path}-wal"
    import os
    wal_mtime, wal_size = 0, 0
    try:
        wal_mtime, wal_size = os.stat(wal_path)  # type: ignore[attr-defined]
    except OSError:
        pass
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


def artifact_record_category(artifact_data: dict[str, Any]) -> str | None:
    """Return the stored artifact category, or None when it is blank."""
    metadata = artifact_data.get("artifact_metadata") or {}
    raw = metadata.get("category")
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None


def category_select_options(assessments: list[dict[str, Any]]) -> list[str]:
    """Build dropdown options from categories actually present in assessments."""
    named = sorted(
        {
            category
            for category in (artifact_record_category(item) for item in assessments)
            if category
        }
    )
    options = [ALL_CATEGORIES_LABEL, *named]
    if any(artifact_record_category(item) is None for item in assessments):
        options.append(NO_CATEGORY_LABEL)
    return options


def filter_assessments_by_category(
    assessments: list[dict[str, Any]],
    selected_category: str,
) -> list[dict[str, Any]]:
    """Keep assessments for one category. ``All Categories`` keeps every record."""
    if selected_category in ("", ALL_CATEGORIES_LABEL):
        return list(assessments)
    if selected_category == NO_CATEGORY_LABEL:
        return [item for item in assessments if artifact_record_category(item) is None]
    return [
        item
        for item in assessments
        if artifact_record_category(item) == selected_category
    ]


def summarize_eligibility(assessments: list[dict[str, Any]]) -> dict[str, int]:
    """Count assessments by the same eligibility field the summary cards use."""

    def _count(label: str) -> int:
        return sum(1 for item in assessments if item.get("eligibility") == label)

    return {
        ELIGIBILITY_READY: _count(ELIGIBILITY_READY),
        ELIGIBILITY_READY_CONDITIONS: _count(ELIGIBILITY_READY_CONDITIONS),
        ELIGIBILITY_NOT_READY: _count(ELIGIBILITY_NOT_READY),
        ELIGIBILITY_REQUIRES_REVIEW: _count(ELIGIBILITY_REQUIRES_REVIEW),
    }


def summary_from_assessments(
    assessments: list[dict[str, Any]],
    as_of: str,
) -> dict[str, Any]:
    """Build the metric-card summary from one assessment list."""
    counts = summarize_eligibility(assessments)
    return {
        "as_of": as_of,
        "total_artifacts": len(assessments),
        "ready": counts[ELIGIBILITY_READY],
        "ready_with_conditions": counts[ELIGIBILITY_READY_CONDITIONS],
        "not_ready": counts[ELIGIBILITY_NOT_READY],
        "requires_review": counts[ELIGIBILITY_REQUIRES_REVIEW],
    }


# ---------------------------------------------------------------------------
# Cached loaders
# ---------------------------------------------------------------------------

@st.cache_data(ttl=300, max_entries=8, show_spinner=False)
def _load_collection_signature(db_path: str) -> tuple[int, int, int, int]:
    """Cache key based on database metadata only (as_of is separate)."""
    import database
    from pathlib import Path
    path = Path(db_path)
    return _database_signature(str(path.expanduser().resolve()))


@st.cache_data(ttl=300, max_entries=32, show_spinner=False)
def _load_collection_assessments(
    db_path: str,
    signature: tuple[int, int, int, int],
    as_of_key: str,
) -> list[dict[str, Any]]:
    """Load all artifact assessments, cached by database metadata and date."""
    from heritagevault.services.exhibition_readiness import assess_collection_readiness
    result = assess_collection_readiness(db_path=db_path, as_of=as_of_key)
    return list(result.get("artifacts", []))


# ---------------------------------------------------------------------------
# Section renderers
# ---------------------------------------------------------------------------

def _render_metrics(summary: dict[str, Any]) -> None:
    """Render the headline readiness metrics."""
    total = int(summary["total_artifacts"])
    ready = int(summary["ready"])
    ready_cond = int(summary["ready_with_conditions"])
    not_ready = int(summary["not_ready"])
    requires_review = int(summary["requires_review"])

    st.markdown(
        ui.section_header(
            "Exhibition Readiness",
            "Collection-wide readiness overview",
            f"Assessed on {summary.get('as_of', '—')}. "
            "Readiness score ranges 0–100; eligibility is derived from "
            "condition, HeritageGuard risk, conservation, restoration and conflict rules.",
        ),
        unsafe_allow_html=True,
    )

    cards = [
        {
            "label": "Total artifacts assessed",
            "value": f"{total:,}",
            "hint": "Objects included in the exhibition readiness assessment",
        },
        {
            "label": "Ready",
            "value": f"{ready:,}",
            "hint": "Eligible for exhibition without conditions",
            "tone": ELIGIBILITY_METRIC_TONES[ELIGIBILITY_READY],
        },
        {
            "label": "Ready with Conditions",
            "value": f"{ready_cond:,}",
            "hint": "Eligible for exhibition with noted concerns",
            "tone": ELIGIBILITY_METRIC_TONES[ELIGIBILITY_READY_CONDITIONS],
        },
        {
            "label": "Not Ready",
            "value": f"{not_ready:,}",
            "hint": "Not recommended for exhibition at this time",
            "tone": ELIGIBILITY_METRIC_TONES[ELIGIBILITY_NOT_READY],
        },
        {
            "label": "Requires Review",
            "value": f"{requires_review:,}",
            "hint": "Active conflicts or ambiguous scoring; curatorial review needed",
            "tone": ELIGIBILITY_METRIC_TONES[ELIGIBILITY_REQUIRES_REVIEW],
        },
    ]
    st.markdown(ui.metric_grid(cards), unsafe_allow_html=True)


def _render_eligibility_distribution_figure(counts: dict[str, int]) -> go.Figure:
    """Build the horizontal eligibility-category distribution chart.

    ``counts`` is keyed by the eligibility labels used on the summary cards
    (Ready, Ready with Conditions, Not Ready, Requires Review).
    """
    # Order: Ready → Ready with Conditions → Not Ready → Requires Review
    order = [ELIGIBILITY_READY, ELIGIBILITY_READY_CONDITIONS, ELIGIBILITY_NOT_READY, ELIGIBILITY_REQUIRES_REVIEW]
    counts = {cat: int(counts.get(cat, 0)) for cat in order}
    tone_colors = {
        "ok": "#7fb98a",
        "gold": "#c9a24a",
        "danger": "#d98a7d",
        "warning": "#e0a95e",
    }

    figure = go.Figure(
        go.Bar(
            x=[counts[cat] for cat in order],
            y=[cat for cat in order],
            orientation="h",
            marker_color=[
                tone_colors.get(ELIGIBILITY_TONES[cat], "#9cafc4") for cat in order
            ],
            text=[counts[cat] for cat in order],
            textposition="outside",
            textfont={"color": "beige", "size": 12},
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
            "color": "#9cafc4",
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


def _render_score_distribution_figure(assessments: list[dict[str, Any]]) -> go.Figure:
    """Build the histogram of readiness scores."""
    if not assessments:
        figure = go.Figure()
        figure.add_annotation(
            text="No assessments available",
            xref="paper",
            yref="paper",
            x=0.5,
            y=0.5,
            showarrow=False,
        )
        return figure

    scores = [a["score"] for a in assessments]
    min_score = min(scores)
    max_score = max(scores)
    # Build bins 0, 10, 20, ..., 100
    bins = list(range(0, 110, 10))
    # Clip to bin range
    clipped = [min(max(s, 0), 100) for s in scores]

    figure = go.Figure(
        go.Histogram(
            x=clipped,
            nbinsx=10,
            marker_color="blue",
            marker_line_color="#c9a24a",
            marker_line_width=0.5,
            opacity=0.7,
            hovertemplate="Score %{x:.0f}/100<extra></extra>",
        )
    )
    # Add vertical line for average
    avg = sum(scores) / len(scores) if scores else 0
    figure.add_vline(
        x=avg,
        line_dash="dash",
        line_color="rgb(255,0,0)",
        annotation_text=f"Average: {avg:.1f}",
        annotation_position="top",
    )

    figure.update_layout(
        height=280,
        margin={"l": 8, "r": 8, "t": 10, "b": 8},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={
            "family": "Inter, Segoe UI, sans-serif",
            "color": "#9cafc4",
            "size": 11,
        },
        xaxis={
            "title": "Readiness Score",
            "range": [-5, 105],
            "dtick": 10,
            "showgrid": True,
            "gridcolor": "rgba(255,255,255,0.06)",
        },
        yaxis={"showgrid": False, "title": None},
        bargap=0.1,
        bargroupgap=0.1,
    )
    return figure


def _render_artifact_table_row(artifact_data: dict[str, Any]) -> None:
    """Render one row of the artifact assessment table."""
    # artifact_data comes from the per-artifact assessment dict
    # Keys: artifact_id, name, category, condition_status, risk_category,
    #       score, eligibility, positive_factors, negative_factors, conflicts, recommendation
    artifact_id = artifact_data.get("artifact_id", "?")
    name = artifact_data.get("artifact_metadata", {}).get("name", "Unknown")
    category = artifact_data.get("artifact_metadata", {}).get("category", "—")
    condition = artifact_data.get("artifact_metadata", {}).get("condition_status", "—")
    risk_category = artifact_data.get("artifact_metadata", {}).get("risk_category", "—")
    score = artifact_data.get("score", 0)
    eligibility = artifact_data.get("eligibility", ELIGIBILITY_NOT_READY)

    with st.container(border=True):
        cols = st.columns([3.4, 1.1, 1.2, 1.0], gap="small")
        with cols[0]:
            st.markdown(f"**{ui.esc(name)}**")
            category_label = artifact_record_category(artifact_data) or NO_CATEGORY_LABEL
            accession = artifact_data.get("artifact_metadata", {}).get("accession_number", "")
            st.caption(f"Accession: {ui.esc(str(accession))} · {ui.esc(category_label)}")
        with cols[1]:
            st.markdown(f"**{score}** / 100")
        with cols[2]:
            st.markdown(
                ui.chip(
                    eligibility,
                    ELIGIBILITY_TONES.get(eligibility, ""),
                ),
                unsafe_allow_html=True,
            )
        with cols[3]:
            if st.button(
                "Details",
                key=f"er_detail_{artifact_id}",
                use_container_width=True,
                help="Show detailed assessment",
            ):
                st.session_state["er_selected_artifact_id"] = int(artifact_id)
                request_scroll("er_scroll_anchor", "hv-exhibition-detail")
                st.rerun()


def _render_artifact_detail(
    artifact_id: int,
    as_of_key: str,
    db_path: str,
) -> None:
    """Render the full assessment detail for one artifact."""
    try:
        result = assess_artifact_readiness(
            artifact_id, db_path=db_path, as_of=as_of_key
        )
    except ValueError as exc:
        st.error(f"Invalid assessment date: {exc}")
        return
    except Exception as exc:  # broad but safe; service raises specific errors
        st.error(f"Could not assess artifact {artifact_id}: {exc}")
        return

    if "error" in result and result["error"] == "artifact not found":
        st.warning(f"Artifact {artifact_id} not found in the database.")
        if st.button("Clear selection", key="er_clear_select", use_container_width=True):
            st.session_state.pop("er_selected_artifact_id", None)
            st.rerun()
        return

    # Header
    meta = result.get("artifact_metadata", {})
    st.markdown(
        ui.section_header(
            "Artifact Readiness Detail",
            str(meta.get("name", f"Artifact {artifact_id}")),
            f"{meta.get('accession_number', '—')} · condition "
            f"{meta.get('condition_status', '—')} · assessed {as_of_key}",
        ),
        unsafe_allow_html=True,
    )

    # Score + eligibility metric grid
    score = int(result.get("score", 0))
    eligibility = result.get("eligibility", ELIGIBILITY_NOT_READY)

    st.markdown(
        ui.metric_grid(
            [
                {
                    "label": "Readiness score",
                    "value": f"{score} / 100",
                    "hint": "Lower scores indicate more concerns; 100 = fully ready",
                    "tone": ELIGIBILITY_METRIC_TONES.get(eligibility, ""),
                },
                {
                    "label": "Eligibility",
                    "value": eligibility,
                    "hint": "Derived from score and factor rules",
                    "tone": ELIGIBILITY_METRIC_TONES.get(eligibility, ""),
                },
                {
                    "label": "Positive factors",
                    "value": "; ".join(
                        f[0] for f in result.get("positive_factors", [])
                    ) or "None identified",
                    "tone": "",
                },
                {
                    "label": "Negative factors",
                    "value": "; ".join(
                        f[0] for f in result.get("negative_factors", [])
                    ) or "None identified",
                    "tone": "",
                },
            ]
        ),
        unsafe_allow_html=True,
    )

    # Conflicts
    conflicts = result.get("conflicts", [])
    if conflicts:
        with st.expander(f"Exhibition conflicts ({len(conflicts)} detected)"):
            for c in conflicts:
                ctype = c.get("type", "unknown")
                code = c.get("exhibition_code", "—")
                title = c.get("exhibition_title", "—")
                period = c.get("period", "—")
                detail = c.get("detail", "—")
                st.markdown(
                    f"**{ctype.replace('_', ' ').title()}**: {code} — {title}",
                )
                st.caption(f"Period: {period}")
                st.caption(detail)
    else:
        st.caption("No exhibition conflicts detected.")

    # Recommendation
    recommendation = result.get("recommendation", "")
    if recommendation:
        st.info(f"Recommendation: {recommendation}")
    else:
        st.info("No recommendation available.")

    # Positive / Negative factors expandable
    with st.expander("Positive factors"):
        for label, expl in result.get("positive_factors", []):
            st.markdown(f"• **{label}**: {expl}")

    with st.expander("Negative factors"):
        for label, expl in result.get("negative_factors", []):
            st.markdown(f"• **{label}**: {expl}")

    # Recommendation action
    st.markdown(
        ui.panel(
            "Recommended next action",
            ui.note(result.get("recommendation", "—")),
        ),
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------------
# View entry point
# ---------------------------------------------------------------------------


def render_exhibition_readiness(
    db_path: str | Path | None = None,
    as_of: Any = None,
) -> None:
    """Render the Exhibition Readiness Intelligence dashboard.

    Parameters
    ----------
    db_path:
        Optional SQLite database path. Defaults to ``config.DATABASE_PATH``.
    as_of:
        Optional assessment date (``date``, ``datetime`` or ISO string).
        Defaults to today. The view never creates a database; a missing file
        is reported without invoking the service.
    """
    as_of_key = _normalize_as_of(as_of)
    _init_session_state()
    database_path = _resolve_database_path(db_path)

    if not Path(database_path).is_file():
        st.warning(
            "No HeritageVault database was found at "
            f"`{database_path}`. Initialize the database before using Exhibition Readiness."
        )
        return

    signature = _database_signature(database_path)
    db_path_str = str(database_path)

    try:
        collections = _load_collection_assessments(db_path_str, signature, as_of_key)
    except ValueError as exc:
        st.error(f"Invalid assessment date: {exc}")
        return
    except Exception as exc:  # broad but safe; service raises specific errors
        st.error(f"Exhibition Readiness could not read the database: {exc}")
        return

    # --- Filters ---
    # Category options come from the assessed records. A missing category is
    # offered only when at least one record actually has a blank category.
    category_options = category_select_options(collections)
    if st.session_state.get("er_category_selector") not in category_options:
        st.session_state["er_category_selector"] = ALL_CATEGORIES_LABEL

    selected_category = st.selectbox(
        "Category",
        options=category_options,
        key="er_category_selector",
    )

    # Eligibility filter
    eligibility_options = ["All", ELIGIBILITY_READY, ELIGIBILITY_READY_CONDITIONS,
                           ELIGIBILITY_NOT_READY, ELIGIBILITY_REQUIRES_REVIEW]
    selected_eligibility = st.selectbox(
        "Eligibility",
        options=eligibility_options,
        index=eligibility_options.index(st.session_state.er_eligibility_filter)
        if st.session_state.er_eligibility_filter in eligibility_options
        else 0,
        key="er_eligibility_selector",
    )

    # Update eligibility filter state
    if selected_eligibility == "All":
        st.session_state.er_eligibility_filter = "All"
    else:
        st.session_state.er_eligibility_filter = selected_eligibility

    # Category scope drives the summary cards and both charts. The eligibility
    # control below narrows only the artifact list.
    category_scoped = filter_assessments_by_category(collections, selected_category)
    filtered_collections = list(category_scoped)

    # Eligibility filter (AND with category)
    if st.session_state.er_eligibility_filter != "All":
        eligibility_map = {
            ELIGIBILITY_READY: "Ready",
            ELIGIBILITY_READY_CONDITIONS: "Ready with Conditions",
            ELIGIBILITY_NOT_READY: "Not Ready",
            ELIGIBILITY_REQUIRES_REVIEW: "Requires Review",
        }
        target_eligibility = eligibility_map.get(
            st.session_state.er_eligibility_filter, ""
        )
        if target_eligibility:
            filtered_collections = [
                a for a in filtered_collections
                if a.get("eligibility", "") == target_eligibility
            ]

    # Cards and the eligibility chart share the category-scoped assessments.
    summary = summary_from_assessments(category_scoped, as_of_key)
    _render_metrics(summary)

    # Eligibility distribution chart
    fig_dist = _render_eligibility_distribution_figure(summarize_eligibility(category_scoped))
    st.markdown(
        ui.section_header(
            "Eligibility Distribution",
            "Artifacts by eligibility category",
            "Distribution across the four readiness categories.",
        ),
        unsafe_allow_html=True,
    )
    st.plotly_chart(fig_dist, width="stretch", config={"displayModeBar": False})

    # Score distribution chart
    fig_scores = _render_score_distribution_figure(category_scoped)
    st.markdown(
        ui.section_header(
            "Readiness Score Distribution",
            "Histogram of readiness scores across the collection",
            "Scores range from 0 to 100. A higher score indicates greater readiness.",
        ),
        unsafe_allow_html=True,
    )
    st.plotly_chart(fig_scores, width="stretch", config={"displayModeBar": False})

    # --- Artifact assessment table (filtered) ---
    st.markdown(
        ui.section_header(
            "Artifact Assessments",
            "Per-artifact readiness detail",
            "Select an artifact to inspect its score, eligibility, factors and conflicts.",
        ),
        unsafe_allow_html=True,
    )

    st.caption(
        f"Showing {len(filtered_collections):,} of {len(collections):,} artifacts"
    )
    if not filtered_collections:
        st.info("No artifacts match your criteria. Check that the filters are correct.")
    else:
        # Build a simplified data view for the table
        # Each entry: artifact_id, name, category, condition, risk, score, eligibility
        for artifact_data in filtered_collections:
            _render_artifact_table_row(artifact_data)

    # Selected artifact detail
    selected_id = st.session_state.get("er_selected_artifact_id")
    if selected_id is not None:
        render_anchor("hv-exhibition-detail")
        try:
            art_id = int(selected_id)
        except (TypeError, ValueError):
            st.session_state.pop("er_selected_artifact_id", None)
            st.session_state.pop("er_scroll_anchor", None)
            st.warning("The selected artifact is invalid. Please choose another artifact.")
            scroll_if_requested("er_scroll_anchor", "hv-exhibition-detail")
            return
        _render_artifact_detail(art_id, as_of_key, db_path_str)

        # Close button
        if st.button("Close detail", key="er_close_detail", use_container_width=True):
            st.session_state.pop("er_selected_artifact_id", None)
            st.session_state.pop("er_scroll_anchor", None)
            st.rerun()

        scroll_if_requested("er_scroll_anchor", "hv-exhibition-detail")
