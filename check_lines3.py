#!/usr/bin/env python3
with open('app.py', 'r', encoding='utf-8', errors='replace') as f:
    content = f.read()

# Print lines 44-80
lines = content.split('\n')
for i in range(43, min(80, len(lines))):
    line = lines[i]
    # Remove leading/trailing whitespace for display, but show first 80 chars
    print(f'Line {i+1}: {line[:80]}')
