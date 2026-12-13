#!/usr/bin/env python
import re

with open('heritagevault/services/visitor_intelligence.py', 'r') as f:
    content = f.read()

# Find and replace the csv.writer line
old_line = "    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)"
new_line = "    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator='\\\\n')"

# Actually, we need a single backslash-n in the final file
new_line_correct = "    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator='\\n')"

if old_line in content:
    content = content.replace(old_line, new_line_correct)
    with open('heritagevault/services/visitor_intelligence.py', 'w') as f:
        f.write(content)
    print("Replacement successful")
else:
    print("Old line not found")
    # Show what's around line 670
    lines = content.split('\n')
    for i in range(668, 675):
        if i < len(lines):
            print(f'{i}: {lines[i][:80]}')
