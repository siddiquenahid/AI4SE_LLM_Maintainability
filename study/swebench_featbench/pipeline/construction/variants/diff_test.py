"""Differential test: run an original program and a variant on the same inputs and compare what they do.

  python3 diff_test.py record ORIGINAL.py CASES.pkl TESTFILE_OR_CODE...   # collect inputs (from the tests + mutants)
  python3 diff_test.py replay PROGRAM.py CASES.pkl OUT.json                 # run every input, write observations

Inputs come from executing the task's dataset tests against the ORIGINAL program: every outermost call the tests
make into the program (functions, methods with the object's state before the call, constructors) is pickled.
Asserts are turned into plain evaluations so a failing check (e.g. the target bug) does not stop collection.
Each recorded call is then mutated (numbers +-1/0/-1/x2, strings ''/reversed/+'a', lists []/reversed/[:-1]...).

replay loads PROGRAM.py as module "source" (so pickled objects bind to that program's classes) and records for each
case: the return value, the exception class, printed output, and the arguments and object state after the call,
all in a canonical form. Two programs behave the same on these inputs iff their replay files are equal (cases that
time out in either program are left out of the comparison). Standard library only. Runs trusted benchmark code.
"""
import ast, contextlib, io, itertools, json, math, pickle, random, re, signal, sys, types

ADDRESS = re.compile(r' at 0x[0-9a-fA-F]+')
MAX_CASES, MUTANTS_PER_CALL, CALL_SECONDS, MAX_TIMEOUTS_PER_TARGET = 1500, 12, 1.0, 3


class CallTimeout(BaseException):  # not catchable by `except Exception` in test code
    pass


def _alarm(signum, frame):
    raise CallTimeout()


def load(path):
    mod = types.ModuleType('source')
    mod.__file__ = str(path)
    sys.modules['source'] = mod
    exec(compile(open(path).read(), 'source.py', 'exec'), mod.__dict__)
    return mod


def targets(mod):
    """(qualname, owner, attr) for functions and methods defined in the program."""
    out = []
    for name, obj in list(vars(mod).items()):
        if isinstance(obj, types.FunctionType) and obj.__module__ == 'source':
            out.append((name, mod, name))
        elif isinstance(obj, type) and obj.__module__ == 'source':
            for a, f in list(vars(obj).items()):
                if isinstance(f, types.FunctionType):
                    out.append((f'{name}.{a}', obj, a))
    return out


class _Unassert(ast.NodeTransformer):
    def visit_Assert(self, node):
        t = ast.Try(body=[ast.Expr(node.test)],
                    handlers=[ast.ExceptHandler(type=ast.Name('Exception', ast.Load()), name=None, body=[ast.Pass()])],
                    orelse=[], finalbody=[])
        return ast.copy_location(t, node)


def _statements(code):
    tree = _Unassert().visit(ast.parse(code))
    out = []
    for s in tree.body:  # flatten `if True:` / `if __name__ == ...` wrappers used by the datasets
        if isinstance(s, ast.If) and not s.orelse:
            out.extend(s.body)
        else:
            out.append(s)
    return [ast.fix_missing_locations(ast.Module(body=[s], type_ignores=[])) for s in out]


def record(orig, out, test_sources):
    mod = load(orig)
    cases, depth = [], [0]

    def wrap(qual, f, is_method, is_init):
        def w(*a, **k):
            if depth[0] == 0 and len(cases) < MAX_CASES:
                try:
                    kind = 'init' if is_init else ('method' if is_method else 'func')
                    payload = (a[1:], k) if is_init else (a, k)
                    cases.append((qual, kind, pickle.dumps(payload)))
                except Exception:
                    pass
            depth[0] += 1
            try:
                return f(*a, **k)
            finally:
                depth[0] -= 1
        w.__wrapped_original__ = f
        return w

    originals = {}
    for qual, owner, attr in targets(mod):
        f = getattr(owner, attr) if owner is mod else vars(owner)[attr]
        originals[qual] = (owner, attr, f)
        setattr(owner, attr, wrap(qual, f, owner is not mod, owner is not mod and attr == '__init__'))
    signal.signal(signal.SIGALRM, _alarm)
    ns = dict(vars(mod))
    for src in test_sources:
        for stmt in _statements(src):
            signal.setitimer(signal.ITIMER_REAL, 5)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    exec(compile(stmt, 'tests.py', 'exec'), ns)
            except BaseException:
                pass
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
    for qual, (owner, attr, f) in originals.items():
        setattr(owner, attr, f)
    recorded = len(cases)
    rng = random.Random(20261123)
    for qual, kind, blob in list(cases[:recorded]):
        a, k = pickle.loads(blob)
        start = 1 if kind == 'method' else 0
        made = 0
        for i in range(start, len(a)):
            for mv in mutate(a[i], rng):
                if made >= MUTANTS_PER_CALL or len(cases) >= MAX_CASES:
                    break
                b = list(a)
                b[i] = mv
                try:
                    cases.append((qual, kind, pickle.dumps((tuple(b), k))))
                    made += 1
                except Exception:
                    pass
    # unique cases, stable order
    seen, uniq = set(), []
    for c in cases:
        if c not in seen:
            seen.add(c)
            uniq.append(c)
    pickle.dump(uniq, open(out, 'wb'))
    print(json.dumps({'recorded_calls': recorded, 'cases': len(uniq)}))


