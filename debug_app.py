with open('app.py', 'r') as f:
    lines = f.readlines()
for i in range(185, 210):
    print(f'{i+1}: {lines[i]}', end='')
