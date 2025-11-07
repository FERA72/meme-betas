from pathlib import Path
lines = Path('scanner/integrated_scanner.py').read_text(encoding='utf-8').splitlines()
start, end = 120, 220
for i in range(start, end):
    print(f'{i+1}: {lines[i]}')
