"""Call recorder for the repository differential test (loaded through PYTHONPATH as sitecustomize).

Active only when DIFFTRACE_OUT is set (a directory). DIFFTRACE_FILES lists the transformed source files
(os.pathsep-separated absolute paths), DIFFTRACE_ROOT the repository. Every call into a function defined in one of them is recorded as
  [arguments before the call, result or exception class, the same argument objects after the call]
in a canonical form built WITHOUT running any of the program's own code: no __repr__, __eq__, __len__, __iter__,
properties, __class__ or __getattr__ of program objects is called (types are checked on type(o) with issubclass,
never with isinstance, which reads __class__). Object state is read through the __dict__ and slot descriptors of the
object's type; builtin containers are read with the builtin methods. The first MAX_RECORDS calls
per function are kept (a hash per record and per part, and the record itself, compressed); later calls are only counted. At exit the process writes
DIFFTRACE_OUT/<pid>.json. Functions are identified as <file relative to the root>::<qualified name> (from Python's ast,
so the same id in the original and the variant even when line numbers move).
Normalized so that two runs of the same code agree: object addresses, UUIDs and temporary paths in text are replaced
by placeholders; dict items and object attributes are compared sorted by key (so a change that only reorders a dict
is not detected); Python's `random` is made deterministic (_deterministic_random). Standard library only; works on Python 3.6+.
"""
import ast, atexit, base64, hashlib, json, os, random, re, sys, threading, types, zlib

MAX_RECORDS, MAX_DEPTH, MAX_NODES, MAX_ITEMS, MAX_STR, PREVIEW = 150, 4, 1500, 40, 300, 400
ADDRESS = re.compile(r'0x[0-9a-fA-F]{6,}')
UUID = re.compile(r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}')
TEMP = re.compile(r'(?:/tmp|/var/tmp|/private/var/folders|/var/folders)/[^\s\'"]+')
SAFE_REPR_MODULES = {'datetime', 'decimal', 'fractions', 'pathlib', 'uuid', 're', 'ipaddress', 'enum'}
OPAQUE = (types.FunctionType, types.BuiltinFunctionType, types.MethodType, types.ModuleType, types.CodeType,
          types.GeneratorType, types.FrameType, types.TracebackType, type)


def function_nodes(src):
    """[(qualname, ast node)] for every function in source order; a repeated qualname gets #2, #3..."""
    out, seen = [], {}

    def walk(node, prefix):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                q = prefix + ch.name
                seen[q] = seen.get(q, 0) + 1
                out.append((q if seen[q] == 1 else '%s#%d' % (q, seen[q]), ch))
                walk(ch, q + '.')
            elif isinstance(ch, ast.ClassDef):
                walk(ch, prefix + ch.name + '.')
            else:
                walk(ch, prefix)
    walk(ast.parse(src), '')
    return out


def qualnames(src):
    """{line: qualname} for the def line and first decorator line of every function."""
    out = {}
    for name, node in function_nodes(src):
        for ln in [node.lineno] + [d.lineno for d in node.decorator_list]:
            out.setdefault(ln, name)
    return out


def _hash(text):
    return hashlib.sha1(text.encode('utf-8', 'replace')).hexdigest()[:16]


def _tname(t):
    return _text('%s.%s' % (getattr(t, '__module__', '?'), getattr(t, '__qualname__', getattr(t, '__name__', '?'))))


def _text(s):
    s = TEMP.sub('<tmp>', UUID.sub('<uuid>', ADDRESS.sub('0x?', s)))
    return s if len(s) <= MAX_STR else '%s...(%d)' % (s[:MAX_STR], len(s))


def _state(o, t):
    """(name, value) pairs of an object's instance dict and slots, read through the type's own descriptors."""
    pairs = []
    for cls in t.__mro__:
        d = cls.__dict__.get('__dict__')
        if d is not None:
            if type(d).__name__ == 'getset_descriptor':
                try:
                    inst = d.__get__(o, t)
                    if type(inst) is dict:
                        pairs += list(dict.items(inst))
                except Exception:
                    pass
            break
    for cls in t.__mro__:
        slots = cls.__dict__.get('__slots__')
        if slots is None:
            continue
        for s in ([slots] if isinstance(slots, str) else list(slots)):
            if not isinstance(s, str) or s in ('__dict__', '__weakref__'):
                continue
            key = '_%s%s' % (cls.__name__.lstrip('_'), s) if s.startswith('__') and not s.endswith('__') else s
            desc = cls.__dict__.get(key)
            if desc is not None and type(desc).__name__ == 'member_descriptor':
                try:
                    pairs.append((s, desc.__get__(o, t)))
                except AttributeError:
                    pairs.append((s, '<unset>'))
    return pairs


