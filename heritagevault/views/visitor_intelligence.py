"""Visitor Intelligence view module.

Streamlit UI for the Visitor Intelligence dashboard.

Read-only display, no database writes.
"""

from __future__ import annotations

import csv
import io
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import config
from heritagevault.services.visitor_intelligence import (
    _safe_csv_value,
    export_exhibition_analytics_csv,
    export_revenue_summary_csv,
    get_exhibition_visitor_analytics,
    get_revenue_analytics,
    get_visitor_dashboard_metrics,
    get_visitor_demographics,
    get_visitor_records,
    get_visitor_trends,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _resolve_database_path(db_path: str | Path | None) -> str:
    """Resolve the database path, defaulting to the configured production path."""
    path = Path(db_path) if db_path is not None else Path(config.DATABASE_PATH)
    return str(path.expanduser().resolve())


def _records_to_csv(records: list[dict[str, Any]]) -> str:
    """Serialise filtered visitor records to a CSV string safely."""
    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
    writer.writerow(
        [
            "visitor_id",
            "visit_date",
            "visitor_name",
            "visitor_type",
            "group_size",
            "country",
            "age_group",
            "ticket_type",
            "exhibition_name",
            "satisfaction_rating",
            "revenue",
        ]
    )
    for record in records:
        writer.writerow(
            [
                _safe_csv_value(record.get("visitor_id", "")),
                _safe_csv_value(record.get("visit_date", "")),
                _safe_csv_value(record.get("visitor_name", "")),
                _safe_csv_value(record.get("visitor_type", "")),
                _safe_csv_value(record.get("group_size", "")),
                _safe_csv_value(record.get("country", "")),
                _safe_csv_value(record.get("age_group", "")),
                _safe_csv_value(record.get("ticket_type", "")),
                _safe_csv_value(record.get("exhibition_name", "")),
                _safe_csv_value(record.get("satisfaction_rating", "")),
                _safe_csv_value(record.get("revenue", "")),
            ]
        )
    return output.getvalue()


def _pie_figure(counts: dict[str, int], title: str) -> go.Figure:
    """Build a pie chart from a counts mapping (ignoring unknown/None keys)."""
    cleaned = {key: value for key, value in counts.items() if key is not None}
    figure = go.Figure(
        go.Pie(
            labels=list(cleaned.keys()),
            values=list(cleaned.values()),
            hole=0.35,
            textinfo="label+percent",
        )
    )
    figure.update_layout(title=title, height=360, showlegend=False)
    return figure


def _format_percentage_summary(percentages: dict[str, float]) -> str:
    """Format a ``label -> percentage`` mapping as one readable caption line."""
    parts = [f"{label}: {value:.1f}%" for label, value in percentages.items()]
    return " · ".join(parts) if parts else "No data"


# ---------------------------------------------------------------------------
# Main rendering function
# ---------------------------------------------------------------------------

def render_visitor_intelligence(db_path: str | None = None) -> None:
    """Render the Visitor Intelligence dashboard."""
    resolved_path = _resolve_database_path(st.session_state.get("db_path") or db_path)

    demographics = get_visitor_demographics(db_path=resolved_path)

    # --- Shared filter sidebar ---
    st.sidebar.header("Visitor Filters")

    filter_dates = st.sidebar.checkbox("Filter by visit date", value=False)
    start_date: date | None = None
    end_date: date | None = None
    if filter_dates:
        start_date = st.sidebar.date_input("From", value=None)
        end_date = st.sidebar.date_input("To", value=None)

    country_filter = st.sidebar.multiselect(
        "Country",
        options=sorted(k for k in demographics["country"]["counts"] if k != "Others"),
        default=[],
    )
    age_group_filter = st.sidebar.multiselect(
        "Age group",
        options=sorted(
            key for key in demographics["age_group"]["counts"] if key is not None
        ),
        default=[],
    )
    ticket_type_filter = st.sidebar.multiselect(
        "Ticket type",
        options=sorted(demographics["ticket_type"]["counts"]),
        default=[],
    )
    visitor_type_filter = st.sidebar.multiselect(
        "Visitor type",
        options=sorted(demographics["visitor_type"]["counts"]),
        default=[],
    )

    # Visitor type distribution display
    if "visitor_type" in demographics and demographics["visitor_type"]["counts"]:
        vt = demographics["visitor_type"]
        st.markdown("### Visitor Type Distribution")
        counts = vt["counts"]
        # Display as rows instead of pie chart for consistency
        for visitor_type, count in sorted(counts.items(), key=lambda x: x[1], reverse=True):
            st.markdown(f"- **{visitor_type}**: {count} visitors")
    st.title("👥 Visitor Intelligence")
    st.markdown("Analytics and reporting for museum visitor data.")

    # --- Section 1: Dashboard Overview ---
    st.subheader("Dashboard Overview")
    try:
        metrics = get_visitor_dashboard_metrics(
            db_path=resolved_path,
            start_date=start_date,
            end_date=end_date,
        )
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Visitors", metrics["total_visitors"])
        with col2:
            st.metric("Total People (group_size sum)", metrics["total_people"])
        with col3:
            st.metric("Average Satisfaction", metrics["average_satisfaction"] or "N/A")
        with col4:
            st.metric("Total Revenue", f"${metrics['total_revenue']:,.2f}")

        c1, c2 = st.columns(2)
        with c1:
            st.metric(
                "Average Revenue per Visit",
                f"${metrics['average_revenue_per_visit']:,.2f}",
            )
        with c2:
            st.caption(f"Total Visits: {metrics['total_visits']}")
    except Exception as exc:
        st.error(f"Error loading dashboard metrics: {exc}")

    # --- Section 2: Visitor Trends ---
    st.subheader("Visitor Trends")
    try:
        freq = st.radio(
            "Frequency",
            ["daily", "weekly", "monthly"],
            horizontal=True,
            key="trends_freq_radio",
        )
        trends_df = get_visitor_trends(
            db_path=resolved_path,
            start_date=start_date,
            end_date=end_date,
            frequency=freq,
        )
        if trends_df.empty:
            st.info("No data available for the selected date range.")
        else:
            title_map = {
                "daily": "Daily Visitor Trends",
                "weekly": "Weekly Visitor Trends",
                "monthly": "Monthly Visitor Trends",
            }
            fig = go.Figure(
                go.Bar(x=trends_df["period"], y=trends_df["visitors"])
            )
            fig.update_layout(
                title=title_map[freq],
                height=400,
                showlegend=False,
                xaxis_tickangle=-45,
                xaxis_title="Period",
                yaxis_title="Visitors",
            )
            st.plotly_chart(fig, width="stretch")

            # People and revenue on a shared x-axis with a secondary axis for revenue.
            fig2 = make_subplots(specs=[[{"secondary_y": True}]])
            fig2.add_trace(
                go.Bar(
                    x=trends_df["period"],
                    y=trends_df["people"],
                    name="People",
                    marker_color="lightblue",
                ),
                secondary_y=False,
            )
            fig2.add_trace(
                go.Scatter(
                    x=trends_df["period"],
                    y=trends_df["revenue"],
                    name="Revenue",
                    mode="lines+markers",
                    marker_color="salmon",
                ),
                secondary_y=True,
            )
            fig2.update_layout(
                title="People and Revenue by Period",
                height=400,
                xaxis_tickangle=-45,
                xaxis_title="Period",
            )
            fig2.update_yaxes(title_text="People", secondary_y=False)
            fig2.update_yaxes(title_text="Revenue ($)", secondary_y=True)
            st.plotly_chart(fig2, width="stretch")
    except Exception as exc:
        st.error(f"Error loading visitor trends: {exc}")

    # --- Section 3: Demographics ---
    st.subheader("Visitor Demographics")
    try:
        col_a, col_b = st.columns(2)

        with col_a:
            vt = demographics["visitor_type"]
            st.markdown("**Visitor Type Distribution**")
            if vt["counts"]:
                st.plotly_chart(_pie_figure(vt["counts"], "Visitor Type"), width="stretch")
            else:
                st.caption("No data available.")

            ag = demographics["age_group"]
            st.markdown("**Age Group Distribution**")
            if ag["counts"]:
                st.plotly_chart(_pie_figure(ag["counts"], "Age Group"), width="stretch")
            else:
                st.caption("No data available.")

        with col_b:
            ctry = demographics["country"]
            st.markdown("**Country Distribution**")
            if ctry["counts"]:
                top_10 = dict(list(ctry["counts"].items())[:10])
                st.plotly_chart(
                    _pie_figure(top_10, "Top 10 Countries"), width="stretch"
                )
                if "Others" in ctry["counts"]:
                    st.caption(f"Others: {ctry['counts']['Others']} visitors")
            else:
                st.caption("No country data available.")

            tt = demographics["ticket_type"]
            st.markdown("**Ticket Type Distribution**")
            if tt["counts"]:
                st.plotly_chart(_pie_figure(tt["counts"], "Ticket Type"), width="stretch")
            else:
                st.caption("No ticket type data available.")

        st.caption(
            f"Visitor type percentages: {vt['percentages']}"
            if vt["counts"]
            else "No data"
        )
        st.caption(
            f"Age group percentages: {_format_percentage_summary(ag['percentages'])}"
            if ag["counts"]
            else "No data"
        )
        st.caption(
            f"Country percentages: {_format_percentage_summary(ctry['percentages'])}"
            if ctry["counts"]
            else "No data"
        )
        st.caption(
            f"Ticket type percentages: {_format_percentage_summary(tt['percentages'])}"
            if tt["counts"]
            else "No data"
        )
    except Exception as exc:
        st.error(f"Error loading demographics: {exc}")

    # --- Section 4: Exhibition Intelligence ---
    exhibition_titles: dict[int, str] = {}
    st.subheader("Exhibition Intelligence")
    try:
        ex_analytics = get_exhibition_visitor_analytics(db_path=resolved_path)
        if ex_analytics["exhibitions"]:
            ex_list_sorted = sorted(
                ex_analytics["exhibitions"],
                key=lambda item: item["visitor_count"],
                reverse=True,
            )
            exhibition_titles = {
                int(item["exhibition_id"]): item["title"]
                or f"Exhibition {item['exhibition_id']}"
                for item in ex_list_sorted
                if item.get("exhibition_id") is not None
            }

            st.markdown("**Top Exhibitions by Visitor Count**")
            ex_rows = []
            for exhibition in ex_list_sorted[:10]:
                satisfaction = exhibition["average_satisfaction"]
                satisfaction_text = (
                    f"{satisfaction}/5" if satisfaction is not None else "N/A"
                )
                ex_rows.append(
                    {
                        "Exhibition": exhibition["title"]
                        or f"ID {exhibition['exhibition_id']}",
                        "Visitors": exhibition["visitor_count"],
                        "Revenue": f"${exhibition['revenue']:,.2f}",
                        "Avg Satisfaction": satisfaction_text,
                        "Expected": exhibition["expected_visitors"],
                    }
                )
            st.dataframe(pd.DataFrame(ex_rows), hide_index=True, width="stretch")

            if any(exhibition["revenue"] > 0 for exhibition in ex_list_sorted[:10]):
                fig5 = go.Figure(
                    go.Bar(
                        x=[
                            exhibition["title"] or f"ID {exhibition['exhibition_id']}"
                            for exhibition in ex_list_sorted[:10]
                        ],
                        y=[exhibition["revenue"] for exhibition in ex_list_sorted[:10]],
                    )
                )
                fig5.update_layout(
                    title="Revenue by Exhibition",
                    height=400,
                    xaxis_title="Exhibition",
                    yaxis_title="Revenue ($)",
                    xaxis_tickangle=-45,
                )
                st.plotly_chart(fig5, width="stretch")
        else:
            st.info("No exhibition data available.")
    except Exception as exc:
        st.error(f"Error loading exhibition analytics: {exc}")

    # --- Section 5: Satisfaction Analytics ---
    st.subheader("Satisfaction Analytics")
    try:
        overall_sat = metrics["average_satisfaction"] if "metrics" in locals() else None
        if overall_sat is None:
            overall_sat = get_visitor_dashboard_metrics(
                db_path=resolved_path, start_date=start_date, end_date=end_date
            )["average_satisfaction"]

        st.metric(
            "Overall Average Satisfaction",
            f"{overall_sat}/5" if overall_sat else "N/A",
        )

        where_parts = ["satisfaction_rating IS NOT NULL"]
        params: list[Any] = []
        if start_date is not None:
            where_parts.append("visit_date >= ?")
            params.append(start_date.isoformat())
        if end_date is not None:
            where_parts.append("visit_date <= ?")
            params.append(end_date.isoformat())

        conn = sqlite3.connect(resolved_path)
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT satisfaction_rating, COUNT(*) FROM visitors "
                f"WHERE {' AND '.join(where_parts)} "
                "GROUP BY satisfaction_rating ORDER BY satisfaction_rating",
                params,
            )
            sat_rows = cursor.fetchall()
        finally:
            conn.close()

        if sat_rows:
            labels = [str(row[0]) for row in sat_rows]
            values = [row[1] for row in sat_rows]
            fig6 = go.Figure(
                go.Pie(labels=labels, values=values, hole=0.35, textinfo="label+percent")
            )
            fig6.update_layout(title="Satisfaction Distribution", height=360)
            st.plotly_chart(fig6, width="stretch")
        else:
            st.caption("No satisfaction ratings available.")

        if overall_sat is not None and overall_sat < 3:
            st.warning(
                f"⚠️ Overall satisfaction is below 3/5 ({overall_sat:.1f}). "
                "Consider gathering visitor feedback."
            )
        elif overall_sat is not None:
            st.success(f"✅ Overall satisfaction is above 3/5 ({overall_sat:.1f}).")
    except Exception as exc:
        st.error(f"Error loading satisfaction analytics: {exc}")

    # --- Section 6: Revenue Analytics ---
    st.subheader("Revenue Analytics")
    try:
        rev_analytics = get_revenue_analytics(
            db_path=resolved_path, start_date=start_date, end_date=end_date
        )

        col_r1, col_r2 = st.columns(2)
        with col_r1:
            st.metric("Total Revenue", f"${rev_analytics['total_revenue']:,.2f}")
        with col_r2:
            st.metric(
                "Avg Revenue per Visit",
                f"${rev_analytics['average_revenue_per_visit']:,.2f}",
            )

        if rev_analytics["revenue_by_ticket_type"]:
            fig7 = go.Figure(
                go.Bar(
                    x=list(rev_analytics["revenue_by_ticket_type"].keys()),
                    y=list(rev_analytics["revenue_by_ticket_type"].values()),
                )
            )
            fig7.update_layout(
                title="Revenue by Ticket Type",
                height=400,
                xaxis_title="Ticket Type",
                yaxis_title="Revenue ($)",
            )
            st.plotly_chart(fig7, width="stretch")

        if rev_analytics["revenue_by_exhibition"]:
            fig8 = go.Figure(
                go.Bar(
                    x=[
                        exhibition_titles.get(key, "Unassigned")
                        if key is not None
                        else "Unassigned"
                        for key in rev_analytics["revenue_by_exhibition"]
                    ],
                    y=list(rev_analytics["revenue_by_exhibition"].values()),
                )
            )
            fig8.update_layout(
                title="Revenue by Exhibition",
                height=400,
                xaxis_title="Exhibition",
                yaxis_title="Revenue ($)",
            )
            st.plotly_chart(fig8, width="stretch")

        if rev_analytics["revenue_by_date"]:
            fig9 = go.Figure(
                go.Scatter(
                    x=list(rev_analytics["revenue_by_date"].keys()),
                    y=list(rev_analytics["revenue_by_date"].values()),
                    mode="lines+markers",
                )
            )
            fig9.update_layout(
                title="Revenue by Date",
                height=400,
                xaxis_title="Date",
                yaxis_title="Revenue ($)",
            )
            st.plotly_chart(fig9, width="stretch")
    except Exception as exc:
        st.error(f"Error loading revenue analytics: {exc}")

    # --- Section 7: Visitor Records ---
    st.subheader("Visitor Records")
    records: list[dict[str, Any]] = []
    try:
        records = get_visitor_records(
            db_path=resolved_path,
            start_date=start_date,
            end_date=end_date,
        )

        if country_filter:
            records = [r for r in records if r["country"] in country_filter]
        if visitor_type_filter:
            records = [r for r in records if r["visitor_type"] in visitor_type_filter]
        if age_group_filter:
            records = [r for r in records if r["age_group"] in age_group_filter]
        if ticket_type_filter:
            records = [r for r in records if r["ticket_type"] in ticket_type_filter]

        st.caption(f"Showing {len(records)} visitor records")

        if records:
            st.dataframe(pd.DataFrame(records), hide_index=True, width="stretch")
        else:
            st.info("No visitor records match the selected filters.")
    except Exception as exc:
        st.error(f"Error loading visitor records: {exc}")

    # --- Section 8: Reports and Downloads ---
    st.subheader("Reports and Downloads")
    try:
        col_d1, col_d2, col_d3 = st.columns(3)

        with col_d1:
            st.download_button(
                label="Download Visitor Records CSV",
                data=_records_to_csv(records),
                file_name="visitor_records.csv",
                mime="text/csv",
                width="stretch",
            )

        with col_d2:
            st.download_button(
                label="Download Exhibition Analytics CSV",
                data=export_exhibition_analytics_csv(db_path=resolved_path),
                file_name="exhibition_analytics.csv",
                mime="text/csv",
                width="stretch",
            )

        with col_d3:
            st.download_button(
                label="Download Revenue Summary CSV",
                data=export_revenue_summary_csv(db_path=resolved_path),
                file_name="revenue_summary.csv",
                mime="text/csv",
                width="stretch",
            )
    except Exception as exc:
        st.error(f"Error generating CSV exports: {exc}")


# ---------------------------------------------------------------------------
# For direct script execution: render the page
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    render_visitor_intelligence()
