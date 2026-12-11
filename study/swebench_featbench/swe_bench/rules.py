"""The four rules of the full SWE-bench run: naming, control_flow_extended, decomposition, duplication.

naming, decomposition and duplication are exactly the rules of construction/variants/transforms.py (whole file) and
variants_function_level/scoped_transforms.py (limited to target functions). Neither file is modified.

control_flow_extended = the three rewrites of the old control_flow rule plus five more, all inside functions only:
  old  split_and          `if a and b:` -> `if a:` + nested `if b:`
  old  elif_to_else_if    `elif c:` -> `else:` + nested `if c:`
  old  guard_to_else      `if c: return/raise/continue/break` + rest -> `if c: ... else: rest`
  A    invert_and_swap    `if c: X else: Y` -> `if not (c): Y else: X`  (`if not c: X else: Y` -> `if c: Y else: X`)
  B    bool_return_to_if  `return <always True/False>` -> `if <it>: return True else: return False`; only for `not ...`,
                          `in`/`not in`/`is`/`is not` comparisons and isinstance/issubclass/callable/hasattr/bool calls
                          (not when the module defines one of those names)
  C    single_exit        a function that ends in an if/else chain whose branches all end in `return <value>` (or
                          raise), with no other return, gets one exit: each `return v` -> `result = v`, then one
                          `return result` at the end. The name is unused in the module. Skipped for generators and
                          for functions that call locals/vars/eval/exec/... (a new local would be visible there)
  D    ternary_to_if      `x = a if c else b` (one plain-name target) -> `if c: x = a else: x = b`
  E    de_morgan          `if/while not (a and b):` -> `not a or not b`; `not (a or b)` -> `not a and not b`
Each rewrite keeps the evaluation order and the number of evaluations of every expression. Whatever they get wrong,
the five checks of the run (compiles, test equivalence, transformed reference, issue names, differential test) catch.
Needs libcst (construction/variants/requirements.lock).
"""
import sys
from pathlib import Path

import libcst as cst

HERE = Path(__file__).resolve().parent
SF = HERE.parent
for _p in (SF.parent / 'construction/variants', SF / 'pipeline/construction/variants'):
    if _p.exists():
        sys.path.insert(0, str(_p))
        break
sys.path.insert(0, str(SF / 'variants_function_level'))
import transforms as base  # noqa: E402
import scoped_transforms as scoped  # noqa: E402

TRANSFORMS = ('naming', 'control_flow_extended', 'decomposition', 'duplication')
BOOL_CALLS = {'isinstance', 'issubclass', 'callable', 'hasattr', 'bool'}
BOOL_COMPARE = (cst.In, cst.NotIn, cst.Is, cst.IsNot)
RESULT_NAMES = ('result', 'retval', 'return_value')


def _module_defs(module):
    """Names the module binds at top level (a module-level `isinstance = ...` would make B unsafe)."""
    out = set()
    for s in module.body:
        if isinstance(s, (cst.FunctionDef, cst.ClassDef)):
            out.add(s.name.value)
        elif isinstance(s, cst.SimpleStatementLine):
            for x in s.body:
                if isinstance(x, (cst.Import, cst.ImportFrom)) and not isinstance(x.names, cst.ImportStar):
                    for a in x.names:
                        n = a.asname.name if a.asname else a.name
                        out.add(cst.Module([]).code_for_node(n).split('.')[0])
                elif isinstance(x, cst.Assign):
                    out |= {t.target.value for t in x.targets if isinstance(t.target, cst.Name)}
    return out


def _is_not(e):
    return isinstance(e, cst.UnaryOperation) and isinstance(e.operator, cst.Not)


def _negate(e):
    if _is_not(e) and not e.lpar:
        return e.expression
    if isinstance(e, (cst.Name, cst.Attribute, cst.Call, cst.Subscript)) or e.lpar:
        return cst.UnaryOperation(cst.Not(), e)
    return cst.UnaryOperation(cst.Not(), e.with_changes(lpar=[cst.LeftParen()], rpar=[cst.RightParen()]))


def _trim(block):
    """No blank line right after a block header (comment lines stay)."""
    if not isinstance(block, cst.IndentedBlock) or not block.body:
        return block
    first = block.body[0]
    lines = list(first.leading_lines)
    while lines and lines[0].comment is None:
        lines.pop(0)
    return block.with_changes(body=[first.with_changes(leading_lines=lines), *block.body[1:]])


def _operands(e, op):
    if isinstance(e, cst.BooleanOperation) and isinstance(e.operator, op) and not e.lpar:
        return _operands(e.left, op) + _operands(e.right, op)
    return [e]


def _de_morgan(test):
    if not _is_not(test) or not isinstance(test.expression, cst.BooleanOperation):
        return None
    inner = test.expression
    old = type(inner.operator)
    new = cst.Or if old is cst.And else cst.And
    terms = [cst.UnaryOperation(cst.Not(), o) for o in _operands(inner.with_changes(lpar=[], rpar=[]), old)]
    out = terms[0]
    for t in terms[1:]:
        out = cst.BooleanOperation(left=out, operator=new(), right=t)
    return out.with_changes(lpar=test.lpar, rpar=test.rpar)


