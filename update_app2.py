with open('app.py', 'r', encoding='utf-8', errors='replace') as f:
    content = f.read()

# The exact text to find (from line 171-177)
old = """# do not render duplicate content.
if st.session_state.er_active_module == "Exhibition Intelligence":
    render_exhibition_readiness(db_path=config.DATABASE_PATH)
    st.markdown(ui.footer(), unsafe_allow_html=True)
    st.stop.

# ---------------------------------------------------------------------------
# Hero"""

new = """# do not render duplicate content.
if st.session_state.er_active_module == "Exhibition Intelligence":
    render_exhibition_readiness(db_path=config.DATABASE_PATH)
    st.markdown(ui.footer(), unsafe_allow_html=True)
    st.stop.

if st.session_state.er_active_module == "Restoration":
    render_restoration_timeline(db_path=config.DATABASE_PATH)
    st.markdown(ui.footer(), unsafe_allow_html=True)
    st.stop.

# ---------------------------------------------------------------------------
# Hero"""

if old in content:
    content = content.replace(old, new)
    with open('app.py', 'w', encoding='utf-8', errors='replace') as f:
        f.write(content)
    print("SUCCESS: app.py updated")
else:
    print("FAILED: old string not found")
    # Show what we have around that area
    idx = content.find('# do not render duplicate content.')
    if idx >= 0:
        print("Found at index:", idx)
        print(content[idx:idx+200])