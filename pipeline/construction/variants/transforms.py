"""Behavior-preserving transformations that each change one maintainability property (proposal section 4).

Each transformation takes Python source and returns (new_source, info). info["applied"] is the number of
rewrites; 0 means the property is not applicable to this program and no variant is made. Formatting and
comments outside the rewritten nodes are kept (LibCST). The transformations never look at tasks, tests or
reference solutions; behavior is checked afterwards by validate.py.

  naming         descriptive local variable names -> neutral names v1, v2, ... (parameters, attributes, globals,
                 class members and names that may be looked up dynamically are left alone)
  control_flow   conditions nested more deeply: `if a and b:` -> nested ifs; `elif` -> `else: if`;
                 early-exit guard `if c: return/raise/continue/break` + rest -> `if c: ... else: rest`
  decomposition  helper functions called from exactly one place are inlined into their caller
  duplication    helper functions called from two or more places are copied into every caller
                 (public helpers stay defined for outside callers; private _helpers are removed once inlined)

Only helpers whose body is a single `return <expression>` are inlined, and only at call sites whose arguments
are names, constants or attribute chains (so substituting them cannot change evaluation order or side effects).
Needs libcst (construction/variants/requirements.lock); the run pipeline does not.
"""
import re

import libcst as cst
from libcst import matchers as m
from libcst.metadata import (ComprehensionScope, FunctionScope, MetadataWrapper, ParentNodeProvider,
                             ScopeProvider)

TRANSFORMS = ('naming', 'control_flow', 'decomposition', 'duplication')
DYNAMIC_CALLS = {'locals', 'vars', 'eval', 'exec', 'globals', 'getattr', 'setattr', 'delattr', '__import__'}


def all_identifiers(module):
    names = set()

    class V(cst.CSTVisitor):
        def visit_Name(self, node):
            names.add(node.value)
    module.visit(V())
    return names


def contains(node, matcher):
    return bool(m.findall(node, matcher))


# ----------------------------------------------------------------------------------------------- naming
class _Rename(cst.CSTTransformer):
    def __init__(self, mapping):
        self.mapping = mapping  # id(Name node) -> new name

    def leave_Name(self, original, updated):
        new = self.mapping.get(id(original))
        return updated.with_changes(value=new) if new else updated


def _debug_fstring_names(node):
    """Names inside f-string `{x=}` fields: renaming them would change the printed text."""
    out = set()
    for e in m.findall(node, m.FormattedStringExpression()):
        if e.equal is not None:
            out |= {n.value for n in m.findall(e.expression, m.Name())}
    return out


def naming(src):
    module = cst.parse_module(src)
    wrapper = MetadataWrapper(module)
    scopes = wrapper.resolve(ScopeProvider)
    parents = wrapper.resolve(ParentNodeProvider)
    mod = wrapper.module
    used = all_identifiers(mod)
    skipped_functions = set()
    for fn in m.findall(mod, m.FunctionDef()):
        calls = {c.func.value for c in m.findall(fn, m.Call(func=m.Name()))}
        if calls & DYNAMIC_CALLS or contains(fn, m.Global() | m.Nonlocal()):
            skipped_functions.add(fn)
    debug_names = _debug_fstring_names(mod)

    def owning_function(scope):
        while scope is not None and not isinstance(scope, FunctionScope):
            if not isinstance(scope, ComprehensionScope):
                return None
            scope = scope.parent
        return scope

    candidates = []  # (position key, scope, name)
    seen = set()
    for node, scope in scopes.items():
        if not isinstance(scope, (FunctionScope, ComprehensionScope)) or id(scope) in seen:
            continue
        seen.add(id(scope))
        fscope = owning_function(scope)
        if fscope is None or fscope.node in skipped_functions:
            continue
        # a function nested in a skipped function is skipped too
        p = fscope.node
        skip = False
        while p is not None:
            if p in skipped_functions:
                skip = True
                break
            p = parents.get(p)
        if skip:
            continue
        for a in scope.assignments:
            if type(a).__name__ != 'Assignment' or not isinstance(a.node, cst.Name):
                continue
            par = parents.get(a.node)
            if isinstance(par, (cst.Param, cst.FunctionDef, cst.ClassDef)):
                continue
            name = a.name
            if (len(name) < 2 or name == '_' or name.startswith('__') or re.fullmatch(r'v\d+', name)
                    or name in debug_names):
                continue
            candidates.append((a.node, scope, name))

    mapping, renamed, counter = {}, [], 0
    done = set()
    for node, scope, name in candidates:
        if (id(scope), name) in done:
            continue
        done.add((id(scope), name))
        if any(type(a).__name__ != 'Assignment' or not isinstance(a.node, cst.Name)
               or isinstance(parents.get(a.node), (cst.Param, cst.FunctionDef, cst.ClassDef))
               for a in scope.assignments[name]):
            continue  # the same name is also a parameter / nested def / import in this scope
        counter += 1
        while f'v{counter}' in used:
            counter += 1
        new = f'v{counter}'
        for a in scope.assignments[name]:
            mapping[id(a.node)] = new
            for ref in a.references:
                if isinstance(ref.node, cst.Name):
                    mapping[id(ref.node)] = new
        renamed.append({'old': name, 'new': new})
    if not mapping:
        return src, {'applied': 0}
    out = mod.visit(_Rename(mapping)).code
    stale = sorted({r['old'] for r in renamed if re.search(r'(#|"""|\'\'\')[^\n]*\b' + re.escape(r['old']) + r'\b', src)})
    return out, {'applied': len(renamed), 'renamed': renamed, 'names_in_comments_or_docstrings': stale}


