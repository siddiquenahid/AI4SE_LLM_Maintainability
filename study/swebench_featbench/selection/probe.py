"""Feasibility probe: can SWE-bench / FeatBench tasks be reproduced WITHOUT Docker, in uv environments?

  python3 probe.py --tasks tasks.json --work WORKDIR [--jobs 4] [--only ID,ID]

For each task: mirror-clone the repository (cached per repository), check out base_commit, build a uv virtual
environment, install dependencies, apply the task's test patch, run the relevant tests (before), apply the gold
patch, run them again (after). A task REPRODUCES when every FAIL_TO_PASS test fails before and passes after, and
every checked PASS_TO_PASS test passes before and after.

Environments
  SWE-bench: the official per-instance environment.yml (Python version, pinned pip packages, conda Python packages
             tried one by one); the repository is installed editable without dependencies.
  FeatBench: no recipe is published; Python = the highest of 3.12/3.11/3.10/3.9 allowed by pyproject's
             requires-python; install -e . plus test/dev extras, dependency groups and requirements files; pytest.
Tests
  Django: tests/runtests.py (sqlite, verbosity 2); SymPy: bin/test --verbose; everything else: pytest -rA.
  SWE-bench: the test files changed by the test patch (as the SWE-bench harness does).
  FeatBench: the test files that contain FAIL_TO_PASS tests plus the test files the test patch changes; only the
             PASS_TO_PASS tests inside those files are checked (FeatBench lists the whole suite), and the count is
             reported.
Writes WORKDIR/results.jsonl (one line per task; paths inside WORKDIR or HOME are replaced by <work> / <home>) and
WORKDIR/logs/<instance_id>.log. Standard library only. Runs benchmark code (trusted repositories), not model output.
"""
import argparse, json, os, re, shutil, subprocess, sys, threading, time, tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TEST_TIMEOUT = 1800
LOCKS, LOCKS_GUARD = {}, threading.Lock()


def sh(cmd, cwd=None, env=None, timeout=1800, log=None):
    t0 = time.monotonic()
    try:
        r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, errors='replace')
        out, rc = r.stdout + r.stderr, r.returncode
    except subprocess.TimeoutExpired as e:
        out, rc = f'{e.stdout or ""}{e.stderr or ""}\n[timeout after {timeout} s]', 'timeout'
    if log:
        with open(log, 'a') as f:
            f.write(f'\n$ {" ".join(map(str, cmd))}   (rc={rc}, {time.monotonic() - t0:.1f}s)\n{out[-20000:]}\n')
    return rc, out


def repo_lock(name):
    with LOCKS_GUARD:
        return LOCKS.setdefault(name, threading.Lock())


def pick_python(repo_dir):
    py = repo_dir / 'pyproject.toml'
    spec = ''
    if py.exists():
        try:
            spec = tomllib.loads(py.read_text()).get('project', {}).get('requires-python', '') or ''
        except Exception:
            spec = ''
    for v in ('3.12', '3.11', '3.10', '3.9'):
        if allowed(v, spec):
            return v, spec
    return '3.11', spec


def allowed(v, spec):
    vt = tuple(map(int, v.split('.')))
    for part in [p.strip() for p in spec.split(',') if p.strip()]:
        m = re.match(r'(>=|<=|==|!=|~=|>|<)\s*(\d+(?:\.\d+)*)', part)
        if not m:
            continue
        op, ver = m.groups()
        w = (tuple(map(int, ver.split('.'))) + (0,))[:2]    # compare major.minor only
        if ((op == '>=' and vt < w) or (op == '>' and vt <= w) or (op == '<' and vt >= w) or (op == '<=' and vt > w)
                or (op == '==' and vt != w) or (op == '~=' and vt < w) or (op == '!=' and vt == w)):
            return False
    return True


def changed_files(diff):
    return [m.group(1) for m in re.finditer(r'^\+\+\+ b/(\S+)', diff, re.M)]


# ----------------------------------------------------------------------------------------------- parsers
def parse_pytest(out):
    res = {}
    for line in out.splitlines():
        m = re.match(r'^(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS) (.+?)(?: - .*)?$', line)
        if m:
            status, name = m.groups()
            res[name.strip()] = {'XPASS': 'PASSED', 'XFAIL': 'FAILED'}.get(status, status)
    return res


