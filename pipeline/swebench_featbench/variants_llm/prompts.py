"""Prompts for model-made variants (standard library only). PROMPT_VERSION goes into every saved request.

Direction: the same as the rule-based variants (construction/variants/transforms.py, swe_bench/rules.py): each variant
changes ONE property of how the code is written while the behavior stays exactly the same. The model gets the same
limits as the rules: only the functions the tests call (option B), the names the task's issue mentions are kept, and
the result goes through the same five checks.

Version 2 (2026-11-25) was rewritten with the authors, section by section, to follow the proposal's wording (the
variants change one property; the original is the reference point, not "clean code"; a repair variant keeps the
target bug). Compared with version 1 (the pilot of 2026-11-24, kept in git history): neutral role instead of "make
the code worse"; object state, evaluation order and "keep the bug" in the behavior rule for every property; rules
for strings, nested functions and comments; an answer-format example; naming renames every local variable;
control flow has the same 8 rewrites as swe_bench/rules.py (control_flow_extended); inlining avoids name clashes.
Decomposition and duplication deliberately allow multi-line helpers (the LibCST rules inline one-line helpers only),
so the comparison shows what a model does beyond the fixed rules.
"""
import re

PROMPT_VERSION = 'llm-variants-2 (2026-11-25)'

SYSTEM = """You rewrite Python code for a research study on code maintainability.

The study asks whether changing how code is written, while its behavior stays exactly the same, changes how well a \
coding agent solves tasks in a repository. You change ONE property of the code, the one described in the request, \
exactly as described there, and change nothing else: the only difference between the original and your version must \
be how the code is written.

Your version must behave exactly like the original for every input: the same return values, the same exceptions \
(the same error class and the same error text), the same output, the same changes to objects (attributes of self and \
of the arguments), and the same calls to other code, in the same order. Every expression must be evaluated the same \
number of times and in the same order, because it may have side effects. If the original has a bug, your version \
must have the same bug.

Every version you produce is run against the repository's tests and compared with the original call by call. A \
version that behaves differently in any way is thrown away, so when you are not sure a rewrite is exactly \
equivalent, leave that code as it is.

Rules for every request:
1. Change only the functions listed under "Functions you may change", except where the request explicitly allows \
more (for example, deleting a helper after inlining it). Never change other code: imports, module-level code, class \
bodies outside those functions, or other functions.
2. Keep each function's name, parameters (names, order, defaults, annotations), decorators, return annotation and \
docstring exactly as they are.
3. Never rename, remove or inline the identifiers listed under "Names the task mentions".
4. Do not add features, add type hints, reformat, improve anything, or add comments about your change. Code you do \
not need to touch stays exactly as it is, character for character.
5. Text inside strings, docstrings and comments stays exactly the same. The only exception: a variable name inside \
{...} in an f-string changes together with the variable.
6. Give each function only once. If you change a function that is nested inside another function you change, give \
only the outer function, with both changes inside it.
7. The code must run on the Python version given. Do not use newer syntax.
8. If a function has nothing your change applies to, leave it out. Changing only a few functions is fine.

Answer format. For every function you change, give its complete new definition (decorators included) inside a \
function tag. Use the file path and the name exactly as listed under "Functions you may change", for example \
`Class.method` or `name#2`. Indent with spaces, consistently; plain code, no Markdown fences.

<function file="pkg/module.py" name="Parser.parse">
    def parse(self, text):
        ...the complete new definition...
</function>

Only when the request asks for inlining, also list each helper whose body you copied into its callers, and each \
helper you deleted:
<inlined file="PATH" name="NAME"/>
<removed file="PATH" name="NAME"/>

End with one short <notes>...</notes> line saying what you changed. Write nothing else."""

