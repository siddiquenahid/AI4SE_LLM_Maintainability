#!/usr/bin/env python3
"""Check that this package reproduces the report. Standard library only, Python 3.11 or newer.

usage: python3 tools/verify.py manifest   every file matches MANIFEST.sha256 (nothing missing or changed)
       python3 tools/verify.py tables     rerun every analysis script on the answer tables; compare each output with
                                          the shipped one, then put the shipped files back (--keep: leave the new ones)
       python3 tools/verify.py unpack     join and extract data/raw/*.tar.gz into study/swebench_featbench/runs/
       python3 tools/verify.py answers    rebuild the four main answer tables from the raw runs (needs unpack) and
                                          compare them row by row with the shipped tables

A difference only in the last digits of floating-point numbers (relative 1e-9) is reported as "same up to float
rounding": the shipped outputs were made with Python 3.11, and Python 3.12+ sums floats with compensated summation.
"""
import argparse, csv, hashlib, io, json, re, subprocess, sys, tarfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STUDY = ROOT / 'study'
SF = STUDY / 'swebench_featbench'

# (script, arguments, outputs it writes) in run order: analyze_task_level.py reads analysis.json from the first step
STEPS = [
    ('results/analyze_main.py', ['--replace'], ['results/analysis/TABLES.md', 'results/analysis/analysis.json']),
    ('results/task_level/task_level.py', ['--replace'],
     [f'results/task_level/{f}' for f in ('task_index.csv', 'task_variant.csv', 'task_pairs.csv', 'task_diffs.csv',
                                          'records.json')]),
    ('results/task_level/analyze_task_level.py', ['--replace'],
     [f'results/task_level/{f}' for f in ('SUMMARY.md', 'summary.json', 'cells.csv')]),
    ('analysis/swe_variants.py', [], ['analysis/swe-variants/REPORT.md', 'analysis/swe-variants/report.json']),
    ('analysis/swe_variants.py', ['--reps', '3'],
     ['analysis/swe-variants-reps3/REPORT.md', 'analysis/swe-variants-reps3/report.json']),
    ('analysis/confidence.py', [], ['analysis/swe-variants-ci/REPORT.md', 'analysis/swe-variants-ci/report.json']),
    ('analysis/confidence.py', ['--reps', '3'],
     ['analysis/swe-variants-ci-reps3/REPORT.md', 'analysis/swe-variants-ci-reps3/report.json']),
    ('analysis/robustness.py', ['--reps', '3'],
     ['analysis/robustness-reps3/REPORT.md', 'analysis/robustness-reps3/report.json']),
]
MAIN_MODELS = ['qwen3-coder-30b-a3b', 'qwen3.6-35b-a3b', 'qwen3.8-27b-medium', 'gpt-oss-120b-medium']
NUM = re.compile(r'-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?')


def json_diffs(x, y, path='$', out=None):
    """All differences between two parsed JSON values, ignoring key order and float noise (relative 1e-9)."""
    out = [] if out is None else out
    if isinstance(x, dict) and isinstance(y, dict):
        if x.keys() != y.keys():
            out.append((path, f'keys {sorted(set(x) ^ set(y))[:5]} differ'))
        for k in x.keys() & y.keys():
            json_diffs(x[k], y[k], f'{path}.{k}', out)
    elif isinstance(x, list) and isinstance(y, list):
        if len(x) != len(y):
            out.append((path, f'{len(x)} items shipped, {len(y)} rebuilt'))
        for i, (p, q) in enumerate(zip(x, y)):
            json_diffs(p, q, f'{path}[{i}]', out)
    elif isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool):
        if abs(x - y) > 1e-9 * max(1.0, abs(x), abs(y)):
            out.append((path, (x, y)))
    elif x != y:
        out.append((path, f'{x!r} shipped, {y!r} rebuilt'))
    return out


def monte_carlo_p(path, v):
    """A sign-flip p-value (10,000 draws) that moved by at most 3 draws: a floating-point tie between the observed and
    a resampled statistic broke the other way (Python 3.12+ sums floats differently from 3.11)."""
    return (isinstance(v, tuple) and re.search(r'\.p(_holm)?$', path) is not None
            and abs(v[0] - v[1]) <= 3 / 10001 + 1e-12)


