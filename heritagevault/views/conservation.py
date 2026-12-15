"""Streamlit view for Conservation Management.

Uses existing conservation_records and artifact data. No fake records are
created; scheduling/updating actions write only user-submitted data.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import streamlit as st

import config
from heritagevault import components as ui
from heritagevault.scrolling import render_anchor, request_scroll, scroll_if_requested
from heritagevault.services.conservation import (
    ALL_STATUSES,
    get_artifact_detail,
    get_summary,
    list_artifact_options,
    list_conservator_assignments,
    list_material_cost_rows,
    list_treatments,
    schedule_treatment,
    update_treatment_status,
)


def _resolve_database_path(db_path: str | Path | None) -> Path:
    path = Path(db_path) if db_path is not None else Path(config.DATABASE_PATH)
    return path.expanduser().resolve()


def _fmt_date(value: Any) -> str:
    if not value:
        return "N/A"
    text = str(value)[:10]
    try:
        return date.fromisoformat(text).strftime("%d %b %Y")
    except ValueError:
        return str(value)


def _fmt_cost(value: Any) -> str:
    try:
        return f"${float(value):,.2f}"
    except (TypeError, ValueError):
        return "N/A"


def _status_tone(status: str) -> str:
    return {
        "Planned": "gold",
        "In Progress": "gold",
        "On Hold": "danger",
        "Completed": "ok",
        "Cancelled": "",
    }.get(status, "")


def _priority_tone(priority: str) -> str:
    return {"High": "danger", "Medium": "gold", "Normal": "", "Closed": "ok"}.get(priority, "")


def _artifact_label(option: dict[str, Any]) -> str:
    return f"{option.get('name', 'Unknown')} ({option.get('accession_number', 'N/A')})"


def _render_dashboard(summary: dict[str, Any]) -> None:
    st.markdown(
        ui.section_header(
            "Conservation Management",
            "Treatment planning and conservation workload",
            "Summary values are calculated from actual artifact and conservation records.",
        ),
        unsafe_allow_html=True,
    )
    st.markdown(
        ui.metric_grid(
            [
                {
                    "label": "Artifacts requiring conservation",
                    "value": str(summary.get("total_requiring_conservation", 0)),
                    "hint": "Poor/Critical condition or open conservation treatment",
                    "tone": "warn" if int(summary.get("total_requiring_conservation", 0)) > 0 else "",
                },
                {
                    "label": "Pending treatments",
                    "value": str(summary.get("pending_treatments", 0)),
                    "hint": "Status: Planned",
                },
                {
                    "label": "In progress",
                    "value": str(summary.get("in_progress_treatments", 0)),
                    "hint": "Status: In Progress",
                    "tone": "warn" if int(summary.get("in_progress_treatments", 0)) > 0 else "",
                },
                {
                    "label": "Completed treatments",
                    "value": str(summary.get("completed_treatments", 0)),
                    "hint": "Status: Completed",
                },
                {
                    "label": "High-priority cases",
                    "value": str(summary.get("high_priority_cases", 0)),
                    "hint": "Open treatment with Poor/Critical condition or overdue schedule",
                    "tone": "danger" if int(summary.get("high_priority_cases", 0)) > 0 else "",
                },
            ]
        ),
        unsafe_allow_html=True,
    )


def _render_treatment_management(treatments: list[dict[str, Any]], db_path: str) -> None:
    st.markdown(
        ui.section_header(
            "Treatment Management",
            "Artifact-wise conservation treatments",
            "Inspect individual treatment records and open artifact conservation details.",
        ),
        unsafe_allow_html=True,
    )

    if not treatments:
        st.info("No conservation treatment records are available yet. Use Treatment Scheduling to record a treatment.")
        return

    status_options = ["All"] + list(ALL_STATUSES)
    status_filter = st.selectbox("Treatment status", status_options, key="cm_status_filter")
    filtered = treatments if status_filter == "All" else [t for t in treatments if t.get("status") == status_filter]
    st.caption(f"Showing {len(filtered):,} of {len(treatments):,} treatment records")

    for row in filtered:
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([3.2, 1.4, 1.2, 1.0], gap="small")
            with c1:
                st.markdown(f"**{ui.esc(row.get('artifact_name', 'Unknown'))}**")
                st.caption(
                    f"Accession {ui.esc(row.get('accession_number', 'N/A'))} · "
                    f"{ui.esc(row.get('category', 'N/A'))} · Condition: {ui.esc(row.get('condition_status', 'N/A'))}"
                )
                st.caption(f"Recommended/recorded treatment: {ui.esc(row.get('treatment_type') or 'N/A')}")
            with c2:
                st.markdown(f"Priority: {ui.esc(row.get('conservation_priority', 'N/A'))}")
                st.caption(f"Conservator: {ui.esc(row.get('conservator_name') or 'N/A')}")
            with c3:
                st.markdown(
                    ui.chip(str(row.get("status", "N/A")), _status_tone(str(row.get("status", "")))),
                    unsafe_allow_html=True,
                )
                st.caption(f"Scheduled: {_fmt_date(row.get('scheduled_date'))}")
            with c4:
                if st.button("Inspect", key=f"cm_inspect_{row['record_id']}", use_container_width=True):
                    st.session_state["cm_selected_artifact_id"] = int(row["artifact_id"])
                    st.session_state["cm_selected_record_id"] = int(row["record_id"])
                    request_scroll("cm_scroll_anchor", "hv-conservation-detail")
                    st.rerun()

    selected_artifact_id = st.session_state.get("cm_selected_artifact_id")
    selected_record_id = st.session_state.get("cm_selected_record_id")
    if selected_artifact_id is None:
        return

    render_anchor("hv-conservation-detail")
    detail = get_artifact_detail(int(selected_artifact_id), db_path=db_path)
    if detail is None:
        st.warning("The selected artifact could not be found.")
        if st.button("Clear selection", key="cm_clear_missing"):
            st.session_state.pop("cm_selected_artifact_id", None)
            st.session_state.pop("cm_selected_record_id", None)
            st.session_state.pop("cm_scroll_anchor", None)
            st.rerun()
        scroll_if_requested("cm_scroll_anchor", "hv-conservation-detail")
        return

    artifact = detail["artifact"]
    st.markdown("---")
    st.markdown(
        ui.section_header(
            "Artifact conservation details",
            f"{artifact.get('name', 'Unknown artifact')}",
            f"Accession {artifact.get('accession_number', 'N/A')} · {artifact.get('category', 'N/A')} · {artifact.get('condition_status', 'N/A')}",
        ),
        unsafe_allow_html=True,
    )
    st.markdown(
        ui.panel(
            "Artifact",
            ui.kv_rows(
                [
                    ("Accession number", str(artifact.get("accession_number") or "N/A"), ""),
                    ("Category", str(artifact.get("category") or "N/A"), ""),
                    ("Current condition", str(artifact.get("condition_status") or "N/A"), "danger" if artifact.get("condition_status") in ("Poor", "Critical") else ""),
                    ("Storage location", str(artifact.get("storage_location") or "N/A"), ""),
                    ("Last inspection", _fmt_date(artifact.get("last_inspection_date")), ""),
                    ("Condition notes", str(artifact.get("condition_notes") or "N/A"), ""),
                ]
            ),
        ),
        unsafe_allow_html=True,
    )

    treatments_for_artifact = detail["treatments"]
    selected_treatment = None
    for t in treatments_for_artifact:
        if selected_record_id is not None and int(t["record_id"]) == int(selected_record_id):
            selected_treatment = t
            break
    if selected_treatment is not None:
        t = selected_treatment
        st.markdown("#### Selected treatment record")
        st.markdown(
            ui.panel(
                f"Treatment #{t['record_id']} · {t.get('treatment_type') or 'Treatment'}",
                ui.kv_rows([
                    ("Status", str(t.get("status") or "N/A"), _status_tone(str(t.get("status") or ""))),
                    ("Conservator", str(t.get("conservator_name") or "N/A"), ""),
                    ("Scheduled date", _fmt_date(t.get("scheduled_date")), ""),
                    ("Completed date", _fmt_date(t.get("completed_date")), ""),
                    ("Materials used", str(t.get("materials_used") or "N/A"), ""),
                    ("Cost", _fmt_cost(t.get("cost")), ""),
                    ("Description", str(t.get("description") or "N/A"), ""),
                    ("Notes", str(t.get("notes") or "N/A"), ""),
                ]),
            ),
            unsafe_allow_html=True,
        )

        with st.expander("Update selected treatment status", expanded=False):
            with st.form(key=f"cm_update_{t['record_id']}"):
                current = t.get("status") if t.get("status") in ALL_STATUSES else "Planned"
                new_status = st.selectbox("Status", list(ALL_STATUSES), index=list(ALL_STATUSES).index(current))
                new_scheduled = st.text_input("Scheduled date (YYYY-MM-DD)", value=str(t.get("scheduled_date") or ""))
                new_completed = st.text_input("Completed date (YYYY-MM-DD)", value=str(t.get("completed_date") or ""))
                new_notes = st.text_area("Notes", value=str(t.get("notes") or ""))
                submitted = st.form_submit_button("Save treatment update")
            if submitted:
                try:
                    update_treatment_status(
                        record_id=int(t["record_id"]),
                        status=new_status,
                        scheduled_date=new_scheduled or None,
                        completed_date=new_completed or None,
                        notes=new_notes,
                        db_path=db_path,
                    )
                    st.success("Treatment record updated.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not update treatment: {exc}")

    if st.button("Close conservation details", key="cm_close_details", use_container_width=True):
        st.session_state.pop("cm_selected_artifact_id", None)
        st.session_state.pop("cm_selected_record_id", None)
        st.session_state.pop("cm_scroll_anchor", None)
        st.rerun()

    scroll_if_requested("cm_scroll_anchor", "hv-conservation-detail")


def _render_scheduling(artifact_options: list[dict[str, Any]], known_conservators: list[str], db_path: str) -> None:
    st.markdown(
        ui.section_header(
            "Treatment Scheduling",
            "Schedule or record a conservation treatment",
            "Entries are saved to the existing conservation_records table only when you submit this form.",
        ),
        unsafe_allow_html=True,
    )
    if not artifact_options:
        st.info("No artifacts are available. Initialize artifact records before scheduling treatments.")
        return

    option_map = {f"{_artifact_label(a)} [ID {a['artifact_id']}]": a for a in artifact_options}
    labels = list(option_map.keys())
    conservator_choices = ["(Enter new name)"] + known_conservators
    with st.form("cm_schedule_form", clear_on_submit=False):
        selected_label = st.selectbox("Artifact", labels)
        treatment_type = st.text_input("Treatment plan / treatment type", placeholder="e.g. Surface cleaning, corrosion treatment")
        conservator_pick = st.selectbox("Conservator (existing)", conservator_choices)
        conservator_name = st.text_input("Conservator name (new or override)", placeholder="Enter conservator name")
        scheduled = st.date_input("Treatment date (scheduled)", value=date.today())
        status = st.selectbox("Treatment status", list(ALL_STATUSES), index=0)
        description = st.text_area("Treatment description / plan", placeholder="Describe the planned treatment")
        materials_used = st.text_input("Materials used (if known)", placeholder="Optional")
        cost = st.number_input("Recorded cost (actual/known)", min_value=0.0, value=0.0, step=50.0, format="%.2f")
        notes = st.text_area("Notes", placeholder="Optional notes")
        submitted = st.form_submit_button("Schedule treatment")

    if submitted:
        try:
            artifact = option_map[selected_label]
            final_conservator = conservator_name.strip() or (conservator_pick if conservator_pick != "(Enter new name)" else "")
            new_id = schedule_treatment(
                artifact_id=int(artifact["artifact_id"]),
                conservator_name=final_conservator,
                treatment_type=treatment_type,
                description=description,
                status=status,
                scheduled_date=scheduled,
                completed_date=(scheduled if status == "Completed" else None),
                materials_used=materials_used,
                cost=cost,
                notes=notes,
                db_path=db_path,
            )
            st.success(f"Conservation treatment record #{new_id} saved.")
            st.session_state["cm_selected_artifact_id"] = int(artifact["artifact_id"])
            st.session_state["cm_selected_record_id"] = int(new_id)
            st.rerun()
        except Exception as exc:
            st.error(f"Could not schedule treatment: {exc}")


def _render_conservator_assignments(assignments: list[dict[str, Any]]) -> None:
    st.markdown(
        ui.section_header(
            "Conservator Assignments",
            "Workload by conservator",
            "Assignments are derived from actual conservation treatment records. No staff names are invented.",
        ),
        unsafe_allow_html=True,
    )
    if not assignments:
        st.info("No conservator assignments are recorded yet. Enter a conservator name when scheduling a treatment.")
        return

    for row in assignments:
        with st.container(border=True):
            left, right = st.columns([2.2, 1.2])
            with left:
                st.markdown(f"**{ui.esc(row.get('conservator_name', 'Unknown'))}**")
                st.caption(f"Next scheduled: {_fmt_date(row.get('next_scheduled_date'))}")
            with right:
                st.caption(
                    f"Total: {int(row.get('total_treatments') or 0)} | "
                    f"Planned: {int(row.get('planned') or 0)} | "
                    f"In progress: {int(row.get('in_progress') or 0)} | "
                    f"On hold: {int(row.get('on_hold') or 0)} | "
                    f"Completed: {int(row.get('completed') or 0)}"
                )


def _render_materials_cost(rows: list[dict[str, Any]]) -> None:
    st.markdown(
        ui.section_header(
            "Materials and Cost Tracking",
            "Recorded materials and treatment costs",
            "Values shown come from existing conservation records. Quantity and estimated-cost fields are not stored in the current schema unless recorded in notes/materials text.",
        ),
        unsafe_allow_html=True,
    )
    if not rows:
        st.info("No material or cost records are available yet.")
        return

    total = sum(float(r.get("cost") or 0) for r in rows)
    completed_total = sum(float(r.get("cost") or 0) for r in rows if r.get("status") == "Completed")
    open_total = sum(float(r.get("cost") or 0) for r in rows if r.get("status") in ("Planned", "In Progress", "On Hold"))
    st.markdown(
        ui.metric_grid(
            [
                {"label": "Recorded treatment cost (all)", "value": _fmt_cost(total), "hint": "Sum of recorded conservation cost values"},
                {"label": "Open treatments cost", "value": _fmt_cost(open_total), "hint": "Planned/In Progress/On Hold"},
                {"label": "Completed treatments cost", "value": _fmt_cost(completed_total), "hint": "Completed records"},
            ]
        ),
        unsafe_allow_html=True,
    )

    for r in rows:
        with st.container(border=True):
            st.markdown(f"**{ui.esc(r.get('artifact_name', 'Unknown'))}** ({ui.esc(r.get('accession_number', 'N/A'))})")
            st.caption(
                f"Treatment: {ui.esc(r.get('treatment_type') or 'N/A')} | "
                f"Conservator: {ui.esc(r.get('conservator_name') or 'N/A')} | "
                f"Status: {ui.esc(r.get('status') or 'N/A')}"
            )
            st.markdown(
                ui.kv_rows([
                    ("Materials used", str(r.get("materials_used") or "N/A"), ""),
                    ("Quantity", "Not recorded in current schema", ""),
                    ("Estimated cost", "Not recorded in current schema", ""),
                    ("Actual/recorded cost", _fmt_cost(r.get("cost")), ""),
                    ("Scheduled", _fmt_date(r.get("scheduled_date")), ""),
                    ("Completed", _fmt_date(r.get("completed_date")), ""),
                ]),
                unsafe_allow_html=True,
            )


def _render_history(selected_artifact_id: int | None, db_path: str) -> None:
    st.markdown(
        ui.section_header(
            "Conservation History",
            "Artifact treatment and related restoration history",
            "Shows recorded conservation treatments and existing linked restoration history for the selected artifact.",
        ),
        unsafe_allow_html=True,
    )
    if selected_artifact_id is None:
        st.info("Select an artifact in Treatment Management (Inspect) to view conservation and restoration history.")
        return

    detail = get_artifact_detail(int(selected_artifact_id), db_path=db_path)
    if detail is None:
        st.warning("Selected artifact was not found.")
        return

    artifact = detail["artifact"]
    st.caption(f"Artifact: {artifact.get('name', 'Unknown')} ({artifact.get('accession_number', 'N/A')})")

    treatments = detail["treatments"]
    restorations = detail["restorations"]

    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("#### Treatment history")
        if not treatments:
            st.caption("No conservation treatment records for this artifact.")
        for t in treatments:
            st.markdown(
                ui.panel(
                    f"{_fmt_date(t.get('scheduled_date'))} · {t.get('treatment_type') or 'Treatment'}",
                    ui.kv_rows([
                        ("Status", str(t.get("status") or "N/A"), _status_tone(str(t.get("status") or ""))),
                        ("Conservator", str(t.get("conservator_name") or "N/A"), ""),
                        ("Description", str(t.get("description") or "N/A"), ""),
                        ("Materials used", str(t.get("materials_used") or "N/A"), ""),
                        ("Cost", _fmt_cost(t.get("cost")), ""),
                        ("Completed", _fmt_date(t.get("completed_date")), ""),
                        ("Notes", str(t.get("notes") or "N/A"), ""),
                    ]),
                ),
                unsafe_allow_html=True,
            )

    with right:
        st.markdown("#### Related restoration history")
        if not restorations:
            st.caption("No restoration records for this artifact.")
        for r in restorations:
            st.markdown(
                ui.panel(
                    f"{_fmt_date(r.get('start_date'))} · {r.get('restoration_type') or 'Restoration'}",
                    ui.kv_rows([
                        ("Status", str(r.get("status") or "N/A"), _status_tone(str(r.get("status") or ""))),
                        ("Restorer", str(r.get("restorer_name") or "N/A"), ""),
                        ("Description", str(r.get("description") or "N/A"), ""),
                        ("Start", _fmt_date(r.get("start_date")), ""),
                        ("End", _fmt_date(r.get("end_date")), ""),
                        ("Cost", _fmt_cost(r.get("cost")), ""),
                        ("Outcome", str(r.get("outcome") or "N/A"), ""),
                    ]),
                ),
                unsafe_allow_html=True,
            )


def render_conservation_management(db_path: str | Path | None = None) -> None:
    """Render the Conservation Management module."""
    database_path = _resolve_database_path(db_path)
    if not database_path.is_file():
        st.warning(
            f"No HeritageVault database was found at `{database_path}`. Initialize the database before using Conservation Management."
        )
        return

    db = str(database_path)
    summary = get_summary(db_path=db)
    _render_dashboard(summary)

    st.markdown("---")
    treatments = list_treatments(db_path=db)
    _render_treatment_management(treatments, db)

    st.markdown("---")
    artifact_options = list_artifact_options(db_path=db)
    assignments = list_conservator_assignments(db_path=db)
    known_conservators = [str(a.get("conservator_name")) for a in assignments if a.get("conservator_name")]
    _render_scheduling(artifact_options, known_conservators, db)

    st.markdown("---")
    _render_conservator_assignments(assignments)

    st.markdown("---")
    material_rows = list_material_cost_rows(db_path=db)
    _render_materials_cost(material_rows)

    st.markdown("---")
    _render_history(st.session_state.get("cm_selected_artifact_id"), db)
