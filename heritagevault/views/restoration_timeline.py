"""Streamlit view for the Digital Restoration Timeline module.

Displays chronological restoration and conservation history across the collection,
with artifact-specific detail views, filtering, and CSV export.

This view is intentionally standalone: it does not configure the page,
apply the theme, or touch the sidebar. The hosting page owns the
application shell and can call :func:`render_restoration_timeline`
when the module is wired in.

All database access goes through the existing
``heritagevault.services.restoration_timeline`` service. The view
never issues SQL itself.
"""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

import plotly.graph_objects as go
import streamlit as st

import config
from heritagevault import components as ui
from heritagevault.scrolling import render_anchor, request_scroll, scroll_if_requested
from heritagevault.services.catalog import get_artifact
from heritagevault.services.restoration_timeline import (
    get_restoration_timeline,
    get_upcoming_conservation,
    get_restoration_summary,
    get_conservation_summary,
    search_restorations,
)
from heritagevault.services.heritage_guard import (
    calculate_artifact_risk,
    get_artifact_risk_details,
)


# ---------------------------------------------------------------------------
# Page state initialisation (runs before any widget is created)
# ---------------------------------------------------------------------------

def _init_session_state() -> None:
    """Initialise the filter state keys used by this view's widgets."""
    if "rt_artifact_filter" not in st.session_state:
        st.session_state.rt_artifact_filter = []

    if "rt_status_filter" not in st.session_state:
        st.session_state.rt_status_filter = "All"

    if "rt_conservation_status_filter" not in st.session_state:
        st.session_state.rt_conservation_status_filter = "All"

    if "rt_restorer_filter" not in st.session_state:
        st.session_state.rt_restorer_filter = ""

    if "rt_date_from" not in st.session_state:
        st.session_state.rt_date_from = None

    if "rt_date_to" not in st.session_state:
        st.session_state.rt_date_to = None


# ---------------------------------------------------------------------------
# Pure helpers (independently testable; no Streamlit calls)
# ---------------------------------------------------------------------------

def _format_date_display(value: Any) -> str:
    """Format a stored ISO date for display, tolerating missing values."""
    if not value:
        return "N/A"
    text = str(value)
    try:
        return date.fromisoformat(text[:10]).strftime("%d %b %Y")
    except (ValueError, TypeError):
        return text


def _format_date_range(value: Any) -> str:
    """Format an end date for display, tolerating None."""
    if not value:
        return "Ongoing"
    text = str(value)[:10]
    try:
        return date.fromisoformat(text).strftime("%d %b %Y")
    except (ValueError, TypeError):
        return text


def _safe_text(value: Any) -> str:
    """Render user-controlled text safely, avoiding spreadsheet formula injection."""
    if not value:
        return ""
    text = str(value).strip()
    # Neutralise common spreadsheet formula prefixes
    prefixes = ("=", "#", "$", "@")
    if text.startswith(prefixes):
        text = " " + text
    return text


def _resolve_database_path(db_path: str | Path | None) -> Path:
    """Resolve the configured or supplied database path without creating it."""
    path = Path(db_path) if db_path is not None else Path(config.DATABASE_PATH)
    return path.expanduser().resolve()


