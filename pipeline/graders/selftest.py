"""Grader self-test: check every grader against answers whose correct verdict is known.

usage: python3 graders/selftest.py [--pairs DIR] [--cohort FILE] [--grader FAMILY] [--jobs N] [--out FILE]

For each task and variant it grades:
  reference   grading/reference.<v>.*          must PASS
  alternate   grading/controls/alternate.<v>.*  must PASS (a different valid answer)
  wrong       grading/controls/wrong.<v>.*      must FAIL
  malformed   grading/controls/malformed.<v>.*  must FAIL
  starting    context.<v>.py (edit/repair only)  must FAIL (the unedited starting program)
  empty       "" (all tasks)                     must FAIL
Exit code 0 only if every verdict matches. No model is involved; only trusted, study-written answers run.
Repository tasks (grader repo-tests) need the task environments: they are checked only when MAINT_REPO_WORK is set
(on a machine where `run.py repo-variants` built them) and are reported as skipped otherwise.
"""
import argparse, json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent


def candidates(task_dir, v):
    meta = json.loads((task_dir / 'task.json').read_text())
    tt = meta['record']['task_type']
    out = []
    for f in sorted((task_dir / 'grading').glob(f'reference.{v}.*')):
        if f.suffix != '.patch':
            out.append(('reference', f, True))
    for f in sorted((task_dir / 'grading/controls').glob(f'*.{v}.*')):
        label = f.name.split('.')[0]
        out.append((label, f, label == 'alternate'))
    if tt in ('feature_edit', 'bug_repair'):
        out += [('starting', f, False) for f in task_dir.glob(f'context.{v}.py')]
    out.append(('empty', None, False))
    return out


def infrastructure_error(res):
    """Detect a crash in grader code (vendored modules), as opposed to the candidate failing."""
    if res.get('error'):
        return f"{res.get('error')}: {res.get('message', '')}"[:300]
    blob = json.dumps(res.get('details') or {})
    if 'Traceback' in blob and '/graders/' in blob:
        return 'traceback inside grader code'
    return None


def run_one(task_dir, v, label, path, expect):
    with tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False) as tmp:
        tmp.write(path.read_text() if path else '')
    try:
        r = subprocess.run([sys.executable, '-B', str(HERE / 'grade.py'), str(task_dir), v, tmp.name],
                           capture_output=True, text=True, timeout=900)
        res = json.loads(r.stdout) if r.stdout.strip() else dict(error='no output', stderr=r.stderr[-1500:])
    except Exception as e:
        res = dict(error=type(e).__name__, message=str(e))
    finally:
        Path(tmp.name).unlink()
    got = res.get('passed')
    infra = infrastructure_error(res)
    if infra:
        got = None  # a crash inside the grader's own code is never a valid verdict
    return dict(infrastructure_error=infra,task=str(task_dir.relative_to(REPO)), variant=v, candidate=label, expected=expect, passed=got,
                ok=(got is expect), error=res.get('error'), message=res.get('message'),
                grader=res.get('grader'), details=res.get('details') if got is not expect else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pairs', default=str(REPO / 'pairs'))
    ap.add_argument('--cohort', help='file with pair IDs (default: all pairs)')
    ap.add_argument('--grader', help='only tasks of this grader family')
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--out', help='write the full JSON report here')
    a = ap.parse_args()
    pairs = Path(a.pairs)
    ids = None
    if a.cohort:
        ids = {l.strip() for l in Path(a.cohort).read_text().splitlines() if l.strip() and not l.startswith('#')}
    jobs, skipped = [], 0
    for tj in sorted(pairs.glob('*/tasks/*/task.json')):
        td = tj.parent
        if ids is not None and td.parents[1].name not in ids:
            continue
        family = json.loads(tj.read_text())['grader']
        if a.grader and family != a.grader:
            continue
        if family == 'repo-tests' and not os.environ.get('MAINT_REPO_WORK'):
            skipped += sum(len(candidates(td, v)) for v in ('v0', 'v1'))
            continue
        for v in ('v0', 'v1'):
            for label, path, expect in candidates(td, v):
                jobs.append((td, v, label, path, expect))
    with ThreadPoolExecutor(a.jobs) as ex:
        results = list(ex.map(lambda j: run_one(*j), jobs))
    bad = [r for r in results if not r['ok']]
    by = {}
    for r in results:
        k = r['grader'] or 'error'
        s = by.setdefault(k, [0, 0])
        s[0] += 1
        s[1] += r['ok']
    for k, (n, good) in sorted(by.items()):
        print(f'{k:24} {good}/{n} verdicts as expected')
    for r in bad[:40]:
        print('MISMATCH', r['task'], r['variant'], r['candidate'], 'expected', r['expected'], 'got', r['passed'],
              r['infrastructure_error'] or '')
    if a.out:
        Path(a.out).write_text(json.dumps(dict(total=len(results), mismatches=len(bad), results=results), indent=1, default=str))
    if skipped:
        print(f'repo-tests                skipped ({skipped} checks): set MAINT_REPO_WORK on a machine with the task environments')
    print(f'TOTAL {len(results) - len(bad)}/{len(results)} as expected')
    sys.exit(0 if not bad else 1)


if __name__ == '__main__':
    main()
