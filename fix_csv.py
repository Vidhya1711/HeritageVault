with open('heritagevault/services/visitor_intelligence.py', 'r') as f:
    content = f.read()

old = """    # Data rows with formula injection protection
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

new = """    # Data rows with formula injection protection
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

if old in content:
    content = content.replace(old, new)
    with open('heritagevault/services/visitor_intelligence.py', 'w') as f:
        f.write(content)
    print("Replacement successful")
else:
    print("Old string not found")
    # Debug: print what we have around that area
    idx = content.find('# Data rows with formula injection protection')
    if idx >= 0:
        print("Found at index", idx)
        print(content[idx:idx+300])
