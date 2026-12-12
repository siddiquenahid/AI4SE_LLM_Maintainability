#!/usr/bin/env python3
"""Builds one table per model from the raw run folders, with one row for each graded answer.
Usage: python3 analysis/build_tables.py [--replace]   (writes data/answers/answers-<model>.csv for the main runs
       and data/answers/answers-allfour-<model>.csv for the combined-change runs)
Also writes data/answers/answer-text-sha256.csv: the sha256 of the answer text of every v0 answer of the SWE-bench
bug-repair pairs, for the run-to-run check of analysis/analyze_allfour.py (section E) without the raw runs.
"""
import csv, hashlib, json, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
COHORTS = REPO / 'pipeline/cohorts'
RUNS = REPO / 'data/runs'             # data/raw/*.tar.gz unpacked (python3 reproduce.py --raw)


def cohort(path):
    return {l.split('#')[0].strip() for l in open(path) if l.split('#')[0].strip()}


KINDS = [('swe-libcst', cohort(COHORTS / 'swebench-oneshot.txt')),
         ('swe-llm-haiku', cohort(COHORTS / 'swebench-haiku-oneshot.txt')),
         ('repo-libcst', cohort(COHORTS / 'repo-generated.txt')),
         ('old', cohort(COHORTS / 'usable.txt')),
         ('swe-allfour-libcst', cohort(COHORTS / 'swebench-all-four-oneshot.txt')),        # combined-change pairs:
         ('swe-allfour-haiku', cohort(COHORTS / 'swebench-haiku-all-four-oneshot.txt'))]   # only in answers-allfour-*
TIER_A = cohort(COHORTS / 'tier-a.txt')

MODELS = {   # output name -> (model label, [(run folder, bundle folder or '')], setup function)
    'qwen3-coder-30b-a3b': ('Qwen3-Coder-30B-A3B-Instruct-AWQ',
                            [(r, '') for r in ('swe-oneshot-001', 'swe-haiku-oneshot-001', 'repo-oneshot-001',
                                               'usable-qwen3coder-001')], None),
    'qwen3.6-35b-a3b': ('Qwen3.6-35B-A3B-FP8 (thinking)', 'q36-main-001', 'q36'),
    'qwen3.8-27b-medium': ('Qwen3.8-27B-FP8 (reasoning_effort medium)', 'q38-main-med-001', None),
    'gpt-oss-120b-medium': ('gpt-oss-120b (reasoning_effort medium)', 'goss-main-med-001', None),
    'devstral-small-2-24b': ('Devstral-Small-2-24B-Instruct-2512 (FP8)', 'devstral-main-001', None),
}
ALLFOUR = {   # combined-change runs (v1 has 2-4 of the four changes): same settings per model as its main run
    'qwen3-coder-30b-a3b': ('Qwen3-Coder-30B-A3B-Instruct-AWQ', 'allfour-qwen3coder-001', None),
    'qwen3.6-35b-a3b': ('Qwen3.6-35B-A3B-FP8 (thinking)', 'allfour-q36-001', None),
    'qwen3.8-27b-medium': ('Qwen3.8-27B-FP8 (reasoning_effort medium)', 'allfour-q38-med-001', None),
    'gpt-oss-120b-medium': ('gpt-oss-120b (reasoning_effort medium)', 'allfour-goss-med-001', None),
    'devstral-small-2-24b': ('Devstral-Small-2-24B-Instruct-2512 (FP8)', 'allfour-devstral-001', None),
}
SETUP_DEFAULT = {'qwen3-coder-30b-a3b': '1xa5000', 'qwen3.6-35b-a3b': '2ada-pp2',
                 'qwen3.8-27b-medium': '6ada-pp6', 'gpt-oss-120b-medium': '10a4000-pp10', 'devstral-small-2-24b': '9a4000-pp9'}
SETUP_ALLFOUR = {'qwen3-coder-30b-a3b': '1ada', 'qwen3.6-35b-a3b': '6ada-pp6', 'qwen3.8-27b-medium': '6ada-pp6',
                 'gpt-oss-120b-medium': '10a4000-pp10', 'devstral-small-2-24b': '9a4000-pp9'}
COLUMNS = ['model', 'run', 'bundle', 'attempt_id', 'pair_id', 'task_id', 'task_type', 'kind', 'in_tier_a', 'dataset',
           'base_id', 'direction_group', 'construction_intent', 'variant', 'repetition', 'seed', 'passed',
           'passed_strict', 'grading_error', 'finish_reason', 'answer_empty', 'prompt_tokens', 'completion_tokens',
           'reasoning_tokens', 'answer_tokens', 'request_seconds', 'completed', 'setup']


