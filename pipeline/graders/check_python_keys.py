"""Check that this Python reproduces the stage9 Q&A answer keys.

usage: python3 graders/check_python_keys.py [--pairs DIR]

For each stage9 Q&A task, run grading/program.<v>.py on the question inputs with the vendored stage9
worker and compare {value, exception, arguments_after} with grading/reference.<v>.json. The keys were
made with CPython 3.12; a mismatch would mean this interpreter behaves differently on those inputs.
(Stage3 and stage10 Python keys use other derivation code and are not re-derived here.)
"""
import argparse, importlib.util, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
from _lib import typed_equal  # noqa: E402

spec_ = importlib.util.spec_from_file_location('s9', HERE / 'python-probe-stage9/adapter.py')
s9 = importlib.util.module_from_spec(spec_)
spec_.loader.exec_module(s9)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pairs', default=str(REPO / 'pairs'))
    a = ap.parse_args()
    total = good = 0
    for tj in sorted(Path(a.pairs).glob('expand9-*/tasks/qa/task.json')):
        td = tj.parent
        g = json.loads((td / 'grading/spec.json').read_text())
        q = g['qualification_pair']
        ids = set(g.get('case_ids') or [c['id'] for c in q['cases']])
        cases = [c for c in q['cases'] if c['id'] in ids]
        for v in ('v0', 'v1'):
            key = json.loads((td / f'grading/reference.{v}.json').read_text())
            res = s9.run(td / q['reference_paths'][v], q['spec'], cases, test=False)
            obs = {c['id']: c.get('observed') for c in res.get('cases', [])}
            ok = all(typed_equal(obs.get(k), key[k]) for k in key) and set(obs) == set(key)
            total += 1
            good += ok
            if not ok:
                bad = [k for k in key if not typed_equal(obs.get(k), key[k])]
                print('MISMATCH', td.parents[1].name, v, bad[:5])
    print(f'Python {sys.version.split()[0]}: {good}/{total} stage9 Q&A keys reproduced')
    sys.exit(0 if good == total else 1)


if __name__ == '__main__':
    main()
