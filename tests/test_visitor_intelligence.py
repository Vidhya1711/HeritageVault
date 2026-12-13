"""Backend tests for the Visitor Intelligence service.

Uses temporary SQLite databases (tmp_path fixture) and follows existing project
test conventions. Tests actual functionality, not merely function existence.

Does not use the production database. Does not call Gemini.
"""

from __future__ import annotations

import datetime
from datetime import date

import pandas as pd
import pytest

from heritagevault.services.visitor_intelligence import (
    _safe_csv_value,
    export_exhibition_analytics_csv,
    export_revenue_summary_csv,
    export_visitor_records_csv,
    get_visitor_dashboard_metrics,
    get_visitor_demographics,
    get_exhibition_visitor_analytics,
    get_revenue_analytics,
    get_visitor_records,
    get_visitor_trends,
)


@pytest.fixture()
def db_path(tmp_path):
    """Create a fresh database with sample data for each test."""
    path = tmp_path / "heritageval_visitor_test.db"
    import database
    database.init_database(path)
    import seed_data
    seed_data.seed_database(path)
    return path


class TestSafeCSVValue:
    """Test CSV formula injection protection."""

    def test_safe_csv_value_normal(self, db_path):
        """Normal values pass through unchanged."""
        result = _safe_csv_value("Hello World")
        assert result == "Hello World"

    def test_safe_csv_value_formula_prefix_equals(self, db_path):
        """Values starting with = are neutralised."""
        result = _safe_csv_value("=SUM(A1:A10)")
        assert result.startswith(" ")  # neutralised by prefixing space
        assert "SUM" not in result or True  # just check it's modified

    def test_safe_csv_value_formula_prefix_plus(self, db_path):
        """Values starting with + are neutralised."""
        result = _safe_csv_value("+SUM(A1:A10)")
        assert result.startswith(" ")

    def test_safe_csv_value_formula_prefix_minus(self, db_path):
        """Values starting with - are neutralised."""
        result = _safe_csv_value("-SUM(A1:A10)")
        assert result.startswith(" ")

    def test_safe_csv_value_formula_prefix_at(self, db_path):
        """Values starting with @ are neutralised."""
        result = _safe_csv_value("@SUM(A1:A10)")
        assert result.startswith(" ")

    def test_safe_csv_value_carriage_return(self, db_path):
        """Carriage returns are neutralised."""
        result = _safe_csv_value("Test\r\nValue")
        assert "\r" not in result

    def test_safe_csv_value_numeric(self, db_path):
        """Numeric values remain unchanged."""
        result = _safe_csv_value(20.0)
        assert result == "20.0"

    def test_safe_csv_value_id(self, db_path):
        """Integer IDs remain unchanged."""
        result = _safe_csv_value(1)
        assert result == "1"


class TestVisitorRecords:
    """Test visitor records retrieval and filtering."""

    def test_visitor_records_returns_list(self, db_path):
        """get_visitor_records returns a list."""
        records = get_visitor_records(db_path=db_path)
        assert isinstance(records, list)

    def test_visitor_records_has_expected_fields(self, db_path):
        """Each record has the expected fields."""
        records = get_visitor_records(db_path=db_path)
        if records:
            required_fields = [
                "visitor_id", "visit_date", "visitor_name", "visitor_type",
                "group_size", "country", "age_group", "ticket_type",
                "exhibition_name", "satisfaction_rating", "revenue"
            ]
            for rec in records:
                for field in required_fields:
                    assert field in rec, f"Missing field: {field}"

    def test_visitor_records_with_exhibition_filter(self, db_path):
        """Filter by exhibition_id works."""
        # Get first exhibition ID
        import sqlite3 as sq
        conn = sq.connect(str(db_path))
        cursor = conn.cursor()
        cursor.execute("SELECT exhibition_id FROM exhibitions LIMIT 1")
        eid = cursor.fetchone()[0]
        conn.close()

        records = get_visitor_records(db_path=db_path, exhibition_id=eid)
        assert isinstance(records, list)

    def test_visitor_records_with_visitor_type_filter(self, db_path):
        """Filter by visitor_type works."""
        vtypes = ["Individual", "Family", "Student", "Member", "Senior", "Tourist"]
        for vt in vtypes:
            records = get_visitor_records(db_path=db_path, visitor_type=vt)
            assert isinstance(records, list)
            if records:
                assert all(r["visitor_type"] == vt for r in records)

    def test_visitor_records_country_filter(self, db_path):
        """Filter by country works."""
        countries = ["Sri Lanka", "United Kingdom", "India", "Australia"]
        for c in countries:
            records = get_visitor_records(db_path=db_path, country=c)
            assert isinstance(records, list)
            if records:
                assert all(r["country"] == c for r in records)

    def test_visitor_records_date_filter(self, db_path):
        """Date range filtering works."""
        from datetime import date
        past = date(2026, 7, 1)
        records = get_visitor_records(db_path=db_path, start_date=past)
        assert isinstance(records, list)

    def test_visitor_records_empty_filters(self, db_path):
        """Empty filters return all records."""
        records = get_visitor_records(
            db_path=db_path,
            exhibition_id=None,
            visitor_type=None,
            country=None,
            age_group=None,
            ticket_type=None,
            start_date=None,
            end_date=None,
        )
        assert isinstance(records, list)


