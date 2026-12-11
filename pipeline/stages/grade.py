"""Stage 4 - grade: bundle/ + responses/  ->  <run>/grades/<attempt_id>.json

usage: python3 stages/grade.py --run-dir runs/<id> [--jobs N] [--regrade qa [--unsandboxed-qa]]

For every saved answer, two views are graded with graders/grade.py:
  strict        the raw answer, unchanged
  single_fence  if the whole answer is exactly one Markdown code fence (```lang ... ```) with nothing
                around it, the code inside; otherwise identical to strict
The run's primary view (config "primary_view") gives "passed"; both are always recorded.

Model output is code that gets executed. With the server profile's grading.sandbox = "bwrap" (Linux),
each grading call runs in bubblewrap: no network, read-only filesystem except a small /tmp, the
unprivileged "nobody" user, all capabilities dropped, plus CPU and wall-time limits. Child processes
are allowed (the graders start a Python worker or javac/java). grading.sandbox = "none" is for trusted
self-tests and development only.
A crash inside grader code is recorded as a grading error ("grading_error"), never as a wrong answer;
re-running grades only answers without a grade.

--regrade TYPE grades every saved answer of that task type again, for example after a grader starts recording
more details. It prints how many verdicts changed (expected: 0) and marks each new grade with "regraded".
--unsandboxed-qa (only with --regrade qa) grades on this machine without a sandbox, with the current Python:
Q&A graders only parse the answer as JSON and never execute it.
"""
import argparse, json, os, re, resource, shutil, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stagelib import load_config, read_json, read_jsonl, repo_work_dir, require_keys, set_status, utc, write_json  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
FENCE = re.compile(r'\A```[A-Za-z0-9_+.-]*[ \t]*\n(.*?)\n?```\Z', re.S)


def single_fence(text):
    m = FENCE.match(text.strip())
    if m and '```' not in m.group(1):
        return m.group(1), True
    return text, False


def repo_task(run_dir, cfg, job):
    """Repository tasks (grader repo-tests) run the benchmark's tests in the task's own environment. Returns
    (extra bwrap arguments, extra environment), or ([], {}) for every other task. The environment folder is mounted
    read-only; the task's repository gets a temporary overlay, so writes never reach it."""
    tdir = run_dir / 'bundle' / job['task_dir']
    if read_json(tdir / 'task.json')['grader'] != 'repo-tests':
        return [], {}
    work = repo_work_dir(cfg['server'])
    repo = f'{work}/tasks/{read_json(tdir / "grading/spec.json")["instance_id"]}/repo'
    return (['--ro-bind', work, work, '--overlay-src', repo, '--tmp-overlay', repo],
            {'MAINT_REPO_WORK': work, 'MAINT_REPO_OVERLAY': repo})


def bwrap_argv(g, task_dir_in_box, variant, run_dir, answer_file, extra=([], {})):
    a = ['bwrap', '--unshare-all', '--die-with-parent', '--new-session', '--uid', '65534', '--gid', '65534',
         '--clearenv', '--setenv', 'PATH', '/usr/bin:/bin', '--setenv', 'HOME', '/tmp',
         '--setenv', 'PYTHONDONTWRITEBYTECODE', '1', '--setenv', 'PYTHONHASHSEED', '0',
         '--ro-bind', '/usr', '/usr', '--ro-bind', '/etc', '/etc',
         '--symlink', 'usr/bin', '/bin', '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
         '--proc', '/proc', '--dev', '/dev', '--size', str(256 * 1024 ** 2), '--tmpfs', '/tmp',
         '--ro-bind', str(REPO / 'graders'), '/box/graders',
         '--ro-bind', str((run_dir / 'bundle/pairs').resolve()), '/box/pairs',
         '--ro-bind', str(answer_file), '/box/answer.txt']
    for k, v in g.get('env', {}).items():
        a += ['--setenv', k, str(v)]
    for p in g.get('extra_ro_binds', []):
        a += ['--ro-bind', p, p]
    a += extra[0]
    for k, v in extra[1].items():
        a += ['--setenv', k, v]
    return a + ['--chdir', '/tmp', '--cap-drop', 'ALL', g['python'], '-B', '/box/graders/grade.py',
                task_dir_in_box, variant, '/box/answer.txt']


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (300, 300))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024 ** 2, 64 * 1024 ** 2))


def grade_text(run_dir, g, job, text, cfg=None):
    # The answer goes in a private (0700) directory, so other users of the machine cannot read it. bwrap
    # bind-mounts the file itself to /box/answer.txt, so the sandbox does not need access to the directory.
    box = tempfile.mkdtemp(prefix='maint-grade-')
    answer = Path(box) / 'answer.txt'
    answer.write_text(text)
    os.chmod(answer, 0o644)
    f = argparse.Namespace(name=str(answer))
    try:
        extra = repo_task(run_dir, cfg, job) if cfg else ([], {})
        env = None
        if g['sandbox'] == 'bwrap':
            argv = bwrap_argv(g, '/box/' + job['task_dir'], job['variant'], run_dir, f.name, extra)
        else:   # no sandbox (trusted answers only): repo-tests then makes its own overlay with bwrap
            argv = [g['python'], '-B', str(REPO / 'graders/grade.py'), str(run_dir / 'bundle' / job['task_dir']), job['variant'], f.name]
            env = dict(os.environ, **{k: v for k, v in extra[1].items() if k == 'MAINT_REPO_WORK'}) if extra[1] else None
        t0 = time.monotonic()
        try:
            r = subprocess.run(argv, capture_output=True, text=True, timeout=g.get('timeout_seconds', 600), preexec_fn=limits, env=env)
        except subprocess.TimeoutExpired:
            return dict(passed=False, timeout=True, wall_seconds=g.get('timeout_seconds', 600))
        wall = round(time.monotonic() - t0, 3)
        try:
            out = json.loads(r.stdout)
        except ValueError:
            return dict(grading_error=f'grader produced no result (exit {r.returncode})', stderr=r.stderr[-2000:], wall_seconds=wall)
        if 'error' in out:
            return dict(grading_error=f'{out["error"]}: {out.get("message", "")}', wall_seconds=wall)
        blob = json.dumps(out.get('details', {}))
        if 'Traceback' in blob and '/graders/' in blob:
            return dict(grading_error='traceback inside grader code', details=out['details'], wall_seconds=wall)
        return dict(passed=out['passed'], grader=out['grader'], details=out['details'], wall_seconds=wall)
    finally:
        shutil.rmtree(box, ignore_errors=True)


