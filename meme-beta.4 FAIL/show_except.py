from pathlib import Path
lines = Path('scanner/integrated_scanner.py').read_text(encoding='utf-8').splitlines()
for idx, line in enumerate(lines):
    if line.strip().startswith('except Exception as e:'):
        for j in range(idx, idx+10):
            print(f'{j+1}: {lines[j].encode("ascii","backslashreplace").decode()}')
        break
