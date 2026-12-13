import sqlite3

conn = sqlite3.connect('data/heritagevault.db')
cursor = conn.cursor()

# Get all tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
tables = cursor.fetchall()
print('=== TABLES ===')
for t in tables:
    print(f'  {t[0]}')

print()
# Full schema for each table
for table in tables:
    table_name = table[0]
    cursor.execute(f"PRAGMA table_info({table_name})")
    columns = cursor.fetchall()
    print(f'=== {table_name} ===')
    for col in columns:
        print(f'  {col}')
    print()
    
    # Check foreign keys
    try:
        cursor.execute(f"PRAGMA foreign_key_list({table_name})")
        fks = cursor.fetchall()
        if fks:
            print(f'  FK: {fks}')
    except:
        pass
    
    # Count rows
    cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
    count = cursor.fetchone()[0]
    print(f'  Rows: {count}')
    print()

conn.close()
print('DONE')