"""The task list of the full SWE-bench run: every eligible SWE-bench Verified task, in swe_bench/tasks/.

  python3 swebench_featbench/swe_bench/make_tasks.py [--allow-newer-dataset]

Eligible = the documented rule of selection/candidates.py, without the 25-task cap:
  pure-Python repositories (django, sympy, sphinx, pytest, pylint, requests, flask, seaborn, xarray); not astropy,
  matplotlib, scikit-learn (compiled extensions from old sources); not Django < 4.0 (Python 3.6, which uv cannot install).
Whether a task reproduces without Docker is decided on the lab machine (variants/run_variants.py step 2); those that do
not are left out there, with the reason.

Writes swe_bench/tasks/swe-bench/<instance_id>/{task.json, gold.patch, test.patch, environment.yml, problem_statement.md,
hints.md} and swe_bench/tasks/index.json. The 25 tasks of the earlier selection (../tasks/swe-bench/) are copied as
they are (their task.json already holds the probe result). The issue texts are git-ignored (../.gitignore).
Uses the dataset and SWE-bench revisions recorded in ../selection/candidate-order.json: if the dataset has changed
since, it stops (unless --allow-newer-dataset). Standard library only; downloads public benchmark data.
"""
import argparse, json, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SF = HERE.parent
sys.path.insert(0, str(SF / 'selection'))
import candidates as C  # noqa: E402

DS = 'princeton-nlp/SWE-bench_Verified'
OUT = HERE / 'tasks'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--allow-newer-dataset', action='store_true')
    a = ap.parse_args()
    recorded = json.loads((SF / 'selection/candidate-order.json').read_text())['revisions']
    now = C.revision('dataset', DS)
    if now != recorded[DS] and not a.allow_newer_dataset:
        raise SystemExit(f'{DS} is now at {now}, the selection used {recorded[DS]}: rerun with --allow-newer-dataset')
    swe_sha = recorded['SWE-bench/SWE-bench (environment.yml)']
    rows = C.rows(DS)
    eligible = sorted((r for r in rows if r['repo'] in C.PURE
                       and not (r['repo'] == 'django/django' and float(r['version']) < 4.0)), key=lambda r: r['instance_id'])
    old = {e['instance_id']: SF / e['folder'] for e in json.loads((SF / 'tasks/index.json').read_text())
           if e['benchmark'] == 'swe-bench-verified'}
    if OUT.exists():
        shutil.rmtree(OUT)
    index, by_repo = [], {}
    for k, r in enumerate(eligible):
        iid = r['instance_id']
        d = OUT / 'swe-bench' / iid
        if iid in old:
            shutil.copytree(old[iid], d)
        else:
            d.mkdir(parents=True)
            py, pkgs, yml = C.swe_env(iid, swe_sha)
            t = dict(benchmark='swe-bench-verified', order=k, instance_id=iid, repo=r['repo'], base_commit=r['base_commit'],
                     version=r['version'], created_at=r.get('created_at'),
                     FAIL_TO_PASS=C.as_list(r['FAIL_TO_PASS']), PASS_TO_PASS=C.as_list(r['PASS_TO_PASS']),
                     python=py, packages=pkgs,
                     files=dict(gold_patch='gold.patch', test_patch='test.patch', environment='environment.yml',
                                texts='problem_statement.md (+ hints.md): not in git; written by swe_bench/make_tasks.py'))
            (d / 'task.json').write_text(json.dumps(t, indent=1) + '\n')
            (d / 'gold.patch').write_text(r['patch'])
            (d / 'test.patch').write_text(r['test_patch'])
            (d / 'environment.yml').write_text(yml)
            (d / 'problem_statement.md').write_text(r['problem_statement'].rstrip('\n') + '\n')
            if (r.get('hints_text') or '').strip():
                (d / 'hints.md').write_text(r['hints_text'].rstrip('\n') + '\n')
        if not (d / 'problem_statement.md').exists():
            raise SystemExit(f'{old[iid]} has no problem_statement.md: run selection/fetch_texts.py first')
        index.append(dict(benchmark='swe-bench-verified', instance_id=iid, repo=r['repo'],
                          folder=f'swe_bench/tasks/swe-bench/{iid}', earlier_selection=iid in old))
        by_repo[r['repo']] = by_repo.get(r['repo'], 0) + 1
        print(f'{k + 1:4}/{len(eligible)} {iid}', flush=True)
    (OUT / 'index.json').write_text(json.dumps(index, indent=1) + '\n')
    (OUT / 'README.md').write_text(
        f'# Task list of the full SWE-bench run\n\nWritten by `../make_tasks.py`: {len(index)} eligible SWE-bench Verified '
        f'tasks (dataset revision `{now}`, environment files of SWE-bench `{swe_sha}`), {sum(e["earlier_selection"] for e in index)} '
        'of them from the earlier 25-task selection.\n\n| Repository | Tasks |\n|---|---|\n'
        + ''.join(f'| {k} | {v} |\n' for k, v in sorted(by_repo.items()))
        + f'\nNot eligible: {len(rows) - len(eligible)} of {len(rows)} (astropy, matplotlib, scikit-learn; Django < 4.0).\n')
    print(f'{len(index)} tasks in {OUT.relative_to(SF.parent)}: {by_repo}')


if __name__ == '__main__':
    main()
