#!/usr/bin/env python3
with open('app.py', 'r', encoding='utf-8', errors='replace') as f:
    content = f.read()

marks = ['er_active_module', 'render_exhibition_readiness', 'Exhibition Intelligence']
for m in marks:
    count = content.count(m)
    print(f"'{m}' count: {count}")

lines = content.split('\n')
for i, line in enumerate(lines[44:52], 45):
    print(f"Line {i}: {line[:60]}")