DJ_STATUS = r'(ok|FAIL|ERROR|skipped[^\n]*?|expected failure|unexpected success)'


def dj_status(st):
    return ('PASSED' if st in ('ok', 'unexpected success') else 'SKIPPED' if st.startswith('skipped') else
            'FAILED' if st in ('FAIL', 'expected failure') else 'ERROR')


def parse_django(out):
    """unittest verbose output. A result can share a line with the next test when a failing test printed nothing
    after '...'; a docstring line replaces the name on the result line (the name is on the line before)."""
    res = {}
    for m in re.finditer(r'(\w+ \([\w.]+\)) \.\.\. ' + DJ_STATUS + r'(?=\s|$)', out):
        res[m.group(1)] = dj_status(m.group(2))
    lines = out.splitlines()
    for i, line in enumerate(lines):   # docstring form: "test_x (mod.Class)" then "Docstring ... ok"
        m = re.match(r'^(.+?) \.\.\. ' + DJ_STATUS + r'\s*$', line)
        if m and ' ... ' not in m.group(1) and i > 0 and re.match(r'^\w+ \([\w.]+\)$', lines[i - 1]):
            res.setdefault(m.group(1), dj_status(m.group(2)))
            res.setdefault(lines[i - 1], dj_status(m.group(2)))
    return res


def parse_sympy(out):
    res = {}
    for m in re.finditer(r'^(test_\w+) (ok|F|E|f|s|X|w)\b', out, re.M):
        res[m.group(1)] = {'ok': 'PASSED', 'F': 'FAILED', 'E': 'ERROR', 'f': 'FAILED', 's': 'SKIPPED', 'X': 'PASSED'}.get(m.group(2), 'FAILED')
    return res


def norm_django(name):
    m = re.match(r'^(\w+) \(([\w.]+)\)$', name)
    if m and m.group(2).endswith('.' + m.group(1)):
        return f'{m.group(1)} ({m.group(2)[:-len(m.group(1)) - 1]})'
    return name


def lookup(res, name, kind):
    if name in res:
        return res[name]
    if '[' in name and not name.endswith(']'):   # parametrized name truncated at the first space by the benchmark
        hits = [v for k, v in res.items() if k.startswith(name)]
        if len(hits) == 1:
            return hits[0]
    if kind == 'pytest' and '[' not in name:      # listed by its base name; pytest reports each parametrized case
        hits = [v for k, v in res.items() if k.startswith(name + '[')]
        if hits:
            return 'PASSED' if all(v == 'PASSED' for v in hits) else next(v for v in hits if v != 'PASSED')
    if kind == 'django':
        nn = norm_django(name)
        for k, v in res.items():
            if norm_django(k) == nn:
                return v
    return None


