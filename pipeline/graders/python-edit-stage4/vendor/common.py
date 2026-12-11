"""Offline edit-task construction helpers. Historical stages are read-only inputs."""
import ast
import difflib
import hashlib
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent

def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()

def rows(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]

def save(path, value):
    path = OUT / path
    value = value if isinstance(value, bytes) else value.encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == value, f"Use a new revision instead of replacing {path}"
    else:
        path.write_bytes(value)
    return str(path.relative_to(ROOT))

def dump(path, value):
    return save(path, json.dumps(value, indent=2, ensure_ascii=False) + '\n')

def jsonl(path, values):
    return save(path, ''.join(json.dumps(v, ensure_ascii=False) + '\n' for v in values))

def patch(a, b):
    return ''.join(line if line.endswith('\n') else line + '\n\\ No newline at end of file\n'
                   for line in difflib.unified_diff(a.splitlines(True), b.splitlines(True),
                                                   fromfile='a/source.py', tofile='b/source.py'))

def measure(source):
    tree = ast.parse(source)
    def depth(node, level=0):
        level += isinstance(node, ast.If)
        return max([level] + [depth(c, level) for c in ast.iter_child_nodes(node)])
    return {'bytes': len(source.encode()), 'lines': len(source.splitlines()),
            'functions': sum(isinstance(n, ast.FunctionDef) for n in ast.walk(tree)),
            'calls': sum(isinstance(n, ast.Call) for n in ast.walk(tree)),
            'if_nodes': sum(isinstance(n, ast.If) for n in ast.walk(tree)),
            'max_ast_if_depth': depth(tree), 'model_tokens': None}
