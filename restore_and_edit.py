#!/usr/bin/env python3
"""Restore original app.py and apply targeted fixes."""

import re

# Read the current app.py
with open('app.py', 'r', encoding='utf-8') as f:
    content = f.read()

print(f"File length: {len(content)} chars")
print(f"Has 'er_active_module': {'er_active_module' in content}")
print(f"Has 'render_exhibition_readiness': {'render_exhibition_readiness' in content}")
print(f"From line 31 import: {content.split(chr(10))[31]}")