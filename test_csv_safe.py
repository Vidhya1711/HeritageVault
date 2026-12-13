from heritagevault.services.visitor_intelligence import _safe_csv_value

result = _safe_csv_value('=SUM(A1:A10)')
print('Result:', repr(result))
print('Starts with space:', result.startswith(' '))

result2 = _safe_csv_value('+SUM(A1:A10)')
print('Result2:', repr(result2))

result3 = _safe_csv_value('Normal text')
print('Result3:', repr(result3))
