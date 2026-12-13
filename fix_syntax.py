#!/usr/bin/env python
import re

with open('heritagevault/services/visitor_intelligence.py', 'r') as f:
    content = f.read()

# The file has broken lineterminator lines. Replace them with a single correct line.
# Current broken pattern (from reading the file):
# "    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator='\n"
# "')\n"
# 
# Fix: replace with single line:
#     writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator='\n')

# Use regex to find and replace the broken pattern
# The pattern has a single quote, backslash-n, and then a closing single quote broken across lines
pattern = r"    writer = csv\.writer\(output, quoting=csv\.QUOTE_MINIMAL, lineterminator='\\n\"\n\)"
replacement = "    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator='\\n')"

# Actually, let me just do a simple string replacement
# The file currently has these two lines:
#     writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator='\n")
# ')
# 
# I want to replace them with:
#     writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator='\n')

# Find the exact broken text and replace
broken = """    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator='\n")
)"""

fixed = """    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator='\n')"""

if broken in content:
    content = content.replace(broken, fixed)
    print("Fixed the broken lineterminator")
else:
    print("Broken pattern not found")
    # Show what's there
    idx = content.find("lineterminator")
    if idx >= 0:
        print("Found lineterminator at", idx)
        print(repr(content[idx-20:idx+50]))

with open('heritagevault/services/visitor_intelligence.py', 'w') as f:
    f.write(content)
