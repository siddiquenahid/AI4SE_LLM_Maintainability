"""Check that the installed JDK reproduces the recorded Java observations behind the SWE answer keys.

usage: python3 graders/check_java_keys.py [--pairs DIR]

The stage7/stage8 SWE answer keys (Q&A) and expected outputs (masked completion) were produced on JDK 17.
This re-runs each original variant (pairs/<id>/v0.java, v1.java) through the vendored harness on the
JDK that jdk_locator finds, and compares the records with grading/expected/observations.<v>.json:
  exact      every field identical, including diagnostic exception messages
  graded     identical in the fields the graders compare (stage7: result; stage8: canonical result)
"graded" mismatches mean the keys would not describe this JDK's behavior; "exact"-only mismatches are
diagnostic message text the graders ignore.
"""
import argparse, json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent


def worker(family, pairs):
    sys.path.insert(0, str(HERE))
    sys.path.insert(0, str(HERE / family / 'vendor'))
    from _lib import typed_equal
    from java_checks import execute
    import jdk_locator
    rows = []
    stage = {'java-slice-stage7': 'stage7-swe-expansion', 'java-slice-stage8': 'stage8-swe-replacement'}[family]
    seen = set()
    for tj in sorted(Path(pairs).glob('*/tasks/*/task.json')):
        meta = json.loads(tj.read_text())
        if meta['source_stage'] != stage:
            continue
        td = tj.parent
        spec = json.loads((td / 'grading/spec.json').read_text())
        pair = json.loads((td.parents[1] / 'pair.json').read_text())
        for v in ('v0', 'v1'):
            obs_rel = (spec.get('expected_observations') or spec.get('observations'))[v]
            key = (td.parents[1].name, v)
            if key in seen:
                continue
            seen.add(key)
            source = (td.parents[1] / pair['record']['variant_paths'][v]).read_text()
            expected = json.loads((td / obs_rel).read_text())['records']
            if family == 'java-slice-stage7':
                result, _, _ = execute(dict(spec['specification'], methods=spec['specification']['slice_methods'][v]), source)
                actual = result.get('records', [])
                graded = len(actual) == len(expected) and all(a['case'] == e['case'] and typed_equal(a['result'], e['result']) for a, e in zip(actual, expected))
            else:
                sys.path.insert(0, str(HERE / 'java-slice-stage8'))
                import importlib.util
                s = importlib.util.spec_from_file_location('a8', HERE / 'java-slice-stage8/adapter.py')
                a8 = importlib.util.module_from_spec(s); s.loader.exec_module(a8)
                result, _, _ = execute(spec['key'], source, v)
                actual = result.get('records', [])
                graded = typed_equal([a8.canonical(x) for x in actual], [a8.canonical(x) for x in expected])
            rows.append(dict(pair=key[0], variant=v, records=len(expected), exact=typed_equal(actual, expected), graded=graded,
                             compile_exit=result.get('compile_exit'), run_exit=result.get('run_exit')))
    print(json.dumps(dict(jdk=str(jdk_locator.jdk_bin()), rows=rows)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pairs', default=str(REPO / 'pairs'))
    ap.add_argument('--worker')
    a = ap.parse_args()
    if a.worker:
        return worker(a.worker, a.pairs)
    ok = True
    for fam in ('java-slice-stage7', 'java-slice-stage8'):
        r = subprocess.run([sys.executable, '-B', __file__, '--worker', fam, '--pairs', a.pairs], capture_output=True, text=True, timeout=1800)
        if r.returncode:
            print(fam, 'FAILED', r.stderr[-1500:])
            ok = False
            continue
        d = json.loads(r.stdout)
        rows = d['rows']
        g = sum(x['graded'] for x in rows)
        e = sum(x['exact'] for x in rows)
        print(f'{fam}: JDK {d["jdk"]}: {g}/{len(rows)} variants reproduce the graded observations; {e}/{len(rows)} reproduce every field exactly')
        for x in rows:
            if not x['graded'] or not x['exact']:
                print('   ', x)
        ok = ok and g == len(rows)
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
