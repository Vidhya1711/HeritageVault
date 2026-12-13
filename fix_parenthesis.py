#!/usr/bin/env python3
f = open('app.py', 'rb')
d = f.read()
f.close()
lines = d.split(b'\n')

# Fix: add closing ) for st.markdown( at line 201 (index 200)
# Currently line 201 is: b'        unsafe_allow_html True,'
# Need to change it to: b'        unsafe_allow_html True),'
# and adjust line 202 accordingly

# Line 200 (index 199): b'            ),'  ← closes ui.note
# Line 201 (index 200): b'        unsafe_allow_html True,'  ← needs ) added
# Line 202 (index 201): b'    st.markdown(ui.footer(), unsafe_allow_html True)'  ← app-level st.markdown

# Change line 201 to close st.markdown
lines[200] = b'        unsafe_allow_html True),'

# Now line 202 (index 201) is the app-level st.markdown, but it currently has
# '    st.markdown(ui.footer(), unsafe_allow_html True)' which references
# unsafe_allow_html that is now consumed by the upper st.markdown.
# We need to remove unsafe_allow_html from this line since it's no longer needed
# or keep it - let's just remove the redundant param
lines[201] = b'    st.markdown(ui.footer())'

# Write back
with open('app.py', 'wb') as f:
    f.write(b'\n'.join(lines))

print("Fixed the st.markdown closing parenthesis")
