"""Turn a model's answer into a variant: parse the changed functions, put them into the files, keep only confirmed changes.

Standard library only (used on the controller by generate.py and on the lab machine by llm_checks.py).

The model returns whole function definitions, never whole files:
    <function file="PATH" name="QUALNAME"> ...code... </function>
    <inlined file="PATH" name="QUALNAME"/>     helper whose body was copied into callers (decomposition, duplication)
    <removed file="PATH" name="QUALNAME"/>     helper deleted after inlining
QUALNAME is the name from the list the prompt gives ("Class.method", "outer.inner", "name#2" for a second definition
with the same name, as in variants/difftrace/sitecustomize.function_nodes). Each definition replaces exactly the lines
of the original definition (decorators included); nothing outside the listed functions can change. An edit is ignored,
with the reason recorded, when it names a function that is not allowed, does not parse as one definition of that
function, changes the function's signature, decorators or docstring, or makes the file fail to parse.
"""
import ast, io, re, sys, textwrap, tokenize
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'variants'))
import repo_difftest as D  # noqa: E402  (standard library only; gives function_nodes and changed_functions)

FUNC = re.compile(r'<function\s+file="([^"]+)"\s+name="([^"]+)"\s*>(.*?)</function>', re.S)
MARK = re.compile(r'<(inlined|removed)\s+file="([^"]+)"\s+name="([^"]+)"\s*/?>')
FENCE = re.compile(r'^\s*```[a-zA-Z]*\s*\n(.*?)\n\s*```\s*$', re.S)


def parse_answer(text):
    """{'edits': [{file, name, code}], 'inlined': [(file, name)], 'removed': [(file, name)], 'notes': str}"""
    edits = []
    for f, name, code in FUNC.findall(text):
        m = FENCE.match(code)
        code = m.group(1) if m else code.strip('\n')
        edits.append(dict(file=f, name=name, code=code))
    marks = {'inlined': [], 'removed': []}
    for kind, f, name in MARK.findall(text):
        marks[kind].append((f, name))
    notes = re.search(r'<notes>(.*?)</notes>', text, re.S)
    return dict(edits=edits, inlined=marks['inlined'], removed=marks['removed'], notes=notes.group(1).strip() if notes else '')


def units(src):
    """{qualname: (first line, last line, column, node)} for every function, lines 1-based and inclusive."""
    out = {}
    for q, node in D.tracer.function_nodes(src):
        first = min([node.lineno] + [d.lineno for d in node.decorator_list])
        out[q] = (first, node.end_lineno, node.col_offset, node)
    return out


def _string_lines(code):
    """Line numbers (1-based) that are continuation lines of a multi-line string: never re-indented.
    Indented code is tokenized inside an `if 1:` block so that its first line may start at any column."""
    first = next((l for l in code.split('\n') if l.strip()), '')
    wrapped = first[:1] in (' ', '\t')
    text, shift = ('if 1:\n' + code, 1) if wrapped else (code, 0)
    keep = set()
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type in (tokenize.STRING, getattr(tokenize, 'FSTRING_MIDDLE', -1), getattr(tokenize, 'FSTRING_END', -1)) \
                    and tok.end[0] > tok.start[0]:
                keep.update(range(tok.start[0] + 1 - shift, tok.end[0] + 1 - shift))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        raise ValueError('cannot tokenize the definition')
    return keep


def reindent(code, col):
    """Shift a definition so that its first line starts at column col (lines inside multi-line strings untouched)."""
    lines = code.split('\n')
    first = next((l for l in lines if l.strip()), '')
    have = len(first) - len(first.lstrip(' '))
    if have == col:
        return code
    if '\t' in first[:max(have, 1)]:
        raise ValueError('tab indentation')
    skip = _string_lines(code)
    out = []
    for i, l in enumerate(lines, 1):
        if i in skip or not l.strip():
            out.append(l)
        elif have > col:
            lead = len(l) - len(l.lstrip(' '))
            if lead < have - col:
                raise ValueError('inconsistent indentation')
            out.append(l[have - col:])
        else:
            out.append(' ' * (col - have) + l)
    return '\n'.join(out)


def _docstring(node):
    return ast.get_docstring(node, clean=False)


