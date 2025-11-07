from pathlib import Path

data = Path('pump.html').read_bytes()
print('bytes length', len(data))
print('first 40 bytes', data[:40])
try:
    text = data.decode('utf-8')
    print('decoded length', len(text))
    print('first 200 chars:', text[:200])
except UnicodeDecodeError as exc:
    print('decode error', exc)
