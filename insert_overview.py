#!/usr/bin/env python3
f = open('app.py', 'rb')
d = f.read()
f.close()
lines = d.split(b'\n')

# Insert overview = load_overview() after line 71 (the closing } of health except block)
# and before line 72 (empty line)
# Current line 71 is: b'    }'
# Current line 72 is: b''
# Current line 73 is: b'# ---------------------------------------------------------------------------'

# Insert after line 71 (index 71), so the new line becomes line 72, pushing others down
new_line = b'overview = load_overview()\n'
insert_after = 71  # 0-indexed, after line 71 (which is index 71)

# Insert the new line
new_lines = lines[:insert_after+1] + [new_line] + lines[insert_after+1:]

with open('app.py', 'wb') as f:
    f.write(b''.join(new_lines))

print("Inserted overview = load_overview()")