# ------------------------------------------------------------------------------------------ control flow
TERMINATORS = (cst.Return, cst.Raise, cst.Continue, cst.Break)


def _ends_with_exit(body):
    stmts = body.body
    if not stmts:
        return False
    last = stmts[-1]
    if isinstance(body, cst.SimpleStatementSuite):
        return isinstance(last, TERMINATORS)
    return isinstance(last, cst.SimpleStatementLine) and isinstance(last.body[-1], TERMINATORS)


def _ws(node):
    """`if(x)` is valid only while the test keeps its parentheses; give rewritten tests a space."""
    if isinstance(node, cst.If) and not node.test.lpar and not node.whitespace_before_test.value:
        return node.with_changes(whitespace_before_test=cst.SimpleWhitespace(' '))
    return node


def _space(test, node):
    """`if(x)` is valid only while the test keeps its parentheses."""
    ws = node.whitespace_before_test
    return ws if (ws.value or test.lpar) else cst.SimpleWhitespace(' ')


def _and_operands(expr):
    if isinstance(expr, cst.BooleanOperation) and isinstance(expr.operator, cst.And) and not expr.lpar:
        return _and_operands(expr.left) + _and_operands(expr.right)
    return [expr]


class _ControlFlow(cst.CSTTransformer):
    def __init__(self):
        self.depth = 0  # inside a function body
        self.counts = {'split_and': 0, 'elif_to_else_if': 0, 'guard_to_else': 0}

    def visit_FunctionDef(self, node):
        self.depth += 1

    def leave_FunctionDef(self, original, updated):
        self.depth -= 1
        return updated

    def visit_ClassDef(self, node):
        self.depth_stack = getattr(self, 'depth_stack', []) + [self.depth]
        self.depth = 0  # class bodies are not rewritten (methods are, via visit_FunctionDef)

    def leave_ClassDef(self, original, updated):
        self.depth = self.depth_stack.pop()
        return updated

    def leave_If(self, original, updated):
        if not self.depth:
            return updated
        if isinstance(updated.orelse, cst.If):  # elif -> else: if
            self.counts['elif_to_else_if'] += 1
            updated = updated.with_changes(orelse=cst.Else(body=cst.IndentedBlock(body=[updated.orelse])))
        ops = _and_operands(updated.test)
        if updated.orelse is None and len(ops) > 1:
            self.counts['split_and'] += len(ops) - 1
            inner = updated.with_changes(test=ops[-1], leading_lines=[], whitespace_before_test=_space(ops[-1], updated))
            for op in reversed(ops[1:-1]):
                inner = cst.If(test=op, body=cst.IndentedBlock(body=[inner]))
            updated = updated.with_changes(test=ops[0], body=cst.IndentedBlock(body=[inner]),
                                           whitespace_before_test=_space(ops[0], updated))
        return _ws(updated)

    def _guards(self, stmts):
        stmts = list(stmts)
        for i, s in enumerate(stmts):
            if (isinstance(s, cst.If) and s.orelse is None and i + 1 < len(stmts) and _ends_with_exit(s.body)):
                rest = self._guards(stmts[i + 1:])
                self.counts['guard_to_else'] += 1
                return stmts[:i] + [s.with_changes(orelse=cst.Else(body=cst.IndentedBlock(body=rest)))]
        return stmts

    def leave_IndentedBlock(self, original, updated):
        if not self.depth:
            return updated
        return updated.with_changes(body=self._guards(updated.body))


