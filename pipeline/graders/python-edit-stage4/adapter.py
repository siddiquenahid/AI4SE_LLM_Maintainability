"""Edit/repair grader: dataset tests + study behavior profile (vendored runtime/worker/profiles).

Mirrors the original grade.py: runtime.run(profile_key, candidate, dataset_tests) and success field "accepted".
"""
import tempfile
from pathlib import Path
from runtime import run


def grade(ctx, v, text):
    with tempfile.TemporaryDirectory(prefix='edit-grade-') as d:
        cand = Path(d) / 'candidate.py'
        cand.write_text(text)
        r = run(ctx.record['profile_key'], cand, ctx.path(ctx.record['private_upstream_test_paths'][v]))
    out = {k: x for k, x in r.items() if k != 'cases'}
    out['passed'] = bool(r.get('accepted'))
    return out
