"""HeritageVault — Streamlit entry point (foundation build).

This shell proves the design system and database layer end to end. The eight
product modules will be added incrementally in later build steps.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import plotly.graph_objects as go
import streamlit as st

import config
import database
import seed_data
from heritagevault import components as ui
from heritagevault.services.overview import load_overview
from heritagevault.services.catalog import (
    VALID_CATEGORIES,
    VALID_CONDITIONS,
    get_artifact,
    get_artifact_counts,
    list_artifacts,
    search_artifacts,
)
from heritagevault.theme import COLORS, apply_theme
from heritagevault.views.assistant import render_ai_assistant
from heritagevault.views.heritage_guard import render_heritage_guard
from heritagevault.views.exhibition_readiness import render_exhibition_readiness


def _fmt_int(value):
    """Format a value as an integer string, tolerating None and non-numeric types."""
    try:
        return f"{int(value):,}" if value is not None else "0"
    except (TypeError, ValueError):
        return "0"


def _fmt_money(value: object) -> str:
    """Format a stored money value as a currency string."""
    try:
        return f"${float(value):,.0f}"
    except (TypeError, ValueError):
        return "$0"


CONDITION_COLORS = {
    "Excellent": COLORS["success"],
    "Good": COLORS["success"],
    "Fair": COLORS["warning"],
    "Poor": COLORS["warning"],
    "Critical": COLORS["danger"],
}


def _format_date(value: object) -> str:
    """Format a stored ISO date for display, tolerating missing values."""
    if not value:
        return "N/A"
    text = str(value)
    try:
        from datetime import date
        return date.fromisoformat(text[:10]).strftime("%d %b %Y")
    except ValueError:
        return text


st.set_page_config(
    page_title=f"{config.APP_NAME} · Museum Intelligence",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)
apply_theme()

CONFIG_MODULE = config

# ---------------------------------------------------------------------------
# Session-state initialisation (must happen before any widget runs)
# ---------------------------------------------------------------------------
if "er_active_module" not in st.session_state:
    st.session_state.er_active_module = "dashboard"

# ---------------------------------------------------------------------------
# Database health diagnostics
# ---------------------------------------------------------------------------
try:
    database_conn = database.connect()
    health = {
        "ok": database_conn.integrity,
        "size_kb": float(database_conn.size_kb or 0),
        "missing_tables": len(database_conn.missing_tables or []),
        "foreign_key_violations": len(database_conn.foreign_key_violations or []),
        "schema_version": database_conn.schema_version,
        "tables": len(database_conn.tables),
    }
    database_conn.close()
except Exception:
    health = {
        "ok": False,
        "size_kb": 0.0,
        "missing_tables": [],
        "foreign_key_violations": [],
        "schema_version": "?",
        "tables": 0,
    }

# ---------------------------------------------------------------------------
# Overview load
# ---------------------------------------------------------------------------
overview = load_overview()

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(ui.sidebar_brand(), unsafe_allow_html=True)
    st.markdown(
        ui.sidebar_navigation(active_key=st.session_state.er_active_module),
        unsafe_allow_html=True,
    )
    st.markdown(
        ui.sidebar_status(
            database_ok=bool(health["ok"]),
            gemini_ok=config.gemini_is_configured(),
            db_size_kb=float(health.get("size_kb", 0.0)),
        ),
        unsafe_allow_html=True,
    )
    st.caption(
        "Modules unlock step by step as the platform is built. "
        "This build delivers the foundation and data layer."
    )

    # ---- Module selector (drives er_active_module) ----
    # The sidebar navigation HTML is generated from PLANNED_MODULES; we add a
    # compact selectbox that updates er_active_module so the active-key highlight
    # and conditional rendering stay in sync.
    module_labels = [
        "Dashboard",
        "Catalog",
        "HeritageGuard",
        "Exhibition Intelligence",
        "Conservation",
        "Visitors",
        "Restoration",
        "AI Heritage Assistant",
    ]
    if st.session_state.er_active_module not in module_labels:
        st.session_state.er_active_module = "dashboard"

    selected = st.selectbox(
        "Module",
        module_labels,
        index=module_labels.index(st.session_state.er_active_module) if st.session_state.er_active_module in module_labels else 0,
        key="er_module_selector",
        label_visibility="hidden",
    )
    if selected != st.session_state.er_active_module:
        st.session_state.er_active_module = selected
        st.rerun()

# ---------------------------------------------------------------------------
# Module content rendering
# ---------------------------------------------------------------------------
# Render the selected module's content. When Exhibition Intelligence is selected,
# render the exhibition readiness dashboard and stop so the other sections
# do not render duplicate content.
if st.session_state.er_active_module == "Exhibition Intelligence":
    render_exhibition_readiness(db_path=config.DATABASE_PATH)
    st.markdown(ui.footer(), unsafe_allow_html=True)
    st.stop()

if st.session_state.er_active_module == "Restoration":
    render_restoration_timeline(db_path=config.DATABASE_PATH)
    st.markdown(ui.footer(), unsafe_allow_html=True)
    st.stop()

# ---------------------------------------------------------------------------
# Hero
# ---------------------------------------------------------------------------
hero_chips = [
    ui.chip(
        "Database ready" if overview["ready"] else "Database not ready",
        "ok" if overview["ready"] else "danger",
    ),
    ui.chip("6 core tables", "gold"),
    ui.chip("Schema v1"),
    ui.chip(
        "Gemini connected" if config.gemini_is_configured() else "Gemini key missing",
        "ok" if config.gemini_is_configured() else "",
    ),
]
st.markdown(
    ui.hero(
        eyebrow="Foundation Build · Step 01",
        title_html='Heritage, <span>intelligently</span> preserved.',
        subtitle=(
            "HeritageVault unifies artifact records, conservation schedules, exhibitions, "
            "visitor analytics and restoration history in one museum intelligence platform — "
            "grounded in a single, validated SQLite collection."
        ),
        chips=hero_chips,
    ),
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Onboarding state (database missing or incomplete)
# ---------------------------------------------------------------------------
if not overview["ready"]:
    st.markdown(
        ui.section_header(
            "Setup",
            "Initialize the museum database",
            "Create the six related tables and load a realistic sample collection.",
        ),
        unsafe_allow_html=True,
    )
    left, right = st.columns([1.5, 1], gap="large")
    with left:
        st.markdown(
            ui.panel(
                "What this step creates",
                ui.kv_rows(
                    [
                        ("Core tables", "6", "gold"),
                        ("Sample artifacts", "28 across 10 categories", ""),
                        ("Conservation records", "17", ""),
                        ("Exhibitions & assignments", "6 exhibitions · 26 loans", ""),
                        ("Visitor history", "150 days of visits", ""),
                        ("Restoration history", "15 records with follow-ups", ""),
                        ("Foreign-key enforcement", "Enabled on every connection", "ok"),
                    ]
                ),
            ),
            unsafe_allow_html=True,
        )
        if health.get("problems"):
            with st.expander("Diagnostics", expanded=False):
                for problem in health["problems"]:
                    st.write(f"- {problem}")
        if st.button("Initialize & load sample data", type="primary"):
            try:
                with st.spinner("Creating schema and loading museum records…"):
                    database.init_database()
                    report = seed_data.seed_database()
                st.success(report.message)
                st.rerun()
            except database.DatabaseError as exc:
                st.error(str(exc))
                st.caption(
                    "If the existing file is corrupted, rebuild it from a terminal with: "
                    "python scripts/init_db.py --reset --yes"
                )
    with right:
        st.markdown(
            ui.panel(
                "Or use the command line",
                ui.kv_rows(
                    [
                        ("Initialize", "python scripts/init_db.py", "gold"),
                        ("Verify", "python scripts/verify_db.py", "gold"),
                        ("Rebuild", "python scripts/init_db.py --reset --yes", "gold"),
                    ]
                )
                + ui.note(
                    "API keys live in <strong>.env</strong>, never in source control. "
                    "Copy <strong>.env.example</strong> to get started."
                ),
            ),
            unsafe_allow_html=True,
        )
    st.markdown(ui.footer(), unsafe_allow_html=True)
    st.stop()

# ---------------------------------------------------------------------------
# Metric cards
# ---------------------------------------------------------------------------
st.markdown(
    ui.section_header(
        "Collection at a glance",
        "Operational snapshot",
        "Live counts from the HeritageVault SQLite collection.",
    ),
    unsafe_allow_html=True,
)
st.markdown(
    ui.metric_grid(
        [
            {
                "label": "Artifacts",
                "value": _fmt_int(overview["metrics"].get("artifacts")),
                "hint": f"{_fmt_int(overview["metrics"].get('on_display'))} currently on display",
            },
            {
                "label": "Critical condition",
                "value": _fmt_int(overview["metrics"].get("critical")),
                "hint": "Objects at highest conservation risk",
                "tone": "danger" if overview["metrics"].get("critical") else "",
            },
            {
                "label": "Overdue inspections",
                "value": _fmt_int(overview["metrics"].get("overdue_inspections")),
                "hint": "Past their inspection interval",
                "tone": "danger" if overview["metrics"].get("overdue_inspections") else "",
            },
            {
                "label": "Open treatments",
                "value": _fmt_int(overview["metrics"].get("open_conservation")),
                "hint": "Planned, in progress or on hold",
                "tone": "warn" if overview["metrics"].get("open_conservation") else "",
            },
            {
                "label": "Follow-ups overdue",
                "value": _fmt_int(overview["metrics"].get("follow_ups_overdue")),
                "hint": "Restoration monitoring past due",
                "tone": "danger" if overview["metrics"].get("follow_ups_overdue") else "",
            },
            {
                "label": "Active exhibitions",
                "value": _fmt_int(overview["metrics"].get("active_exhibitions")),
                "hint": f"{_fmt_int(overview["metrics"].get('upcoming_exhibitions'))} upcoming",
                "tone": "warn" if overview["metrics"].get("active_exhibitions") else "",
            },
        ]
    ),
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Smart Artifact Catalog section
# ---------------------------------------------------------------------------
st.markdown(
    ui.section_header(
        "Smart Artifact Catalog",
        "Search and explore the museum's collection",
        "Use the filters below to find specific artifacts in the HeritageVault collection.",
    ),
    unsafe_allow_html=True,
)

# Initialize session state for selected artifact and search results
if "selected_artifact_id" not in st.session_state:
    st.session_state.selected_artifact_id = None
if "search_results" not in st.session_state:
    # Load the full collection once. Applied filters stay in session state so
    # unrelated reruns (opening a detail view, etc.) do not reset the results.
    st.session_state.search_results = list_artifacts()

# Filters frame
with st.expander("Filters", expanded=False):
    col1, col2, col3, col4, col5 = st.columns(5, gap="small")
    with col1:
        search_term = st.text_input(
            "Search (name / accession / description)",
            value="",
            placeholder="e.g. Hadrian, bronze, portrait",
            key="catalog_search",
        )
    with col2:
        counts = get_artifact_counts()
        cat_options = [
            c.replace("category_", "").replace("_", " ").title()
            for c in counts.keys()
            if c.startswith("category_")
        ] if counts else CONFIG_MODULE.VALID_CATEGORIES
        selected_categories = st.multiselect(
            "Category",
            options=cat_options if cat_options else CONFIG_MODULE.VALID_CATEGORIES,
            default=[],
            key="catalog_categories",
        )
    with col3:
        all_conditions = ["All"] + list(VALID_CONDITIONS)
        selected_condition = st.selectbox(
            "Condition",
            options=all_conditions,
            index=0,
            key="catalog_condition",
        )
    with col4:
        storage_location = st.text_input(
            "Storage location",
            value="",
            placeholder="e.g. Gallery A, Vault 2",
            key="catalog_storage",
        )
    with col5:
        selected_display = st.selectbox(
            "Display status",
            options=["All", "On Display", "In Storage"],
            index=0,
            key="catalog_display",
        )
        min_val = st.number_input(
            "Min. estimated value",
            value=0.0,
            min_value=0.0,
            step=1000.0,
            format="%d",
            key="catalog_min_value",
        )
        max_val = st.number_input(
            "Max. estimated value",
            value=999999999.0,
            min_value=0.0,
            step=1000.0,
            format="%d",
            key="catalog_max_value",
        )

    # Apply filters button. Results are only replaced when the user explicitly
    # applies valid filters; unrelated reruns keep the current result set.
    if st.button("Apply Filters", type="primary"):
        # Build filters dict for the service
        filters: dict[str, Any] = {}
        if search_term:
            filters["keyword"] = search_term
        # Category filter - convert user-friendly names back to internal keys
        if selected_categories:
            cat_map = {c.replace(" ", "_"): c for c in CONFIG_MODULE.VALID_CATEGORIES}
            category_conditions: list[str] = []
            for cat_name in selected_categories:
                for key, val in cat_map.items():
                    if key.lower() in cat_name.lower() or val.lower() in cat_name.lower():
                        category_conditions.append(key)
                        break
            if category_conditions:
                # Use OR logic between selected categories.
                # Build a WHERE clause fragment: category IN (...) or multiple OR conditions.
                unique_cats = list(dict.fromkeys(category_conditions))  # preserve order, remove duplicates
                if len(unique_cats) == 1:
                    filters["category"] = unique_cats[0]
                else:
                    # Multiple categories: use OR-separated LIKE conditions.
                    # The catalog service already supports this via the keyword path,
                    # but for category filter we construct the SQL fragment directly.
                    filters["_category_or"] = " OR ".join(
                        f"category = '{cat}'" for cat in unique_cats
                    )
        if selected_condition != "All":
            filters["condition"] = selected_condition
        if storage_location:
            filters["storage_location"] = storage_location
        # Display status filter - map three-state selectbox to is_on_display
        if selected_display == "On Display":
            filters["is_on_display"] = 1
        elif selected_display == "In Storage":
            filters["is_on_display"] = 0
        # else "All" -> no is_on_display filter
        if min_val > max_val:
            st.error("Minimum estimated value must be less than or equal to maximum estimated value.")
        else:
            filters["min_estimated_value"] = min_val
            filters["max_estimated_value"] = max_val

            # Execute search
            try:
                results = search_artifacts(filters)
                st.session_state.search_results = results
                st.success(f"Found {len(results)} artifact(s) matching your criteria.")
            except database.DatabaseError as exc:
                st.error(str(exc))
                st.session_state.search_results = []

# Display counts
col_counts1, col_counts2 = st.columns(2, gap="large")
with col_counts1:
    total_counts = get_artifact_counts()
    st.metric("Total artifacts", total_counts.get("total", 0))
with col_counts2:
    if st.session_state.search_results is not None:
        st.metric("Search results", len(st.session_state.search_results))
    else:
        st.metric("Search results", 0)

# Display artifacts
st.markdown("### Artifact Results")

results = st.session_state.search_results if st.session_state.search_results else []

if results:
    # Responsive grid - 3 cards per row
    cards_per_row = 3

    for i in range(0, len(results), cards_per_row):
        row_cards = results[i : i + cards_per_row]
        cols = st.columns(cards_per_row)
        for j, artifact in enumerate(row_cards):
            with cols[j]:
                is_selected = (
                    st.session_state.selected_artifact_id
                    == artifact["artifact_id"]
                )
                selected_class = " hv-metric-gold" if is_selected else ""
                # Build artifact card HTML using concatenation to keep the
                # inline CSS readable and avoid nested quote problems.
                card_html = (
                    f'<div class="hv-metric{selected_class}" style="cursor: pointer; '
                    "border-radius: 12px; padding: 0.95rem 1rem; "
                    "margin-bottom: 0.5rem; border: 1px solid var(--hv-border); "
                    "background: linear-gradient(160deg, "
                    'rgba(255,255,255,0.045), rgba(255,255,255,0.008));">'
                )
                card_html += (
                    "<div style=\"font-family: 'Cormorant Garamond', Georgia, "
                    "serif; font-size: 0.8rem; font-weight: 600; "
                    "color: var(--hv-beige); margin-bottom: 0.25rem;\">"
                )
                card_html += ui.esc(artifact["accession_number"])
                card_html += "</div>"
                card_html += (
                    '<div style="font-size: 1.1rem; font-weight: 600; '
                    'color: var(--hv-beige); margin-bottom: 0.1rem;">'
                )
                card_html += ui.esc(artifact["name"])
                card_html += "</div>"
                card_html += (
                    '<div style="font-size: 0.65rem; color: var(--hv-muted);">'
                )
                card_html += (
                    ui.esc(artifact["category"])
                    + " · "
                    + ui.esc(artifact["condition_status"])
                )
                card_html += "</div>"
                card_html += "</div>"
                st.markdown(card_html, unsafe_allow_html=True)

                if st.button(
                    "View ##" + str(artifact["artifact_id"]),
                    key="view_" + str(artifact["artifact_id"]),
                    use_container_width=True,
                ):
                    st.session_state.selected_artifact_id = artifact["artifact_id"]
                    st.rerun()
else:
    st.info("No artifacts match your criteria. Try adjusting your filters.")

# Detail view area
if st.session_state.selected_artifact_id is not None:
    artifact = get_artifact(st.session_state.selected_artifact_id)
    if artifact:
        st.markdown("---")
        st.markdown(
            ui.section_header(
                f"Detail: {artifact['accession_number']} — {artifact['name']}",
                "Full artifact record",
                "",
            ),
            unsafe_allow_html=True,
        )
        detail_rows = [
            ("Accession number", artifact["accession_number"]),
            ("Name", artifact["name"]),
            ("Category", artifact["category"]),
            ("Historical period", artifact.get("period") or "N/A"),
            ("Material", artifact["material"]),
            ("Condition status", artifact["condition_status"]),
            ("Storage location", artifact.get("storage_location") or "N/A"),
            ("On display", "Yes" if artifact.get("is_on_display") else "No"),
            ("Estimated value", _fmt_money(artifact.get("estimated_value", 0))),
            ("Insurance value", _fmt_money(artifact.get("insurance_value", 0))),
            ("Creator", artifact.get("creator") or "N/A"),
            ("Description", artifact.get("description") or "N/A"),
            ("Origin", artifact.get("origin") or "N/A"),
            ("Dimensions", artifact.get("dimensions") or "N/A"),
            ("Creation year", artifact.get("year_created") or "N/A"),
            ("Acquisition date", artifact.get("acquisition_date") or "N/A"),
            ("Acquisition source", artifact.get("acquisition_source") or "N/A"),
            ("Last inspection date", artifact.get("last_inspection_date") or "N/A"),
            ("Inspection interval (days)", artifact.get("inspection_interval_days") or "N/A"),
            ("Condition notes", artifact.get("condition_notes") or "N/A"),
        ]
        st.markdown(
            ui.kv_rows([(k, v, "") for k, v in detail_rows]),
            unsafe_allow_html=True,
        )
        if st.button("Close detail view", use_container_width=True):
            st.session_state.selected_artifact_id = None
            st.rerun()
    else:
        st.error("Artifact not found. The record may have been removed.")
        if st.button("Clear selection", use_container_width=True):
            st.session_state.selected_artifact_id = None
            st.rerun()

st.markdown("---")
render_heritage_guard()

st.markdown("---")
render_ai_assistant()

# ---------------------------------------------------------------------------
# Collection snapshot + database health
# ---------------------------------------------------------------------------
left, right = st.columns([1.55, 1], gap="large")

with left:
    st.markdown(
        ui.section_header(
            "Collection health",
            "Condition distribution",
            "Every object is catalogued against five conservation condition levels.",
        ),
        unsafe_allow_html=True,
    )
    conditions = overview["conditions"]
    figure = go.Figure(
        go.Bar(
            x=[row["count"] for row in conditions],
            y=[row["condition"] for row in conditions],
            orientation="h",
            marker_color=[CONDITION_COLORS.get(row["condition"], COLORS["gold"]) for row in conditions],
            text=[row["count"] for row in conditions],
            textposition="outside",
            textfont={"color": COLORS["beige"], "size": 12},
            hovertemplate="%{y}: %{x} artifact(s)<extra></extra>",
        )
    )
    figure.update_layout(
        height=290,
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
    st.plotly_chart(figure, width="stretch", config={"displayModeBar": False})

    follow_ups = overview["follow_ups"]
    follow_up_rows = []
    today_iso = date.today().isoformat()
    for item in follow_ups:
        due = item["next_follow_up_date"]
        tone = "danger" if due and due <= today_iso else ""
        follow_up_rows.append(
            (
                f"{item['accession_number']} · {item['restoration_type']}",
                f"{_format_date(due)} · {item['status']}",
                tone,
            )
        )
    st.markdown(
        ui.panel(
            "Restoration follow-ups (next due)",
            ui.kv_rows(follow_up_rows)
            if follow_up_rows
            else '<div class="hv-kv-key">No follow-ups recorded.</div>',
        ),
    )

with right:
    st.markdown(
        ui.section_header(
            "System",
            "Database health",
            "Integrity, relationships and readiness for the AI assistant.",
        ),
        unsafe_allow_html=True,
    )
    conditions_ready = health["ok"]
    tables_ready = len(health["missing_tables"]) == 0
    fk_clean = not health["foreign_key_violations"]
    st.markdown(
        ui.panel(
            "Diagnostics",
            ui.kv_rows(
                [
                    ("Schema version", f"v{health['schema_version']}", "gold"),
                    ("Tables present", f"{health['tables']} / 6", "ok" if tables_ready else "danger"),
                    ("SQLite integrity", str(health.get("integrity", False)), "ok" if conditions_ready else "danger"),
                    ("Foreign keys", "Clean" if fk_clean else f"{len(health['foreign_key_violations'])} violation(s)", "ok" if fk_clean else "danger"),
                    ("Database size", f"{health.get('size_kb', 0):,.1f} KB", ""),
                    ("Latest visitor record", _format_date(overview["metrics"].get("latest_visit")), ""),
                    ("Visitor attendance · 30 days", _fmt_int(overview["metrics"].get("visits_30d")), ""),
                    ("Ticket revenue · 30 days", _fmt_money(overview["metrics"].get("revenue_30d")), "gold"),
                ]
            ),
        )
        + '<div style="height:0.7rem"></div>'
        + ui.panel(
            "AI readiness",
            ui.kv_rows(
                [
                    ("Gemini API key", "Configured" if config.gemini_is_configured() else "Not configured", "ok" if config.gemini_is_configured() else "danger"),
                    ("Model", config.GEMINI_MODEL, "gold"),
                    ("Response grounding", "Database records only", "ok"),
                    ("Temperature", f"{config.GEMINI_TEMPERATURE:.1f}", ""),
                ]
            )
            + ui.note(
                "The assistant will receive retrieved SQLite rows as its only factual "
                "context, and will be instructed to say when information is unavailable."
            ),
        ),
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------------
# Module roadmap
# ---------------------------------------------------------------------------
st.markdown(
    ui.section_header(
        "Platform roadmap",
        "Eight integrated modules",
        "This foundation supports every planned module; pages will be delivered in the next steps.",
    ),
    unsafe_allow_html=True,
)
module_columns = st.columns(2, gap="large")
half = (len(config.PLANNED_MODULES) + 1) // 2
with module_columns[0]:
    st.markdown(
        ui.module_list(config.PLANNED_MODULES[:half], badge="Planned"),
        unsafe_allow_html=True,
    )
with module_columns[1]:
    st.markdown(
        ui.module_list(config.PLANNED_MODULES[half:], badge="Planned"),
        unsafe_allow_html=True,
    )

st.markdown(
    '<div style="height:0.9rem"></div>'
    + ui.note(
        "<strong>Step 03 complete:</strong> modular project structure, validated SQLite schema "
        "with six related tables, foreign-key enforcement, idempotent sample data, a verification "
        "suite, the museum design system, HeritageGuard scoring and the read-only AI Heritage "
        "Assistant are now live. Exhibition readiness and the remaining modules arrive in later "
        "reviewed steps."
    ),
    unsafe_allow_html=True,
)
st.markdown(ui.footer(), unsafe_allow_html=True)
