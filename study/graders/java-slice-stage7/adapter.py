"""Java method-slice completion grader from stage7 (copied from stage7-swe-expansion/grade.py)."""
import json
from java_checks import execute
from _lib import typed_equal


def grade(ctx, v, answer):
    g = ctx.spec
    reference = ctx.path(g['references'][v]).read_text()
    if len(answer.encode()) > 256 * 1024:
        return dict(passed=False, reason='answer byte limit')
    c = g['region_correspondence'][v]
    source = ctx.path(c['prefix_path']).read_text() + answer + ctx.path(c['suffix_path']).read_text()
    spec = dict(g['specification'], methods=g['specification']['slice_methods'][v])
    try:
        result, code, spans = execute(spec, source)
    except (IndexError, ValueError) as e:
        return dict(passed=False, reason='source extraction rejected', error=str(e))
    expected = json.loads(ctx.path(g['expected_observations'][v]).read_text())['records']
    actual = result.get('records', [])
    wrong = [r['case'] for i, r in enumerate(expected)
             if i >= len(actual) or actual[i]['case'] != r['case'] or not typed_equal(actual[i]['result'], r['result'])]
    return dict(passed=bool(result['passed'] and len(actual) == len(expected) and not wrong), exact_match=answer == reference,
                compile_exit=result.get('compile_exit'), run_exit=result.get('run_exit'), wrong_cases=wrong,
                case_count=len(expected), compiler_stderr=(result.get('compiler_stderr') or '')[:2000])
