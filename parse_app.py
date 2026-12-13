import re

with open('app.py', 'r', encoding='utf-8', errors='replace') as f:
    content = f.read()

# Find ALL rendering blocks - just print the module names and first few lines
blocks = re.split(r'(if st.session_state.er_active_module == ".+?:)', content)
for i, block in enumerate(blocks[:20]):
    if 'er_active_module' in block:
        print(f'=== BLOCK {i} ===')
        print(block[:300])
        print()