"""Collect what the model needs for each task (runs on the lab machine, standard library only).

  python3 prepare.py --tasks-root swebench_featbench/tasks --work PROBE_WORK --rule-summary RULE_OUT/summary.json --out INPUTS

For every task: the files the gold patch touches, as they are at the base commit (read with `git show`, the
repository is not changed), and the functions of those files that the original's tests call. The calls come from
the two recorded original runs of the rule-based run (PROBE_WORK/difftrace/<id>/a and b, written by
variants/repo_variants.py); a task whose recorded runs had a problem (timeout, no record) gets no function, exactly
as in the rule-based run. llm_checks.py records the original again and confirms every change against that new
recording, so this list only tells the model where it may make changes.
Writes INPUTS/<instance_id>.json.
"""
import argparse, json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'selection'))
import probe  # noqa: E402


def called_functions(trace_dir):
    """file::qualname with at least one recorded call in run a (the rule-based run uses run a the same way)."""
    out = set()
    for p in sorted((trace_dir / 'a').glob('*.json')):
        for fid, rec in json.loads(p.read_text()).items():
            if rec['calls']:
                out.add(fid)
    return sorted(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tasks-root', required=True, type=Path)
    ap.add_argument('--work', required=True, type=Path)
    ap.add_argument('--rule-summary', required=True, type=Path)
    ap.add_argument('--out', required=True, type=Path)
    a = ap.parse_args()
    problems = {s['instance_id']: s.get('differential_inputs', {}).get('problems', [])
                for s in json.loads(a.rule_summary.read_text())}
    a.out.mkdir(parents=True, exist_ok=True)
    for entry in json.loads((a.tasks_root / 'index.json').read_text()):
        iid = entry['instance_id']
        folder = a.tasks_root.resolve() / entry['folder'].split('tasks/', 1)[1]
        t = json.loads((folder / 'task.json').read_text())
        repo = a.work / 'tasks' / iid / 'repo'
        files = [f for f in probe.changed_files((folder / 'gold.patch').read_text()) if f.endswith('.py')]
        texts = {}
        for f in files:
            r = subprocess.run(['git', '-C', str(repo), 'show', f'{t["base_commit"]}:{f}'], capture_output=True, text=True)
            texts[f] = r.stdout if r.returncode == 0 else None
        prob = problems.get(iid, ['task missing from the rule-based summary'])
        called = [] if prob else [c for c in called_functions(a.work / 'difftrace' / iid) if c.split('::')[0] in texts]
        out = dict(instance_id=iid, benchmark=t['benchmark'], repo=t['repo'], base_commit=t['base_commit'],
                   python=t['probe'].get('python'), files=texts, called=called, trace_problems=prob)
        (a.out / f'{iid}.json').write_text(json.dumps(out, indent=1) + '\n')
        print(f'{iid:40} files={len(files)} called={len(called)} {"; ".join(prob)[:60]}', flush=True)


if __name__ == '__main__':
    main()
