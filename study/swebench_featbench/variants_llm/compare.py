"""Compare rule-made and model-made variants (standard library only; runs anywhere with the inputs).

  python3 compare.py --inputs INPUTS --source rule=variants_results --source llm=variants_llm_results [--only ID,ID] [--json OUT]

INPUTS comes from prepare.py (the original files at the base commit). A source is a folder with
<instance_id>/<property>/variant.patch and check.json (repo_variants.py, llm_checks.py), or a generate.py output folder
(usage.json, no checks yet). Each variant patch is applied to the original files in a temporary folder and measured
on the functions it changes, before and after:
  size        functions changed or removed, patch lines, lines of the changed functions
  naming      local names that disappear, their mean length before -> after the rename, share of short/generic names
  control     deepest nesting (if/for/while/with/try) and number of `if` statements in the changed functions
  helpers     functions removed, repeated lines (a stripped line of 25+ characters seen twice or more in the file)
  side changes  names_changed: some identifier differs; structure_changed: the code differs with every name blanked.
              A naming variant should change names only, the others the structure only (helpers may do both).
"""
import argparse, ast, json, re, statistics, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import splice  # noqa: E402

PROPERTIES = ['naming', 'control_flow', 'decomposition', 'duplication']
GENERIC = {'data', 'tmp', 'temp', 'val', 'value', 'res', 'result', 'ret', 'obj', 'item', 'items', 'elem', 'lst', 'flag',
           'info', 'thing', 'stuff', 'foo', 'bar', 'arg', 'args2', 'var', 'out', 'output', 'buf', 'cur', 'el'}
NEST = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.Try)


def generic(name):
    return len(name) <= 2 or name.lower() in GENERIC or bool(re.fullmatch(r'[a-z]{1,4}\d+|v\d+|var\d+|tmp\d*', name))


def depth(node, d=0):
    best = d
    for ch in ast.iter_child_nodes(node):
        best = max(best, depth(ch, d + 1 if isinstance(ch, NEST) else d))
    return best


def local_names(node):
    out = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Name):
            out.add(n.id)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            out.add(n.name)
    return out


def blank(node):
    node = ast.parse(ast.unparse(node))
    for n in ast.walk(node):
        for field in ('id', 'arg', 'name', 'attr'):
            if isinstance(getattr(n, field, None), str):
                setattr(n, field, '_')
    return ast.dump(node)


def repeated_lines(src):
    seen = {}
    for line in src.splitlines():
        s = line.strip()
        if len(s) >= 25 and not s.startswith('#'):
            seen[s] = seen.get(s, 0) + 1
    return sum(c for c in seen.values() if c >= 2)


def apply_patch(files, patch):
    with tempfile.TemporaryDirectory() as d:
        for f, src in files.items():
            if src is not None:
                (Path(d) / f).parent.mkdir(parents=True, exist_ok=True)
                (Path(d) / f).write_text(src)
        p = subprocess.run(['git', 'apply', '--unsafe-paths', '-p1', '-'], cwd=d, input=patch, text=True, capture_output=True)
        if p.returncode:
            raise ValueError(f'patch does not apply: {p.stderr[:200]}')
        return {f: (Path(d) / f).read_text() if (Path(d) / f).exists() else None for f in files}


def measure(files, patch):
    var = apply_patch(files, patch)
    m = dict(functions_changed=0, functions_removed=0, lines_before=0, lines_after=0, renamed=0, renamed_len_before=[],
             renamed_len_after=[], generic_before=0, generic_after=0, depth_before=0, depth_after=0, ifs_before=0,
             ifs_after=0, repeated_before=0, repeated_after=0, names_changed=False, structure_changed=False,
             patch_lines=sum(1 for l in patch.splitlines() if l[:1] in '+-' and l[:3] not in ('+++', '---')))
    for f, src in files.items():
        if src is None or var.get(f) == src:
            continue
        a, b = splice.units(src), splice.units(var[f])
        la, lb = src.splitlines(), var[f].splitlines()
        m['repeated_before'] += repeated_lines(src)
        m['repeated_after'] += repeated_lines(var[f])
        for q, (s, e, _, node) in a.items():
            if q not in b:
                m['functions_removed'] += 1
                continue
            s2, e2, _, node2 = b[q]
            if la[s - 1:e] == lb[s2 - 1:e2]:
                continue
            if any(q.startswith(o + '.') for o in a if o != q and o in b and la[a[o][0] - 1:a[o][1]] != lb[b[o][0] - 1:b[o][1]]):
                continue   # nested in a changed function: counted with it
            m['functions_changed'] += 1
            m['lines_before'] += e - s + 1
            m['lines_after'] += e2 - s2 + 1
            gone, new = local_names(node) - local_names(node2), local_names(node2) - local_names(node)
            m['renamed'] += len(gone)
            m['renamed_len_before'] += [len(n) for n in gone]
            m['renamed_len_after'] += [len(n) for n in new]
            m['generic_before'] += sum(map(generic, gone))
            m['generic_after'] += sum(map(generic, new))
            m['depth_before'] = max(m['depth_before'], depth(node))
            m['depth_after'] = max(m['depth_after'], depth(node2))
            m['ifs_before'] += sum(isinstance(n, ast.If) for n in ast.walk(node))
            m['ifs_after'] += sum(isinstance(n, ast.If) for n in ast.walk(node2))
            if gone or new:
                m['names_changed'] = True
            if blank(node) != blank(node2):
                m['structure_changed'] = True
    for k in ('renamed_len_before', 'renamed_len_after'):
        m[k] = round(statistics.mean(m[k]), 1) if m[k] else None
    return m