def compare(old, new, name=''):
    """'identical' | 'same up to float rounding' | 'same content, ...' | 'DIFFERENT: <first difference>'"""
    if old == new:
        return 'identical'
    if name.endswith('.json'):
        x, y = json.loads(old), json.loads(new)
        diffs = json_diffs(x, y)
        real = [d for d in diffs if not monte_carlo_p(*d)]
        if real:
            return f'DIFFERENT ({len(real)} values), first: {real[0][0]}: {real[0][1]}'
        if diffs:
            shown = '; '.join(f'{p}: {v[0]:.4f} -> {v[1]:.4f}' for p, v in diffs[:3])
            return (f'same content, except {len(diffs)} Monte Carlo p-value(s) that moved by at most 3 of 10,000 '
                    f'draws (float ties; Python version): {shown}')
        if json.dumps(x, sort_keys=True) == json.dumps(y, sort_keys=True):
            return 'same content (only the order of keys differs)'
        return 'same content up to float rounding (key order may differ)'
    a, b = old.decode('utf-8', 'replace').splitlines(), new.decode('utf-8', 'replace').splitlines()
    if len(a) == len(b):
        for x, y in zip(a, b):
            if x == y:
                continue
            if NUM.sub('#', x) != NUM.sub('#', y):
                break
            nx, ny = [float(v) for v in NUM.findall(x)], [float(v) for v in NUM.findall(y)]
            if any(abs(p - q) > 1e-9 * max(1.0, abs(p), abs(q)) for p, q in zip(nx, ny)):
                break
        else:
            return 'same up to float rounding'
    for i, (x, y) in enumerate(zip(a, b), 1):
        if x != y:
            return f'DIFFERENT at line {i}:\n      shipped: {x[:160]}\n      rebuilt: {y[:160]}'
    return f'DIFFERENT: {len(a)} lines shipped, {len(b)} rebuilt'


def cmd_manifest(_):
    bad = 0
    lines = (ROOT / 'MANIFEST.sha256').read_text().splitlines()
    for line in lines:
        digest, name = line.split('  ', 1)
        p = ROOT / name
        if not p.exists():
            print(f'MISSING  {name}'); bad += 1
        elif hashlib.sha256(p.read_bytes()).hexdigest() != digest:
            print(f'CHANGED  {name}'); bad += 1
    print(f'{len(lines) - bad} of {len(lines)} files match MANIFEST.sha256')
    return bad == 0


def cmd_tables(a):
    shipped = {o: (SF / o).read_bytes() for _, _, outs in STEPS for o in outs}
    ok = True
    try:
        for script, args, outs in STEPS:
            t = time.time()
            r = subprocess.run([sys.executable, str(SF / script), *args], cwd=STUDY, capture_output=True, text=True)
            print(f'{script} {" ".join(args)}  ({time.time() - t:.0f} s)')
            if r.returncode:
                print(r.stdout[-2000:], r.stderr[-2000:]); return False
            for o in outs:
                res = compare(shipped[o], (SF / o).read_bytes(), o)
                ok &= not res.startswith('DIFFERENT')
                print(f'  {o}: {res}')
    finally:
        if not a.keep:
            for o, data in shipped.items():
                (SF / o).write_bytes(data)
    print('ALL OUTPUTS REPRODUCED' if ok else 'SOME OUTPUTS DIFFER (see above)')
    return ok


def cmd_unpack(_):
    raw = ROOT / 'data/raw'
    runs = sorted({p.name.split('.tar.gz')[0] for p in raw.glob('*.tar.gz*')})
    for run in runs:
        parts = sorted(raw.glob(f'{run}.tar.gz.part*')) or [raw / f'{run}.tar.gz']
        stream = io.BytesIO(b''.join(p.read_bytes() for p in parts))
        with tarfile.open(fileobj=stream, mode='r:gz') as tar:
            tar.extractall(SF, filter='data')
            print(f'{run}: {len(tar.getmembers())} files -> study/swebench_featbench/runs/{run}/')
    return True


def cmd_answers(_):
    sys.path.insert(0, str(SF / 'results'))
    import build_tables as bt
    ok = True
    for name in MAIN_MODELS:
        label, spec, setup_kind = bt.MODELS[name]
        first = spec[0][0] if isinstance(spec, list) else spec
        if not (bt.RUNS / first).exists():
            print(f'{name}: raw runs not found; run "python3 tools/verify.py unpack" first'); return False
        buf = io.StringIO(newline='')
        w = csv.DictWriter(buf, fieldnames=bt.COLUMNS, lineterminator='\n')
        w.writeheader()
        n = 0
        for row in bt.rows(name, label, spec, setup_kind, bt.SETUP_DEFAULT):
            w.writerow(row); n += 1
        res = compare((SF / f'results/answers-{name}.csv').read_bytes(), buf.getvalue().encode())
        ok &= not res.startswith('DIFFERENT')
        print(f'answers-{name}.csv: {n} answers rebuilt from the raw runs: {res}')
    print('ALL ANSWER TABLES REPRODUCED' if ok else 'SOME ANSWER TABLES DIFFER (see above)')
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=['manifest', 'tables', 'unpack', 'answers'])
    ap.add_argument('--keep', action='store_true', help='tables: keep the rebuilt outputs instead of the shipped ones')
    a = ap.parse_args()
    if sys.version_info < (3, 11):
        raise SystemExit('Python 3.11 or newer is needed')
    sys.exit(0 if globals()[f'cmd_{a.command}'](a) else 1)


if __name__ == '__main__':
    main()
