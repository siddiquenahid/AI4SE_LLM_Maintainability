"""Differential test for repository variants: run the original and the variant on the same inputs, compare behavior.

Inputs are the calls that a set of test files makes into the transformed files:
  - the task's own test files (with the hidden test patch applied, as in the test-equivalence check);
  - the other test files in the same directories;
  - test files anywhere in the repository that import a transformed module;
  in that order, at most EXTRA_TEST_FILES beyond the task's own.
difftrace/sitecustomize.py records each call into a function of a transformed file: arguments before the call, the
return value or exception class, and the argument objects (including `self`) after the call. The original is run
TWICE to separate the program's behavior from run-to-run noise (see compare(): values that differ between the two
original runs, such as a clock time or a thread id, are ignored position by position; a function whose number of
calls differs between them is "unstable" and not compared). The variant passes when every compared function has the
same records as the original (same number of calls, the same first MAX_RECORDS records outside the noise), and every
test of the larger test set gets the same result (tests whose result differs between the original runs are left
out). Inlined helpers (decomposition,
duplication) are not compared: the variant calls them less often or not at all, by design.

Coverage is reported, not required: `changed` = functions whose code differs between original and variant (ast),
`exercised` = changed functions that the inputs call at least once in the original. A changed function the tests
never call is not confirmed by this test.
"""
import base64, importlib.util, json, os, re, shutil, zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRACER_DIR = HERE / 'difftrace'
EXTRA_TEST_FILES = 30
_spec = importlib.util.spec_from_file_location('difftrace_tracer', TRACER_DIR / 'sitecustomize.py')
tracer = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tracer)   # install() does nothing here: DIFFTRACE_OUT is not set in this process


def is_test_file(rel):
    name = rel.rsplit('/', 1)[-1]
    return name.endswith('.py') and name != '__init__.py' and (
        name.startswith('test') or name.endswith('_test.py') or name == 'tests.py')


def module_name(rel):
    m = rel[:-3].replace('/', '.')
    m = m[:-len('.__init__')] if m.endswith('.__init__') else m
    return m[len('src.'):] if m.startswith('src.') else m


def imports_module(text, mod):
    parent, _, last = mod.rpartition('.')
    pats = [r'\bimport\s+' + re.escape(mod) + r'\b', r'\bfrom\s+' + re.escape(mod) + r'\s+import\b']
    if parent:
        pats += [r'\bfrom\s+' + re.escape(parent) + r'\s+import\s+[^\n(]*\b' + re.escape(last) + r'\b',
                 r'\bfrom\s+' + re.escape(parent) + r'\s+import\s*\([^)]*\b' + re.escape(last) + r'\b']
    return any(re.search(p, text) for p in pats)


def input_test_files(repo, git, task_files, touched, kind):
    """The task's test files, then siblings, then importers of a transformed module (deterministic order)."""
    tracked = [f for f in git(repo, 'ls-files', '*.py').splitlines() if is_test_file(f)]
    if kind == 'django':
        tracked = [f for f in tracked if f.startswith('tests/')]
    task = list(task_files)
    dirs = {f.rsplit('/', 1)[0] for f in task if '/' in f}
    siblings = sorted(f for f in tracked if f not in task and f.rsplit('/', 1)[0] in dirs)
    mods = [module_name(f) for f in touched]
    importers = []
    for f in sorted(tracked):
        if f in task or f in siblings:
            continue
        try:
            text = (repo / f).read_text(errors='replace')
        except OSError:
            continue
        if any(imports_module(text, m) for m in mods):
            importers.append(f)
    extra = (siblings + importers)[:EXTRA_TEST_FILES]
    return task + extra, dict(task=len(task), siblings=len(siblings), importers=len(importers), extra_used=len(extra))


def deterministic(cmd, kind):
    """The test command with the runner's own random seed fixed (SymPy's runner picks a new seed every run)."""
    if kind == 'sympy' and '--seed' not in cmd:
        i = cmd.index('bin/test') + 1
        return cmd[:i] + ['--seed', '0'] + cmd[i:]
    return cmd


def traced_run(repo, cmd, parse, sh, targets, out_dir, log, timeout):
    """Run cmd with the recorder; returns (function records, test results, problem or None)."""
    out_dir = Path(out_dir)
    shutil.rmtree(out_dir, ignore_errors=True)
    out_dir.mkdir(parents=True)
    env = dict(os.environ, LANG='C.UTF-8', LC_ALL='C.UTF-8', PYTHONIOENCODING='utf8', PYTHONHASHSEED='0',
               PYTHONWARNINGS='ignore::UserWarning,ignore::SyntaxWarning,ignore::DeprecationWarning',
               PYTHONPATH=os.pathsep.join([str(TRACER_DIR)] + ([os.environ['PYTHONPATH']] if os.environ.get('PYTHONPATH') else [])),
               DIFFTRACE_OUT=str(out_dir), DIFFTRACE_ROOT=str(repo), DIFFTRACE_FILES=os.pathsep.join(map(str, targets)))
    rc, out = sh(cmd, cwd=repo, env=env, timeout=timeout, log=log)
    blocks, unreadable = [], []
    for p in sorted(out_dir.glob('*.json')):
        try:
            blocks.append(json.loads(p.read_text()))
        except ValueError:
            unreadable.append(p.name)
    errors = sorted(p.name for p in out_dir.glob('*.error'))
    problem = None
    if rc == 'timeout':
        problem = 'test run timed out'
    elif not blocks:
        problem = 'no call record was written (the test process did not exit normally)'
    elif unreadable or errors:
        problem = f'call records could not be written or read: {(unreadable + errors)[:3]}'
    # several processes (e.g. a test runner that re-executes itself): order their records by content, not by pid
    blocks.sort(key=lambda b: json.dumps(b, sort_keys=True))
    rec = {}
    for b in blocks:
        for f, v in b.items():
            r = rec.setdefault(f, {'calls': 0, 'hashes': [], 'previews': []})
            r['calls'] += v['calls']
            r['hashes'] += v['hashes']
            r['previews'] += v['previews']
    return rec, parse(out), problem


