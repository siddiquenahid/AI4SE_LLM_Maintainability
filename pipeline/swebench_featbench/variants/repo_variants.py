"""File-level variants of repository tasks (SWE-bench / FeatBench), with behavior checks run in the task's environment.

  PYTHON_WITH_LIBCST repo_variants.py --tasks-root swebench_featbench/tasks --work PROBE_WORK --out OUT [--only ID,ID] [--jobs N]

Tasks are independent (each has its own repository and environment), so --jobs N runs N tasks at a time.

Scope: the Python source files that the task's gold patch touches (only their location is used, never the patch
content). Each transformation in construction/variants/transforms.py (naming, control_flow, decomposition,
duplication) is applied to every touched file; a file the rule does not apply to stays unchanged; if no file
changes, the property is "not applicable" for the task.

Only confirmed changes are kept (proposal: "Any change that we can not confirm to not have any effects on original
functionalities will be skipped"). The differential test can only confirm functions that its inputs call. So the
whole-file variant is made first, then the same rule is applied again limited to the functions that the original's
recorded test runs call (variants_function_level/scoped_transforms.py); if a kept rewrite still changes a function
that is never called (a nested function, an inlined helper on a branch the tests do not take), the functions
containing it are dropped too. The checks below run on this confirmed variant; check.json -> scope records the
whole-file size and the dropped functions.

A variant is kept only if ALL checks pass:
  1. every transformed file compiles with the task's own Python;
  2. test equivalence: with the hidden test patch applied, the task's tests give exactly the same result per test on
     the variant as on the original repository (the bug or missing feature is still there; nothing else changes);
  3. transformed reference: the gold-patched files, transformed the same way, pass every FAIL_TO_PASS test and every
     checked PASS_TO_PASS test (the task stays solvable in the variant);
  4. request names: the variant does not rename or inline an identifier that the problem statement names as code;
  5. differential test (repo_difftest.py): the task's tests plus related test files are run with a call recorder on
     the original (twice, to find nondeterministic functions) and on the variant; every call into the transformed
     files must have the same arguments, result or exception, and argument/object state after the call, and every
     test of the larger set the same result. How many of the changed functions these inputs reach is reported.
Writes OUT/<instance_id>/<transformation>/{variant.patch, reference.patch, check.json} and OUT/summary.json.
variant.patch = original -> variant (touched files); reference.patch = variant -> transformed reference (the
solution expressed in the variant's code). Environments and repositories come from the selection probe
(PROBE_WORK/tasks/<id>/{repo,venv}); test commands and result parsing are the probe's.
"""
import argparse, concurrent.futures, difflib, json, re, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'selection'))
# The LibCST rules (construction/variants/): kept in swebench_featbench/pipeline/; at the repository root only in
# the combined tree that pipeline/run.py builds and copies to the lab machines.
sys.path.insert(0, str(next((p for p in (HERE.parents[1] / 'construction/variants', HERE.parent / 'pipeline/construction/variants')
                              if p.exists()), HERE.parent / 'pipeline/construction/variants')))
sys.path.insert(0, str(HERE.parent / 'variants_function_level'))
import probe  # noqa: E402
import transforms as T  # noqa: E402
import repo_difftest as D  # noqa: E402
import scoped_transforms as S  # noqa: E402


def names_code(name, text):
    if not re.search(r'\b' + re.escape(name) + r'\b', text):
        return False
    if re.search(r'[_0-9]|[a-z][A-Z]', name):
        return True
    return bool(re.search(r'[`\'"]' + re.escape(name) + r'[`\'"(]', text))


def git(repo, *args, check=True):
    r = subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f'git {" ".join(args)}: {r.stderr[-500:]}')
    return r.stdout


def reset(repo, base):
    git(repo, 'checkout', '-q', '-f', base)
    git(repo, 'clean', '-fdq', '-e', '*.egg-info', '-e', '*.dist-info')


def test_setup(t, repo, vpy, test_files=None):
    kind = 'django' if t['repo'] == 'django/django' else 'sympy' if t['repo'] == 'sympy/sympy' else 'pytest'
    test_files = test_files or t['probe']['test_files']
    if kind == 'django':
        labels = [f[len('tests/'):-3].replace('/', '.') for f in test_files if f.startswith('tests/')]
        return kind, [vpy, 'tests/runtests.py', '--verbosity', '2', '--settings=test_sqlite', '--parallel', '1', *labels], probe.parse_django
    if kind == 'sympy':
        return kind, [vpy, 'bin/test', '-C', '--verbose', *test_files], probe.parse_sympy
    return kind, [vpy, '-m', 'pytest', '-rA', '-p', 'no:cacheprovider', '-o', 'addopts=', *test_files], probe.parse_pytest


