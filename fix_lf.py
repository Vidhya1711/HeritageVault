with open('heritagevault/services/visitor_intelligence.py', 'r') as f:
    content = f.read()

old = """    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)"""

new = """    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator='\n')"""

if old in content:
    content = content.replace(old, new)
    with open('heritagevault/services/visitor_intelligence.py', 'w') as f:
        f.write(content)
    print("Replacement successful")
else:
    print("Old string not found")
