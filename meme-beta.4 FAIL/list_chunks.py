import re
from pathlib import Path

html = Path("pump.html").read_text()
chunks = sorted(set(re.findall(r"/_next/static/chunks/[^\\\"]+", html)))
for chunk in chunks:
    print(chunk)
