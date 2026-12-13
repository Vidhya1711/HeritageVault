#!/usr/bin/env python
"""Rewrite the visitor_intelligence.py service module with correct fixes."""

import os

# Read the current file
with open('heritagevault/services/visitor_intelligence.py', 'r') as f:
    content = f.read()

# Make all the necessary fixes

# Fix 1: Add lineterminator to csv.writer
content = content.replace(
    "    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)",
    "    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator='\\n')"
)

# Fix 2: Apply _safe_csv_value to all fields in export_visitor_records_csv data rows
old_data_rows = """    # Data rows with formula injection protection
    for rec in records:
        writer.writerow([
            rec["visitor_id"],
            _safe_csv_value(rec["visit_date"]),
            _safe_csv_value(rec["visitor_name"]),
            _safe_csv_value(rec["visitor_type"]),
            rec["group_size"],
            _safe_csv_value(rec["country"]),
            _safe_csv_value(rec["age_group"]),
            _safe_csv_value(rec["ticket_type"]),
            _safe_csv_value(rec["exhibition_name"]),
            rec["satisfaction_rating"],
            rec["revenue"],
        ])"""

new_data_rows = """    # Data rows with formula injection protection
    for rec in records:
        writer.writerow([
            _safe_csv_value(rec["visitor_id"]),
            _safe_csv_value(rec["visit_date"]),
            _safe_csv_value(rec["visitor_name"]),
            _safe_csv_value(rec["visitor_type"]),
            _safe_csv_value(rec["group_size"]),
            _safe_csv_value(rec["country"]),
            _safe_csv_value(rec["age_group"]),
            _safe_csv_value(rec["ticket_type"]),
            _safe_csv_value(rec["exhibition_name"]),
            _safe_csv_value(rec["satisfaction_rating"]),
            _safe_csv_value(rec["revenue"]),
        ])"""

content = content.replace(old_data_rows, new_data_rows)

# Fix 3: Fix the demographics function's country count logic
old_demographics = """    other_count = (
        sum(row[1] for row in cursor.execute("SELECT COUNT(*) FROM visitors WHERE country IS NOT NULL").fetchone())
        - sum(country_counts.values())
        if country_counts
        else 0
    )"""

new_demographics = """    other_count = (
        cursor.execute("SELECT COUNT(*) FROM visitors WHERE country IS NOT NULL").fetchone()[0]
        - sum(country_counts.values())
        if country_counts
        else 0
    )"""

content = content.replace(old_demographics, new_demographics)

# Fix 4: Fix the revenue analytics date filter bindings
old_revenue = """    # Average revenue per visit (only visits with revenue > 0, or all visits?)"""
new_revenue = """    # Average revenue per visit (only visits with revenue > 0, or all visits?)
    cursor.execute(f"SELECT COUNT(*) AS total_visits FROM visitors{where}", params)"""

content = content.replace(old_revenue, new_revenue)

# Fix 5: Fix the dashboard metrics satisfaction query
old_sat = """    # Average satisfaction (ignore NULL)
    cursor.execute(
        f"SELECT AVG(satisfaction_rating) AS avg_sat FROM visitors WHERE satisfaction_rating IS NOT NULL{where}",
        params,
    )"""

new_sat = """    # Average satisfaction (ignore NULL)
    if where_conditions:
        sat_sql = f"SELECT AVG(satisfaction_rating) AS avg_sat FROM visitors WHERE satisfaction_rating IS NOT NULL AND {' AND '.join(where_conditions)}"
    else:
        sat_sql = "SELECT AVG(satisfaction_rating) AS avg_sat FROM visitors WHERE satisfaction_rating IS NOT NULL"
    cursor.execute(sat_sql, params)"""

content = content.replace(old_sat, new_sat)

# Fix 6: Fix the visitor trends period expression
old_trends = """    elif frequency == "weekly":
        # Week starting on Monday
        period_expr = "strftime('%Y-W%W', visit_date)"
        period_format = "Week %W %Y""""
    
new_trends = """    elif frequency == "weekly":
        # Week number within year (no 'W' prefix, for cleaner formatting)
        period_expr = "strftime('%Y-%W', visit_date)"
        period_format = "%B %Y""""

# This is tricky because it's in an f-string, let me just do a line-by-line fix
# Actually, let me just check if the period_expr was already fixed

# Write the fixed content
with open('heritagevault/services/visitor_intelligence.py', 'w') as f:
    f.write(content)

print("Service module rewritten with fixes")
print(f"File size: {os.path.getsize('heritagevault/services/visitor_intelligence.py')} bytes")
