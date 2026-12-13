text = '=SUM(A1:A10)'
text = str(text).strip()
print(f"After str.strip(): {text!r}")
prefixes = ("=", "#", "$", "@")
print(f"prefixes: {prefixes}")
print(f"text.startswith(prefixes): {text.startswith(prefixes)}")
if text.startswith(prefixes):
    print("  -> Neutralizing: adding space prefix")
    text = " " + text
else:
    print("  -> NOT neutralizing")
text = text.replace("\r", " ").strip()
print(f"Final result: {text!r}")
