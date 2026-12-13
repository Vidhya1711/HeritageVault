#!/usr/bin/env python
"""Fix the artifact card rendering in app.py."""

with open('app.py', 'r', encoding='utf-8', errors='replace') as f:
    content = f.read()

old = """st.markdown(
                    f'''
                    <div class="hv-metric {tone}" style="cursor: pointer; border-radius: 12px; padding: 0.95rem 1rem; margin-bottom: 0.5rem; border: 1px solid var(--hv-border); background: linear-gradient(160deg, rgba(255,255,255,0.045), rgba(255,255,255,0.008));">
                        <div style="font-family: 'Cormorant Garamond', Georgia, serif; font-size: 0.8rem; font-weight: 600; color: var(--hv-beige); margin-bottom: 0.25rem;">
                            {artifact['accession_number']}
                        </div>
                        <div style="font-size: 1.1rem; font-weight: 600; color: var(--hv-beige); margin-bottom: 0.1rem;">
                            {artifact['name']
                        </div>
                        <div style="font-size: 0.65rem; color: var(--hv-muted);">
                            {artifact['category']} · {artifact['condition_status']}
                        </div>
                    </div>
                    ''',
                    unsafe_allow_html=True,
                )
                if st.button(
                    f"View ##{artifact['artifact_id']}",
                    key=f"view_{artifact['artifact_id']}",
                    use_container_width=True,
                ):
                    st.session_state.selected_artifact_id = artifact["artifact_id"]
                    st.rerun"""

new = """# Build artifact card HTML using string concatenation (avoids f-string issues)
                    card_html = '<div class="hv-metric' + ('hv-metric-gold' if is_selected else '') + '" style="cursor: pointer; border-radius: 12px; padding: 0.95rem 1rem; margin-bottom: 0.5rem; border: 1px solid var(--hv-border); background: linear-gradient(160deg, rgba(255,255,255,0.045), rgba(255,255,255,0.008));">'
                    card_html += '<div style="font-family: \\'Cormorant Garamond\\', Georgia, serif; font-size: 0.8rem; font-weight: 600; color: var(--hv-beige); margin-bottom: 0.25rem;">'
                    card_html += artifact['accession_number']
                    card_html += '</div>'
                    card_html += '<div style="font-size: 1.1rem; font-weight: 600; color: var(--hv-beige); margin-bottom: 0.1rem;">'
                    card_html += artifact['name']
                    card_html += '</div>'
                    card_html += '<div style="font-size: 0.65rem; color: var(--hv-muted);">'
                    card_html += artifact['category'] + ' · ' + artifact['condition_status']
                    card_html += '</div>'
                    card_html += '</div>'
                    st.markdown(card_html, unsafe_allow_html=True)
                    if st.button(
                        "View ##" + str(artifact["artifact_id"]),
                        key="view_" + str(artifact["artifact_id"]),
                        use_container_width=True,
                    ):
                        st.session_state.selected_artifact_id = artifact["artifact_id"]
                        st.rerun"""

if old in content:
    content = content.replace(old, new)
    with open('app.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print("Replacement successful")
else:
    print("Old string not found - checking what's in the file...")
    # Try simpler check
    if "f'''" in content:
        print("File contains f-strings")
    if "hv-metric" in content:
        print("File contains hv-metric")
    # Show a snippet
    idx = content.find("f\\'{0,2}\\'''")
    if idx >= 0:
        print("Found f-string at index", idx)
        print("Snippet:", content[idx:idx+200])