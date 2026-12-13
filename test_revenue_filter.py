from heritagevault.services.visitor_intelligence import get_revenue_analytics
from datetime import date
import tempfile, os

tmp = tempfile.mkdtemp()
path = os.path.join(tmp, 'test.db')
import database
database.init_database(path)
import seed_data
seed_data.seed_database(path)

# Test with date filter
print("Testing with date filter...")
try:
    analytics = get_revenue_analytics(db_path=path, start_date=date(2026, 7, 1), end_date=date(2026, 7, 31))
    print('Success:', analytics)
except Exception as e:
    print('Error type:', type(e).__name__)
    print('Error:', e)

print("\nTesting without filter...")
try:
    analytics = get_revenue_analytics(db_path=path)
    print('Success:', analytics)
except Exception as e:
    print('Error type:', type(e).__name__)
    print('Error:', e)
