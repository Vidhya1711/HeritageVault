with open('app.py', 'rb') as f:
    content = f.read()

# Find the Exhibition Intelligence block
idx = content.find(b'if st.session_state.er_active_module == "Exhibition Intelligence"')
print(f"Found at byte: {idx}")

# Print surrounding context
start = idx - 50
end = idx + 200
print(content[start:end].decode('utf-8', errors='replace'))