class _Returns(cst.CSTVisitor):
    """Returns and yields of one function body, not of nested functions, classes or lambdas."""
    def __init__(self):
        self.returns, self.yields, self.dynamic = 0, False, False

    def visit_FunctionDef(self, node):
        return False

    def visit_ClassDef(self, node):
        return False

    def visit_Lambda(self, node):
        return False

    def visit_Return(self, node):
        self.returns += 1

    def visit_Yield(self, node):
        self.yields = True

    def visit_Call(self, node):
        if isinstance(node.func, cst.Name) and node.func.value in base.DYNAMIC_CALLS:
            self.dynamic = True


def _tail(stmts, name):
    """Replace the final returns of a statement list by assignments to name: (new statements, count) or None."""
    if not stmts:
        return None
    last = stmts[-1]
    if isinstance(last, cst.SimpleStatementLine):
        r = last.body[-1]
        if isinstance(r, cst.Return) and r.value is not None:
            assign = cst.Assign(targets=[cst.AssignTarget(cst.Name(name))], value=r.value, semicolon=r.semicolon)
            return [*stmts[:-1], last.with_changes(body=[*last.body[:-1], assign])], 1
        if isinstance(r, cst.Raise):
            return list(stmts), 0
        return None
    if isinstance(last, cst.If) and isinstance(last.body, cst.IndentedBlock) and last.orelse is not None:
        b = _tail(list(last.body.body), name)
        if b is None:
            return None
        o = last.orelse
        if isinstance(o, cst.Else) and isinstance(o.body, cst.IndentedBlock):
            e = _tail(list(o.body.body), name)
            new_o = None if e is None else o.with_changes(body=o.body.with_changes(body=e[0]))
        elif isinstance(o, cst.If):
            e = _tail([o], name)
            new_o = None if e is None else e[0][0]
        else:
            return None
        if e is None:
            return None
        return [*stmts[:-1], last.with_changes(body=last.body.with_changes(body=b[0]), orelse=new_o)], b[1] + e[1]
    return None


