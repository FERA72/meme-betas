from pathlib import Path
text = Path('chunk_list.txt').read_text()
lines = text.splitlines()
print('lines', len(lines))
for line in lines[:10]:
    print(repr(line[:120]))
