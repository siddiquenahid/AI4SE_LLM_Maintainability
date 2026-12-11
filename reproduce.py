#!/usr/bin/env python3
"""Rebuild every result table of the report and check that it matches the committed one.

usage: python3 reproduce.py          rebuild results/ from data/answers/ (about 2 minutes)
       python3 reproduce.py --raw    first unpack data/raw/ into data/runs/ and rebuild data/answers/ from the raw
                                     model responses and grades, then rebuild results/ (needs about 1.5 GB of disk)

Python 3.12 or newer, standard library only.
"""
import os, subprocess, sys, tarfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [   # (script in analysis/, arguments); analyze_task_level.py reads what the two steps before it write
    ('analyze_main.py', ['--replace']),
    ('task_level.py', ['--replace']),
    ('analyze_task_level.py', ['--replace']),
    ('swe_variants.py', []),
    ('swe_variants.py', ['--reps', '3']),
    ('confidence.py', []),
    ('confidence.py', ['--reps', '3']),
    ('robustness.py', ['--reps', '3']),
]
ENV = dict(os.environ, PYTHONHASHSEED='0')    # same order of keys in the JSON outputs on every run


def snapshot(folder):
    return {p.relative_to(ROOT).as_posix(): p.read_bytes() for p in sorted((ROOT / folder).rglob('*')) if p.is_file()}


def run(script, args):
    t = time.time()
    r = subprocess.run([sys.executable, str(ROOT / 'analysis' / script), *args], cwd=ROOT, env=ENV,
                       capture_output=True, text=True)
    print(f'  analysis/{script} {" ".join(args)}  ({time.time() - t:.0f} s)')
    if r.returncode:
        sys.exit(f'{script} failed:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}')


def compare(before, after):
    same = [n for n in before if after.get(n) == before[n]]
    changed = [n for n in before if n in after and after[n] != before[n]]
    missing = [n for n in before if n not in after]
    new = [n for n in after if n not in before]
    for n in changed:
        print(f'  CHANGED  {n}')
    for n in missing:
        print(f'  MISSING  {n}')
    for n in new:
        print(f'  NEW      {n}')
    print(f'  {len(same)} of {len(before)} files identical')
    return not (changed or missing or new)


def unpack():
    raw = ROOT / 'data/raw'
    runs = sorted({p.name.split('.tar.gz')[0] for p in raw.glob('*.tar.gz*')})
    for name in runs:
        parts = sorted(raw.glob(f'{name}.tar.gz.part*')) or [raw / f'{name}.tar.gz']
        if len(parts) > 1:      # archives over 90 MB are stored in parts: join them first
            joined = ROOT / 'data/runs' / f'{name}.tar.gz'
            joined.parent.mkdir(parents=True, exist_ok=True)
            with open(joined, 'wb') as out:
                for p in parts:
                    out.write(p.read_bytes())
            parts = [joined]
        with tarfile.open(parts[0], 'r:gz') as tar:
            tar.extractall(ROOT / 'data/runs', filter='data')
        if parts[0].parent.name == 'runs':
            parts[0].unlink()
        print(f'  data/raw/{name} -> data/runs/{name}/')


def main():
    if sys.version_info < (3, 12):
        sys.exit('Python 3.12 or newer is needed')
    write = '--write' in sys.argv          # build the results without comparing (used when the repository is made)
    ok = True
    if '--raw' in sys.argv:
        print('1. unpack the raw runs')
        unpack()
        print('2. rebuild data/answers/ from the raw runs')
        before = snapshot('data/answers')
        run('build_tables.py', ['--replace'])
        ok &= compare(before, snapshot('data/answers'))
    print('rebuild results/ from data/answers/')
    before = {} if write else snapshot('results')
    for d in ('main', 'task_level'):
        (ROOT / 'results' / d).mkdir(parents=True, exist_ok=True)
    for script, args in STEPS:
        run(script, args)
    if not write:
        ok &= compare(before, snapshot('results'))
        print('ALL RESULTS REPRODUCED' if ok else 'SOME FILES DIFFER: see `git diff` for the details')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
