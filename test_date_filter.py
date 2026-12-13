import sqlite3
from datetime import date

# Open the test database
path = 'C:\\Users\\Vidhya\\OneDrive\\Documents\\HeritageVault\\tests\\test_visitor_intelligence.py'  # wrong, need the actual db
# Let me use the tmp_path database instead
import tempfile, os
tmp = tempfile.mkdtemp()
path = os.path.join(tmp, 'test.db')

import database
database.init_database(path)
import seed_data
seed_data.seed_database(path)

conn = sqlite3.connect(path)
cursor = conn.cursor()

# Check visitors table schema
cursor.execute("PRAGMA table_info(visitors)")
cols = cursor.fetchall()
print("Visitors columns:")
for c in cols:
    print(f"  {c}")

# Check sample data
cursor.execute("SELECT visit_date FROM visitors LIMIT 3")
dates = cursor.fetchall()
print("\nSample visit_dates:", dates)

# Test date filter
past = date(2026, 7, 1)
e = past.isoformat()
print(f"\nDate filter string: {e}")

where_parts = ["visit_date >= ?", "visit_date <= ?"]
where = " WHERE " + " AND ".join(where_parts)
params = [past.isoformat(), date(2026, 7, 31).isoformat()]

sql = f"SELECT COUNT(*) AS total FROM visitors{where}"
print(f"\nSQL: {sql}")
print(f"Params: {params}")

try:
    cursor.execute(sql, params)
    result = cursor.fetchone()
    print(f"Result: {result}")
except Exception as e:
    print(f"Error: {e}")

conn.close()