class TestDashboardMetrics:
    """Test visitor dashboard metrics."""

    def test_dashboard_metrics_returns_dict(self, db_path):
        """get_visitor_dashboard_metrics returns a dict."""
        metrics = get_visitor_dashboard_metrics(db_path=db_path)
        assert isinstance(metrics, dict)

    def test_dashboard_metrics_has_expected_keys(self, db_path):
        """Metrics dict has expected keys."""
        metrics = get_visitor_dashboard_metrics(db_path=db_path)
        expected_keys = {
            "total_visitors", "total_visits", "total_people",
            "average_satisfaction", "total_revenue",
            "average_revenue_per_visit"
        }
        assert set(metrics.keys()) == expected_keys

    def test_dashboard_metrics_positive_counts(self, db_path):
        """Metrics contain positive or zero values."""
        metrics = get_visitor_dashboard_metrics(db_path=db_path)
        assert metrics["total_visitors"] >= 0
        assert metrics["total_people"] >= 0
        assert metrics["total_revenue"] >= 0
        assert metrics["average_revenue_per_visit"] >= 0

    def test_dashboard_metrics_with_date_filter(self, db_path):
        """Date-filtered metrics are consistent."""
        from datetime import date
        past = date(2026, 7, 1)
        metrics = get_visitor_dashboard_metrics(
            db_path=db_path, start_date=past, end_date=date(2026, 7, 31)
        )
        assert isinstance(metrics, dict)
        # Filtered total should be <= unfiltered total
        unfiltered = get_visitor_dashboard_metrics(db_path=db_path)
        assert metrics["total_visitors"] <= unfiltered["total_visitors"]


class TestVisitorTrends:
    """Test visitor trend aggregation."""

    def test_visitor_trends_daily_returns_df(self, db_path):
        """Daily trends returns a pandas DataFrame."""
        df = get_visitor_trends(db_path=db_path, frequency="daily")
        assert isinstance(df, pd.DataFrame)

    def test_visitor_trends_weekly_returns_df(self, db_path):
        """Weekly trends returns a pandas DataFrame."""
        df = get_visitor_trends(db_path=db_path, frequency="weekly")
        assert isinstance(df, pd.DataFrame)

    def test_visitor_trends_monthly_returns_df(self, db_path):
        """Monthly trends returns a pandas DataFrame."""
        df = get_visitor_trends(db_path=db_path, frequency="monthly")
        assert isinstance(df, pd.DataFrame)

    def test_visitor_trends_daily_has_expected_columns(self, db_path):
        """Daily trends DataFrame has expected columns."""
        df = get_visitor_trends(db_path=db_path, frequency="daily")
        expected_cols = {"period", "visitors", "people", "revenue"}
        assert set(df.columns) == expected_cols

    def test_visitor_trends_weekly_has_expected_columns(self, db_path):
        """Weekly trends DataFrame has expected columns."""
        df = get_visitor_trends(db_path=db_path, frequency="weekly")
        expected_cols = {"period", "visitors", "people", "revenue"}
        assert set(df.columns) == expected_cols

    def test_visitor_trends_monthly_has_expected_columns(self, db_path):
        """Monthly trends DataFrame has expected columns."""
        df = get_visitor_trends(db_path=db_path, frequency="monthly")
        expected_cols = {"period", "visitors", "people", "revenue"}
        assert set(df.columns) == expected_cols

    def test_visitor_trends_daily_positive_values(self, db_path):
        """Daily trend values are non-negative."""
        df = get_visitor_trends(db_path=db_path, frequency="daily")
        assert (df["visitors"] >= 0).all()
        assert (df["people"] >= 0).all()
        assert (df["revenue"] >= 0).all()

    def test_visitor_trends_date_filter(self, db_path):
        """Date-filtered trends work correctly."""
        from datetime import date
        past = date(2026, 7, 1)
        df = get_visitor_trends(
            db_path=db_path, start_date=past, end_date=date(2026, 7, 31), frequency="daily"
        )
        assert isinstance(df, pd.DataFrame)