def status(d):
    summary = d.parent.parent / 'summary.json'
    if not (d / 'check.json').exists() and summary.exists():
        for t in json.loads(summary.read_text()):
            r = t.get('results', {}).get(d.name) if t.get('instance_id') == d.parent.name else None
            if r:
                return r.get('status'), r.get('reasons', [])
    if (d / 'check.json').exists():
        c = json.loads((d / 'check.json').read_text())
        return c.get('status'), c.get('reasons', [])
    if (d / 'usage.json').exists():
        u = json.loads((d / 'usage.json').read_text())
        return ('generated' if u.get('status') == 'answered' else u.get('status')), [u.get('reason', '')]
    return 'missing', []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--inputs', required=True, type=Path)
    ap.add_argument('--source', action='append', required=True, help='LABEL=FOLDER')
    ap.add_argument('--only')
    ap.add_argument('--json', type=Path)
    a = ap.parse_args()
    sources = dict(s.split('=', 1) for s in a.source)
    ids = a.only.split(',') if a.only else sorted(p.stem for p in a.inputs.glob('*.json'))
    rows = []
    for iid in ids:
        files = json.loads((a.inputs / f'{iid}.json').read_text())['files']
        for prop in PROPERTIES:
            for label, folder in sources.items():
                d = Path(folder) / iid / prop
                st, reasons = status(d)
                row = dict(instance_id=iid, property=prop, source=label, status=st, reasons=reasons)
                patch = (d / 'variant.patch').read_text() if (d / 'variant.patch').exists() else ''
                if patch.strip():
                    try:
                        row.update(measure(files, patch))
                    except Exception as e:
                        row['measure_error'] = f'{type(e).__name__}: {e}'[:200]
                rows.append(row)
    head = f'{"task":30} {"property":13} {"src":4} {"status":14} {"fn":>3} {"-fn":>3} {"lines":>9} {"ren":>3} ' \
           f'{"len":>9} {"gen":>3} {"depth":>5} {"ifs":>7} {"rep":>7} side'
    print(head)
    for r in rows:
        if 'functions_changed' not in r:
            print(f'{r["instance_id"][:30]:30} {r["property"]:13} {r["source"]:4} {str(r["status"])[:14]:14} '
                  f'{"; ".join(x for x in r["reasons"] if x)[:60]}')
            continue
        side = ('N' if r['names_changed'] else '-') + ('S' if r['structure_changed'] else '-')
        print(f'{r["instance_id"][:30]:30} {r["property"]:13} {r["source"]:4} {str(r["status"])[:14]:14} '
              f'{r["functions_changed"]:3} {r["functions_removed"]:3} {r["lines_before"]:4}>{r["lines_after"]:<4} '
              f'{r["renamed"]:3} {str(r["renamed_len_before"]):>4}>{str(r["renamed_len_after"]):<4} {r["generic_after"]:3} '
              f'{r["depth_before"]:2}>{r["depth_after"]:<2} {r["ifs_before"]:3}>{r["ifs_after"]:<3} '
              f'{r["repeated_before"]:3}>{r["repeated_after"]:<3} {side}')
    print('\nfn: functions changed, -fn: removed, lines: lines of the changed functions, ren: names that disappear, '
          'len: their mean length -> the new names\' mean length, gen: new names that are short/generic, depth: deepest '
          'nesting, ifs: if statements, rep: repeated lines in the file, side: N names changed, S structure changed')
    if a.json:
        a.json.write_text(json.dumps(rows, indent=1) + '\n')


if __name__ == '__main__':
    main()
