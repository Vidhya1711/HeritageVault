text = '=SUM(A1:A10)'
prefixes = ("=", "#", "$", "@")
print("text.startswith(prefixes):", text.startswith(prefixes))
print("text.startswith('='):", text.startswith('='))

# Now test the function
from heritagevault.services.visitor_intelligence import _safe_csv_value
result = _safe_csv_value(text)
print("Function result:", repr(result))
print("Starts with space:", result.startswith(" "))
