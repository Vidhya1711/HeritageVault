#!/usr/bin/env python3
f = open('app.py', 'rb')
d = f.read()
f.close()
lines = d.split(b'\n')

# Replace lines 187-205 (0-indexed: 186-204) with correct structure
new_lines = [
    b'    with right:',                                                       # 187 (was 187)
    b'        st.markdown(',                                                  # 188 (was 188)
    b'            ui.panel(',                                                 # 189 (was 189)
    b'                "Or use the command line",',                            # 190 (was 190)
    b'                ui.kv_rows(',                                           # 191 (was 191)
    b'                    [',                                                 # 192 (was 192)
    b'                        ("Initialize", "python scripts/init_db.py", "gold"),',  # 193
    b'                        ("Verify", "python scripts/verify_db.py", "gold"),',  # 194
    b'                        ("Rebuild", "python scripts/init_db.py --reset --yes", "gold"),',  # 195
    b'                    ]',                                                 # 196 (was 196)
    b'                )',                                                     # 197 (was 197)
    b'                + ui.note(',                                            # 198 (was 198)
    b'                    "API keys live in <strong>.env</strong>, never in source control. ",  # 199
    b'                    "Copy <strong>.env.example</strong> to get started.",',  # 200
    b'                ),',                                                    # 201 (was 201)
    b'            ),',                                                       # 202 - closes st.markdown (was 202, was 203)
    b'        unsafe_allow_html=True,',                                       # 203 - NEW: at correct 8-space indent
    b'    st.markdown(ui.footer(), unsafe_allow_html=True)',                 # 204 - adjusted: removed redundant unsafe_allow_html
    b'    st.stop()',                                                       # 205 (was 205)
]

# Replace the lines
for i, new_line in enumerate(new_lines):
    lines[186 + i] = new_line

# Write back
with open('app.py', 'wb') as f:
    f.write(b'\n'.join(lines))

print("Fixed lines 187-205")
