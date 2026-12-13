with open('app.py', 'r', encoding='utf-8', errors='replace') as f:
    content = f.read()

# Use the exact substring from the file - found at index 5576
old = 'do not render duplicate content.\nif st.session_state.er_active_module == "Exhibition Intelligence":\n    render_exhibition_readiness(db_path=config.DATABASE_PATH)\n    st.markdown(ui.footer(), unsafe_allow_html=True)\n    st.stop()\n\n# ---------------------------------------------------------------------------\n# Hero'

# Check if old is in content
idx = content.find(old)
print(f'old found at index: {idx}')

if idx >= 0:
    new = '''# do not render duplicate content.
if st.session_state.er_active_module == "Exhibition Intelligence":
    render_exhibition_readiness(db_path=config.DATABASE_PATH)
    st.markdown(ui.footer(), unsafe_allow_html=True)
    st.stop.

if st.session_state.er_active_module == "Restoration":
    render_restoration_timeline(db_path=config.DATABASE_PATH)
    st.markdown(ui.footer(), unsafe_allow_html=True)
    st.stop.

# ---------------------------------------------------------------------------
# Hero'''

    content = content.replace(old, new)
    with open('app.py', 'w', encoding='utf-8', errors='replace') as f:
        f.write(content)
    print('SUCCESS: app.py updated')
else:
    print('FAILED: old string not found')
    # Show surrounding context
    print('Around index 5576:')
    print(repr(content[5576:5650]))