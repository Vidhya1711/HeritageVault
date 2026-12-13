import os
import shutil

# Clear all __pycache__ directories
for root, dirs, files in os.walk('heritagevault'):
    if '__pycache__' in dirs:
        pc_path = os.path.join(root, '__pycache__')
        shutil.rmtree(pc_path)
        print(f"Cleared: {pc_path}")

for root, dirs, files in os.walk('tests'):
    if '__pycache__' in dirs:
        pc_path = os.path.join(root, '__pycache__')
        shutil.rmtree(pc_path)
        print(f"Cleared: {pc_path}")

print("Done clearing cache")