def changed_functions(files, original, variant):
    """file::qualname of functions whose code differs (or that were removed) between original and variant."""
    out = []
    for f in files:
        a, b = original.get(f), variant.get(f)
        if a is None or b is None or a == b:
            continue
        fa = {q: tracer.ast.dump(n) for q, n in tracer.function_nodes(a)}
        fb = {q: tracer.ast.dump(n) for q, n in tracer.function_nodes(b)}
        out += [f'{f}::{q}' for q, d in fa.items() if fb.get(q) != d]
    return sorted(out)


EMPTY = {'calls': 0, 'hashes': [], 'previews': []}
PARTS = ('arguments', 'result', 'state_after')


def _same(x, y):
    return (x or EMPTY)['calls'] == (y or EMPTY)['calls'] and (x or EMPTY)['hashes'] == (y or EMPTY)['hashes']


def _records(r):
    return [json.loads(zlib.decompress(base64.b64decode(p['record']))) for p in r['previews']]


def _noise(a, b, path=()):
    """Positions (paths into a record) where two runs of the original differ: a clock time, a thread id..."""
    if a == b:
        return set()
    if type(a) is list and type(b) is list and len(a) == len(b):
        out = set()
        for i, (x, y) in enumerate(zip(a, b)):
            out |= _noise(x, y, path + (i,))
        return out
    return {path}


def _mismatch(a, v, noise, path=()):
    """First path where the variant's record differs from the original's outside the noise, else None."""
    if path in noise or a == v:
        return None
    if type(a) is list and type(v) is list and len(a) == len(v):
        for i, (x, y) in enumerate(zip(a, v)):
            m = _mismatch(x, y, noise, path + (i,))
            if m is not None:
                return m
        return None
    return path


def _at(rec, path):
    for i in path:
        rec = rec[i]
    return json.dumps(rec, default=str)[:300]


def compare(orig_a, orig_b, var, tests_a, tests_b, tests_v, changed, skip_helpers=()):
    """Functions are compared in one of three ways:
    exact    - both original runs recorded identical calls: the variant's records must be identical (hashes);
    masked   - both original runs made the same number of calls but some values differ (a clock time, a thread
               id): those positions are ignored, record by record, and every other value must be identical;
    unstable - the two original runs made a different number of calls: not compared.
    """
    skip = set(skip_helpers)
    skipped = lambda fid: fid.split('::', 1)[1].split('.')[-1].split('#')[0] in skip
    names = sorted((set(orig_a) | set(orig_b) | set(var)))
    exact, masked, unstable, differing, masked_values = [], [], [], {}, 0
    for f in names:
        a, b, v = orig_a.get(f) or EMPTY, orig_b.get(f) or EMPTY, var.get(f) or EMPTY
        if a['calls'] != b['calls'] or len(a['hashes']) != len(b['hashes']):
            unstable.append(f)
            continue
        if skipped(f):
            continue
        noise = None
        if a['hashes'] != b['hashes']:
            ra, rb = _records(a), _records(b)
            noise = [_noise(x, y) for x, y in zip(ra, rb)]
            masked_values += sum(len(n) for n in noise)
            masked.append(f)
        else:
            exact.append(f)
        if a['calls'] != v['calls'] or len(a['hashes']) != len(v['hashes']):
            differing[f] = dict(calls=(a['calls'], v['calls']), differs_in=['call count'])
            continue
        if noise is None and a['hashes'] == v['hashes']:
            continue
        ra, rv = _records(a), _records(v)
        for i, (x, y) in enumerate(zip(ra, rv)):
            path = _mismatch(x, y, noise[i] if noise is not None else set())
            if path is not None:
                differing[f] = dict(calls=(a['calls'], v['calls']), first_differing_call=i,
                                    differs_in=[PARTS[path[0]]] if path else ['record'],
                                    original=_at(x, path), variant=_at(y, path))
                break
    flaky = {t for t in set(tests_a) | set(tests_b) if tests_a.get(t) != tests_b.get(t)}
    test_diff = {t: (tests_a.get(t), tests_v.get(t)) for t in set(tests_a) | set(tests_v)
                 if t not in flaky and tests_a.get(t) != tests_v.get(t)}
    compared = exact + masked
    called = {f for f, r in orig_a.items() if r['calls']}
    exercised = [f for f in changed if f in called]
    return dict(
        equal=not differing and not test_diff,
        functions_compared=len(compared), functions_exact=len(exact), functions_masked=len(masked),
        masked_values=masked_values,
        calls_compared=sum(len(orig_a[f]['hashes']) for f in compared if f in orig_a),
        calls_total=sum(orig_a[f]['calls'] for f in compared if f in orig_a),
        unstable_functions=unstable,
        skipped_inlined_helpers=sorted(f for f in names if skipped(f)),
        differing_functions=len(differing), differing=dict(list(differing.items())[:5]),
        tests=len(tests_v), flaky_tests=len(flaky), differing_tests=len(test_diff),
        differing_test_examples=dict(list(sorted(test_diff.items()))[:5]),
        changed_functions=len(changed), changed_exercised=len(exercised),
        changed_exercised_compared=len([f for f in exercised if f in compared]),
        changed_not_exercised=[f for f in changed if f not in called][:40],
    )
