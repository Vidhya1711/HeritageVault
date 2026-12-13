#!/usr/bin/env python3
with open('heritagevault/views/exhibition_readiness.py', 'r') as f:
    content = f.read()

idx = content.find('def render_exhibition_readiness')
print(content[idx:])
