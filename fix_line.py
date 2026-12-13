#!/usr/bin/env python
with open('heritagevault/services/visitor_intelligence.py', 'r') as f:
    lines = f.readlines()

# Fix line 671 (index 670) - the lineterminator line
# We need to replace it with the correct single line
# The correct line is:     writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator='\n')

# Write the correct line with proper escaping for the file
correct_line = '    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator=\\'\\\\n\\')\n'

lines[670] = correct_line

with open('heritagevault/services/visitor_intelligence.py', 'w') as f:
    f.writelines(lines)
print('Line fixed:', repr(lines[670]))