def mutate(x, rng):
    if isinstance(x, bool):
        return [not x]
    if isinstance(x, int):
        return [0, 1, -1, x + 1, x - 1, 2 * x, -x]
    if isinstance(x, float):
        return [0.0, -x, x + 1.5, x / 2]
    if isinstance(x, str):
        return ['', x[::-1], x + 'a', x[1:], x.upper(), x + x]
    if isinstance(x, list):
        out = [[], x[::-1], x[:-1], x + x[:1]]
        if x and all(isinstance(e, (int, float)) and not isinstance(e, bool) for e in x):
            out.append([e + 1 for e in x])
            out.append(sorted(x))
        return out
    if isinstance(x, tuple):
        return [tuple(x[::-1]), tuple(x[:-1])]
    if isinstance(x, dict):
        return [{}, dict(list(x.items())[:-1])]
    return []


def canon(x, depth=0, seen=None):
    seen = set() if seen is None else seen
    if depth > 12:
        return '<depth>'
    if x is None or isinstance(x, (bool, int, str, bytes)):
        return [type(x).__name__, ADDRESS.sub(' at 0x?', repr(x))]   # object addresses differ between runs
    if isinstance(x, float):
        return ['float', 'nan' if math.isnan(x) else repr(x)]
    if id(x) in seen:
        return '<cycle>'
    seen = seen | {id(x)}
    if isinstance(x, (list, tuple)):
        return [type(x).__name__, [canon(e, depth + 1, seen) for e in x]]
    if isinstance(x, dict):
        items = [[canon(k, depth + 1, seen), canon(v, depth + 1, seen)] for k, v in x.items()]
        return ['dict', items]  # insertion order is behavior too
    if isinstance(x, (set, frozenset)):
        return [type(x).__name__, sorted(json.dumps(canon(e, depth + 1, seen)) for e in x)]
    if isinstance(x, types.GeneratorType):
        return ['generator', [canon(e, depth + 1, seen) for e in itertools.islice(x, 1000)]]
    if isinstance(x, (types.FunctionType, types.MethodType, type)):
        return ['callable', getattr(x, '__qualname__', '?')]
    if hasattr(x, '__dict__'):
        return ['object', type(x).__qualname__, canon(vars(x), depth + 1, seen)]
    if hasattr(type(x), '__slots__'):
        return ['object', type(x).__qualname__, [canon(getattr(x, s, None), depth + 1, seen) for s in type(x).__slots__]]
    return ['other', type(x).__qualname__, ADDRESS.sub(' at 0x?', repr(x))[:200]]


def replay(prog, cases_file, out):
    mod = load(prog)
    cases = pickle.load(open(cases_file, 'rb'))
    signal.signal(signal.SIGALRM, _alarm)
    results, timeouts = [], {}
    for qual, kind, blob in cases:
        random.seed(0)
        obs = {}
        if timeouts.get(qual, 0) >= MAX_TIMEOUTS_PER_TARGET:
            results.append({'timeout': True, 'not_run': True})
            continue
        try:
            a, k = pickle.loads(blob)
        except Exception as e:
            results.append({'unpickle_error': type(e).__name__})
            continue
        buf = io.StringIO()
        signal.setitimer(signal.ITIMER_REAL, CALL_SECONDS)
        try:
            with contextlib.redirect_stdout(buf):
                if kind == 'init':
                    r = getattr(mod, qual.split('.')[0])(*a, **k)
                elif kind == 'method':
                    r = getattr(type(a[0]), qual.split('.', 1)[1])(*a, **k)
                else:
                    r = getattr(mod, qual)(*a, **k)
            signal.setitimer(signal.ITIMER_REAL, 0)
            obs['return'] = canon(r)
        except CallTimeout:
            obs = {'timeout': True}
            timeouts[qual] = timeouts.get(qual, 0) + 1
        except RecursionError:
            obs['raise'] = 'RecursionError'
        except BaseException as e:
            obs['raise'] = type(e).__name__
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
        if 'timeout' not in obs:
            try:
                obs['stdout'] = ADDRESS.sub(' at 0x?', buf.getvalue()[:5000])
                obs['args_after'] = canon(a)
                obs['kwargs_after'] = canon(k)
            except Exception as e:
                obs['canon_error'] = type(e).__name__
        results.append(obs)
    json.dump(results, open(out, 'w'))


def compare(a_file, b_file):
    a, b = json.load(open(a_file)), json.load(open(b_file))
    if len(a) != len(b):
        return dict(equal=False, reason='different case counts')
    compared = mismatches = skipped = 0
    first = None
    for i, (x, y) in enumerate(zip(a, b)):
        if x.get('timeout') or y.get('timeout'):
            skipped += 1
            continue
        compared += 1
        if x != y:
            mismatches += 1
            first = first if first is not None else dict(case=i, original=x, variant=y)
    return dict(equal=mismatches == 0, compared=compared, mismatches=mismatches, timeouts_skipped=skipped,
                first_mismatch=first)


if __name__ == '__main__':
    sys.setrecursionlimit(5000)
    cmd = sys.argv[1]
    if cmd == 'record':
        record(sys.argv[2], sys.argv[3], [open(p).read() if p.endswith('.py') else p for p in sys.argv[4:]])
    elif cmd == 'replay':
        replay(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        raise SystemExit(__doc__)
