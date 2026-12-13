from heritagevault.services.visitor_intelligence import get_visitor_dashboard_metrics
from datetime import date

# Test with date filter
metrics = get_visitor_dashboard_metrics(db_path='C:\\Users\\Vidhya\\OneDrive\\Documents\\HeritageVault\\data\\heritagevault.db', start_date=date(2026, 7, 1), end_date=date(2026, 7, 31))
print('Filtered metrics:', metrics)

# Test without filter
metrics2 = get_visitor_dashboard_metrics(db_path='C:\\Users\\Vidhya\\OneDrive\\Documents\\HeritageVault\\data\\heritagevault.db')
print('Unfiltered metrics:', metrics2)
