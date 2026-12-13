with open('app.py', 'r', encoding='utf-8', errors='replace') as f:
    content = f.read()

# Find the exact spot: after "st.stop()\n# ---------------------------------------------------------------------------" in the module content section
# Replace the pattern that includes the Exhibition block and the "# ---------------------------------------------------------------------------" separator

old = """if st.session_state.er_active_module == "Exhibition Intelligence":
    render_exhibition_readiness(db_path=config.DATABASE_PATH)
    st.markdown(ui.footer(), unsafe_allow_html=True)
    st.stop()

# ---------------------------------------------------------------------------
# Module content rendering
# ---------------------------------------------------------------------------
# Render the selected module's content. When Exhibition Intelligence is selected,
# render the exhibition readiness dashboard and stop so the other sections
# do not render duplicate content."""

new = """if st.session_state.er_active_module == "Exhibition Intelligence":
    render_exhibition_readiness(db_path=config.DATABASE_PATH)
    st.markdown(ui.footer(), unsafe_allow_html=True)
    st.stop()

if st.session_state.er_active_module == "Restoration":
    render_restoration_timeline(db_path=config.DATABASE_PATH)
    st.markdown(ui.footer(), unsafe_allow_html=True)
    st.stop()

# ---------------------------------------------------------------------------
# Module content rendering
# ---------------------------------------------------------------------------
# Render the selected module's content. When Exhibition Intelligence is selected,
# render the exhibition readiness dashboard and stop so the other sections
# do not render duplicate content."""

if old in content:
    content = content.replace(old, new)
    with open('app.py', 'w', encoding='utf-8', errors='replace') as f:
        f.write(content)
    print("SUCCESS: app.py updated")
else:
    print("FAILED: old string not found")
    # Try to find what's around line 172
    lines = content.split('\n')
    for i in range(165, 180):
        if i < len(lines):
            print(f"Line {i+1}: {lines[i][:100]}")