import sqlite3
conn = sqlite3.connect('data/heritagevault.db')
cursor = conn.cursor()
cursor.execute('SELECT strftime("%Y-%W", visit_date) FROM visitors LIMIT 3')
print('Result with %%Y-%%W:', cursor.fetchall())
cursor.execute('SELECT strftime("%Y-W%%W", visit_date) FROM visitors LIMIT 3')
print('Result with %%Y-%%W%%W:', cursor.fetchall())
cursor.close()
