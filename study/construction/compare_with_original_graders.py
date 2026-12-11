"""Verification: the repo's graders must give the same verdicts as the original study graders.

usage: python3.12 construction/compare_with_original_graders.py --study COPY_OF_STUDY [--jobs N] [--out FILE]

Run it against a COPY of the study workspace: the original stage7/stage8 graders write cache files
into their own folders. For every task and variant, the self-test candidates (reference, controls,
starting program, empty answer) are graded twice, by the original grader (its CLI, in the copy) and by
graders/grade.py, and the success fields are compared. The original graders need the macOS temurin-17
JDK path they hard-code, so this check runs where that JDK exists.
"""
import argparse, json, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'graders'))
from selftest import candidates  # noqa: E402

# original entrypoint (relative to the study root) and its success field, by source stage + task type
ROUTES = {
    ('stage3-degradation', 'qa'): ('stage3-degradation/grade.py', 'correct'),
    ('stage3-degradation', 'masked_completion'): ('stage3-degradation/grade.py', 'behavior'),
    ('stage4-editing', None): ('stage4-editing/grade.py', 'accepted'),
    ('review-2026-11-13', None): ('review-2026-11-13/grade.py', 'accepted'),
    ('stage6-maintenance-expansion/batch1', None): ('stage6-maintenance-expansion/batch1/grade.py', 'accepted'),
    ('stage6-maintenance-expansion/batch2', None): ('stage6-maintenance-expansion/batch2/grade.py', 'accepted'),
    ('stage7-swe-expansion', None): ('stage7-swe-expansion/grade.py', 'passed'),
    ('stage8-swe-replacement', None): ('stage8-swe-replacement/grade.py', 'passed'),
    ('stage9-expansion', None): ('stage9-expansion/grade.py', 'passed'),
    ('stage10-tier-a', None): ('stage10-tier-a/tools/grade.py', 'passed'),
}


def original_verdict(study, meta, v, answer_path):
    stage, tt = meta['source_stage'], meta['record']['task_type']
    entry, field = ROUTES.get((stage, tt)) or ROUTES[(stage, None)]
    entry = study / entry
    if stage == 'stage10-tier-a':
        ds = 'mbpp' if 'mbpp' in meta['original_task_id'] else 'swe'
        pid = meta['original_task_id'].split('/')[0]
        args = [str(study / f'stage10-tier-a/{ds}/graders/{pid}/qa.json'), v, str(answer_path)]
    else:
        args = [meta['original_task_id'], v, str(answer_path)]
    r = subprocess.run([sys.executable, '-B', entry.name, *args], cwd=entry.parent, capture_output=True, text=True, timeout=300)
    try:
        out = json.loads(r.stdout)
    except Exception:
        return None, (r.stderr or r.stdout)[-400:]
    return bool(out.get(field)), None


def new_verdict(task_dir, v, answer_path):
    r = subprocess.run([sys.executable, '-B', str(REPO / 'graders/grade.py'), str(task_dir), v, str(answer_path)],
                       capture_output=True, text=True, timeout=300)
    out = json.loads(r.stdout)
    return out.get('passed'), out.get('error')


def check(study, task_dir, v, label, path):
    meta = json.loads((task_dir / 'task.json').read_text())
    with tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False) as tmp:
        tmp.write(path.read_text() if path else '')
    try:
        old, old_err = original_verdict(study, meta, v, tmp.name)
        new, new_err = new_verdict(task_dir, v, tmp.name)
    finally:
        Path(tmp.name).unlink()
    return dict(task=str(task_dir.relative_to(REPO)), variant=v, candidate=label, grader=meta['grader'],
                original=old, new=new, same=(old is not None and old == new), original_error=old_err, new_error=new_err)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--study', required=True, type=Path)
    ap.add_argument('--jobs', type=int, default=6)
    ap.add_argument('--grader')
    ap.add_argument('--out')
    a = ap.parse_args()
    jobs = []
    for tj in sorted((REPO / 'pairs').glob('*/tasks/*/task.json')):
        if a.grader and json.loads(tj.read_text())['grader'] != a.grader:
            continue
        for v in ('v0', 'v1'):
            for label, path, _ in candidates(tj.parent, v):
                jobs.append((a.study.resolve(), tj.parent, v, label, path))
    with ThreadPoolExecutor(a.jobs) as ex:
        res = list(ex.map(lambda j: check(*j), jobs))
    by = {}
    for r in res:
        s = by.setdefault(r['grader'], [0, 0])
        s[0] += 1
        s[1] += r['same']
    for k, (n, same) in sorted(by.items()):
        print(f'{k:24} {same}/{n} identical verdicts')
    diff = [r for r in res if not r['same']]
    for r in diff[:30]:
        print('DIFF', r['task'], r['variant'], r['candidate'], 'original', r['original'], 'new', r['new'], r['original_error'] or '')
    print(f'TOTAL {len(res) - len(diff)}/{len(res)} identical')
    if a.out:
        Path(a.out).write_text(json.dumps(dict(total=len(res), differences=len(diff), results=res), indent=1))
    sys.exit(0 if not diff else 1)


if __name__ == '__main__':
    main()