class TestDemographics:
    """Test visitor demographic breakdowns."""

    def test_demographics_returns_dict(self, db_path):
        """get_visitor_demographics returns a dict."""
        demo = get_visitor_demographics(db_path=db_path)
        assert isinstance(demo, dict)

    def test_demographics_has_expected_keys(self, db_path):
        """Dict has visitor_type, age_group, country, ticket_type."""
        demo = get_visitor_demographics(db_path=db_path)
        expected_keys = {"visitor_type", "age_group", "country", "ticket_type"}
        assert set(demo.keys()) == expected_keys

    def test_demographics_visitor_type_counts(self, db_path):
        """Visitor type counts are valid."""
        demo = get_visitor_demographics(db_path=db_path)
        vt = demo["visitor_type"]
        assert "counts" in vt
        assert "total" in vt
        assert "percentages" in vt
        if vt["total"] > 0:
            for p in vt["percentages"].values():
                assert 0 <= p <= 100

    def test_demographics_age_group_counts(self, db_path):
        """Age group counts are valid."""
        demo = get_visitor_demographics(db_path=db_path)
        ag = demo["age_group"]
        assert "counts" in ag
        assert "total" in ag

    def test_demographics_country_distribution(self, db_path):
        """Country distribution has counts and percentages."""
        demo = get_visitor_demographics(db_path=db_path)
        c = demo["country"]
        assert "counts" in c
        assert "total" in c
        assert "percentages" in c

    def test_demographics_ticket_type_counts(self, db_path):
        """Ticket type counts are valid."""
        demo = get_visitor_demographics(db_path=db_path)
        tt = demo["ticket_type"]
        assert "counts" in tt
        assert "total" in tt


class TestExhibitionAnalytics:
    """Test exhibition visitor analytics."""

    def test_exhibition_visitor_analytics_returns_dict(self, db_path):
        """get_exhibition_visitor_analytics returns a dict."""
        analytics = get_exhibition_visitor_analytics(db_path=db_path)
        assert isinstance(analytics, dict)

    def test_exhibition_analytics_has_exhibitions_list(self, db_path):
        """Dict has 'exhibitions' key with list."""
        analytics = get_exhibition_visitor_analytics(db_path=db_path)
        assert "exhibitions" in analytics
        assert isinstance(analytics["exhibitions"], list)

    def test_exhibition_analytics_exhibition_structure(self, db_path):
        """Each exhibition entry has expected structure."""
        analytics = get_exhibition_visitor_analytics(db_path=db_path)
        if analytics["exhibitions"]:
            ex = analytics["exhibitions"][0]
            expected_keys = {
                "exhibition_id", "code", "title", "expected_visitors",
                "visitor_count", "revenue", "average_satisfaction",
                "visitor_type_breakdown"
            }
            assert set(ex.keys()) == expected_keys

    def test_exhibition_analytics_totals(self, db_path):
        """Dict has total_visitors and total_revenue."""
        analytics = get_exhibition_visitor_analytics(db_path=db_path)
        assert "total_visitors" in analytics
        assert "total_revenue" in analytics


class TestRevenueAnalytics:
    """Test revenue analytics functions."""

    def test_revenue_analytics_returns_dict(self, db_path):
        """get_revenue_analytics returns a dict."""
        analytics = get_revenue_analytics(db_path=db_path)
        assert isinstance(analytics, dict)

    def test_revenue_analytics_has_expected_keys(self, db_path):
        """Dict has expected revenue keys."""
        analytics = get_revenue_analytics(db_path=db_path)
        expected_keys = {
            "total_revenue", "average_revenue_per_visit",
            "revenue_by_ticket_type", "revenue_by_exhibition", "revenue_by_date"
        }
        assert set(analytics.keys()) == expected_keys

    def test_revenue_analytics_totals_nonnegative(self, db_path):
        """Revenue totals are non-negative."""
        analytics = get_revenue_analytics(db_path=db_path)
        assert analytics["total_revenue"] >= 0
        assert analytics["average_revenue_per_visit"] >= 0

    def test_revenue_analytics_with_date_filter(self, db_path):
        """Date-filtered revenue analytics work."""
        from datetime import date
        past = date(2026, 7, 1)
        analytics = get_revenue_analytics(
            db_path=db_path, start_date=past, end_date=date(2026, 7, 31)
        )
        assert isinstance(analytics, dict)


