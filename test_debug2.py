import sqlite3
import os
import tempfile

# Create a fresh database
tmp = tempfile.mkdtemp()
path = os.path.join(tmp, 'test.db')

import database
database.init_database(path)
import seed_data
report = seed_data.seed_database(path)
print(f"Seed report: {report}")

# Now test the metrics function
from heritagevault.services.visitor_intelligence import get_visitor_dashboard_metrics
from datetime import date

# Test 1: No filter
print("\n=== Test 1: No filter ===")
try:
    metrics = get_visitor_dashboard_metrics(db_path=path)
    print(f"Metrics: {metrics}")
except Exception as e:
    print(f"Error: {e}")

# Test 2: With date filter
print("\n=== Test 2: With date filter ===")
try:
    past = date(2026, 7, 1)
    metrics = get_visitor_dashboard_metrics(db_path=path, start_date=past, end_date=date(2026, 7, 31))
    print(f"Metrics: {metrics}")
except Exception as e:
    print(f"Error: {e}")

# Test 3: Manual query
print("\n=== Test 3: Manual query ===")
conn = sqlite3.connect(path)
conn.row_factory = sqlite3.Row
cursor = conn.cursor()

past = date(2026, 7, 1)
e = date(2026, 7, 31)

where_parts = ["visit_date >= ?", "visit_date <= ?"]
where = " WHERE " + " AND ".join(where_parts)
params = [past.isoformat(), e.isoformat()]

queries = [
    f"SELECT COUNT(*) AS total FROM visitors{where}",
    f"SELECT COALESCE(SUM(group_size), 0) AS total_people FROM visitors{where}",
    f"SELECT AVG(satisfaction_rating) AS avg_sat FROM visitors WHERE satisfaction_rating IS NOT NULL{where}",
    f"SELECT COALESCE(SUM(revenue), 0) AS total_revenue FROM visitors{where}",
]

for q in queries:
    try:
        cursor.execute(q, params)
        result = cursor.fetchone()
        print(f"  OK: {q[:60]}... -> {result}")
    except Exception as ex:
        print(f"  ERROR: {q[:60]}... -> {ex}")

conn.close()
