import ast
from pathlib import Path

FILES = [
    "core/helius.py",
    "core/dex_poller.py",
    "core/notifier.py",
    "core/market.py",
    "core/scoring.py",
    "core/store.py",
]

ok = True
for p in FILES:
    try:
        ast.parse(Path(p).read_text(encoding="utf-8"))
        print(f"OK  {p}")
    except Exception as e:
        ok = False
        print(f"ERR {p}: {e}")

if not ok:
    raise SystemExit(1)

