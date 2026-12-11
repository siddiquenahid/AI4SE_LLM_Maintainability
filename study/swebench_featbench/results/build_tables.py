#!/usr/bin/env python3
"""Build one analysis table per main run: one row per answer, joined from the run folders (bundle/jobs.jsonl,
responses/, grades/). Standard library only; Python 3.8+.

usage: python3 swebench_featbench/results/build_tables.py            writes swebench_featbench/results/answers-<model>.csv
                                                                     and answers-allfour-<model>.csv
       python3 swebench_featbench/results/build_tables.py --replace  allow replacing tables that already exist

Columns
  model, run, bundle       model label; run folder under swebench_featbench/runs/; bundle folder inside it
  attempt_id               file name of the answer in responses/ and grades/
  pair_id, task_id, task_type, dataset, base_id, direction_group, construction_intent   from bundle/jobs.jsonl
  kind                     swe-libcst (cohort swebench-oneshot) | swe-llm-haiku (swebench-haiku-oneshot) |
                           repo-libcst (pipeline/cohorts/repo-generated) | old (cohorts/usable.txt) |
                           swe-allfour-libcst (swebench-all-four-oneshot) | swe-allfour-haiku (swebench-haiku-all-four-oneshot):
                           SWE-bench pairs whose v1 has 2-4 of the four changes together (swe_bench/all-four/), only in
                           the answers-allfour-<model>.csv tables
  in_tier_a                old pairs only: pair is in cohorts/tier-a.txt
  variant, repetition, seed    v0 = original, v1 = variant; seed = 17 + repetition in every run
  passed                   verdict of the primary view (single_fence); passed_strict = strict view
  grading_error            empty when grading worked
  finish_reason            stop | length (length = output limit reached)
  answer_empty             1 when the answer text is empty or whitespace
  prompt_tokens, completion_tokens, reasoning_tokens, answer_tokens   from the server (completion = reasoning + answer)
  request_seconds, completed   wall time of the request; UTC time it finished
  setup                    serving setup when it changed during a run (Qwen3.6: 8ada-pp8 or 2ada-pp2, see its README);
                           otherwise the single setup of the run
answers-<model>.csv holds the answers of the main runs, answers-allfour-<model>.csv those of the all-four runs. The Qwen3-Coder tier-A run (tierA-qwen3coder-001) is left out: tier A is a
subset of the usable run, which has the same prompts and seeds.
"""
import csv, json, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SF = HERE.parent                      # swebench_featbench/
REPO = SF.parent
RUNS = SF / 'runs'


def cohort(path):
    return {l.split('#')[0].strip() for l in open(path) if l.split('#')[0].strip()}


KINDS = [('swe-libcst', cohort(SF / 'swe_bench/cohorts/swebench-oneshot.txt')),
         ('swe-llm-haiku', cohort(SF / 'swe_bench/cohorts/swebench-haiku-oneshot.txt')),
         ('repo-libcst', cohort(SF / 'pipeline/cohorts/repo-generated.txt')),
         ('old', cohort(REPO / 'cohorts/usable.txt')),
         ('swe-allfour-libcst', cohort(SF / 'swe_bench/cohorts/swebench-all-four-oneshot.txt')),
         ('swe-allfour-haiku', cohort(SF / 'swe_bench/cohorts/swebench-haiku-all-four-oneshot.txt'))]
TIER_A = cohort(REPO / 'cohorts/tier-a.txt')

MODELS = {   # output name -> (model label, [(run folder, bundle folder or '')], setup function)
    'qwen3-coder-30b-a3b': ('Qwen3-Coder-30B-A3B-Instruct-AWQ',
                            [(r, '') for r in ('swe-oneshot-001', 'swe-haiku-oneshot-001', 'repo-oneshot-001',
                                               'usable-qwen3coder-001')], None),
    'qwen3.6-35b-a3b': ('Qwen3.6-35B-A3B-FP8 (thinking)', 'q36-main-001', 'q36'),
    'qwen3.8-27b-medium': ('Qwen3.8-27B-FP8 (reasoning_effort medium)', 'q38-main-med-001', None),
    'gpt-oss-120b-medium': ('gpt-oss-120b (reasoning_effort medium)', 'goss-main-med-001', None),
    'devstral-small-2-24b': ('Devstral-Small-2-24B-Instruct-2512 (FP8)', 'devstral-main-001', None),
}
ALLFOUR = {   # all-four runs (2026-12-11): same settings per model as its main run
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
                       completed=r.get('completed', ''), setup=setup)


def main():
    replace = '--replace' in sys.argv
    jobs = [(f'answers-{n}.csv', n, v, SETUP_DEFAULT) for n, v in MODELS.items()] + \
           [(f'answers-allfour-{n}.csv', n, v, SETUP_ALLFOUR) for n, v in ALLFOUR.items()]
    for file_name, out_name, (label, spec, setup_kind), setups in jobs:
        out = HERE / file_name
        if out.exists() and not replace:
            raise SystemExit(f'{out} exists; use --replace to rebuild it')
        data = list(rows(out_name, label, spec, setup_kind, setups))
        tmp = out.with_name(out.name + '.tmp')
        with open(tmp, 'x', newline='') as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator='\n')
            w.writeheader()
            w.writerows(data)
        os.replace(tmp, out)
        print(f'{out.relative_to(REPO)}: {len(data)} rows')


if __name__ == '__main__':
    main()