def run_tests(repo, cmd, parse, log):
    env = dict(__import__('os').environ, LANG='C.UTF-8', LC_ALL='C.UTF-8', PYTHONIOENCODING='utf8',
               PYTHONWARNINGS='ignore::UserWarning,ignore::SyntaxWarning,ignore::DeprecationWarning')
    rc, out = probe.sh(cmd, cwd=repo, env=env, timeout=probe.TEST_TIMEOUT, log=log)
    return parse(out)


def apply_patch(repo, patch_file):
    r = subprocess.run(['git', '-C', str(repo), 'apply', '--whitespace=nowarn', str(patch_file)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f'patch does not apply: {r.stderr[-400:]}')


def touched(gold):
    return [f for f in probe.changed_files(gold) if f.endswith('.py')]


def transform_texts(texts, name, scope=None):
    """Apply a rule to each file's text: to the whole file (scope None) or inside scope[file]'s functions only."""
    infos, content = {}, {}
    for f, src in texts.items():
        if src is None:
            infos[f], content[f] = {'applied': 0, 'note': 'file does not exist at this point'}, None
        elif scope is None:
            content[f], infos[f] = T.apply(name, src)
        elif not scope.get(f):
            infos[f], content[f] = {'applied': 0, 'note': 'no confirmed function'}, src
        else:
            content[f], infos[f] = S.apply(name, src, scope[f], ())
    return infos, content


def transform_files(repo, files, name, scope=None):
    """Transform each file in place; returns per-file info, the removed/renamed identifiers, count, contents."""
    texts = {f: (repo / f).read_text() if (repo / f).exists() else None for f in files}
    infos, content = transform_texts(texts, name, scope)
    removed, applied = [], 0
    for f, info in infos.items():
        if info['applied']:
            (repo / f).write_text(content[f])
            applied += info['applied']
            if name == 'naming':
                removed += [r['old'] for r in info.get('renamed', [])]
            elif name in ('decomposition', 'duplication'):
                removed += info.get('helpers', [])
    return infos, removed, applied, content


def _references(node, name):
    return any((isinstance(n, D.tracer.ast.Name) and n.id == name) or (isinstance(n, D.tracer.ast.Attribute) and n.attr == name)
               for n in D.tracer.ast.walk(node))


def confirmed_scope(files, original, name, called):
    """The functions whose rewrites the differential test can confirm (see the module docstring)."""
    _, whole = transform_texts(original, name)
    whole_changed = D.changed_functions(files, original, whole)
    # start from the called functions that the whole-file variant changes: confirming only removes changes, it never
    # adds a rewrite the whole-file rule did not make
    keep = set(called) & set(whole_changed)
    scope = {f: sorted({fid.split('::', 1)[1].split('#')[0] for fid in keep if fid.startswith(f + '::')})
             for f in files if original.get(f) is not None}
    dropped = []
    for _ in range(10):
        _, content = transform_texts(original, name, scope)
        changed = D.changed_functions(files, original, content)
        unconfirmed = [c for c in changed if c not in called]
        if not unconfirmed:
            return scope, content, dict(whole_file_changed_functions=len(whole_changed), changed_functions=len(changed),
                                        dropped_functions=sorted(set(dropped)),
                                        not_called=sorted(set(whole_changed) - set(called)))
        for c in unconfirmed:
            f, q = c.split('::', 1)
            q = q.split('#')[0]
            nodes = dict(D.tracer.function_nodes(original[f]))
            # drop the confirmed functions that contain the unconfirmed one (it is nested in them) ...
            drop = {t for t in scope[f] if q == t or q.startswith(t + '.')}
            # ... and, when it is a helper the rule removed (inlined), the confirmed functions that call it
            if content.get(f) is not None and q not in dict(D.tracer.function_nodes(content[f])):
                drop |= {t for t in scope[f] if t in nodes and _references(nodes[t], q.split('.')[-1])}
            if not drop:   # cannot attribute the change: confirm nothing in this file
                drop = set(scope[f])
            scope[f] = [t for t in scope[f] if t not in drop]
            dropped += [f'{f}::{t}' for t in drop]
    raise RuntimeError('confirmed scope did not converge')


def unified(files, a, b):
    """A git-style patch from content a to content b (dicts file -> text; None = file absent)."""
    out = []
    for f in files:
        x, y = a.get(f), b.get(f)
        if x == y:
            continue
        out += difflib.unified_diff((x or '').splitlines(True), (y or '').splitlines(True),
                                    f'a/{f}' if x is not None else '/dev/null', f'b/{f}' if y is not None else '/dev/null')
    return ''.join(out)


def compiles(repo, files, vpy):
    r = subprocess.run([vpy, '-c', 'import sys,ast\nfor f in sys.argv[1:]: compile(open(f).read(), f, "exec")', *files],
                       cwd=repo, capture_output=True, text=True)
    return r.returncode == 0, r.stderr[-800:]


def one_task(t, folder, work, out):
    iid = t['instance_id']
    tdir = work / 'tasks' / iid
    repo, vpy = tdir / 'repo', str(tdir / 'venv/bin/python')
    log = out / iid / 'tests.log'
    (out / iid).mkdir(parents=True, exist_ok=True)
    log.write_text('')
    gold, testp = folder / 'gold.patch', folder / 'test.patch'
    files = touched(gold.read_text())
    problem = (folder / 'problem_statement.md').read_text() if (folder / 'problem_statement.md').exists() else ''
    kind, cmd, parse = test_setup(t, repo, vpy)
    summary = dict(instance_id=iid, benchmark=t['benchmark'], repo=t['repo'], touched_files=files, results={})
    # baselines: original (bug present) and original + gold patch
    reset(repo, t['base_commit'])
    original = {f: (repo / f).read_text() if (repo / f).exists() else None for f in files}
    apply_patch(repo, testp)
    base = run_tests(repo, cmd, parse, log)
    # differential-test inputs: the original, recorded twice
    dt_files, dt_info = D.input_test_files(repo, git, t['probe']['test_files'], files, kind)
    dt_cmd = D.deterministic(test_setup(t, repo, vpy, dt_files)[1], kind)
    targets = [repo / f for f in files if (repo / f).exists()]
    trace_dir = work / 'difftrace' / iid
    orig_a, tests_a, prob_a = D.traced_run(repo, dt_cmd, parse, probe.sh, targets, trace_dir / 'a', log, probe.TEST_TIMEOUT)
    orig_b, tests_b, prob_b = D.traced_run(repo, dt_cmd, parse, probe.sh, targets, trace_dir / 'b', log, probe.TEST_TIMEOUT)
    summary['differential_inputs'] = dict(test_files=dt_files, **dt_info, tests=len(tests_a),
                                          functions_called=sum(1 for r in orig_a.values() if r['calls']),
                                          calls=sum(r['calls'] for r in orig_a.values()), problems=[p for p in (prob_a, prob_b) if p])
    reset(repo, t['base_commit'])
    apply_patch(repo, gold)
    apply_patch(repo, testp)
    base_fixed = run_tests(repo, cmd, parse, log)
    summary['baseline_tests'] = len(base)
    for name in T.TRANSFORMS:
        t0 = time.monotonic()
        res = dict(transformation=name)
        try:
            # the variant: only changes the differential test can confirm (functions the original's tests call)
            reset(repo, t['base_commit'])
            called = {f for f, r in orig_a.items() if r['calls']} if not (prob_a or prob_b) else set()
            scope, _, scope_info = confirmed_scope(files, original, name, called)
            res['scope'] = dict(scope_info, confirmed_functions=scope)
            infos, removed, applied, vcontent = transform_files(repo, files, name, scope)
            res['files'] = infos
            if not applied:
                whole = scope_info['whole_file_changed_functions']
                res['status'] = 'not_applicable'
                if whole:
                    res['reasons'] = [f'none of the {whole} functions the rule changes is called by the tests']
                summary['results'][name] = res
                print(f'{iid:40} {name:14} {res["status"]:15} {"; ".join(res.get("reasons", []))[:110]}', flush=True)
                continue
            vdiff = git(repo, 'diff')
            ok, err = compiles(repo, files, vpy)
            checks = {'compiles': ok}
            if ok:
                apply_patch(repo, testp)
                vres = run_tests(repo, cmd, parse, log)
                diff = {k: (base.get(k), vres.get(k)) for k in set(base) | set(vres) if base.get(k) != vres.get(k)}
                checks['test_equivalence'] = dict(equal=not diff and bool(vres), tests=len(vres), differing=len(diff),
                                                  examples=dict(list(diff.items())[:5]))
                # the differential test (same state: variant + hidden test patch)
                var_rec, tests_v, prob_v = D.traced_run(repo, dt_cmd, parse, probe.sh, targets, trace_dir / name, log,
                                                        probe.TEST_TIMEOUT)
                skip = removed if name in ('decomposition', 'duplication') else []
                dt = D.compare(orig_a, orig_b, var_rec, tests_a, tests_b, tests_v,
                               D.changed_functions(files, original, vcontent), skip)
                dt['problems'] = [p for p in (prob_a, prob_b, prob_v) if p]
                dt['passes'] = dt['equal'] and not dt['problems']
                checks['differential'] = dt
                # the transformed reference
                reset(repo, t['base_commit'])
                apply_patch(repo, gold)
                rinfos, _, _, rcontent = transform_files(repo, files, name, scope)
                apply_patch(repo, testp)
                rres = run_tests(repo, cmd, parse, log)
                f2p = {n: probe.lookup(rres, n, kind) for n in t['FAIL_TO_PASS']}
                p2p_names = t['PASS_TO_PASS']
                if not t['benchmark'].startswith('swe'):
                    files_t = set(t['probe']['test_files'])
                    p2p_names = [n for n in p2p_names if n.split('::')[0] in files_t]
                p2p = {n: probe.lookup(rres, n, kind) for n in p2p_names}
                bad = {n: v for n, v in {**f2p, **p2p}.items() if v != 'PASSED'}
                checks['transformed_reference'] = dict(passes=not bad, f2p=len(f2p), p2p=len(p2p),
                                                       failing=dict(list(bad.items())[:5]))
                # reference.patch = variant -> transformed reference (the fix written in the variant's code)
                (out / iid / name).mkdir(parents=True, exist_ok=True)
                (out / iid / name / 'reference.patch').write_text(unified(files, vcontent, rcontent))
            named = sorted({n for n in removed if names_code(n, problem)})
            checks['request_names_kept'] = not named
            res['checks'] = checks
            reasons = []
            if not ok:
                reasons.append(f'does not compile: {err[-200:]}')
            else:
                if not checks['test_equivalence']['equal']:
                    reasons.append(f'test results differ from the original ({checks["test_equivalence"]["differing"]} tests)')
                if not checks['transformed_reference']['passes']:
                    reasons.append('transformed reference does not pass the task')
                dt = checks['differential']
                if dt['problems']:
                    reasons.append(f'differential test could not run: {"; ".join(dt["problems"])}')
                elif not dt['equal']:
                    reasons.append(f'differential test: {dt["differing_functions"]} functions and '
                                   f'{dt["differing_tests"]} tests behave differently from the original')
            if named:
                reasons.append(f'renames or inlines identifiers the problem statement names: {named}')
            res.update(status='rejected' if reasons else 'accepted', reasons=reasons)
            (out / iid / name).mkdir(parents=True, exist_ok=True)
            (out / iid / name / 'variant.patch').write_text(vdiff)
            res['variant_patch_lines'] = sum(1 for l in vdiff.splitlines() if l[:1] in '+-' and l[:3] not in ('+++', '---'))
        except Exception as e:
            res.update(status='error', reasons=[f'{type(e).__name__}: {e}'[:400]])
        res['seconds'] = round(time.monotonic() - t0, 1)
        (out / iid / name).mkdir(parents=True, exist_ok=True)
        (out / iid / name / 'check.json').write_text(json.dumps(res, indent=1) + '\n')
        summary['results'][name] = res
        print(f'{iid:40} {name:14} {res["status"]:15} {"; ".join(res.get("reasons", []))[:110]}', flush=True)
    reset(repo, t['base_commit'])
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tasks-root', required=True, type=Path)
    ap.add_argument('--work', required=True, type=Path)
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--only')
    ap.add_argument('--jobs', type=int, default=1)
    a = ap.parse_args()
    index = json.loads((a.tasks_root / 'index.json').read_text())
    if a.only:
        index = [t for t in index if t['instance_id'] in a.only.split(',')]
    work, out = a.work.resolve(), a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    def run(entry):
        folder = a.tasks_root.resolve() / entry['folder'].split('tasks/', 1)[1]   # absolute: git runs inside the repo
        t = json.loads((folder / 'task.json').read_text())
        try:
            return one_task(t, folder, work, out)
        except Exception as e:
            print(f'{entry["instance_id"]}: task failed: {e}', flush=True)
            return dict(instance_id=entry['instance_id'], error=f'{type(e).__name__}: {e}'[:400])
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool:
        summaries = list(pool.map(run, index))   # results in index order
    text = json.dumps(summaries, indent=1).replace(str(work), '<work>').replace(str(Path.home()), '<home>')
    (out / 'summary.json').write_text(text + '\n')
    print('repo variants finished')


if __name__ == '__main__':
    main()
