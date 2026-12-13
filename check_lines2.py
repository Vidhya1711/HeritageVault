#!/usr/bin/env python3
with open('app.py', 'r', encoding='utf-8', errors='replace') as f:
    lines = f.readlines()
for i in range(94, 105):
    print(f"{i+1}: {lines[i].rstrip()[:80]}")
