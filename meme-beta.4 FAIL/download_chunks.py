import urllib.request
from pathlib import Path

base = "https://pump.fun"
root = Path("chunks")
root.mkdir(exist_ok=True)

with open("chunk_list_clean.txt", "r", encoding="utf-8") as f:
    for raw in f:
        chunk = raw.strip()
        if not chunk:
            continue
        url = base + chunk
        local_name = chunk.split('/')[-1].split('?')[0]
        local_path = root / local_name
        if not local_path.exists():
            try:
                data = urllib.request.urlopen(url).read()
                local_path.write_bytes(data)
            except Exception as exc:
                print(f"FAILED {url}: {exc}")
                continue
        try:
            text = local_path.read_text(errors="ignore")
        except Exception as exc:
            print(f"READ FAIL {local_name}: {exc}")
            continue
        if "pulse" in text.lower():
            print(f"HIT {local_name} -> {url}")
