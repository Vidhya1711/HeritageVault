"""Visitor Intelligence view module.

Streamlit UI for the Visitor Intelligence dashboard.

Read-only display, no database writes.
"""

from __future__ import annotations

import streamlit as st

from heritagevault.services.visitor_intelligence import (
    export_visitor_records_csv,
    export_exhibition_analytics_csv,
    export_revenue_summary_csv,
    get_visitor_dashboard_metrics,
    get_visitor_demographics,
    get_exhibition_visitor_analytics,
    get_revenue_analytics,
    get_visitor_trends,
    get_visitor_records,
)


def render_visitor_intelligence():
    """Render the Visitor Intelligence dashboard."""
    st.set_page_config(page_title="Visitor Intelligence", page_icon="👥", layout="wide")

    st.title("👥 Visitor Intelligence")
    st.markdown("Analytics and reporting for museum visitor data.")

    # --- Shared filter sidebar ---
    st.sidebar.header("Filters")

    db_path = st.session_state.get("db_path")

    # Date range filter
    st.sidebar.subheader("Date Range")
    date_range = st.sidebar.date_input(
        "Visit date range",
        value=(),
        help="Select a start and end date to filter visitor records.",
    )

    # Visitor type filter
    st.sidebar.subheader("Visitor Type")
    visitor_type_filter = st.sidebar.multiselect(
        "Visitor type",
        options=[],  # will be populated after we know the data
        default=[],
    )

    # Country filter
    st.sidebar.subheader("Country")
    country_filter = st.sidebar.multiselect(
        "Country",
        options=[],
        default=[],
    )

    # Age group filter
    st.sidebar.subheader("Age Group")
    age_group_filter = st.sidebar.multiselect(
        "Age group",
        options=[],
        default=[],
    )

    # Ticket type filter
    st.sidebar.subheader("Ticket Type")
    ticket_type_filter = st.sidebar.multiselect(
        "Ticket type",
        options=[],
        default=[],
    )

    # Build filter dicts for service calls
    start_date = None
    end_date = None
    if len(date_range) == 2:
        start_date = date_range[0]
        end_date = date_range[1]

    # Populate filter options on first render
    if (
        "first_visit_intelligence_render" not in st.session_state
        or st.session_state.first_visit_intelligence_render
    ):
        try:
            from heritagevault.services.visitor_intelligence import (
                get_visitor_demographics,
                get_exhibition_visitor_analytics,
            )

            demo = get_visitor_demographics(db_path=db_path)
            countries = sorted(
                [
                    k
                    for k, v in demo["country"]["counts"].items()
                    if k != "Others"
                ]
            )
            ticket_types = sorted(
                demo["ticket_type"]["counts"].keys()
            )
            visitor_types = sorted(
                demo["visitor_type"]["counts"].keys()
            )

            st.session_state.countries = countries
            st.session_state.ticket_types = ticket_types
            st.session_state.visitor_types = visitor_types
        except Exception:
            pass
        st.session_state.first_visit_intelligence_render = False

    # Apply filters from session state
    country_filter = st.sidebar.multiselect(
        "Country",
        options=st.session_state.get("countries", []),
        default=st.session_state.get("country_filter", []),
    )
    age_group_filter = st.sidebar.multiselect(
        "Age group",
        options=st.session_state.get("age_groups", []),
        default=st.session_state.get("age_group_filter", []),
    )
    ticket_type_filter = st.sidebar.multiselect(
        "Ticket type",
        options=st.session_state.get("ticket_types", []),
        default=st.session_state.get("ticket_type_filter", []),
    )
    visitor_type_filter = st.sidebar.multiselect(
        "Visitor type",
        options=st.session_state.get("visitor_types", []),
        default=st.session_state.get("visitor_type_filter", []),
    )

    # Store filter state
    st.session_state.country_filter = country_filter
    st.session_state.age_group_filter = age_group_filter
    st.session_state.ticket_type_filter = ticket_type_filter
    st.session_state.visitor_type_filter = visitor_type_filter

    # --- Section 1: Dashboard Overview ---
    st.section("Dashboard Overview")
    try:
        metrics = get_visitor_dashboard_metrics(
            db_path=db_path,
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
            st.metric("Average Revenue per Visit", metrics["average_revenue_per_visit"])
        with c2:
            st.caption(f"Total Visits: {metrics['total_visits']}")

    except Exception as e:
        st.error(f"Error loading dashboard metrics: {e}")

    # --- Section 2: Visitor Trends ---
    st.section("Visitor Trends")
    try:
        freq = st.radio(
            "Frequency",
            ["daily", "weekly", "monthly"],
            horizontal=True,
            key="trends_freq_radio",
        )
        trends_df = get_visitor_trends(
            db_path=db_path,
            start_date=start_date,
            end_date=end_date,
            frequency=freq,
        )
        if trends_df.empty:
            st.info("No data available for the selected date range.")
        else:
            import plotly.express as go

            title_map = {"daily": "Daily Visitor Trends", "weekly": "Weekly Visitor Trends", "monthly": "Monthly Visitor Trends"}
            fig = go.Figure(
                go.Bar(
                    x=trends_df["period"],
                    y=trends_df["visitors"],
                    title=title_map[freq],
                    labels={"x": "Period", "y": "Visitors"},
                )
            )
            fig.update_layout(showlegend=False, height=400, xaxis_tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)

            # Also show people and revenue bars
            fig2 = go.Figure()
            fig2.add_trace(
                go.Bar(x=trends_df["period"], y=trends_df["people"], name="People", marker_color="lightblue")
            )
            fig2.add_trace(
                go.Bar(x=trends_df["period"], y=trends_df["revenue"], name="Revenue", marker_color="salmon", secondary_y=True)
            )
            fig2.update_layout(
                title="People and Revenue by Period",
                barmode="group",
                height=400,
                xaxis_tickangle=-45,
            )
            st.plotly_chart(fig2, use_container_width=True)
    except Exception as e:
        st.error(f"Error loading visitor trends: {e}")

    # --- Section 3: Demographics ---
    st.section("Visitor Demographics")
    try:
        demographics = get_visitor_demographics(db_path=db_path)
        col_a, col_b = st.columns(2)

        with col_a:
            st.markdown("**Visitor Type Distribution**")
            vt = demographics["visitor_type"]
            if vt["counts"]:
                import plotly.express as go_pie

                fig = go_pie.Pie(
                    labels=list(vt["counts"].keys()),
                    values=list(vt["counts"].values()),
                    title="Visitor Type",
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.caption("No data available.")

            st.markdown("**Age Group Distribution**")
            ag = demographics["age_group"]
            if ag["counts"]:
                fig2 = go_pie.Pie(
                    labels=list(ag["counts"].keys()),
                    values=list(ag["counts"].values()),
                    title="Age Group",
                )
                st.plotly_chart(fig2, use_container_width=True)
            else:
                st.caption("No data available.")

        with col_b:
            st.markdown("**Country Distribution**")
            ctry = demographics["country"]
            if cty["counts"]:
                top_10 = dict(list(ctry["counts"].items())[:10])
                fig3 = go_pie.Pie(
                    labels=list(top_10.keys()),
                    values=list(top_10.values()),
                    title="Top 10 Countries",
                )
                st.plotly_chart(fig3, use_container_width=True)
                if "Others" in cty["counts"]:
                    st.caption(f"Others: {ctry['counts']['Others']} visitors")
            else:
                st.caption("No country data available.")

            st.markdown("**Ticket Type Distribution**")
            tt = demographics["ticket_type"]
            if tt["counts"]:
                fig4 = go_pie.Pie(
                    labels=list(tt["counts"].keys()),
                    values=list(tt["counts"].values()),
                    title="Ticket Type",
                )
                st.plotly_chart(fig4, use_container_width=True)
            else:
                st.caption("No ticket type data available.")

        # Percentage breakdowns
        st.caption(
            f"Visitor type percentages: {vt['percentages']}"
            if vt["counts"]
            else "No data"
        )
        st.caption(
            f"Age group percentages: {ag['percentages']}"
            if ag["counts"]
            else "No data"
        )
        st.caption(
            f"Country percentages: {ctry['percentages']}"
            if cty["counts"]
            else "No data"
        )
        st.caption(
            f"Ticket type percentages: {tt['percentages']}"
            if tt["counts"]
            else "No data"
        )

    except Exception as e:
        st.error(f"Error loading demographics: {e}")

    # --- Section 4: Exhibition Intelligence ---
    st.section("Exhibition Intelligence")
    try:
        ex_analytics = get_exhibition_visitor_analytics(db_path=db_path)
        if ex_analytics["exhibitions"]:
            ex_list = ex_analytics["exhibitions"]
            # Sort by visitor count descending
            ex_list_sorted = sorted(ex_list, key=lambda x: x["visitor_count"], reverse=True)

            # Top exhibitions table
            st.markdown("**Top Exhibitions by Visitor Count**")
            ex_rows = []
            for ex in ex_list_sorted[:10]:
                sat_str = f"{ex['average_satisfaction']}/5" if ex['average_satisfaction'] is not None else "N/A"
                ex_rows.append(
                    {
                        "Exhibition": ex["title"] or f"ID {ex['exhibition_id']}",
                        "Visitors": ex["visitor_count"],
                        "Revenue": f"${ex['revenue']:,.2f}",
                        "Avg Satisfaction": sat_str,
                        "Expected": ex["expected_visitors"],
                    }
                )
            import pandas as pd

            st.dataframe(pd.DataFrame(ex_rows), hide_index=True, use_container_width=True)

            # Revenue by exhibition chart
            if any(ex["revenue"] > 0 for ex in ex_list_sorted[:10]):
                fig5 = go.Figure(
                    go.Bar(
                        x=[ex["title"] or f"ID {ex['exhibition_id']}" for ex in ex_list_sorted[:10]],
                        y=[ex["revenue"] for ex in ex_list_sorted[:10]],
                        title="Revenue by Exhibition",
                        labels={"x": "Exhibition", "y": "Revenue ($)"},
                    )
                )
                st.plotly_chart(fig5, use_container_width=True)
        else:
            st.info("No exhibition data available.")

    except Exception as e:
        st.error(f"Error loading exhibition analytics: {e}")

    # --- Section 5: Satisfaction Analytics ---
    st.section("Satisfaction Analytics")
    try:
        # Overall satisfaction
        from heritagevault.services.visitor_intelligence import get_visitor_dashboard_metrics

        metrics = get_visitor_dashboard_metrics(db_path=db_path)
        overall_sat = metrics["average_satisfaction"]
        st.metric("Overall Average Satisfaction", f"{overall_sat}/5" if overall_sat else "N/A")

        # Satisfaction distribution
        conn = sqlite3.connect(_resolve_database_path(db_path))
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            "SELECT satisfaction_rating, COUNT(*) FROM visitors WHERE satisfaction_rating IS NOT NULL GROUP BY satisfaction_rating ORDER BY satisfaction_rating"
        )
        sat_rows = cursor.fetchall()
        conn.close()

        if sat_rows:
            import plotly.express as go_sat

            labels = [str(r[0]) for r in sat_rows]
            values = [r[1] for r in sat_rows]
            fig6 = go_sat.Figure(
                go_sat.Pie(labels=labels, values=values, title="Satisfaction Distribution")
            )
            st.plotly_chart(fig6, use_container_width=True)
        else:
            st.caption("No satisfaction ratings available.")

        # Low satisfaction indicator
        if overall_sat is not None and overall_sat < 3:
            st.warning(f"⚠️ Overall satisfaction is below 3/5 ({overall_sat:.1f}). Consider gathering visitor feedback.")
        elif overall_sat is not None:
            st.success(f"✅ Overall satisfaction is above 3/5 ({overall_sat:.1f}).")

    except Exception as e:
        st.error(f"Error loading satisfaction analytics: {e}")

    # --- Section 6: Revenue Analytics ---
    st.section("Revenue Analytics")
    try:
        rev_analytics = get_revenue_analytics(db_path=db_path, start_date=start_date, end_date=end_date)

        col_r1, col_r2 = st.columns(2)
        with col_r1:
            st.metric("Total Revenue", f"${rev_analytics['total_revenue']:,.2f}")
        with col_r2:
            st.metric("Avg Revenue per Visit", f"${rev_analytics['average_revenue_per_visit']:,.2f}")

        # Revenue by ticket type chart
        if rev_analytics["revenue_by_ticket_type"]:
            import plotly.express as go_r

            fig7 = go_r.Figure(
                go_r.Bar(
                    x=list(rev_analytics["revenue_by_ticket_type"].keys()),
                    y=list(rev_analytics["revenue_by_ticket_type"].values()),
                    title="Revenue by Ticket Type",
                    labels={"x": "Ticket Type", "y": "Revenue ($)"},
                )
            )
            st.plotly_chart(fig7, use_container_width=True)

        # Revenue by exhibition chart
        if rev_analytics["revenue_by_exhibition"]:
            fig8 = go_r.Figure(
                go_r.Bar(
                    x=[f"Exhibition {k}" for k in rev_analytics["revenue_by_exhibition"].keys()],
                    y=list(rev_analytics["revenue_by_exhibition"].values()),
                    title="Revenue by Exhibition",
                    labels={"x": "Exhibition", "y": "Revenue ($)"},
                )
            )
            st.plotly_chart(fig8, use_container_width=True)

        # Revenue by date chart
        if rev_analytics["revenue_by_date"]:
            fig9 = go_r.Figure(
                go_r.Scatter(
                    x=list(rev_analytics["revenue_by_date"].keys()),
                    y=list(rev_analytics["revenue_by_date"].values()),
                    mode="lines+markers",
                    title="Revenue by Date",
                    labels={"x": "Date", "y": "Revenue ($)"},
                )
            )
            st.plotly_chart(fig9, use_container_width=True)

    except Exception as e:
        st.error(f"Error loading revenue analytics: {e}")

    # --- Section 7: Visitor Records ---
    st.section("Visitor Records")
    try:
        records = get_visitor_records(
            db_path=db_path,
            exhibition_id=None,
            visitor_type=None,
            country=None,
            age_group=None,
            ticket_type=None,
            start_date=start_date,
            end_date=end_date,
        )

        # Apply additional filters from session state
        if st.session_state.get("country_filter"):
            records = [r for r in records if r["country"] in st.session_state.country_filter]
        if st.session_state.get("visitor_type_filter"):
            records = [r for r in records if r["visitor_type"] in st.session_state.visitor_type_filter]
        if st.session_state.get("age_group_filter"):
            records = [r for r in records if r["age_group"] in st.session_state.age_group_filter]
        if st.session_state.get("ticket_type_filter"):
            records = [r for r in records if r["ticket_type"] in st.session_state.ticket_type_filter]

        st.caption(f"Showing {len(records)} visitor records")

        if records:
            import pandas as pd

            df = pd.DataFrame(records)
            st.dataframe(df, hide_index=True, use_container_width=True)
        else:
            st.info("No visitor records match the selected filters.")

    except Exception as e:
        st.error(f"Error loading visitor records: {e}")

    # --- Section 8: Reports and Downloads ---
    st.section("Reports and Downloads")
    try:
        col_d1, col_d2, col_d3 = st.columns(3)

        # 1. Visitor Records CSV
        with col_d1:
            if st.button("Download Visitor Records CSV"):
                csv_data = export_visitor_records_csv(
                    db_path=db_path,
                    country=country_filter if country_filter else None,
                    visitor_type=visitor_type_filter if visitor_type_filter else None,
                    age_group=age_group_filter if age_group_filter else None,
                    ticket_type=ticket_type_filter if ticket_type_filter else None,
                    start_date=start_date,
                    end_date=end_date,
                )
                st.download_button(
                    label="Save Visitor Records CSV",
                    data=csv_data,
                    file_name="visitor_records.csv",
                    mime="text/csv",
                )

        # 2. Exhibition Analytics CSV
        with col_d2:
            if st.button("Download Exhibition Analytics CSV"):
                csv_data = export_exhibition_analytics_csv(db_path=db_path)
                st.download_button(
                    label="Save Exhibition CSV",
                    data=csv_data,
                    file_name="exhibition_analytics.csv",
                    mime="text/csv",
                )

        # 3. Revenue Summary CSV
        with col_d3:
            if st.button("Download Revenue Summary CSV"):
                csv_data = export_revenue_summary_csv(db_path=db_path)
                st.download_button(
                    label="Save Revenue Summary",
                    data=csv_data,
                    file_name="revenue_summary.csv",
                    mime="text/csv",
                )

    except Exception as e:
        st.error(f"Error generating CSV exports: {e}")


# ---------------------------------------------------------------------------
# For direct script execution: render the page
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    render_visitor_intelligence()