def canon(o, depth=MAX_DEPTH, budget=None, path=None):
    budget = budget if budget is not None else [MAX_NODES]
    path = path if path is not None else set()
    budget[0] -= 1
    if budget[0] < 0:
        return '<budget>'
    t = type(o)
    if o is None or t in (bool, int, float, complex):
        return repr(o)
    if t is str:
        return 's:' + _text(o)
    if t in (bytes, bytearray):
        return 'b:' + _text(repr(bytes(o[:MAX_STR])))
    if issubclass(t, OPAQUE):
        return '<%s %s>' % (t.__name__, _text(getattr(o, '__qualname__', getattr(o, '__name__', ''))))
    if depth <= 0:
        return '<%s>' % _tname(t)
    if id(o) in path:
        return '<cycle %s>' % _tname(t)
    path.add(id(o))
    try:
        sub = lambda x: canon(x, depth - 1, budget, path)
        if issubclass(t, dict):
            items = sorted(([sub(k), sub(v)] for k, v in dict.items(o)), key=lambda kv: json.dumps(kv[0], sort_keys=True))
            return ['dict', _tname(t), len(items), items[:MAX_ITEMS]]
        if issubclass(t, (list, tuple)):
            items = list(list.__iter__(o)) if issubclass(t, list) else list(tuple.__iter__(o))
            return ['seq', _tname(t), len(items), [sub(x) for x in items[:MAX_ITEMS]]]
        if issubclass(t, (set, frozenset)):
            items = sorted(json.dumps(sub(x), sort_keys=True)
                           for x in (set.__iter__(o) if issubclass(t, set) else frozenset.__iter__(o)))
            return ['set', _tname(t), len(items), items[:MAX_ITEMS]]
        if issubclass(t, BaseException):
            return ['exc', _tname(t), sub(BaseException.args.__get__(o))]
        if getattr(t, '__module__', None) in SAFE_REPR_MODULES:
            try:
                return ['repr', _tname(t), _text(repr(o))]
            except Exception:
                return '<%s>' % _tname(t)
        state = sorted(([k if type(k) is str else sub(k), sub(v)] for k, v in _state(o, t)),
                       key=lambda kv: json.dumps(kv[0], sort_keys=True))
        return ['obj', _tname(t), state[:MAX_ITEMS]]
    finally:
        path.discard(id(o))


class Recorder:
    def __init__(self, files, out, root):
        self.out, self.cwd = out, os.getcwd()
        self.files = {}
        for f in files:
            try:
                rel = os.path.relpath(os.path.realpath(f), os.path.realpath(root)).replace(os.sep, '/')
                with open(f) as fh:
                    self.files[os.path.realpath(f)] = {ln: rel + '::' + q for ln, q in qualnames(fh.read()).items()}
            except Exception:
                pass
        self.codes, self.data, self.lock = {}, {}, threading.Lock()

    def fid(self, code):
        v = self.codes.get(code)
        if v is None:
            v = False
            if not code.co_name.startswith('<'):
                fn = code.co_filename
                fn = os.path.realpath(fn if os.path.isabs(fn) else os.path.join(self.cwd, fn))
                lines = self.files.get(fn)
                if lines is not None:
                    v = lines.get(code.co_firstlineno, False)
            self.codes[code] = v
        return v

    def trace(self, frame, event, arg):
        if event != 'call':
            return None
        name = self.fid(frame.f_code)
        if not name:
            return None
        with self.lock:
            entry = self.data.setdefault(name, [0, [], []])
            entry[0] += 1
            keep = len(entry[1]) < MAX_RECORDS
        if not keep:
            return None
        code = frame.f_code
        n = code.co_argcount + code.co_kwonlyargcount + bool(code.co_flags & 4) + bool(code.co_flags & 8)
        loc = frame.f_locals
        args = [(a, loc[a]) for a in code.co_varnames[:n] if a in loc]
        before = [[a, canon(v)] for a, v in args]
        raised = [None]

        def local(frame, event, arg):
            if event == 'exception':
                raised[0] = _tname(arg[0])
            elif event == 'line':
                raised[0] = None
            elif event == 'return':
                outcome = ['raise', raised[0]] if raised[0] else ['return', canon(arg)]
                record = [before, outcome, [[a, canon(v)] for a, v in args]]
                parts = [json.dumps(x, sort_keys=True, default=str) for x in record]
                h = [_hash(x) for x in parts]
                full = base64.b64encode(zlib.compress(json.dumps(record, default=str).encode('utf-8', 'replace'), 6))
                with self.lock:
                    entry[1].append(_hash(''.join(h)))
                    entry[2].append({'arguments': h[0], 'result': h[1], 'state_after': h[2],
                                     'result_preview': parts[1][:PREVIEW], 'record': full.decode('ascii')})
            return local
        return local

    def forked(self):
        # a forked child starts with empty records (its parent writes the calls made before the fork)
        self.data, self.lock = {}, threading.Lock()

    def dump(self):
        sys.settrace(None)
        path = os.path.join(self.out, '%d.json' % os.getpid())
        try:
            with open(path + '.part', 'w') as f:
                json.dump({k: {'calls': v[0], 'hashes': v[1], 'previews': v[2]} for k, v in self.data.items()}, f)
            os.replace(path + '.part', path)   # a reader never sees a half-written file
        except Exception as e:
            with open(path + '.error', 'w') as f:
                f.write(repr(e))


def _deterministic_random():
    """The same random inputs for the original and the variant: the global generator is seeded with 0, and every
    random.Random() created without a seed gets the seed 'difftrace-<n>' (n = creation order) instead of OS entropy."""
    counter = [0]
    original_seed = random.Random.seed

    def seed(self, a=None, *args, **kwargs):
        if a is None:
            counter[0] += 1
            a = 'difftrace-%d' % counter[0]
        return original_seed(self, a, *args, **kwargs)
    random.Random.seed = seed
    random.seed(0)


def install():
    out = os.environ.get('DIFFTRACE_OUT')
    if not out:
        return
    files = [f for f in os.environ.get('DIFFTRACE_FILES', '').split(os.pathsep) if f]
    rec = Recorder(files, out, os.environ.get('DIFFTRACE_ROOT') or os.getcwd())
    _deterministic_random()
    if hasattr(os, 'register_at_fork'):
        os.register_at_fork(after_in_child=rec.forked)
    atexit.register(rec.dump)
    threading.settrace(rec.trace)
    sys.settrace(rec.trace)


install()