def control_flow(src):
    module = cst.parse_module(src)
    t = _ControlFlow()
    out = module.visit(t).code
    n = sum(t.counts.values())
    return (out, {'applied': n, 'rewrites': t.counts}) if n else (src, {'applied': 0})


# ------------------------------------------------------------------------------------ helper inlining
SIMPLE_ARG = m.Name() | m.Integer() | m.Float() | m.SimpleString() | m.Attribute()
FORBIDDEN_IN_BODY = (m.Lambda() | m.ListComp() | m.SetComp() | m.DictComp() | m.GeneratorExp() | m.NamedExpr()
                     | m.Yield() | m.Await() | m.Call(func=m.Name('super')))


def _simple_arg(e):
    if isinstance(e, cst.Attribute):
        return _simple_arg(e.value)
    if isinstance(e, cst.UnaryOperation) and isinstance(e.operator, cst.Minus):
        return isinstance(e.expression, (cst.Integer, cst.Float))
    return isinstance(e, (cst.Name, cst.Integer, cst.Float, cst.SimpleString))


def _helper_expr(fn):
    """The returned expression if fn is `def f(params): [docstring] return <expr>` with plain params."""
    if fn.decorators or fn.asynchronous:
        return None
    ps = fn.params
    if isinstance(ps.star_arg, (cst.Param, cst.ParamStar)) or ps.kwonly_params \
            or ps.star_kwarg or ps.posonly_params or any(p.default for p in ps.params):
        return None
    body = list(fn.body.body) if isinstance(fn.body, cst.IndentedBlock) else []
    if body and m.matches(body[0], m.SimpleStatementLine(body=[m.Expr(m.SimpleString() | m.ConcatenatedString())])):
        body = body[1:]
    if len(body) != 1 or not m.matches(body[0], m.SimpleStatementLine(body=[m.Return()])):
        return None
    expr = body[0].body[0].value
    if expr is None or contains(expr, FORBIDDEN_IN_BODY):
        return None
    if any(isinstance(n, cst.Name) and n.value == fn.name.value for n in m.findall(expr, m.Name())):
        return None  # recursive
    return expr


def _strip_attr_names(expr):
    """Names that are attribute names (x.<name>) are not variables."""
    return {id(a.attr) for a in m.findall(expr, m.Attribute())}


