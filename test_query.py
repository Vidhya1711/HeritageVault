import sqlite3
import sys

# Minimal test - run the exact query that's failing
conn = sqlite3.connect('data/heritagevault.db')
cursor = conn.cursor()
# Test the exact query
where = ''
params = []
try:
    cursor.execute(
        f"SELECT COUNT(*) AS completed FROM restoration_records WHERE status = 'Completed'{where}",
        params,
    )
    print('SUCCESS:', cursor.fetchone())
except Exception as e:
    print(f'ERROR: {e}')
    print(f'SQL: SELECT COUNT(*) AS completed FROM restoration_records WHERE status = \"Completed\"{{where}}')
conn.close()