#!/usr/bin/env python3
with open('app.py', 'r', encoding='utf-8', errors='replace') as f:
    content = f.read()

import_key = 'import plotly.graph.objects as go'
sidebar_init = 'if "er_active_module" not in st.session_state:'
health_ref = 'health["ok"]'
overview_ref = 'overview = load_overview()'
nav_dispatch = 'Exhibition Intelligence'

print("Key markers positions:")
for marker in [import_key, sidebar_init, health_ref, overview_ref, nav_dispatch]:
    pos = content.find(marker)
    print(f"  '{marker}': position {pos if pos >= 0 else 'NOT FOUND'}")

# Check the navigation dispatch section
if nav_dispatch in content:
    idx = content.find(nav_dispatch)
    print(f"\nNavigation dispatch found at position {idx}")
    print(content[max(0,idx-20):idx+100])
