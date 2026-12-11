"""Java completion grader from stage3 (harness from stage2 java_checks.py).

Copied from stage3-degradation/grade.py completion(): insert the answer at the gap, compile and run with
the study driver/stubs, and compare with the same harness run on the original variant source.
Success field "behavior" (exception messages ignored); "including_message_agreement" is also reported.
"""
import math
from java_checks import observe

GAP = '<<<MISSING CODE>>>\n'


def equal(a, b):
    if isinstance(b, dict): return isinstance(a, dict) and set(a) == set(b) and all(equal(a[k], b[k]) for k in b)
    if isinstance(b, list): return isinstance(a, list) and len(a) == len(b) and all(equal(x, y) for x, y in zip(a, b))
    if type(b) is bool: return type(a) is bool and a == b
    if type(b) is int: return type(a) in [int, float] and math.isfinite(a) and a == b
    if type(b) is float: return type(a) in [int, float] and math.isfinite(a) and abs(a - b) <= 1e-9
    return type(a) is type(b) and a == b


def without_messages(x):
    if isinstance(x, dict): return {k: without_messages(v) for k, v in x.items() if k != 'message'}
    if isinstance(x, list): return [without_messages(v) for v in x]
    return x


def family(pid):
    return pid.removeprefix('degrade-').removesuffix('-naming')


def grade(ctx, v, candidate):
    context = ctx.path(ctx.record['variant_specific_context_paths'][v]).read_text()
    assert context.count(GAP) == 1
    ref = ctx.path(ctx.record['private_reference_paths'][v]).read_text()
    pid = ctx.original_pair_id
    result = observe(family(pid), context.replace(GAP, candidate))
    expected = observe(family(pid), (ctx.pair_dir / ctx.pair['record']['variant_paths'][v]).read_text())
    behavior = bool(result.get('run', False) and equal(without_messages(result['cases']), without_messages(expected['cases'])))
    return dict(passed=behavior, behavior=behavior, reference_match=candidate.encode() == ref.encode(),
                compile=result.get('compile', False), execution_completed=result.get('run', False),
                including_message_agreement=bool(result.get('run', False) and equal(result['cases'], expected['cases'])),
                scope=result.get('scope'), stderr=(result.get('stderr') or '')[:2000])
