"""Grades question-answer tasks: compares the JSON answer with the key; numbers match within 1e-9."""
import json, math


def equal(a, b):
    if isinstance(b, dict): return isinstance(a, dict) and set(a) == set(b) and all(equal(a[k], b[k]) for k in b)
    if isinstance(b, list): return isinstance(a, list) and len(a) == len(b) and all(equal(x, y) for x, y in zip(a, b))
    if type(b) is bool: return type(a) is bool and a == b
    if type(b) is int: return type(a) in [int, float] and math.isfinite(a) and a == b
    if type(b) is float: return type(a) in [int, float] and math.isfinite(a) and abs(a - b) <= 1e-9
    return type(a) is type(b) and a == b


def grade(ctx, v, answer):
    key = json.loads(ctx.path(ctx.record['private_reference_paths'][v]).read_text())
    try:
        parsed = json.loads(answer)
    except (TypeError, ValueError):
        return dict(passed=False, parsed=False, correct=False)
    ok = equal(parsed, key)
    out = dict(passed=ok, parsed=True, correct=ok)
    if isinstance(key, dict):   # per-case detail for partial credit (added 2026-11-20); the verdict above is unchanged
        out['case_count'] = len(key)
        out['wrong_cases'] = sorted(k for k in key if not isinstance(parsed, dict) or k not in parsed or not equal(parsed[k], key[k]))
        out['extra_cases'] = sorted(k for k in parsed if k not in key) if isinstance(parsed, dict) else []
    return out
