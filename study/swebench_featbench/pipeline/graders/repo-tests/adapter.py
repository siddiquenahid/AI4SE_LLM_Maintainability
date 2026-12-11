"""repo-tests: a complete-file answer for one file of a SWE-bench / FeatBench repository, graded by the benchmark's tests.

Passes when, with the answer in place of the target file and the benchmark's test patch applied, every FAIL_TO_PASS
test and every PASS_TO_PASS test listed in grading/spec.json passes (the SWE-bench rule). No study-written checks.

Needs the task environment: $MAINT_REPO_WORK/tasks/<instance_id>/{repo,venv}, built by `run.py repo-variants`.
Without it, grading is an infrastructure error, never a wrong answer. The repository is never changed:
  - in the pipeline's grading stage, the sandbox mounts a temporary overlay on it and sets MAINT_REPO_OVERLAY;
  - otherwise (self-tests, trusted answers only) the runner is started inside `bwrap --tmp-overlay` itself.
"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def lookup(res, name, kind):
    """A listed test's status in the parsed results (the matching rules of selection/probe.py)."""
    if name in res:
        return res[name]
    if '[' in name and not name.endswith(']'):
        hits = [v for k, v in res.items() if k.startswith(name)]
        if len(hits) == 1:
            return hits[0]
    if kind == 'pytest' and '[' not in name:
        hits = [v for k, v in res.items() if k.startswith(name + '[')]
        if hits:
            return 'PASSED' if all(v == 'PASSED' for v in hits) else next(v for v in hits if v != 'PASSED')
    if kind == 'django':
        import re

        def norm(n):
            m = re.match(r'^(\w+) \(([\w.]+)\)$', n)
            return f'{m.group(1)} ({m.group(2)[:-len(m.group(1)) - 1]})' if m and m.group(2).endswith('.' + m.group(1)) else n
        for k, v in res.items():
            if norm(k) == norm(name):
                return v
    return None


def grade(ctx, variant, answer):
    spec = ctx.spec
    work = os.environ.get('MAINT_REPO_WORK')
    if not work:
        raise RuntimeError('MAINT_REPO_WORK is not set: repository tasks need the task environments '
                           '(built by `run.py repo-variants`; the profile key "repo_work")')
    tdir = Path(work) / 'tasks' / spec['instance_id']
    repo, vpy = tdir / 'repo', tdir / 'venv/bin/python'
    if not (repo / '.git').exists() or not vpy.exists():
        raise RuntimeError(f'no task environment for {spec["instance_id"]} under MAINT_REPO_WORK')
    if not answer.strip():
        return dict(passed=False, reason='empty answer')
    box = Path(tempfile.mkdtemp(prefix='repo-tests-'))
    try:
        (box / 'answer.py').write_text(answer)
        job = dict(repo=str(repo), venv_python=str(vpy), base_commit=spec['base_commit'], target=spec['target'],
                   answer=str(box / 'answer.py'), test_patch=str(ctx.path(spec['test_patch'])), kind=spec['test_command_kind'],
                   test_files=spec['test_files'], timeout_seconds=spec['timeout_seconds'])
        (box / 'job.json').write_text(json.dumps(job))
        argv = [sys.executable, '-B', str(HERE / 'runner.py'), str(box / 'job.json')]
        if os.environ.get('MAINT_REPO_OVERLAY') != str(repo):
            if not shutil.which('bwrap'):
                raise RuntimeError('repository tasks need bubblewrap (bwrap) to grade without changing the task environment')
            argv = ['bwrap', '--dev-bind', '/', '/', '--overlay-src', str(repo), '--tmp-overlay', str(repo),
                    '--die-with-parent', '--setenv', 'MAINT_REPO_OVERLAY', str(repo)] + argv
        p = subprocess.run(argv, capture_output=True, text=True, timeout=spec['timeout_seconds'] + 60)
        try:
            run = json.loads(p.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            raise RuntimeError(f'the test runner gave no result (exit {p.returncode}): {p.stderr[-500:]}')
    finally:
        shutil.rmtree(box, ignore_errors=True)
    if run.get('setup_error'):
        raise RuntimeError(run['setup_error'])
    if run.get('timeout'):
        return dict(passed=False, reason=f'the tests did not finish within {spec["timeout_seconds"]} s', timeout=True)
    res, kind = run['results'], spec['test_command_kind']
    f2p = {n: lookup(res, n, kind) for n in spec['FAIL_TO_PASS']}
    p2p = {n: lookup(res, n, kind) for n in spec['PASS_TO_PASS']}
    bad_f2p = {n: s for n, s in f2p.items() if s != 'PASSED'}
    bad_p2p = {n: s for n, s in p2p.items() if s != 'PASSED'}
    details = dict(passed=not bad_f2p and not bad_p2p and bool(res), tests_parsed=len(res),
                   f2p_total=len(f2p), f2p_passed=len(f2p) - len(bad_f2p), p2p_total=len(p2p), p2p_passed=len(p2p) - len(bad_p2p),
                   failing_f2p=dict(list(bad_f2p.items())[:10]), failing_p2p=dict(list(bad_p2p.items())[:10]))
    if not res:
        details['reason'] = 'no test results could be read (the module may not import)'
        details['tail'] = run.get('tail', '')[-1500:]
    return details