def grade_job(run_dir, cfg, g, job, lock, progress, regrade):
    resp = read_json(run_dir / 'responses' / f'{job["attempt_id"]}.json')
    gp = run_dir / 'grades' / f'{job["attempt_id"]}.json'
    old = read_json(gp) if regrade and gp.exists() else None
    raw = resp['text']
    inner, fenced = single_fence(raw)
    strict = grade_text(run_dir, g, job, raw, cfg)
    sf = dict(strict) if not fenced else grade_text(run_dir, g, job, inner, cfg)
    sf['fence_removed'] = fenced
    views = dict(strict=strict, single_fence=sf)
    primary = views[cfg['primary_view']]
    error = next((v['grading_error'] for v in views.values() if 'grading_error' in v), None)
    rec = dict(attempt_id=job['attempt_id'], task_id=job['task_id'], variant=job['variant'], repetition=job['repetition'],
               primary_view=cfg['primary_view'], passed=None if error else bool(primary.get('passed')),
               grading_error=error, sandbox=g['sandbox'], views=views)
    changed = False
    if regrade:
        rec['regraded'] = utc()
        if old and not old.get('grading_error'):
            changed = any(bool(old['views'][v].get('passed')) != bool(views[v].get('passed')) for v in views)
    write_json(gp, rec)
    with lock:
        progress[0] += 1
        progress[1] += bool(error)
        progress[3] += changed
        if progress[0] % 50 == 0 or progress[0] == progress[2]:
            print(f'  {progress[0]}/{progress[2]} graded ({progress[1]} grading errors)', flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run-dir', required=True, type=Path)
    ap.add_argument('--jobs', type=int)
    ap.add_argument('--regrade', choices=['qa', 'bug_repair', 'feature_edit', 'masked_completion'],
                    help='grade all saved answers of this task type again')
    ap.add_argument('--unsandboxed-qa', action='store_true', help='with --regrade qa: grade locally without a sandbox')
    a = ap.parse_args()
    run_dir = a.run_dir
    cfg = load_config(run_dir)
    g = cfg['server']['grading']
    if a.unsandboxed_qa:
        if a.regrade != 'qa':
            raise SystemExit('--unsandboxed-qa is only allowed with --regrade qa (Q&A answers are parsed, never executed)')
        g = dict(sandbox='none', python=sys.executable, jobs=g.get('jobs', 8), timeout_seconds=g.get('timeout_seconds', 600), env={})
    require_keys(g, ['sandbox', 'python'], 'server profile "grading"')
    if g['sandbox'] == 'bwrap' and not shutil.which('bwrap'):
        raise SystemExit('grading.sandbox is "bwrap" but bwrap is not installed (Linux: apt install bubblewrap)')
    jobs = read_jsonl(run_dir / 'bundle/jobs.jsonl')
    (run_dir / 'grades').mkdir(exist_ok=True)
    todo = []
    for j in jobs:
        if not (run_dir / 'responses' / f'{j["attempt_id"]}.json').exists():
            continue
        gp = run_dir / 'grades' / f'{j["attempt_id"]}.json'
        if gp.exists() and not read_json(gp).get('grading_error') and j['task_type'] != a.regrade:
            continue
        todo.append(j)
    missing = sum(not (run_dir / 'responses' / f'{j["attempt_id"]}.json').exists() for j in jobs)
    print(f'grade: {len(todo)} answers to grade (sandbox: {g["sandbox"]}); {missing} jobs have no answer yet')
    set_status(run_dir, 'grade', 'running', remaining=len(todo))
    lock, progress = threading.Lock(), [0, 0, len(todo), 0]
    with ThreadPoolExecutor(a.jobs or g.get('jobs', 8)) as ex:
        list(ex.map(lambda j: grade_job(run_dir, cfg, g, j, lock, progress, j['task_type'] == a.regrade), todo))
    if a.regrade:
        print(f'grade: re-graded {len(todo)} {a.regrade} answers; verdicts changed in either view: {progress[3]}')
    errors = [p.name for p in (run_dir / 'grades').glob('*.json') if read_json(p).get('grading_error')]
    if errors or missing:
        set_status(run_dir, 'grade', 'needs_attention', grading_errors=len(errors), ungraded_jobs=missing)
        print(f'grade: {len(errors)} grading errors, {missing} jobs without an answer (see grades/*.json)')
        if errors:
            raise SystemExit(1)
    else:
        set_status(run_dir, 'grade', 'complete', graded=len(jobs))
        print('grade: complete')


if __name__ == '__main__':
    main()
