#!/usr/bin/env python3
"""Task-level record of the five main runs: for every task, its original (v0) and rewrite (v1), each model's
repetitions on both, and token use (input, output, total, reasoning, answer). Standard library only; Python 3.8+.

usage: python3 swebench_featbench/results/task_level/task_level.py            writes into this folder
       python3 swebench_featbench/results/task_level/task_level.py --replace  allow replacing files that already exist

Reads only swebench_featbench/results/answers-<model>.csv (one row per answer, see build_tables.py) and the pair
folders (pairs/, swebench_featbench/swe_bench/pairs/, swebench_featbench/pipeline/pairs/). Writes:
  task_index.csv    one row per task (= one rewrite compared with its original): metadata + file paths
  task_variant.csv  one row per model x task x variant: repetitions, pass rate, token statistics, answer files
  task_pairs.csv    one row per model x task: v0 and v1 side by side, differences (v1 - v0) and ratios (v1 / v0)
  task_diffs.csv    one row per task: every model's differences v1 - v0 (pass rate and token means) as columns
  records.json      the same data nested: task -> metadata, models -> v0/v1 -> statistics + every answer,
                    and diff -> v1 - v0 of the means and per repetition
Columns are documented in README.md (this folder).
"""
import csv, hashlib, json, math, os, statistics, sys
from collections import defaultdict
from pathlib import Path

OUT = Path(__file__).resolve().parent         # swebench_featbench/results/task_level/
HERE = OUT.parent                              # swebench_featbench/results/ (answers-<model>.csv)
SF = HERE.parent
REPO = SF.parent
PAIR_DIRS = [REPO / 'pairs', SF / 'swe_bench/pairs', SF / 'pipeline/pairs']
MODELS = [  # (short name used in the outputs, answers table)
    ('qwen3-coder-30b-a3b', 'answers-qwen3-coder-30b-a3b.csv'),
    ('qwen3.6-35b-a3b', 'answers-qwen3.6-35b-a3b.csv'),
    ('qwen3.8-27b-medium', 'answers-qwen3.8-27b-medium.csv'),
    ('gpt-oss-120b-medium', 'answers-gpt-oss-120b-medium.csv'),
    ('devstral-small-2-24b', 'answers-devstral-small-2-24b.csv'),   # added 2026-12-11
]
EXPECTED_REPS = {'qwen3-coder-30b-a3b': 5, 'qwen3.6-35b-a3b': 5, 'qwen3.8-27b-medium': 3, 'gpt-oss-120b-medium': 3,
                 'devstral-small-2-24b': 5}
# token measures: name -> function of one answer row
MEASURES = {
    'input': lambda r: r['prompt_tokens'],
    'output': lambda r: r['completion_tokens'],
    'total': lambda r: r['prompt_tokens'] + r['completion_tokens'],
    'reasoning': lambda r: r['reasoning_tokens'],
    'answer': lambda r: r['answer_tokens'],
}
UNCUT_MEASURES = ['output', 'total', 'reasoning', 'answer']
STATS = ['mean', 'median', 'sd', 'min', 'max']


def rel(p):
    return p.relative_to(REPO).as_posix() if p else ''


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16] if p and p.exists() else ''


def find_pair(pair_id):
    hits = [d / pair_id for d in PAIR_DIRS if (d / pair_id / 'pair.json').exists()]
    if len(hits) != 1:
        raise SystemExit(f'pair {pair_id}: found {len(hits)} pair folders')
    return hits[0]


def one(paths):
    paths = sorted(paths)
    return paths[0] if len(paths) == 1 else None


def load_answers():
    rows = []
    for name, table in MODELS:
        with open(HERE / table, newline='') as f:
            for r in csv.DictReader(f):
                if r['grading_error']:
                    raise SystemExit(f'{table} {r["attempt_id"]}: grading error')
                for k in ('prompt_tokens', 'completion_tokens', 'reasoning_tokens', 'answer_tokens', 'passed',
                          'passed_strict', 'answer_empty', 'repetition', 'seed'):
                    r[k] = int(r[k])
                r['request_seconds'] = float(r['request_seconds'])
                # the split re-tokenizes the reasoning text; on 2 cut Qwen3.8 answers that gives one token more than
                # the server's output count (answer -1): cap reasoning at the output count and flag the answer
                r['token_split_clamped'] = int(r['answer_tokens'] < 0)
                if r['token_split_clamped']:
                    r['reasoning_tokens'], r['answer_tokens'] = r['completion_tokens'], 0
                if r['completion_tokens'] != r['reasoning_tokens'] + r['answer_tokens']:
                    raise SystemExit(f'{table} {r["attempt_id"]}: completion != reasoning + answer')
                r['model_short'] = name
                b = f'{r["bundle"]}/' if r['bundle'] else ''
                r['response_file'] = f'swebench_featbench/runs/{r["run"]}/{b}responses/{r["attempt_id"]}.json'
                r['grade_file'] = f'swebench_featbench/runs/{r["run"]}/{b}grades/{r["attempt_id"]}.json'
                rows.append(r)
    return rows