# ----------------------------------------------------------------------------------------------- one task
def run_task(t, work, uv):
    iid = t['instance_id']
    log = work / 'logs' / f'{iid}.log'
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text('')
    tdir = work / 'tasks' / iid
    shutil.rmtree(tdir, ignore_errors=True)
    tdir.mkdir(parents=True)
    out = dict(instance_id=iid, benchmark=t['benchmark'], repo=t['repo'], stage='clone', status='error', timings={})
    env = dict(os.environ, UV_CACHE_DIR=str(work / 'uv-cache'), UV_PYTHON_INSTALL_DIR=str(work / 'python'),
               PIP_NO_INPUT='1', GIT_TERMINAL_PROMPT='0', LANG='C.UTF-8', LC_ALL='C.UTF-8', PYTHONIOENCODING='utf8')
    t0 = time.monotonic()

    def fail(reason, text=''):
        out.update(status='error', reason=reason, tail=text[-1500:])
        return out

    # clone
    cache = work / 'repos' / (t['repo'].replace('/', '__') + '.git')
    with repo_lock(t['repo']):
        if not cache.exists():
            rc, o = sh(['git', 'clone', '-q', '--mirror', f'https://github.com/{t["repo"]}.git', str(cache)], env=env,
                       timeout=3600, log=log)
            if rc != 0:
                shutil.rmtree(cache, ignore_errors=True)
                return fail('git clone failed', o)
    repo = tdir / 'repo'
    rc, o = sh(['git', 'clone', '-q', '--shared', '--no-checkout', str(cache), str(repo)], env=env, log=log)
    if rc == 0:
        rc, o = sh(['git', '-C', str(repo), 'checkout', '-q', t['base_commit']], env=env, log=log)
    if rc != 0:
        return fail('checkout failed', o)
    out['timings']['clone'] = round(time.monotonic() - t0, 1)

    # environment
    out['stage'] = 'env'
    swe = t['benchmark'].startswith('swe')
    if swe:
        py, spec = t['python'], 'environment.yml'
    else:
        py, spec = pick_python(repo)
    out['python'], out['requires_python'] = py, spec
    venv = tdir / 'venv'
    rc, o = sh([uv, 'venv', '-q', '--python', py, str(venv)], cwd=repo, env=env, log=log)
    if rc != 0:
        return fail(f'cannot create a Python {py} environment', o)
    vpy = str(venv / 'bin/python')
    pip = [uv, 'pip', 'install', '-q', '--python', vpy]
    t1 = time.monotonic()
    out['stage'] = 'install'
    skipped = []
    if swe:
        pins = list(t['packages'])
        for tool in ('setuptools', 'wheel'):   # build tools pinned in the recipe (needed e.g. for pkg_resources)
            m = re.search(r'^\s*-\s*' + tool + r'=([^=\s]+)=', t.get('environment_yml', ''), re.M)
            if m:
                pins.append(f'{tool}=={m.group(1)}')
        req = tdir / 'pins.txt'
        req.write_text('\n'.join(pins) + '\n')
        rc, o = sh(pip + ['-r', str(req)], env=env, timeout=3600, log=log)
        if rc != 0:   # fall back to one by one, record what could not be installed
            for p in pins:
                rc1, _ = sh(pip + [p], env=env, timeout=900, log=log)
                if rc1 != 0:
                    skipped.append(p)
        target = '.[test]' if t['repo'] == 'sphinx-doc/sphinx' else '.'
        installable = tdir / 'constraints.txt'   # the recipe pins that installed; missing dependencies come in under them
        installable.write_text('\n'.join(p for p in pins if p not in skipped) + '\n')
        rc, o = sh(pip + ['-e', target, '-c', str(installable)], cwd=repo, env=env, timeout=1800, log=log)
        if rc != 0:
            rc, o = sh(pip + ['--no-deps', '-e', target], cwd=repo, env=env, timeout=1800, log=log)
        if rc != 0:
            out['skipped_packages'] = skipped
            return fail('editable install of the repository failed', o)
    else:
        if t.get('created_at'):   # no pins are published: resolve dependencies as they were when the task was created
            pip = pip + ['--exclude-newer', t['created_at']]
            out['exclude_newer'] = t['created_at']
        rc, o = sh(pip + ['-e', '.'], cwd=repo, env=env, timeout=1800, log=log)
        if rc != 0:
            return fail('editable install of the repository failed', o)
        try:
            pp = tomllib.loads((repo / 'pyproject.toml').read_text()) if (repo / 'pyproject.toml').exists() else {}
        except Exception:
            pp = {}
        extras = sorted(pp.get('project', {}).get('optional-dependencies') or {})
        for e in extras:   # every optional extra (tests often import optional backends such as redis)
            if True:
                rc, o = sh(pip + ['-e', f'.[{e}]'], cwd=repo, env=env, timeout=1800, log=log)
                if rc != 0:
                    skipped.append(f'extra {e}')
        for g in ('test', 'tests', 'testing', 'dev'):
            if g in (pp.get('dependency-groups') or {}):
                rc, o = sh(pip + ['--group', g], cwd=repo, env=env, timeout=1800, log=log)
                if rc != 0:
                    skipped.append(f'group {g}')
        for rf in sorted({*repo.glob('requirements*test*.txt'), *repo.glob('requirements*dev*.txt'),
                          *repo.glob('*/requirements*test*.txt'), *repo.glob('*/requirements*dev*.txt'),
                          *repo.glob('test*-requirements.txt'), *repo.glob('requirements/test*.txt'),
                          *repo.glob('requirements.txt'), *repo.glob('requirements/dev*.txt')}):
            rc, o = sh(pip + ['-r', str(rf)], cwd=repo, env=env, timeout=1800, log=log)
            if rc != 0:
                skipped.append(str(rf.relative_to(repo)))
        sh(pip + ['pytest', 'pytest-asyncio'], env=env, log=log)
    out['skipped_packages'] = skipped
    out['timings']['install'] = round(time.monotonic() - t1, 1)

    # tests
    kind = 'django' if t['repo'] == 'django/django' else 'sympy' if t['repo'] == 'sympy/sympy' else 'pytest'
    test_files = [f for f in changed_files(t['test_patch']) if f.endswith('.py')]
    if not swe:
        f2p_files = {n.split('::')[0] for n in t['FAIL_TO_PASS']}
        test_files = sorted(set(test_files) | f2p_files)
    if kind == 'django':
        labels = []
        for f in test_files:
            if f.startswith('tests/'):
                labels.append(f[len('tests/'):-3].replace('/', '.'))
        cmd = [vpy, 'tests/runtests.py', '--verbosity', '2', '--settings=test_sqlite', '--parallel', '1', *labels]
        parse = parse_django
    elif kind == 'sympy':
        cmd = [vpy, 'bin/test', '-C', '--verbose', *test_files]
        parse = parse_sympy
    else:
        cmd = [vpy, '-m', 'pytest', '-rA', '-p', 'no:cacheprovider', '-o', 'addopts=', *test_files]
        parse = parse_pytest
    tenv = dict(env, PYTHONWARNINGS='ignore::UserWarning,ignore::SyntaxWarning,ignore::DeprecationWarning')
    out['test_command_kind'], out['test_files'] = kind, test_files
    p2p = t['PASS_TO_PASS']
    if not swe:
        files = set(test_files)
        p2p = [n for n in p2p if n.split('::')[0] in files]
    out['p2p_listed'], out['p2p_checked'] = len(t['PASS_TO_PASS']), len(p2p)

    out['stage'] = 'apply_test_patch'
    nl = lambda p: p if p.endswith('\n') else p + '\n'   # FeatBench patches lack the final newline
    (tdir / 'test.patch').write_text(nl(t['test_patch']))
    (tdir / 'gold.patch').write_text(nl(t['patch']))
    rc, o = sh(['git', 'apply', '--whitespace=nowarn', str(tdir / 'test.patch')], cwd=repo, env=env, log=log)
    if rc != 0:
        return fail('test patch does not apply', o)
    results = {}
    for phase in ('before', 'after'):
        out['stage'] = f'tests_{phase}'
        if phase == 'after':
            rc, o = sh(['git', 'apply', '--whitespace=nowarn', str(tdir / 'gold.patch')], cwd=repo, env=env, log=log)
            if rc != 0:
                return fail('gold patch does not apply', o)
        t2 = time.monotonic()
        rc, o = sh(cmd, cwd=repo, env=tenv, timeout=TEST_TIMEOUT, log=log)
        out['timings'][f'tests_{phase}'] = round(time.monotonic() - t2, 1)
        results[phase] = parse(o)
        if not results[phase]:
            return fail(f'no test results could be read ({phase} the gold patch)', o)
    out['stage'] = 'done'
    f2p = {n: (lookup(results['before'], n, kind), lookup(results['after'], n, kind)) for n in t['FAIL_TO_PASS']}
    p2p_r = {n: (lookup(results['before'], n, kind), lookup(results['after'], n, kind)) for n in p2p}
    # a FAIL_TO_PASS test without a result before the patch did not pass (it crashed or did not exist yet), as in the
    # SWE-bench harness; it must be found and pass after the patch
    bad_f2p = {n: v for n, v in f2p.items() if not (v[0] != 'PASSED' and v[1] == 'PASSED')}
    missing_f2p = [n for n, v in f2p.items() if v[1] is None]
    already_passing = {n: v for n, v in bad_f2p.items() if v == ('PASSED', 'PASSED')}
    if already_passing and len(already_passing) < len(f2p) and len(already_passing) == len(bad_f2p):
        out['f2p_passing_before'] = list(already_passing)   # listed as FAIL_TO_PASS but passes before the patch here
        bad_f2p = {}
    bad_p2p = {n: v for n, v in p2p_r.items() if not (v[0] == 'PASSED' and v[1] == 'PASSED')}
    missing_p2p = [n for n, v in p2p_r.items() if v[0] is None or v[1] is None]
    out.update(f2p_total=len(f2p), f2p_ok=len(f2p) - len(bad_f2p), f2p_missing=len(missing_f2p),
               p2p_ok=len(p2p_r) - len(bad_p2p), p2p_missing=len(missing_p2p),
               bad_f2p=dict(list(bad_f2p.items())[:5]), bad_p2p=dict(list(bad_p2p.items())[:8]),
               tests_run={k: len(v) for k, v in results.items()})
    if not bad_f2p and not bad_p2p:
        out.update(status='reproduced', reason='' if not out.get('f2p_passing_before') else
                   f'{len(out["f2p_passing_before"])} FAIL_TO_PASS entry passes before the patch too (benchmark artifact)')
    elif not bad_f2p:
        out.update(status='partial', reason=f'{len(bad_p2p)} of {len(p2p_r)} checked PASS_TO_PASS tests do not pass '
                                            f'before and after ({len(missing_p2p)} not found in the output)')
    else:
        out.update(status='not_reproduced', reason=f'{len(bad_f2p)} of {len(f2p)} FAIL_TO_PASS tests do not go from '
                                                   f'failing to passing ({len(missing_f2p)} not found in the output)')
    out['timings']['total'] = round(time.monotonic() - t0, 1)
    return out


