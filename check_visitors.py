with open('app.py', 'r', encoding='utf-8', errors='replace') as f:
    content = f.read()

# Find the Visitors module block
idx = content.find('er_active_module == "Visitors"')
if idx >= 0:
    print('Found Visitors module block')
    print(content[idx:idx+600])
else:
    print('Visitors module block not found with exact pattern')
    # Try simpler search
    for i, line in enumerate(content.split('\n')):
        if 'Visitors' in line and 'er_active_module' in line:
            print(f'Line {i+1}: {line[:100]}')