def _signature(node):
    return (type(node).__name__, node.name, ast.dump(node.args), [ast.dump(d) for d in node.decorator_list],
            ast.dump(node.returns) if node.returns is not None else None, _docstring(node))


def check_edit(original_node, code):
    """None if the code is one definition of the same function with the same signature, else the reason."""
    try:
        tree = ast.parse(reindent(code, 0))
    except ValueError as e:
        return f'cannot indent: {e}'
    except SyntaxError as e:
        return f'does not parse: {e.msg} (line {e.lineno})'
    body = tree.body
    if len(body) != 1 or not isinstance(body[0], (ast.FunctionDef, ast.AsyncFunctionDef)):
        return 'is not exactly one function definition'
    if _signature(body[0]) != _signature(original_node):
        return 'changes the name, parameters, decorators, return annotation or docstring'
    return None


def names_in(node):
    """Every identifier a node mentions: names, attributes, parameters, function and class names."""
    out = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Name):
            out.add(n.id)
        elif isinstance(n, ast.Attribute):
            out.add(n.attr)
        elif isinstance(n, ast.arg):
            out.add(n.arg)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
        elif isinstance(n, ast.alias):
            out.add((n.asname or n.name).split('.')[0])
    return out


def _references(src_or_node, name):
    node = ast.parse(src_or_node) if isinstance(src_or_node, str) else src_or_node
    return any((isinstance(n, ast.Name) and n.id == name) or (isinstance(n, ast.Attribute) and n.attr == name)
               for n in ast.walk(node))


def build(original, edits, removed=(), allowed=None):
    """Apply edits to the original files. allowed: set of 'file::qualname' or None (anything).
    Returns (contents, applied edits, ignored [(edit or mark, reason)], applied removals)."""
    contents, applied, ignored, done_removed = dict(original), [], [], []
    by_file = {}
    for e in edits:
        by_file.setdefault(e['file'], []).append(e)
    for f, es in by_file.items():
        src = original.get(f)
        if src is None:
            ignored += [(e, 'file is not one of the task files') for e in es]
            continue
        us = units(src)
        chosen = {}
        for e in es:
            if e['name'] not in us:
                ignored.append((e, 'no function with this name in the file'))
            elif allowed is not None and f'{f}::{e["name"]}' not in allowed:
                ignored.append((e, 'not in the list of functions that may change'))
            else:
                reason = check_edit(us[e['name']][3], e['code'])
                if reason:
                    ignored.append((e, reason))
                else:
                    chosen[e['name']] = e   # a later answer for the same function replaces an earlier one
        # an edit nested inside another chosen edit is part of the outer one
        for q in list(chosen):
            if any(q.startswith(o + '.') for o in chosen if o != q):
                ignored.append((chosen.pop(q), 'nested inside another changed function (the outer definition is used)'))
        lines = src.split('\n')
        for q in sorted(chosen, key=lambda q: -us[q][0]):   # bottom-up: earlier line numbers stay valid
            first, last, col, _ = us[q]
            try:
                code = reindent(chosen[q]['code'], col)
            except ValueError as e:
                ignored.append((chosen[q], f'cannot indent: {e}'))
                continue
            trial = lines[:first - 1] + code.split('\n') + lines[last:]
            try:
                ast.parse('\n'.join(trial))
            except SyntaxError as e:
                ignored.append((chosen[q], f'file does not parse after the change: {e.msg}'))
                continue
            lines = trial
            applied.append(chosen[q])
        contents[f] = '\n'.join(lines)
    for f, q in removed:
        src = contents.get(f)
        if src is None:
            continue
        us = units(src)
        bare = q.split('.')[-1].split('#')[0]
        if q not in us:
            ignored.append(((f, q), 'removed helper not found'))
        elif not bare.startswith('_'):
            ignored.append(((f, q), 'only private helpers (name starting with _) may be removed'))
        elif allowed is not None and f'{f}::{q}' not in allowed:
            ignored.append(((f, q), 'removed helper is not in the list of functions that may change'))
        else:
            first, last, _, _ = us[q]
            lines = src.split('\n')
            trial = '\n'.join(lines[:first - 1] + lines[last:])
            try:
                still = _references(trial, bare)
            except SyntaxError:
                still = True
            if still:
                ignored.append(((f, q), 'removed helper is still used in the file'))
            else:
                contents[f] = trial
                done_removed.append((f, q))
    return contents, applied, ignored, done_removed