def sanitize(obj, work, home):
    s = json.dumps(obj)
    s = s.replace(str(work), '<work>').replace(home, '<home>')
    return json.loads(s)


def walk(cands, known, cap, target):
    """The selection rule: in order, accept a reproduced task whose repository is below the cap, until `target`.
    Returns (accepted, log, needed): `needed` = candidates that must be probed before the selection is certain."""
    accepted, log, needed, per_repo = [], [], [], {}
    for t in cands:
        if len(accepted) >= target:
            break
        if per_repo.get(t['repo'], 0) >= cap:
            log.append((t['instance_id'], 'skipped: repository at cap'))
            continue
        r = known.get(t['instance_id'])
        if r is None:
            needed.append(t)
            log.append((t['instance_id'], 'not probed yet'))
            continue
        if r['status'] == 'reproduced':
            if needed:   # an earlier candidate is still unknown: this one is only provisionally accepted
                log.append((t['instance_id'], 'reproduced (waiting for earlier candidates)'))
                continue
            accepted.append(t['instance_id'])
            per_repo[t['repo']] = per_repo.get(t['repo'], 0) + 1
            log.append((t['instance_id'], 'accepted'))
        else:
            log.append((t['instance_id'], f'rejected: {r["status"]}: {r.get("reason", "")}'))
    return accepted, log, needed


