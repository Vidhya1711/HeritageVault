#!/usr/bin/env python3
with open('app.py', 'rb') as f:
    d = f.read()
lines = d.split(b'\n')

# Build the corrected section as a raw byte string
new_section = b'''    with right:
        st.markdown(
            ui.panel(
                "Or use the command line",
                ui.kv_rows([
                    ("Initialize", "python scripts/init_db.py", "gold"),
                    ("Verify", "python scripts/verify_db.py", "gold"),
                    ("Rebuild", "python scripts/init_db.py --reset --yes", "gold"),
                ])
            )
            + ui.note(
                "API keys live in <strong>.env</strong>, never in source control. "
                "Copy <strong>.env.example</strong> to get started.",
            ),
        unsafe_allow_html=True,
    st.markdown(ui.footer(), unsafe_allow_html=True)
    st.stop()'''

# Verify the new_section has the right number of lines
new_section_lines = new_section.count(b'\n') + 1
print(f"New section has {new_section_lines} lines")

# Replace lines 187-205 (1-indexed) = indices 186-204 (0-indexed) = 19 lines
# Keep everything before line 187 and after line 205
before = lines[:186]
after = lines[205:]

# Check line counts
print(f"Before has {len(before)} lines")
print(f"After has {len(after)} lines")
print(f"Total original lines: {len(lines)}")
print(f"Total after fix: {len(before) + new_section_lines + len(after)}")

result = before + [new_section] + after
with open('app.py', 'wb') as f:
    f.write(b'\n'.join(result))

print("Done - app.py fixed")