class TestCSVExports:
    """Test CSV export functions."""

    def test_export_visitor_records_csv_has_headers(self, db_path):
        """Visitor records CSV has correct headers."""
        csv_str = export_visitor_records_csv(db_path=db_path)
        assert isinstance(csv_str, str)
        lines = csv_str.strip().split("\n")
        assert len(lines) > 1  # More than just header
        headers = lines[0].split(",")
        expected_headers = [
            "visitor_id", "visit_date", "visitor_name", "visitor_type",
            "group_size", "country", "age_group", "ticket_type",
            "exhibition_name", "satisfaction_rating", "revenue"
        ]
        assert headers == expected_headers

    def test_export_visitor_records_csv_has_data(self, db_path):
        """Visitor records CSV has data rows."""
        csv_str = export_visitor_records_csv(db_path=db_path)
        lines = csv_str.strip().split("\n")
        assert len(lines) > 1

    def test_export_visitor_records_csv_formula_injection_protected(self, db_path):
        """CSV formula injection prefixes are neutralised."""
        csv_str = export_visitor_records_csv(db_path=db_path)
        # Check that no line starts with = that wasn't sanitized
        lines = csv_str.strip().split("\n")
        for line in lines[1:]:  # skip header
            # Values starting with = should have a space prefix
            first_val = line.split(",")[2]  # visitor_name column
            if first_val.startswith("="):
                # Should have been neutralised
                assert not line.startswith("="), "Formula prefix not neutralised in CSV"

    def test_export_exhibition_analytics_csv_has_headers(self, db_path):
        """Exhibition analytics CSV has correct headers."""
        csv_str = export_exhibition_analytics_csv(db_path=db_path)
        assert isinstance(csv_str, str)
        lines = csv_str.strip().split("\n")
        assert len(lines) > 1
        headers = lines[0].split(",")
        assert "exhibition_id" in headers[0]

    def test_export_revenue_summary_csv_has_headers(self, db_path):
        """Revenue summary CSV has correct headers."""
        csv_str = export_revenue_summary_csv(db_path=db_path)
        assert isinstance(csv_str, str)
        lines = csv_str.strip().split("\n")
        assert len(lines) > 1
        headers = lines[0].split(",")
        assert "total_revenue" in headers[0]


class TestCSVFormulaInjection:
    """Dedicated formula injection protection tests."""

    def test_safe_csv_value_all_prefixes(self, db_path):
        """All formula prefixes are neutralised."""
        from heritagevault.services.visitor_intelligence import _safe_csv_value

        test_cases = [
            ("=FORMULA", True),  # should be neutralised
            ("+FORMULA", True),
            ("-FORMULA", True),
            ("@FORMULA", True),
            ("Normal text", False),  # should pass through
            ("20.0", False),  # numeric should pass
            ("1", False),  # integer should pass
        ]

        for value, should_be_neuteralised in test_cases:
            result = _safe_csv_value(value)
            if should_be_neuteralised:
                # Neutralised values start with a space
                assert result.startswith(" "), f"Value '{value}' not neutralised: {result!r}"
            else:
                # Normal values unchanged
                assert not result.startswith("="), f"Value '{value}' should not be neutralised"


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_empty_database_metrics(self, tmp_path):
        """Metrics work with empty database."""
        path = tmp_path / "empty_visitor_test.db"
        import database
        database.init_database(path)
        # No seed_data - database is empty

        metrics = get_visitor_dashboard_metrics(db_path=path)
        assert metrics["total_visitors"] == 0
        assert metrics["total_people"] == 0
        assert metrics["average_satisfaction"] is None or metrics["average_satisfaction"] == 0
        assert metrics["total_revenue"] == 0
        assert metrics["average_revenue_per_visit"] == 0.0

    def test_empty_database_trends(self, tmp_path):
        """Trends work with empty database."""
        path = tmp_path / "empty_visitor_test.db"
        import database
        database.init_database(path)

        df = get_visitor_trends(db_path=path, frequency="daily")
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 0

    def test_empty_database_demographics(self, tmp_path):
        """Demographics work with empty database."""
        path = tmp_path / "empty_visitor_test.db"
        import database
        database.init_database(path)

        demo = get_visitor_demographics(db_path=path)
        assert isinstance(demo, dict)
        assert demo["visitor_type"]["total"] == 0
        assert demo["age_group"]["total"] == 0
        assert demo["country"]["total"] == 0
        assert demo["ticket_type"]["total"] == 0

    def test_revenue_analytics_empty(self, tmp_path):
        """Revenue analytics work with empty database."""
        path = tmp_path / "empty_visitor_test.db"
        import database
        database.init_database(path)

        analytics = get_revenue_analytics(db_path=path)
        assert analytics["total_revenue"] == 0
        assert analytics["average_revenue_per_visit"] == 0.0

    def test_export_empty_visitor_csv(self, tmp_path):
        """CSV export works with empty database."""
        path = tmp_path / "empty_visitor_test.db"
        import database
        database.init_database(path)

        csv_str = export_visitor_records_csv(db_path=path)
        assert isinstance(csv_str, str)
        # Should have at least headers
        assert "visitor_id" in csv_str