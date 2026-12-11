"""Java method-slice completion grader from stage8 (copied from stage8-swe-replacement/grade.py)."""
import json
from java_checks import execute
from _lib import typed_equal

# copied from stage8-swe-replacement/tasks.py
MESSAGE_TYPES = {'PMDException', 'ReedSolomonException', 'AssertionFailure', 'UnsupportedOperationException'}


def canonical(record):
    result = dict(record['result'])
    result['message'] = record['diagnostic_message'] if result['exception'] in MESSAGE_TYPES else None
    return result


def grade(ctx, v, answer):
    g = ctx.spec
    ref = ctx.path(g['references'][v]).read_text()
    if len(answer.encode()) > 256 * 1024:
        return dict(passed=False, reason='variant or answer size')
    c = g['region_correspondence'][v]
    s = ctx.path(c['prefix_path']).read_text() + answer + ctx.path(c['suffix_path']).read_text()
    try:
        r, code, spans = execute(g['key'], s, v)
    except (IndexError, ValueError) as e:
        return dict(passed=False, reason=str(e))
    expected = [canonical(x) for x in json.loads(ctx.path(g['observations'][v]).read_text())['records']]
    actual = [canonical(x) for x in r.get('records', [])]
    wrong = [i for i, e in enumerate(expected) if i >= len(actual) or not typed_equal(e, actual[i])]
    return dict(passed=bool(r['passed'] and typed_equal(expected, actual)), exact_match=answer == ref,
                compile_exit=r.get('compile_exit'), run_exit=r.get('run_exit'), wrong_cases=['c' + str(i) for i in wrong],
                compiler_stderr=(r.get('compiler_stderr') or '')[:2000])
