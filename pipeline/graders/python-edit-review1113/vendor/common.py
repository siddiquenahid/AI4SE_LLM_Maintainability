"""Review outputs are additive; delivered stages are immutable inputs."""
import hashlib
import json
from pathlib import Path
OUT = Path(__file__).resolve().parent
ROOT = OUT.parent

def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()

def rows(path):
    return [json.loads(s) for s in Path(path).read_text().splitlines() if s.strip()]

def save(path, value):
    path = OUT / path
    value = value if isinstance(value, bytes) else value.encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == value, f'Use a new revision: {path}'
    else:
        path.write_bytes(value)
    return str(path.relative_to(ROOT))

def dump(path, value): return save(path, json.dumps(value, indent=2, ensure_ascii=False) + '\n')
def jsonl(path, value): return save(path, ''.join(json.dumps(v, ensure_ascii=False) + '\n' for v in value))
