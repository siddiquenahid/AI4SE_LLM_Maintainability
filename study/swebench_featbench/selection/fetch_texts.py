"""Download each selected task's problem statement (and hints) into its task folder.

  python3 swebench_featbench/selection/fetch_texts.py [--allow-newer-dataset]

The texts are public GitHub issue texts, but some quote other people's file paths and addresses, so they are kept
out of git (.gitignore) and fetched here instead. The script checks that each dataset is still at the revision recorded
in candidate-order.json (the selection used that revision); if a dataset has changed, it stops unless
--allow-newer-dataset is given, and then only writes texts whose task is unchanged (same base commit and patches).
Writes tasks/<benchmark>/<id>/problem_statement.md and hints.md (when the task has hints). Standard library only.
"""
import argparse, hashlib, json, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATASETS = {'swe-bench-verified': 'princeton-nlp/SWE-bench_Verified', 'featbench-verified': 'PGCodeLLM/FeatBench-Verified'}


def get(url):
    for i in range(5):
        try:
            return json.load(urllib.request.urlopen(url, timeout=60))
        except Exception as e:
            err = e
            time.sleep(5 * (i + 1))
    raise err


def digest(text):
    return hashlib.sha256((text if text.endswith('\n') else text + '\n').encode()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--allow-newer-dataset', action='store_true')
    a = ap.parse_args()
    recorded = json.loads((HERE / 'candidate-order.json').read_text())['revisions']
    index = json.loads((ROOT / 'tasks/index.json').read_text())
    for bench, ds in DATASETS.items():
        now = get(f'https://huggingface.co/api/datasets/{ds}')['sha']
        if now != recorded[ds] and not a.allow_newer_dataset:
            raise SystemExit(f'{ds} is now at {now}, the selection used {recorded[ds]}. '
                             'Re-run with --allow-newer-dataset to fetch texts for tasks that did not change.')
        rows, off = {}, 0
        while True:
            d = get(f'https://datasets-server.huggingface.co/rows?dataset={ds}&config=default&split=test'
                    f'&offset={off}&length=100')
            rows.update({r['row']['instance_id']: r['row'] for r in d['rows']})
            off += 100
            if off >= d['num_rows_total']:
                break
        n = 0
        for t in (t for t in index if t['benchmark'] == bench):
            folder = ROOT / t['folder']
            r = rows[t['instance_id']]
            task = json.loads((folder / 'task.json').read_text())
            same = (r['base_commit'] == task['base_commit']
                    and digest(r['patch']) == hashlib.sha256((folder / 'gold.patch').read_bytes()).hexdigest()
                    and digest(r['test_patch']) == hashlib.sha256((folder / 'test.patch').read_bytes()).hexdigest())
            if not same:
                print(f'SKIPPED {t["instance_id"]}: the dataset row no longer matches the selected task')
                continue
            (folder / 'problem_statement.md').write_text(r['problem_statement'].rstrip() + '\n')
            if r.get('hints_text'):
                (folder / 'hints.md').write_text(r['hints_text'].rstrip() + '\n')
            n += 1
        print(f'{ds}: texts for {n} tasks (dataset revision {now[:12]})')


if __name__ == '__main__':
    main()