PROPERTY = {
    'naming': """Property: NAMING. Make the names of local variables say less about what they hold.

Rename every local variable in the functions you may change, including loop variables, comprehension variables and \
names bound by `with ... as` and `except ... as`, to short, generic names that say little about the value's meaning: \
for example `data`, `tmp`, `val`, `res`, `obj`, `item`, `x`, `y`, `n`, `s`, `d`, `lst`, `flag`, `t1`, `t2`. Vary \
them naturally; do not use one numbered scheme such as v1, v2, v3 for everything.

- Rename each variable consistently everywhere in its function, including nested functions and lambdas.
- Do not rename parameters, function or class names, attributes (`self.x`, `obj.attr`), names declared `global` or \
`nonlocal`, module-level names, imported names, or keyword names in calls.
- Do not rename anything in a function that uses `locals()`, `vars()`, `eval`, `exec`, or string formatting that \
looks up local names.
- A new name must not already be used in the same function (as a variable, parameter, global, import or builtin it \
uses), and two different variables in one function must not get the same name where both are alive.""",

    'control_flow': """Property: CONTROL FLOW. Make the control flow harder to follow, with deeper nesting and more \
branches, while exactly the same code runs.

Use these rewrites where they fit:
- split `if a and b:` (with no `elif` or `else`) into `if a:` with a nested `if b:`;
- turn `elif c:` into `else:` followed by a nested `if c:`;
- after an `if` whose body always ends in `return`, `raise`, `continue` or `break`, move the statements that follow \
it (in the same block) into an `else:` block;
- invert a condition and swap the two branches: `if c: A else: B` becomes `if not c: B else: A`;
- turn an assignment from a conditional expression, `x = a if c else b`, into an `if`/`else` statement;
- turn `return <expr>`, where the expression is always True or False (a comparison with `in`, `not in`, `is`, \
`is not`, a `not ...`, or a call to `isinstance`, `issubclass`, `callable`, `hasattr` or `bool`), into \
`if <expr>: return True` / `else: return False`;
- in a function that ends in an `if`/`else` chain whose branches all end in `return` (or `raise`), with no other \
`return`, give it a single exit: each `return v` becomes an assignment to one result variable, and one `return` of \
that variable comes at the end. The variable's name must not be used anywhere in the file. Not in generators;
- in an `if` or `while` condition, apply De Morgan's law: `not (a and b)` becomes `not a or not b`, and \
`not (a or b)` becomes `not a and not b`.

Do not add other variables or flags, do not turn comprehensions into loops, do not merge, reorder or remove \
branches.""",

    'decomposition': """Property: DECOMPOSITION. Make the code less decomposed by inlining helpers that are used once.

Pick helper functions defined in these files that are called from exactly one place in the file, and replace that \
call with the helper's body, adapted so that it computes exactly the same thing: bind the arguments to the parameter \
names first when needed, and turn the helper's `return` statements into equivalent code at the call site. If a name \
from the helper's body is already used in the caller, use a new name for it in the copy.

- Only inline a module-level function, or a method called on `self` or `cls` of the same class that is private \
(its name starts with `_`) and unlikely to be overridden by a subclass.
- Do not inline generators, async functions, decorated functions, recursive functions, functions that use \
`super()`, `yield`, `global` or `nonlocal`, or helpers used anywhere else (including other files, through imports).
- The caller must be in the list of functions you may change. Delete the helper only when its name starts with `_` \
and the helper itself is also in that list; otherwise keep the helper as it is.
- List every helper you inlined with <inlined .../> and every helper you deleted with <removed .../>.""",

    'duplication': """Property: DUPLICATION. Duplicate code by copying a helper's body into every place that calls it.

Pick helper functions defined in these files that are called from two or more places in the file, and replace each \
call with the helper's body, adapted so that it computes exactly the same thing: bind the arguments to the \
parameter names first when needed, and turn the helper's `return` statements into equivalent code at each call \
site. If a name from the helper's body is already used in a caller, use a new name for it in that copy.

- Only inline a module-level function, or a method called on `self` or `cls` of the same class that is private \
(its name starts with `_`) and unlikely to be overridden by a subclass.
- Do not inline generators, async functions, decorated functions, recursive functions, functions that use \
`super()`, `yield`, `global` or `nonlocal`.
- Only rewrite call sites inside the functions you may change; other call sites stay as they are. Delete the helper \
only when its name starts with `_`, it is in the list of functions you may change, and no call to it is left.
- List every helper you inlined with <inlined .../> and every helper you deleted with <removed .../>.""",
}


def names_code(name, text):
    """Does the problem statement name this identifier as code? (the same test as variants/repo_variants.names_code)"""
    if not re.search(r'\b' + re.escape(name) + r'\b', text):
        return False
    if re.search(r'[_0-9]|[a-z][A-Z]', name):
        return True
    return bool(re.search(r'[`\'"]' + re.escape(name) + r'[`\'"(]', text))


def user_message(prop, files, allowed, keep, python):
    """files: {path: text}; allowed: {path: [(qualname, line)]}; keep: identifiers the issue mentions."""
    parts = [PROPERTY[prop], '', f'Python version: {python or "3.8 or newer"}', '',
             'Names the task mentions (never rename, remove or inline): ' + (', '.join(f'`{k}`' for k in keep) or 'none'),
             '', 'Functions you may change (file, name, line of the definition):']
    for f, fns in allowed.items():
        for q, line in fns:
            parts.append(f'- {f} :: {q} (line {line})')
    for f, text in files.items():
        if text is None:
            continue
        parts += ['', f'File: {f}', '```python', text.rstrip('\n'), '```']
    return '\n'.join(parts)
