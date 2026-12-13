#!/usr/bin/env python3
import os
path = 'C:/Users/Vidhya/AppData/Local/Programs/Python/Python312/Lib/site-packages/plotly'
if os.path.isdir(path):
    print('\n'.join(os.listdir(path)))
else:
    print(f"Directory not found: {path}")