def kind_of(pair_id):
    for k, s in KINDS:
        if pair_id in s:
            return k
    raise SystemExit(f'pair {pair_id} is in no known cohort')


def bundles(spec):
    if isinstance(spec, list):
        return spec
    return [(spec, p.name) for p in sorted((RUNS / spec).glob('run-*')) if p.is_dir()]


def rows(out_name, label, spec, setup_kind, setups=SETUP_DEFAULT):
    eight = set()
    if setup_kind == 'q36':
        eight = {l.strip() for l in open(RUNS / spec / 'setup-8ada-answers.txt') if l.strip()}
    for run, bundle in bundles(spec):
        d = RUNS / run / bundle if bundle else RUNS / run
        for line in open(d / 'bundle/jobs.jsonl'):
            j = json.loads(line)
            a = j['attempt_id']
            r = json.load(open(d / 'responses' / f'{a}.json'))
            g = json.load(open(d / 'grades' / f'{a}.json'))
            if g['passed'] != g['views'][g['primary_view']]['passed'] or g['primary_view'] != 'single_fence':
                raise SystemExit(f'{d}/{a}: unexpected primary view')
            u, ts = r.get('usage') or {}, r.get('token_split') or {}
            k = kind_of(j['pair_id'])
            setup = setups[out_name]
            if setup_kind == 'q36' and f'{bundle}/responses/{a}.json' in eight:
                setup = '8ada-pp8'
            yield dict(model=label, run=run, bundle=bundle, attempt_id=a, pair_id=j['pair_id'], task_id=j['task_id'],
                       task_type=j['task_type'], kind=k, in_tier_a=int(j['pair_id'] in TIER_A) if k == 'old' else '',
                       dataset=j.get('dataset', ''), base_id=j.get('base_id', ''),
                       direction_group=j.get('direction_group', ''), construction_intent=j.get('construction_intent', ''),
                       variant=j['variant'], repetition=j['repetition'], seed=(r.get('sampling') or {}).get('seed', ''),
                       passed=int(bool(g['passed'])), passed_strict=int(bool(g['views']['strict']['passed'])),
                       grading_error=g.get('grading_error') or '', finish_reason=r.get('finish_reason', ''),
                       answer_empty=int(not (r.get('text') or '').strip()), prompt_tokens=u.get('prompt_tokens', ''),
                       completion_tokens=u.get('completion_tokens', ''), reasoning_tokens=ts.get('reasoning_tokens', ''),
                       answer_tokens=ts.get('answer_tokens', ''), request_seconds=r.get('request_seconds', ''),
                       completed=r.get('completed', ''), setup=setup,
                       _text_sha256=hashlib.sha256((r.get('text') or '').encode()).hexdigest())


def main():
    replace = '--replace' in sys.argv
    jobs = [(f'answers-{n}.csv', n, v, SETUP_DEFAULT) for n, v in MODELS.items()] + \
           [(f'answers-allfour-{n}.csv', n, v, SETUP_ALLFOUR) for n, v in ALLFOUR.items()]
    hashes = []
    for file_name, out_name, (label, spec, setup_kind), setups in jobs:
        out = REPO / 'data/answers' / file_name
        if out.exists() and not replace:
            raise SystemExit(f'{out} exists; use --replace to rebuild it')
        data = list(rows(out_name, label, spec, setup_kind, setups))
        for d in data:
            h = d.pop('_text_sha256')
            if d['variant'] == 'v0' and d['task_type'] == 'bug_repair' and d['kind'].startswith('swe-'):
                hashes.append(dict(run=d['run'], bundle=d['bundle'], attempt_id=d['attempt_id'], answer_sha256=h))
        tmp = out.with_name(out.name + '.tmp')
        with open(tmp, 'x', newline='') as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator='\n')
            w.writeheader()
            w.writerows(data)
        os.replace(tmp, out)
        print(f'{out.relative_to(REPO)}: {len(data)} rows')
    out = REPO / 'data/answers/answer-text-sha256.csv'
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['run', 'bundle', 'attempt_id', 'answer_sha256'], lineterminator='\n')
        w.writeheader()
        w.writerows(sorted(hashes, key=lambda h: (h['run'], h['bundle'], h['attempt_id'])))
    print(f'{out.relative_to(REPO)}: {len(hashes)} rows')


if __name__ == '__main__':
    main()