def task_meta(rows):
    meta = {}
    for r in rows:
        t = r['task_id']
        m = {k: r[k] for k in ('pair_id', 'task_type', 'kind', 'in_tier_a', 'dataset', 'base_id', 'direction_group',
                               'construction_intent')}
        if t in meta and meta[t] != m:
            raise SystemExit(f'task {t}: metadata differs between tables')
        meta[t] = m
    out = {}
    for t, m in sorted(meta.items()):
        pdir = find_pair(m['pair_id'])
        pj = json.load(open(pdir / 'pair.json'))
        vp = (pj.get('record') or {}).get('variant_paths') or {}
        v0 = pdir / vp['v0'] if 'v0' in vp else one(pdir.glob('v0.*'))
        v1 = pdir / vp['v1'] if 'v1' in vp else one(pdir.glob('v1.*'))
        tdir = pdir / 'tasks' / m['task_type']
        if not (tdir / 'prompt.v0.txt').exists() or not (tdir / 'prompt.v1.txt').exists():
            raise SystemExit(f'task {t}: prompts missing in {rel(tdir)}')
        c0, c1 = one(tdir.glob('context.v0.*')), one(tdir.glob('context.v1.*'))
        patch = pdir / 'change.patch'
        out[t] = dict(task_id=t, **m, language=pj.get('language', ''), factor=pj.get('factor', ''),
                      tier=pj.get('tier', ''), pair_dir=rel(pdir),
                      code_v0=rel(v0), code_v1=rel(v1), context_v0=rel(c0), context_v1=rel(c1),
                      prompt_v0=rel(tdir / 'prompt.v0.txt'), prompt_v1=rel(tdir / 'prompt.v1.txt'),
                      change_patch=rel(patch) if patch.exists() else '',
                      code_v0_sha=sha(v0), code_v1_sha=sha(v1),
                      prompt_v0_sha=sha(tdir / 'prompt.v0.txt'), prompt_v1_sha=sha(tdir / 'prompt.v1.txt'))
    # rewrites of the same original: same base_id and task type
    groups = defaultdict(list)
    for t, m in out.items():
        groups[(m['base_id'], m['task_type'])].append(t)
    by_prompt = defaultdict(list)
    for t, m in out.items():
        by_prompt[m['prompt_v0_sha']].append(t)
    for t, m in out.items():
        sib = sorted(x for x in groups[(m['base_id'], m['task_type'])] if x != t)
        m['n_rewrites_of_base'] = len(sib) + 1
        m['other_rewrites_of_base'] = ';'.join(sib)
        m['same_v0_prompt_tasks'] = ';'.join(sorted(x for x in by_prompt[m['prompt_v0_sha']] if x != t))
    return out


def stats(vals):
    if not vals:
        return dict.fromkeys(STATS, '')
    return dict(mean=round(statistics.fmean(vals), 2), median=statistics.median(vals),
                sd=round(statistics.stdev(vals), 2) if len(vals) > 1 else '', min=min(vals), max=max(vals))


def variant_rows(rows):
    cells = defaultdict(list)
    for r in rows:
        cells[(r['model_short'], r['task_id'], r['variant'])].append(r)
    out = []
    for (model, t, v), rs in sorted(cells.items()):
        rs.sort(key=lambda r: r['repetition'])
        reps = [r['repetition'] for r in rs]
        if len(rs) != EXPECTED_REPS[model] or reps != list(range(len(rs))):
            raise SystemExit(f'{model} {t} {v}: repetitions {reps}')
        uncut = [r for r in rs if r['finish_reason'] != 'length']
        d = dict(model=model, task_id=t, variant=v, n=len(rs), n_passed=sum(r['passed'] for r in rs),
                 pass_rate=round(sum(r['passed'] for r in rs) / len(rs), 4),
                 n_passed_strict=sum(r['passed_strict'] for r in rs),
                 n_length_cut=len(rs) - len(uncut), n_empty=sum(r['answer_empty'] for r in rs),
                 n_split_clamped=sum(r['token_split_clamped'] for r in rs),
                 input_varies=int(len({r['prompt_tokens'] for r in rs}) > 1))
        for name, f in MEASURES.items():
            for s, x in stats([f(r) for r in rs]).items():
                d[f'{name}_{s}'] = x
        d['n_uncut'] = len(uncut)
        for name in UNCUT_MEASURES:
            d[f'{name}_mean_uncut'] = round(statistics.fmean([MEASURES[name](r) for r in uncut]), 2) if uncut else ''
        d['request_seconds_mean'] = round(statistics.fmean([r['request_seconds'] for r in rs]), 2)
        d['passed_by_rep'] = ''.join(str(r['passed']) for r in rs)
        d['attempt_ids'] = ';'.join(r['attempt_id'] for r in rs)
        d['response_files'] = ';'.join(r['response_file'] for r in rs)
        out.append(d)
    return out, cells


