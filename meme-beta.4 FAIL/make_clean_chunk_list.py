import re
from pathlib import Path

html = Path('pump.html').read_text()
chunks = sorted(set(re.findall(r"/_next/static/chunks/[^\"\\]+", html)))
Path('chunk_list_clean.txt').write_text('\n'.join(chunks), encoding='utf-8')
print('collected', len(chunks), 'entries')
