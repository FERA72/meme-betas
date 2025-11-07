from pathlib import Path
lines = Path('scanner/integrated_scanner.py').read_text(encoding='utf-8').splitlines()
for idx, line in enumerate(lines):
    if 'pulse_tokens' in line:
        start = idx-5
        end = idx+30
        for j in range(start, end):
            print(f'{j+1}: {lines[j]}')
        break