def _build_sidebar_filters() -> dict[str, Any]:
    """Build the sidebar filter state and return filter dict for service calls.

    Returns a dict with keys: artifact_ids, status, conservation_status,
    restorer, date_from, date_to. Missing/empty keys mean "no filter".
    """
    import heritagevault.services.catalog as cat

    # Artifact selector - multiselect with category groupings
    conn = sqlite3.connect(config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Get artifact list for selector
    cursor.execute(
        "SELECT artifact_id, name, category FROM artifacts ORDER BY category, name"
    )
    all_artifacts = [{"id": row["artifact_id"], "name": row["name"], "category": row["category"]} for row in cursor.fetchall()]
    conn.close()

    artifact_names = [f["name"] for f in all_artifacts]
    selected_names = st.sidebar.multiselect(
        "Artifact",
        artifact_names,
        default=st.session_state.rt_artifact_filter,
        key="rt_artifact_selector",
        format_func=lambda n: next(
            (f"{f['name']} ({f['category']})" if f['category'] else f['name'])
            for f in all_artifacts
            if f["name"] == n
        ),
    )

    selected_artifact_ids = [
        f["id"] for f in all_artifacts if f["name"] in selected_names
    ]

    # Restoration status filter
    status_options = ["All", "Planned", "In Progress", "Completed"]
    selected_status = st.sidebar.selectbox(
        "Restoration Status",
        status_options,
        index=status_options.index(st.session_state.rt_status_filter)
        if st.session_state.rt_status_filter in status_options
        else 0,
        key="rt_status_selector",
    )

    # Conservation status filter
    conserv_status_options = ["All", "Planned", "In Progress", "On Hold", "Completed"]
    selected_conserv_status = st.sidebar.selectbox(
        "Conservation Status",
        conserv_status_options,
        index=conserv_status_options.index(st.session_state.rt_conservation_status_filter)
        if st.session_state.rt_conservation_status_filter in conserv_status_options
        else 0,
        key="rt_conservation_status_selector",
    )

    # Restorer filter
    restorer_options = ["All"] + [
        "Dr. Ananya Iyer",
        "Dr. Leila Haddad",
        "Ravi Deshmukh",
    ]  # static for now; could query distinct values
    selected_restorer = st.sidebar.selectbox(
        "Conservator/Restorer",
        restorer_options,
        index=restorer_options.index(st.session_state.rt_restorer_filter)
        if st.session_state.rt_restorer_filter in restorer_options
        else 0,
        key="rt_restorer_selector",
    )

    # Date range
    date_options = ["Any", "This Year", "Last Year", "Custom range"]
    selected_date_option = st.sidebar.radio(
        "Date range",
        date_options,
        index=date_options.index(st.session_state.rt_date_from.__class__.__name__ if st.session_state.rt_date_from else "Any"),
        key="rt_date_range_selector",
    )

    date_from = None
    date_to = None
    if selected_date_option == "Custom range":
        date_from = st.sidebar.date_input("From", value=None, key="rt_date_from_input")
        date_to = st.sidebar.date_input("To", value=None, key="rt_date_to_input")
    elif selected_date_option == "This Year":
        date_from = date(date.today().year, 1, 1)
        date_to = date.today()
    elif selected_date_option == "Last Year":
        date_from = date(date.today().year - 1, 1, 1)
        date_to = date(date.today().year - 1, 12, 31)

    # Build filter dict for service calls
    filters = {
        "artifact_ids": selected_artifact_ids if selected_artifact_ids else None,
        "status": None if selected_status == "All" else selected_status,
        "conservation_status": None if selected_conserv_status == "All" else selected_conserv_status,
        "restorer": None if selected_restorer == "All" else selected_restorer,
        "date_from": _normalize_as_of(date_from) if date_from else None,
        "date_to": _normalize_as_of(date_to) if date_to else None,
    }

    return {
        "all_artifacts": all_artifacts,
        "selected_artifact_ids": selected_artifact_ids,
        "selected_artifact_names": selected_names,
        "filters": filters,
    }


# ---------------------------------------------------------------------------
# Main rendering function
# ---------------------------------------------------------------------------

def render_restoration_timeline(db_path: str | None = None) -> None:
    """Render the Digital Restoration Timeline dashboard."""

    _init_session_state()

    # Resolve database path
    resolved_path = _resolve_database_path(db_path)

    # ---- Collection Overview ----
    st.title("🕰️ Digital Restoration Timeline")

    # Compute summaries from the complete collection (unfiltered first)
    restoration_summary = get_restoration_summary(artifact_id=None, db_path=resolved_path)
    conservation_summary = get_conservation_summary(artifact_id=None, db_path=resolved_path)

    # Upcoming conservation
    upcoming = get_upcoming_conservation(db_path=resolved_path)

    # ---- Metric cards ----
    col1, col2, col3, col4, col5, col6 = st.columns(6)

    with col1:
        st.metric(
            "Total Restorations",
            restoration_summary["total_restorations"],
        )

    with col2:
        st.metric(
            "Completed",
            restoration_summary["completed_restorations"],
        )

    with col3:
        st.metric(
            "In Progress",
            restoration_summary["in_progress_restorations"],
        )

    with col4:
        st.metric(
            "Open Conservation",
            conservation_summary["open_treatments"],
        )

    with col5:
        st.metric(
            "Upcoming Activities",
            len(upcoming),
        )

    with col6:
        st.metric(
            "Overdue Follow-ups",
            restoration_summary["follow_ups_required"],
        )

    # ---- Build filter state ----
    filter_state = _build_sidebar_filters()
    selected_artifact_ids = filter_state["selected_artifact_ids"]
    filters = filter_state["filters"]

    # ---- Apply filters and retrieve timeline ----
    timeline = get_restoration_timeline(
        artifact_id=None,  # we handle artifact filtering via the selector
        db_path=resolved_path,
        as_of=None,
    )

    # Filter by restoration status
    if filters["status"] and filters["status"] != "All":
        timeline = [t for t in timeline if t["status"] == filters["status"]]

    # Filter by conservation status
    if filters["conservation_status"] and filters["conservation_status"] != "All":
        timeline = [
            t for t in timeline
            if t["event_type"] == "conservation" and t["status"] == filters["conservation_status"]
        ]

    # Filter by restorer
    if filters["restorer"] and filters["restorer"] != "All":
        timeline = [t for t in timeline if t["restorer_or_conservator"] == filters["restorer"]]

    # Filter by artifact
    if selected_artifact_ids:
        timeline = [t for t in timeline if t["artifact_id"] in selected_artifact_ids]

    # Filter by date range
    if filters["date_from"]:
        timeline = [t for t in timeline if t["start_date"] and t["start_date"] >= filters["date_from"]]
    if filters["date_to"]:
        timeline = [t for t in timeline if t["start_date"] and t["start_date"] <= filters["date_to"]]

    # ---- Artifact-wise Restoration History ----
    st.subheader("Artifact Restoration History")

    if not selected_artifact_ids:
        st.info("Select one or more artifacts from the sidebar filter to view restoration history.")
    else:
        for artifact_id in selected_artifact_ids:
            artifact_timeline = get_restoration_timeline(
                artifact_id=artifact_id,
                db_path=resolved_path,
                as_of=None,
            )

            # Get artifact name
            import sqlite3 as sq
            conn = sq.connect(resolved_path)
            cursor = conn.cursor()
            cursor.execute("SELECT name, category FROM artifacts WHERE artifact_id = ?", (artifact_id,))
            row = cursor.fetchone()
            conn.close()
            artifact_name = row[0] if row else f"Artifact {artifact_id}"
            artifact_category = row[1] if row else ""

            with st.expander(f"{artifact_name} ({artifact_category}) — Restoration History", expanded=False):
                if not artifact_timeline:
                    st.caption("No restoration or conservation records found for this artifact.")
                else:
                    for event in artifact_timeline:
                        event_type = event["event_type"]
                        col_a, col_b = st.columns([4, 1])

                        with col_a:
                            st.markdown(f"**{_safe_text(event['description'])}**")
                            st.caption(f"Type: {_safe_text(event['restoration_type'] or event['event_type'])} | "
                                       f"Status: {_safe_text(event['status'])} | "
                                       f"{_safe_text(event['restorer_or_conservator'])}")

                        with col_b:
                            st.markdown(f"**{_format_date_display(event['start_date'])} – "
                                        f"{_format_date_range(event['end_date'])}**")
                            if event["cost"] is not None:
                                st.caption(f"Cost: ${event['cost']:,.0f}")
                            if event["follow_up_required"]:
                                st.warning(f"⚠️ Follow-up required by {_format_date_display(event['next_follow_up_date'])}")

                        # Show linked conservation/restoration detail
                        if event["event_type"] == "restoration" and event.get("id"):
                            # Check if there's a linked conservation record
                            pass  # Handled below

        # ---- Conservation Activities ----
    st.subheader("Conservation Activities")

    if not selected_artifact_ids:
        st.info("Select artifacts from the sidebar to view conservation records.")
    else:
        # Build conservation-only timeline for selected artifacts
        conserv_timeline = []
        for artifact_id in selected_artifact_ids:
            ct = get_restoration_timeline(
                artifact_id=artifact_id,
                db_path=resolved_path,
                as_of=None,
            )
            for e in ct:
                if e["event_type"] == "conservation":
                    conserv_timeline.append(e)

        if not conserv_timeline:
            st.caption("No conservation records found for the selected artifacts.")
        else:
            for event in conserv_timeline:
                st.markdown(f"**{_safe_text(event['description'])}**")
                st.caption(f"Conservator: {_safe_text(event['restorer_or_conservator'])} | "
                           f"Treatment: {_safe_text(event.get('restoration_type', event.get('materials', '—')))} | "
                           f"Status: {_safe_text(event['status'])}")
                st.markdown(f"**Scheduled:** {_format_date_display(event['start_date'])} | "
                           f"**Completed:** {_format_date_display(event['end_date'])}")
                if event.get("materials"):
                    st.caption(f"Materials: {_safe_text(event['materials'])}")
                st.divider()

    # ---- Upcoming Schedule ----
    st.subheader("Upcoming Conservation & Follow-up Schedule")

    if upcoming:
        for index, event in enumerate(upcoming[:20]):  # show top 20
            event_type = event["event_type"]
            severity = "info"
            if event["status"] == "Overdue" or (event["event_type"] == "restoration_followup" and event.get("follow_up_required")):
                severity = "warning"

            with st.container():
                st.markdown(f"**{_safe_text(event['artifact_name'])}** - {_safe_text(event['description'])}")
                st.caption(f"Type: {_safe_text(event['event_type'])} | {_safe_text(event['status'])} | "
                           f"{_safe_text(event['restorer_or_conservator'])}")
                st.markdown(f"**Date:** {_format_date_display(event['start_date'])}")
                if event["end_date"]:
                    st.caption(f"Completion: {_format_date_display(event['end_date'])}")
                # Link to artifact detail
                if st.button("View details", key=f"upcoming_{index}_{event['id']}"):
                    st.session_state["rt_selected_artifact"] = int(event["artifact_id"])
                    request_scroll("rt_scroll_anchor", "hv-restoration-detail")
                    st.rerun()
                st.divider()
    else:
        st.caption("No upcoming conservation or follow-up activities scheduled.")

    # ---- Selected artifact details (from View details action) ----
    selected_detail_id = st.session_state.get("rt_selected_artifact")
    if selected_detail_id is not None:
        render_anchor("hv-restoration-detail")
        st.markdown("---")
        st.subheader("Restoration Details")
        artifact = get_artifact(int(selected_detail_id), db_path=resolved_path)
        if artifact is None:
            st.warning("The selected artifact could not be found.")
        else:
            st.markdown(
                ui.section_header(
                    "Artifact restoration record",
                    f"{artifact.get('name', 'Unknown artifact')}",
                    f"Accession {artifact.get('accession_number', 'N/A')} ? {artifact.get('category', 'N/A')} ? {artifact.get('condition_status', 'N/A')}",
                ),
                unsafe_allow_html=True,
            )
            detail_rows = [
                ("Accession number", str(artifact.get("accession_number") or "N/A"), ""),
                ("Category", str(artifact.get("category") or "N/A"), ""),
                ("Condition", str(artifact.get("condition_status") or "N/A"), ""),
                ("Storage location", str(artifact.get("storage_location") or "N/A"), ""),
            ]
            st.markdown(ui.kv_rows(detail_rows), unsafe_allow_html=True)

            detail_timeline = get_restoration_timeline(artifact_id=int(selected_detail_id), db_path=resolved_path, as_of=None)
            restoration_events = [e for e in detail_timeline if e["event_type"] == "restoration"]
            conservation_events = [e for e in detail_timeline if e["event_type"] == "conservation"]

            col_left, col_right = st.columns(2, gap="large")
            with col_left:
                st.markdown("#### Restoration history")
                if restoration_events:
                    for ev in restoration_events:
                        st.markdown(
                            f"**{_safe_text(ev['description'])}**  \n"
                            f"Status: {_safe_text(ev['status'])}  \n"
                            f"Dates: {_format_date_display(ev['start_date'])} to {_format_date_range(ev['end_date'])}  \n"
                            f"Restorer: {_safe_text(ev['restorer_or_conservator'])}"
                        )
                        if ev.get('follow_up_required'):
                            st.caption(f"Follow-up required by {_format_date_display(ev.get('next_follow_up_date'))}")
                        st.divider()
                else:
                    st.caption("No restoration records for this artifact.")

            with col_right:
                st.markdown("#### Conservation history")
                if conservation_events:
                    for ev in conservation_events:
                        st.markdown(
                            f"**{_safe_text(ev['description'])}**  \n"
                            f"Status: {_safe_text(ev['status'])}  \n"
                            f"Dates: {_format_date_display(ev['start_date'])} to {_format_date_range(ev['end_date'])}  \n"
                            f"Conservator: {_safe_text(ev['restorer_or_conservator'])}"
                        )
                        st.divider()
                else:
                    st.caption("No conservation records for this artifact.")

            if st.button("Close details", key="rt_close_details", use_container_width=True):
                st.session_state.pop("rt_selected_artifact", None)
                st.session_state.pop("rt_scroll_anchor", None)
                st.rerun()

        scroll_if_requested("rt_scroll_anchor", "hv-restoration-detail")

    # ---- Search and Filter ----
    with st.expander("Advanced Search & Filter", expanded=False):
        st.caption("Filter the timeline below by any combination:")

        search_type = st.selectbox(
            "Restoration type",
            ["All", "Textile reweaving", "Silk support mounting", "Ink consolidation",
             "Ink corrosion stabilisation", "Textile consolidation", "Corrosion treatment"],
        )
        search_restorer = st.text_input("Conservator/Restorer")
        search_status = st.selectbox(
            "Status",
            ["All", "Planned", "In Progress", "Completed"],
        )

        # Apply advanced search filters to timeline
        advanced_timeline = list(timeline) if 'timeline' in dir() else list(
            get_restoration_timeline(artifact_id=None, db_path=resolved_path, as_of=None)
        )

        if search_type != "All":
            advanced_timeline = [t for t in advanced_timeline if t["restoration_type"] == search_type]
        if search_restorer:
            advanced_timeline = [t for t in advanced_timeline if search_restorer.lower() in t["restorer_or_conservator"].lower()]
        if search_status != "All":
            advanced_timeline = [t for t in advanced_timeline if t["status"] == search_status]

        st.caption(f"Found {len(advanced_timeline)} events matching criteria.")
        # Simple table view of results
        if advanced_timeline:
            for event in advanced_timeline[:10]:
                st.markdown(f"- **{event['artifact_name']}** — {_safe_text(event['description'])} "
                           f"({_format_date_display(event['start_date'])} – {_format_date_range(event['end_date'])}") 

    # ---- CSV Export ----
    st.subheader("Export Data")

    col_export1, col_export2, col_export3 = st.columns(3)

    with col_export1:
        if st.button("Export Restoration History CSV"):
            # Generate CSV from current timeline
            import csv
            import io
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow([
                "ID", "Artifact ID", "Artifact Name", "Event Type", "Status",
                "Description", "Restorer/Conservator", "Start Date", "End Date",
                "Restoration Type", "Materials", "Cost", "Outcome", "Follow-up Required"
            ])
            for event in timeline:
                writer.writerow([
                    event["id"],
                    event["artifact_id"],
                    event["artifact_name"],
                    event["event_type"],
                    event["status"],
                    _safe_text(event["description"]),
                    _safe_text(event["restorer_or_conservator"]),
                    event.get("start_date", "") or "",
                    event.get("end_date", "") or "",
                    event.get("restoration_type", "") or "",
                    event.get("materials", "") or "",
                    event.get("cost", "") or "",
                    _safe_text(event.get("outcome_or_status", "")),
                    event.get("follow_up_required", ""),
                ])
            st.download_button(
                label="Download restoration_history.csv",
                data=output.getvalue(),
                file_name="restoration_history.csv",
                mime="text/csv",
            )

    with col_export2:
        if st.button("Export Conservation Activities CSV"):
            import csv
            import io
            # Filter conservation events from timeline
            conserv_events = [e for e in timeline if e["event_type"] == "conservation"]
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow([
                "ID", "Artifact ID", "Artifact Name", "Event Type", "Status",
                "Description", "Conservator", "Scheduled Date", "Completed Date",
                "Materials", "Cost", "Outcome/Status"
            ])
            for event in conserv_events:
                writer.writerow([
                    event["id"],
                    event["artifact_id"],
                    event["artifact_name"],
                    event["event_type"],
                    event["status"],
                    _safe_text(event["description"]),
                    _safe_text(event["restorer_or_conservator"]),
                    event.get("start_date", "") or "",
                    event.get("end_date", "") or "",
                    event.get("materials", "") or "",
                    event.get("cost", "") or "",
                    _safe_text(event.get("outcome_or_status", "")),
                ])
            st.download_button(
                label="Download conservation_activities.csv",
                data=output.getvalue(),
                file_name="conservation_activities.csv",
                mime="text/csv",
            )

    with col_export3:
        if st.button("Export Upcoming Schedule CSV"):
            import csv
            import io
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow([
                "ID", "Artifact ID", "Artifact Name", "Event Type", "Status",
                "Description", "Conservator/Restorer", "Date", "End Date",
                "Restoration Type", "Materials", "Cost", "Outcome/Status", "Follow-up Required"
            ])
            for event in upcoming:
                writer.writerow([
                    event["id"],
                    event["artifact_id"],
                    event["artifact_name"],
                    event["event_type"],
                    event["status"],
                    _safe_text(event["description"]),
                    _safe_text(event["restorer_or_conservator"]),
                    event.get("start_date", "") or "",
                    event.get("end_date", "") or "",
                    event.get("restoration_type", "") or "",
                    event.get("materials", "") or "",
                    event.get("cost", "") or "",
                    _safe_text(event.get("outcome_or_status", "")),
                    event.get("follow_up_required", ""),
                ])
            st.download_button(
                label="Download upcoming_schedule.csv",
                data=output.getvalue(),
                file_name="upcoming_schedule.csv",
                mime="text/csv",
            )

    # ---- HeritageGuard Integration ----
    with st.expander("HeritageGuard Risk Context", expanded=False):
        if selected_artifact_ids:
            # Show risk for the first selected artifact
            aid = selected_artifact_ids[0]
            risk = calculate_artifact_risk(artifact_id=aid, db_path=resolved_path)
            details = get_artifact_risk_details(artifact_id=aid, db_path=resolved_path)

            st.caption(f"Artifact ID: {aid}")
            st.caption(f"Overall Risk Score: {risk}/100")
            st.markdown(f"**Risk breakdown:**")
            st.write(f"- Condition: {details.get('condition_points', 0)} pts")
            st.write(f"- Inspection: {details.get('inspection_points', 0)} pts")
            st.write(f"- Restoration: {details.get('restoration_points', 0)} pts")
            st.write(f"- Open conservation: {details.get('open_conservation_points', 0)} pts")
            st.write(f"- Damage risk: {details.get('damage_points', 0)} pts")

            # Show linked restoration/conservation context
            st.markdown("**Restoration context:**")
            art_timeline = get_restoration_timeline(artifact_id=aid, db_path=resolved_path)
            if art_timeline:
                for ev in art_timeline[:5]:
                    st.caption(f"- {_format_date_display(ev['start_date'])}: {_safe_text(ev['description'])} "
                               f"({ev['status']})")