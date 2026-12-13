import re

with open('app.py', 'r', encoding='utf-8', errors='replace') as f:
    content = f.read()

# Find all module blocks
blocks = re.split(r'(if st.session_state.er_active_module == ".+?:)', content)
for i, block in enumerate(blocks):
    if 'Conservation' in block[:300] or 'Visitors' in block[:300]:
        print(f'=== BLOCK {i} (first 300 chars) ===')
        print(block[:300])
        print()