def confirm(files, original, edits, removed, called, allowed=None):
    """Keep only changes the tests can confirm (option B, as in repo_variants.confirmed_scope): every function whose
    code changes must be one the original's tests call. A change in an uncalled function (also one nested in a changed
    function) drops the outermost edit that contains it; an uncalled helper that was removed is put back, and the
    edits of the functions that called it are dropped. Returns (contents, kept edits, kept removals, info)."""
    edits, removed = list(edits), list(removed)
    dropped = []
    for _ in range(50):
        contents, applied, ignored, done_removed = build(original, edits, removed, allowed)
        changed = D.changed_functions(files, original, contents)
        unconfirmed = [c for c in changed if c not in called]
        if not unconfirmed:
            return contents, applied, done_removed, dict(changed_functions=len(changed), changed=changed,
                                                         dropped=sorted(set(dropped)),
                                                         ignored=[dict(what=_label(x), reason=r) for x, r in ignored])
        for c in unconfirmed:
            f, q = c.split('::', 1)
            drop = {e['name'] for e in applied if e['file'] == f and (q == e['name'] or q.startswith(e['name'] + '.'))}
            if (f, q) in done_removed:
                removed = [r for r in removed if r != (f, q)]
                bare = q.split('.')[-1].split('#')[0]
                us = units(original[f])
                drop |= {e['name'] for e in applied if e['file'] == f and e['name'] in us and _references(us[e['name']][3], bare)}
                dropped.append(c)
            if not drop and (f, q) not in done_removed:
                drop = {e['name'] for e in applied if e['file'] == f}   # cannot attribute: confirm nothing in this file
            edits = [e for e in edits if not (e['file'] == f and e['name'] in drop)]
            dropped += [f'{f}::{n}' for n in drop]
    raise RuntimeError('confirmation did not converge')


def _label(x):
    return f'{x["file"]}::{x["name"]}' if isinstance(x, dict) else f'{x[0]}::{x[1]} (removal)'


def removed_identifiers(files, original, contents):
    """Identifiers that occur in an original file but no longer in the variant (renamed, inlined or deleted)."""
    out = set()
    for f in files:
        a, b = original.get(f), contents.get(f)
        if a is None or b is None or a == b:
            continue
        out |= names_in(ast.parse(a)) - names_in(ast.parse(b))
    return sorted(out)


def reference(files, original, gold, contents, kept_edits, kept_removed, inlined):
    """The variant's form of the gold fix: the gold-patched files, with every variant change carried over to the
    functions the gold patch leaves unchanged. A function the gold patch changes keeps its fixed (original-style) code;
    so does a caller into which the variant copied a helper that the gold patch changes (the copy would miss the fix).
    Returns the reference contents (dict) and the functions kept in their gold form."""
    out, kept_gold = dict(gold), []
    helpers = {(f, q.split('.')[-1].split('#')[0]) for f, q in list(inlined) + list(kept_removed)}
    for f in files:
        o, g, v = original.get(f), gold.get(f), contents.get(f)
        if o is None or g is None or v is None or o == v:
            continue
        uo, ug, uv = units(o), units(g), units(v)
        gold_changed = {q for q in uo if q not in ug or ast.dump(uo[q][3]) != ast.dump(ug[q][3])}
        gold_changed_bare = {q.split('.')[-1].split('#')[0] for q in gold_changed}
        edits = []
        for e in kept_edits:
            if e['file'] != f:
                continue
            q = e['name']
            conflict = any(h in gold_changed_bare and _references(uo[q][3], h) and not _references(uv[q][3], h)
                           for ff, h in helpers if ff == f) if q in uv else False
            if q in gold_changed or q not in ug or conflict:
                kept_gold.append(f'{f}::{q}')
            else:
                edits.append(e)
        rem = [(ff, q) for ff, q in kept_removed if ff == f and q not in gold_changed]
        res, applied, ignored, _ = build({f: g}, edits, rem)
        out[f] = res[f]
        kept_gold += [f'{f}::{x["name"]}' for x, _ in ignored if isinstance(x, dict)]
    return out, sorted(set(kept_gold))
