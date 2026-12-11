"""python-probe-stage9: dataset assertion script + probe calls compared with the recorded reference run.

evaluate() and run() are copied from stage9-expansion/grade.py and qualify.py; only path resolution
changed (paths come from the task folder; the worker is vendor/worker.py).
"""
import ast, json, os, subprocess, sys, tempfile
from pathlib import Path

WORKER = Path(__file__).resolve().parent / 'vendor' / 'worker.py'


def equal(a, b):
    if type(a) != type(b): return False
    if isinstance(a, dict): return a.keys() == b.keys() and all(equal(a[k], b[k]) for k in a)
    if isinstance(a, list): return len(a) == len(b) and all(equal(x, y) for x, y in zip(a, b))
    return a == b


def run(source, spec, cases, test=True):
    payload = dict(source=str(source), entry=spec['entry'], cases=cases, test=spec['tests'] if test else '',
                   check=spec['dataset'] in ['humaneval-plus', 'humanevalfix-python'], contract=spec.get('contract') or '')
    with tempfile.TemporaryDirectory(prefix='stage9-') as d:
        f = Path(d) / 'request.json'
        f.write_text(json.dumps(payload))
        r = subprocess.run([sys.executable, '-B', str(WORKER), str(f)], cwd=d, capture_output=True, text=True, timeout=10,
                           env={**os.environ, 'PYTHONHASHSEED': '0', 'PYTHONDONTWRITEBYTECODE': '1'})
        try:
            return dict(json.loads(r.stdout), exit_code=r.returncode)
        except Exception:
            return dict(initialization_error='invalid worker result', stderr=r.stderr[:2000], stdout=r.stdout[:1000])


def observed(result):
    return [dict(id=c['id'], observed=c.get('observed'), invalid_contract=c.get('invalid_contract', False),
                 censored=c.get('censored', False)) for c in result.get('cases', [])]


def grade(ctx, v, text):
    g = ctx.spec
    if len(text.encode()) > 256000:
        return {'passed': False, 'reason': 'answer size'}
    if g['task_type'] == 'masked_completion':
        c = g['region_correspondence'][v]
        source = ctx.path(c['prefix_path']).read_text() + text + ctx.path(c['suffix_path']).read_text()
    else:
        source = text
    try:
        ast.parse(source)
    except SyntaxError:
        return dict(passed=False, syntax_passed=False)
    r = g['qualification_pair']
    log = r['logs']['reference' if g['task_type'] in ['feature_edit', 'bug_repair'] else 'starting'][v]
    expected = json.loads(ctx.path(log).read_text())
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / 'candidate.py'
        p.write_text(source)
        try:
            actual = run(p, r['spec'], r['cases'])
        except BaseException as e:
            return dict(passed=False, syntax_passed=True, reason=type(e).__name__)
    a = observed(actual)
    b = observed(expected)
    wrong = [x['id'] for x, y in zip(b, a) if x != y]
    return dict(passed=bool(actual.get('tests', {}).get('passed') and a and equal(a, b)), syntax_passed=True,
                dataset_tests_passed=bool(actual.get('tests', {}).get('passed')), wrong_cases=wrong,
                exact_match=text == ctx.path(g['reference_paths'][v]).read_text())
