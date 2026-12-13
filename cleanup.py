#!/usr/bin/env python
"""Clean up triple-quoted f-strings in app.py."""

with open('app.py', 'r', encoding='utf-8', errors='replace') as f:
    content = f.read()

# Remove any remaining f'''...f''' patterns that could cause issues
# We'll replace triple-quoted f-strings with regular content
# Strategy: find lines starting with f''' and remove them along with content until the closing '''

lines = content.split('\n')
new_lines = []
i = 0
while i < len(lines):
    line = lines[i]
    # Check if this line is the start of a triple-quoted f-string: f''')
    if i + 2 < len(lines) and line.strip().startswith("f'''") and lines[i+1].strip().startswith("'''") == False and lines[i+2].strip().startswith("'''"):
        # This is a triple-quoted f-string - skip it
        # Find the closing ''')
        j = i + 3
        while j < len(lines) and not lines[j].strip().startswith("'''"):
            j += 1
        if j < len(lines):
            j += 1  # skip the closing '''
        i = j
    else:
        new_lines.append(line)
        i += 1

new_content = '\n'.join(new_lines)
with open('app.py', 'w', encoding='utf-8') as f:
    f.write(new_content)
print("Cleanup done")
print(f"Original lines: {len(lines)}, New lines: {len(new_lines)}")