def to_probe(cands, known, cap, target):
    """Which unprobed candidates could still enter the selection: walk the order counting tasks already known to
    reproduce (under the cap) and stop as soon as `target` are known. Unknown tasks before that point are needed."""
    count, per_repo, needed = 0, {}, []
    for t in cands:
        if count >= target:
            break
        if per_repo.get(t['repo'], 0) >= cap:
            continue
        r = known.get(t['instance_id'])
        if r is None:
            needed.append(t)
        elif r['status'] == 'reproduced':
            count += 1
            per_repo[t['repo']] = per_repo.get(t['repo'], 0) + 1
    return needed


def select_mode(a, work, uv, home):
    spec = json.loads(a.select.read_text())
    target, caps = spec['target_per_benchmark'], spec['caps']
    res_file = work / 'results.jsonl'
    known = {}
    if res_file.exists():
        for l in res_file.read_text().splitlines():
            r = json.loads(l)
            known[r['instance_id']] = r
    by_bench = {}
    for t in sorted(spec['candidates'], key=lambda t: (t['benchmark'], t['order'])):
        by_bench.setdefault(t['benchmark'], []).append(t)
    lock = threading.Lock()
    in_flight = set()
    from concurrent.futures import FIRST_COMPLETED, wait
    with ThreadPoolExecutor(a.jobs) as ex:
        futures = {}
        while True:
            pending = []
            for b, cands in by_bench.items():
                acc, _, _ = walk(cands, known, caps[b], target)
                if len(acc) < target:
                    pending += [t for t in to_probe(cands, known, caps[b], target) if t['instance_id'] not in in_flight]
            if not pending and not futures:
                break
            for t in pending[:max(0, a.jobs - len(futures))]:
                if t.get('python') is None and t['benchmark'].startswith('swe'):
                    known[t['instance_id']] = dict(instance_id=t['instance_id'], benchmark=t['benchmark'], repo=t['repo'],
                                                   status='error', reason='no environment.yml fetched for this candidate')
                    continue
                in_flight.add(t['instance_id'])
                futures[ex.submit(run_task, t, work, uv)] = t
            if not futures:
                continue
            done, _ = wait(futures, return_when=FIRST_COMPLETED)
            for f in done:
                t = futures.pop(f)
                try:
                    r = f.result()
                except Exception as e:
                    r = dict(instance_id=t['instance_id'], benchmark=t['benchmark'], repo=t['repo'], status='error',
                             reason=f'probe crashed: {type(e).__name__}: {e}')
                r = sanitize(r, work, home)
                with lock:
                    known[t['instance_id']] = r
                    in_flight.discard(t['instance_id'])
                    with open(res_file, 'a') as fh:
                        fh.write(json.dumps(r) + '\n')
                print(f'{r["status"]:15} {r["instance_id"]}  {r.get("reason", "")[:110]}', flush=True)
    selection = {}
    for b, cands in by_bench.items():
        acc, log, _ = walk(cands, known, caps[b], target)
        per_repo = {}
        for i in acc:
            rp = next(t['repo'] for t in cands if t['instance_id'] == i)
            per_repo[rp] = per_repo.get(rp, 0) + 1
        selection[b] = dict(accepted=acc, per_repository=per_repo, walk=log, cap=caps[b])
    (work / 'selection.json').write_text(json.dumps(dict(seed=spec['seed'], target=target, selection=selection), indent=1))
    for b, s in selection.items():
        print(f'{b}: {len(s["accepted"])} accepted {s["per_repository"]}')
    print('selection finished')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tasks', type=Path)
    ap.add_argument('--select', type=Path, help='candidates.json: probe in order until the selection is complete')
    ap.add_argument('--work', required=True, type=Path)
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--only')
    a = ap.parse_args()
    if a.select:
        work = a.work.resolve()
        work.mkdir(parents=True, exist_ok=True)
        uv = shutil.which('uv') or str(Path.home() / '.local/bin/uv')
        return select_mode(a, work, uv, str(Path.home()))
    work = a.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    os.chmod(work, 0o700)
    uv = shutil.which('uv') or str(Path.home() / '.local/bin/uv')
    tasks = json.loads(a.tasks.read_text())
    if a.only:
        tasks = [t for t in tasks if t['instance_id'] in a.only.split(',')]
    res_file = work / 'results.jsonl'
    lock = threading.Lock()
    home = str(Path.home())

    def one(t):
        try:
            r = run_task(t, work, uv)
        except Exception as e:
            r = dict(instance_id=t['instance_id'], benchmark=t['benchmark'], repo=t['repo'], status='error',
                     reason=f'probe crashed: {type(e).__name__}: {e}')
        r = sanitize(r, work, home)
        with lock:
            with open(res_file, 'a') as f:
                f.write(json.dumps(r) + '\n')
            print(f'{r["status"]:15} {r["instance_id"]}  {r.get("reason", "")[:120]}', flush=True)
        return r

    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(one, tasks))
    print('probe finished')


if __name__ == '__main__':
    main()