def _inline(src, want):
    module = cst.parse_module(src)
    wrapper = MetadataWrapper(module)
    scopes = wrapper.resolve(ScopeProvider)
    parents = wrapper.resolve(ParentNodeProvider)
    mod = wrapper.module
    top = [s for s in mod.body if isinstance(s, cst.FunctionDef)]
    classes = [s for s in mod.body if isinstance(s, cst.ClassDef)]
    method_names = {}
    for c in classes:
        for s in c.body.body:
            if isinstance(s, cst.FunctionDef):
                method_names.setdefault(s.name.value, []).append(c)

    helpers = {}  # key -> dict(fn, expr, params, kind, cls)
    for fn in top:
        expr = _helper_expr(fn)
        if expr is not None:
            helpers[('func', fn.name.value)] = dict(fn=fn, expr=expr, params=[p.name.value for p in fn.params.params],
                                                    kind='func', cls=None)
    for c in classes:
        for fn in c.body.body:
            if not isinstance(fn, cst.FunctionDef) or len(method_names[fn.name.value]) != 1:
                continue
            expr = _helper_expr(fn)
            ps = [p.name.value for p in fn.params.params]
            if expr is not None and ps and ps[0] == 'self' and not fn.name.value.startswith('__'):
                helpers[('method', c.name.value, fn.name.value)] = dict(fn=fn, expr=expr, params=ps, kind='method', cls=c)

    def enclosing(node, kind):
        p = parents.get(node)
        while p is not None and not isinstance(p, kind):
            p = parents.get(p)
        return p

    def free_names(h):
        attr_ids = _strip_attr_names(h['expr'])
        return {n.value for n in m.findall(h['expr'], m.Name()) if id(n) not in attr_ids} - set(h['params'])

    # call sites
    sites = {k: [] for k in helpers}
    other_refs = {k: 0 for k in helpers}
    for call in m.findall(mod, m.Call()):
        f = call.func
        key = None
        if isinstance(f, cst.Name) and ('func', f.value) in helpers:
            sc = scopes.get(f)
            if sc is not None and any(getattr(a, 'node', None) is helpers[('func', f.value)]['fn'] for a in sc[f.value]):
                key = ('func', f.value)
        elif m.matches(f, m.Attribute(value=m.Name('self'), attr=m.Name())):
            caller_cls = enclosing(call, cst.ClassDef)
            if caller_cls is not None and ('method', caller_cls.name.value, f.attr.value) in helpers:
                key = ('method', caller_cls.name.value, f.attr.value)
        if key is None:
            continue
        h = helpers[key]
        caller = enclosing(call, cst.FunctionDef)
        ok = caller is not None and caller is not h['fn']
        params = h['params'][1:] if h['kind'] == 'method' else h['params']
        args = list(call.args)
        if ok and (len(args) != len(params) or any(a.star or a.keyword for a in args)
                   or not all(_simple_arg(a.value) for a in args)):
            ok = False
        if ok and h['kind'] == 'method':
            cps = [p.name.value for p in caller.params.params]
            ok = bool(cps) and cps[0] == 'self'
        if ok:  # free names of the helper must not be shadowed at the call site
            sc = scopes.get(call)
            for name in free_names(h) - ({'self'} if h['kind'] == 'method' else set()):
                s = sc
                while s is not None and not s.__class__.__name__ == 'GlobalScope':
                    if name in s.assignments and s.assignments[name]:
                        ok = False
                    s = getattr(s, 'parent', None)
            # every parameter must be used, so dropping an argument evaluation cannot change behavior
            used = {n.value for n in m.findall(h['expr'], m.Name())}
            if not set(params) <= used:
                ok = False
        if ok:
            sites[key].append(call)
        else:
            other_refs[key] += 1

    chosen = {k for k, v in sites.items() if v and other_refs[k] == 0
              and ((want == 'decomposition' and len(v) == 1) or (want == 'duplication' and len(v) >= 2))}
    if not chosen:
        return src, {'applied': 0}

    replace = {}
    for k in chosen:
        h = helpers[k]
        for call in sites[k]:
            if h['kind'] == 'method':
                params, args = h['params'], [cst.Name('self')] + [a.value for a in call.args]
            else:
                params, args = h['params'], [a.value for a in call.args]
            mapping = dict(zip(params, args))
            attr_ids = _strip_attr_names(h['expr'])

            class Sub(cst.CSTTransformer):
                def leave_Name(self, original, updated):
                    if id(original) in attr_ids:
                        return updated
                    return mapping.get(original.value, updated)
            new = h['expr'].visit(Sub())
            atomic = isinstance(new, (cst.Call, cst.Name, cst.Attribute, cst.Subscript, cst.Integer, cst.Float,
                                      cst.SimpleString, cst.List, cst.Dict, cst.Set))   # not Tuple: `a, b` needs ( )
            if not new.lpar and not atomic:   # parentheses only where precedence could otherwise change
                new = new.with_changes(lpar=[cst.LeftParen()], rpar=[cst.RightParen()])
            replace[id(call)] = new.with_changes(lpar=list(call.lpar) + list(new.lpar),
                                                 rpar=list(new.rpar) + list(call.rpar)) if call.lpar else new

    # Public helpers stay defined (public interfaces are unchanged, proposal section 4); only their uses inside the
    # program are inlined. Private helpers (_name) are removed once inlined everywhere.
    remove_defs = {id(helpers[k]['fn']) for k in chosen if k[-1].startswith('_') and not k[-1].startswith('__')}
    names = [k[-1] for k in sorted(chosen) if id(helpers[k]['fn']) in remove_defs]

    class Apply(cst.CSTTransformer):
        def leave_Call(self, original, updated):
            return replace.get(id(original), updated)

        def leave_FunctionDef(self, original, updated):
            return cst.RemovalSentinel.REMOVE if id(original) in remove_defs else updated

    out_mod = mod.visit(Apply())
    out = out_mod.code
    # a removed helper must not be referenced anywhere else (e.g. passed as a value)
    if any(re.search(r'\b' + re.escape(n) + r'\b', out) for n in names):
        return src, {'applied': 0, 'note': 'helper name still referenced after inlining'}
    return out, {'applied': sum(len(sites[k]) for k in chosen), 'helpers': sorted(k[-1] for k in chosen),
                 'removed_private_helpers': names, 'kept_public_helpers': sorted(k[-1] for k in chosen if k[-1] not in names),
                 'call_sites': {k[-1]: len(sites[k]) for k in chosen}}


def decomposition(src):
    return _inline(src, 'decomposition')


def duplication(src):
    return _inline(src, 'duplication')


def apply(name, src):
    return {'naming': naming, 'control_flow': control_flow, 'decomposition': decomposition,
            'duplication': duplication}[name](src)
