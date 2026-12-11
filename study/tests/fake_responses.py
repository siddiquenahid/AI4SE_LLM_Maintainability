"""Write known answers into a packaged run, to test grading (e.g. the sandbox on a new server) without a model.

usage: python3 tests/fake_responses.py --run-dir runs/<id>

v0 gets the task's reference answer (must pass). v1 gets the stored "wrong" control if the task has one,
otherwise an empty answer (must fail). Then run: python3 run.py stage grade --run-dir runs/<id>
and python3 tests/fake_responses.py --run-dir runs/<id> --check  to compare verdicts with expectations.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'stages'))
from stagelib import read_json, read_jsonl, write_json  # noqa: E402


def answer_for(td, variant):
    if variant == 'v0':
        return next(f for f in sorted((td / 'grading').glob('reference.v0.*')) if f.suffix != '.patch').read_text(), True
    wrong = sorted((td / 'grading/controls').glob('wrong.v1.*'))
    return (wrong[0].read_text() if wrong else ''), False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run-dir', required=True, type=Path)
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    jobs = read_jsonl(a.run_dir / 'bundle/jobs.jsonl')
    bad = 0
    for j in jobs:
        td = a.run_dir / 'bundle' / j['task_dir']
        text, expect = answer_for(td, j['variant'])
        if a.check:
            g = read_json(a.run_dir / 'grades' / f'{j["attempt_id"]}.json')
            if g['grading_error'] or g['passed'] is not expect:
                bad += 1
                print('MISMATCH', j['task_id'], j['variant'], 'expected', expect, 'got', g['passed'], g['grading_error'] or '')
            continue
        write_json(a.run_dir / 'responses' / f'{j["attempt_id"]}.json',
                   dict(attempt_id=j['attempt_id'], task_id=j['task_id'], variant=j['variant'], repetition=j['repetition'],
                        text=text, finish_reason='stop', usage=dict(prompt_tokens=0, completion_tokens=len(text) // 3),
                        request_seconds=0.0, mode='fake', concurrency=1, resubmitted=False, sampling=j['sampling'],
                        model='fake', provider_response=None))
    if a.check:
        print(f'{len(jobs) - bad}/{len(jobs)} verdicts as expected')
        sys.exit(1 if bad else 0)
    print(f'wrote {len(jobs)} fake responses')


if __name__ == '__main__':
    main()
