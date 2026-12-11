"""Edit/repair grader from stage6 batch2: active dataset tests + study semantic profiles.

Mirrors stage6-maintenance-expansion/batch2/grade.py:
run(profile_key, candidate, active_tests, raw_dataset_tests, entry_point); success field "accepted".
"""
import tempfile
from pathlib import Path
from runtime import run


def grade(ctx, v, text):
    r0 = ctx.record
    with tempfile.TemporaryDirectory(prefix='edit-grade-') as d:
        cand = Path(d) / 'candidate.py'
        cand.write_text(text)
        r = run(r0['profile_key'], cand, ctx.path(r0['private_active_test_paths'][v]),
                ctx.path(r0['private_upstream_test_paths'][v]), r0.get('entry_point'))
    out = {k: x for k, x in r.items() if k != 'cases'}
    out['passed'] = bool(r.get('accepted'))
    return out
