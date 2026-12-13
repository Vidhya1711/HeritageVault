#!/usr/bin/env python3
import sys

# Read the file
with open('app.py', 'r', encoding='utf-8', errors='replace') as f:
    content = f.read()

# Check the problematic area
if "st.markdown(" in content[:2000]:
    # Find all st.markdown positions
    import re
    matches = [(m.start(), m.group()) for m in re.finditer(r'st\.markdown\(', content)]
    print(f"Found {len(matches)} st.markdown( occurrences")
    for pos, match in matches[:5]:
        print(f"  Position {pos}: {match}")

# Print lines around the issue
lines = content.split('\n')
for i, line in enumerate(lines[185:210], 186):
    print(f'{i}: {line[:100]}')
