#!/usr/bin/env python3
f = open('app.py', 'rb')
d = f.read()
f.close()
lines = d.split(b'\n')
for i in range(188, 210):
    print(f'Line {i+1}: {lines[i]}')