class _Extended(base._ControlFlow):
    def __init__(self, targets, used, shadowed):
        super().__init__()
        self.counts.update(invert_and_swap=0, bool_return_to_if=0, single_exit=0, ternary_to_if=0, de_morgan=0)
        self.targets = None if targets is None else set(targets)
        self.stack, self.used, self.shadowed = [], set(used), shadowed
        self.result_name = next((n for n in RESULT_NAMES if n not in self.used), None)
        k = 1
        while self.result_name is None:
            if f'result_{k}' not in self.used:
                self.result_name = f'result_{k}'
            k += 1

    def active(self):
        if not self.depth:
            return False
        return self.targets is None or scoped.in_targets('.'.join(self.stack), self.targets)

    def visit_ClassDef(self, node):
        self.stack.append(node.name.value)
        return super().visit_ClassDef(node)

    def leave_ClassDef(self, original, updated):
        self.stack.pop()
        return super().leave_ClassDef(original, updated)

    def visit_FunctionDef(self, node):
        self.stack.append(node.name.value)
        return super().visit_FunctionDef(node)

    def leave_FunctionDef(self, original, updated):
        act = self.active()
        self.stack.pop()
        updated = super().leave_FunctionDef(original, updated)
        return self._single_exit(updated) if act else updated

    # A, E, then the old rewrites
    def leave_If(self, original, updated):
        if not self.active():
            return updated
        if isinstance(updated.orelse, cst.Else):
            self.counts['invert_and_swap'] += 1
            updated = updated.with_changes(test=_negate(updated.test), body=_trim(updated.orelse.body),
                                           orelse=updated.orelse.with_changes(body=_trim(updated.body)))
        dm = _de_morgan(updated.test)
        if dm is not None:
            self.counts['de_morgan'] += 1
            updated = updated.with_changes(test=dm)
        elif_lines = updated.orelse.leading_lines if isinstance(updated.orelse, cst.If) else None
        updated = super().leave_If(original, updated)
        if elif_lines is not None and isinstance(updated.orelse, cst.Else):
            # a blank line before `elif` goes before the new `else:`, not inside it
            updated = updated.with_changes(orelse=updated.orelse.with_changes(leading_lines=elif_lines,
                                                                              body=_trim(updated.orelse.body)))
        return updated

    def leave_While(self, original, updated):
        if not self.active():
            return updated
        dm = _de_morgan(updated.test)
        if dm is None:
            return updated
        self.counts['de_morgan'] += 1
        return base._ws(updated.with_changes(test=dm))

    def leave_IndentedBlock(self, original, updated):
        return super().leave_IndentedBlock(original, updated) if self.active() else updated

    def _guards(self, stmts):
        """The old guard_to_else, without a blank line right after the new `else:` (comment lines stay)."""
        stmts = list(stmts)
        for i, s in enumerate(stmts):
            if isinstance(s, cst.If) and s.orelse is None and i + 1 < len(stmts) and base._ends_with_exit(s.body):
                rest = self._guards(stmts[i + 1:])
                lines = list(rest[0].leading_lines)
                while lines and lines[0].comment is None:
                    lines.pop(0)
                rest[0] = rest[0].with_changes(leading_lines=lines)
                self.counts['guard_to_else'] += 1
                return stmts[:i] + [s.with_changes(orelse=cst.Else(body=cst.IndentedBlock(body=rest)))]
        return stmts

    # B and D: one statement on its own line becomes an if/else
    def _always_bool(self, e):
        if _is_not(e):
            return True
        if isinstance(e, cst.Comparison):
            return all(isinstance(c.operator, BOOL_COMPARE) for c in e.comparisons)
        return (isinstance(e, cst.Call) and isinstance(e.func, cst.Name) and e.func.value in BOOL_CALLS
                and e.func.value not in self.shadowed)

    def _if_else(self, line, test, yes, no):
        def block(stmt, header=None):
            kw = {} if header is None else {'header': header}
            return cst.IndentedBlock(body=[cst.SimpleStatementLine(body=[stmt])], **kw)
        return base._ws(cst.If(test=test, body=block(yes, line.trailing_whitespace), orelse=cst.Else(body=block(no)),
                               leading_lines=line.leading_lines))

    def leave_SimpleStatementLine(self, original, updated):
        if not self.active() or len(updated.body) != 1:
            return updated
        s = updated.body[0]
        if isinstance(s, cst.Return) and s.value is not None and self._always_bool(s.value):
            self.counts['bool_return_to_if'] += 1
            return self._if_else(updated, s.value, cst.Return(cst.Name('True')), cst.Return(cst.Name('False')))
        if (isinstance(s, cst.Assign) and len(s.targets) == 1 and isinstance(s.targets[0].target, cst.Name)
                and isinstance(s.value, cst.IfExp) and not isinstance(s.value.test, cst.Lambda)):
            v, tgt = s.value, s.targets
            self.counts['ternary_to_if'] += 1
            return self._if_else(updated, v.test, cst.Assign(targets=tgt, value=v.body),
                                 cst.Assign(targets=tgt, value=v.orelse))
        return updated

    # C
    def _single_exit(self, fn):
        if not isinstance(fn.body, cst.IndentedBlock):
            return fn
        r = _Returns()
        fn.body.visit(r)
        if r.yields or r.dynamic or r.returns < 2:
            return fn
        t = _tail(list(fn.body.body), self.result_name)
        if t is None or t[1] != r.returns:
            return fn
        self.counts['single_exit'] += 1
        ret = cst.SimpleStatementLine(body=[cst.Return(cst.Name(self.result_name))])
        return fn.with_changes(body=fn.body.with_changes(body=[*t[0], ret]))


class _Bracket(cst.CSTTransformer):
    """Brackets around an if/while condition that spans several lines but has none. Splitting or negating a condition
    can lift its parts out of the brackets that held the lines together (`if (a\\n and b):` -> `if not a\\n ...`)."""

    def _fix(self, node):
        t = node.test
        if not t.lpar and '\n' in cst.Module([]).code_for_node(t):
            return node.with_changes(test=t.with_changes(lpar=[cst.LeftParen()], rpar=[cst.RightParen()]))
        return node

    def leave_If(self, original, updated):
        return self._fix(updated)

    def leave_While(self, original, updated):
        return self._fix(updated)


def _compiles(code):
    try:
        compile(code, '<variant>', 'exec', dont_inherit=True)
        return True
    except SyntaxError:
        return False


def control_flow_extended(src, targets=None):
    module = cst.parse_module(src)
    t = _Extended(targets, base.all_identifiers(module), _module_defs(module))
    new = module.visit(t)
    out = new.code
    n = sum(t.counts.values())
    if n and not _compiles(out):
        # Only output that does not compile is repaired (fix of 2026-11-25, run swe-full-001: 5 such files), so every
        # variant that compiled before stays byte-identical. If it still does not compile, the file gets no variant.
        out = new.visit(_Bracket()).code
        if not _compiles(out):
            return src, {'applied': 0, 'skipped': 'the rewritten file did not compile'}
    return (out, {'applied': n, 'rewrites': dict(t.counts)}) if n else (src, {'applied': 0})


def apply(name, src):
    """Whole-file rule."""
    return control_flow_extended(src) if name == 'control_flow_extended' else base.apply(name, src)


def apply_scoped(name, src, targets, keep=()):
    """The rule inside the target functions only (qualified names such as "Class.method")."""
    if name == 'control_flow_extended':
        return control_flow_extended(src, targets)
    return scoped.apply(name, src, targets, keep)
