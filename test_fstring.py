import os
os.system('rm -rf heritagevault/services/__pycache__')

from heritagevault.services.visitor_intelligence import get_visitor_trends
import inspect
src = inspect.getsource(get_visitor_trends)
print(src[:600])
