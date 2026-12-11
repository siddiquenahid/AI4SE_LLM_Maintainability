"""Additive local construction helpers. All paths are relative to the study root."""
import ast
import difflib
import hashlib
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]

def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()

def rows(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()]

def save(path, content):
    path = OUT / path
    data = content if isinstance(content, bytes) else content.encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == data, f'Use a new revision: {path}'
    else:
        path.write_bytes(data)
    return str(path.relative_to(ROOT))

def dump(path, value):
    return save(path, json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n')

def jsonl(path, values):
    return save(path, ''.join(json.dumps(v, ensure_ascii=False, allow_nan=False)+'\n' for v in values))

def patch(before, after):
    return ''.join(x if x.endswith('\n') else x+'\n\\ No newline at end of file\n'
                   for x in difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                               fromfile='a/source.py', tofile='b/source.py'))

def measure(source):
    tree = ast.parse(source)
    def depth(n, d=0):
        d += isinstance(n, (ast.If, ast.For, ast.While))
        return max([d]+[depth(c,d) for c in ast.iter_child_nodes(n)])
    return dict(bytes=len(source.encode()), lines=len(source.splitlines()),
                functions=sum(isinstance(n, ast.FunctionDef) for n in ast.walk(tree)),
                calls=sum(isinstance(n, ast.Call) for n in ast.walk(tree)),
                branches=sum(isinstance(n, ast.If) for n in ast.walk(tree)),
                max_control_depth=depth(tree),
                comprehensions=sum(isinstance(n, (ast.ListComp,ast.DictComp,ast.SetComp)) for n in ast.walk(tree)),
                model_tokens=None)