def pair_rows(vrows, meta):
    idx = {(d['model'], d['task_id'], d['variant']): d for d in vrows}
    out = []
    for model, _ in MODELS:
        for t in meta:
            a, b = idx[(model, t, 'v0')], idx[(model, t, 'v1')]
            d = dict(model=model, task_id=t, **{k: meta[t][k] for k in ('pair_id', 'task_type', 'dataset', 'kind',
                                                                       'direction_group', 'base_id')},
                     n_v0=a['n'], n_v1=b['n'], n_passed_v0=a['n_passed'], n_passed_v1=b['n_passed'],
                     pass_rate_v0=a['pass_rate'], pass_rate_v1=b['pass_rate'],
                     pass_rate_diff=round(b['n_passed'] / b['n'] - a['n_passed'] / a['n'], 6),
                     n_length_cut_v0=a['n_length_cut'], n_length_cut_v1=b['n_length_cut'])
            for name in MEASURES:
                x, y = a[f'{name}_mean'], b[f'{name}_mean']
                d[f'{name}_mean_v0'], d[f'{name}_mean_v1'] = x, y
                d[f'{name}_diff'] = round(y - x, 2)
                d[f'{name}_ratio'] = round(y / x, 4) if x else ''
                d[f'{name}_log_ratio'] = round(math.log(y / x), 4) if x and y else ''
            for name in UNCUT_MEASURES:
                x, y = a[f'{name}_mean_uncut'], b[f'{name}_mean_uncut']
                d[f'{name}_diff_uncut'] = round(y - x, 2) if x != '' and y != '' else ''
            out.append(d)
    return out


def write_csv(path, rows, replace):
    if path.exists() and not replace:
        raise SystemExit(f'{rel(path)} exists; use --replace to rebuild it')
    tmp = path.with_name(path.name + '.tmp')
    with open(tmp, 'x', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, path)
    print(f'{rel(path)}: {len(rows)} rows')


def main():
    replace = '--replace' in sys.argv
    rows = load_answers()
    meta = task_meta(rows)
    vrows, cells = variant_rows(rows)
    prows = pair_rows(vrows, meta)
    if len(vrows) != len(MODELS) * len(meta) * 2:
        raise SystemExit(f'{len(vrows)} variant rows for {len(meta)} tasks')
    OUT.mkdir(exist_ok=True)
    write_csv(OUT / 'task_index.csv', list(meta.values()), replace)
    write_csv(OUT / 'task_variant.csv', vrows, replace)
    write_csv(OUT / 'task_pairs.csv', prows, replace)
    pidx = {(d['model'], d['task_id']): d for d in prows}
    wide = []
    for t, m in meta.items():
        w = {k: m[k] for k in ('task_id', 'pair_id', 'task_type', 'dataset', 'kind', 'direction_group', 'base_id')}
        for model, _ in MODELS:
            p = pidx[(model, t)]
            w[f'{model}__pass_rate_diff'] = p['pass_rate_diff']
            for name in MEASURES:
                w[f'{model}__{name}_diff'] = p[f'{name}_diff']
        wide.append(w)
    write_csv(OUT / 'task_diffs.csv', wide, replace)
    vidx = {(d['model'], d['task_id'], d['variant']): d for d in vrows}
    keep =['repetition', 'seed', 'passed', 'passed_strict', 'finish_reason', 'answer_empty', 'prompt_tokens',
            'completion_tokens', 'reasoning_tokens', 'answer_tokens', 'token_split_clamped', 'request_seconds',
            'attempt_id',
            'response_file', 'grade_file']
    rec = {}
    for t, m in meta.items():
        rec[t] = dict(meta=m, models={})
        for model, _ in MODELS:
            rec[t]['models'][model] = {}
            for v in ('v0', 'v1'):
                s = {k: x for k, x in vidx[(model, t, v)].items()
                     if k not in ('model', 'task_id', 'variant', 'attempt_ids', 'response_files', 'passed_by_rep')}
                rec[t]['models'][model][v] = dict(stats=s, answers=[{k: r[k] for k in keep}
                                                                    for r in cells[(model, t, v)]])
            # v1 - v0: of the means, and per repetition (v0 and v1 of a repetition share the seed)
            p = pidx[(model, t)]
            mean = dict(pass_rate=p['pass_rate_diff'], **{name: p[f'{name}_diff'] for name in MEASURES})
            by_rep = []
            for a, b in zip(cells[(model, t, 'v0')], cells[(model, t, 'v1')]):
                if a['repetition'] != b['repetition'] or a['seed'] != b['seed']:
                    raise SystemExit(f'{model} {t}: repetitions of v0 and v1 do not line up')
                by_rep.append(dict(repetition=a['repetition'], seed=a['seed'], passed=b['passed'] - a['passed'],
                                   **{name: f(b) - f(a) for name, f in MEASURES.items()}))
            rec[t]['models'][model]['diff'] = dict(mean=mean, by_repetition=by_rep)
    path = OUT / 'records.json'
    if path.exists() and not replace:
        raise SystemExit(f'{rel(path)} exists; use --replace to rebuild it')
    tmp = path.with_name(path.name + '.tmp')
    with open(tmp, 'x') as f:
        json.dump(rec, f, separators=(',', ':'))
    os.replace(tmp, path)
    print(f'{rel(path)}: {len(rec)} tasks')


if __name__ == '__main__':
    main()
