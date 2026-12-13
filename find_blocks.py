with open('app.py', 'r', encoding='utf-8', errors='replace') as f:
    lines = f.readlines()

# Find lines with "Conservation" and "Visitors" module blocks
for i, line in enumerate(lines):
    if 'er_active_module == "Conservation"' in line:
        print(f"Line {i+1}: {line.rstrip()[:100]}")
    if 'er_active_module == "Visitors"' in line:
        print(f"Line {i+1}: {line.rstrip()[:100]}")