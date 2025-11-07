from pathlib import Path
text = Path('.env').read_text().splitlines()
for idx, line in enumerate(text, 1):
    if line.startswith('SOLSCAN_API_TOKEN'):
        print(idx, line)
