"""qa-json-typed: parsed answer must equal the answer key exactly (types included).

Same semantics as the original stage7/stage8/stage9/stage10 Q&A graders: duplicate keys and NaN/Infinity
are rejected, dict key order is ignored, 1 != 1.0. Stage10's grader also stripped one Markdown fence;
that is now done uniformly before grading (strict/single_fence views), never inside a grader.
"""
from _lib import strict_json, typed_equal

ANSWER_BYTE_LIMIT = 256000


def grade(ctx, v, answer):
    if len(answer.encode()) > ANSWER_BYTE_LIMIT:
        return dict(passed=False, reason='answer size')
    key = strict_json(ctx.path(ctx.record['private_reference_paths'][v]).read_text())
    try:
        got = strict_json(answer)
    except (ValueError, TypeError, RecursionError) as e:
        return dict(passed=False, parsed=False, reason=str(e)[:200])
    out = dict(passed=typed_equal(got, key), parsed=True)
    if isinstance(key, dict):
        out['case_count'] = len(key)
        out['wrong_cases'] = sorted(k for k in key if not isinstance(got, dict) or k not in got or not typed_equal(got[k], key[k]))
        out['extra_cases'] = sorted(k for k in got if k not in key) if isinstance(got, dict) else []
    return out
