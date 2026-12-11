#!/usr/bin/env python3
"""v1 vs v0 on the SWE-bench pairs (LibCST and Claude Haiku variants), for every model of the main runs.

Uses the study's own analysis code (stages/analyze.py: task_summaries, group_test, holm), unchanged:
- answers are matched by repetition (v0 and v1 of a task share the seed of that round);
- per task, the mean v1 - v0 difference over the matched rounds; tasks of the same base task form one group;
- seeded paired sign-flip test over the groups (exact up to 16 nonzero groups, else 10,000 Monte Carlo draws);
- Holm correction over the primary outcomes (correct, output_tokens) of all direction groups of one report.

One report per model and pair kind, exactly as one pipeline run report would be: LibCST groups (`repo-*`) and Haiku
groups (`llm-*`) are never pooled, and direction groups are never pooled. The runs used throughput mode, so request
times are not compared (as in stages/analyze.py).

Input: swebench_featbench/results/answers-<model>.csv (built by results/build_tables.py from the run folders).
Output: swebench_featbench/analysis/swe-variants/REPORT.md and report.json.

usage: python3 swebench_featbench/analysis/swe_variants.py [--reps N]   (--reps 3: only repetitions 0-2, for every model)
Standard library only.
"""
import argparse, csv, json, statistics, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
SF = HERE.parent
REPO = SF.parent
sys.path.insert(0, str(REPO / 'stages'))
from analyze import HOLM_OUTCOMES, group_test, holm, task_summaries  # noqa: E402

MODELS = [('qwen3-coder-30b-a3b', 'Qwen3-Coder-30B-A3B (no thinking)'),
          ('qwen3.6-35b-a3b', 'Qwen3.6-35B-A3B (thinking)'),
          ('qwen3.8-27b-medium', 'Qwen3.8-27B (reasoning medium)'),
          ('gpt-oss-120b-medium', 'gpt-oss-120b (reasoning medium)')]
KINDS = [('swe-libcst', 'LibCST rules'), ('swe-llm-haiku', 'Claude Haiku 5.5')]
OUTCOMES = ['correct', 'output_tokens', 'reasoning_tokens', 'output_tokens_untruncated']
PROPERTY = {'repo-naming': 'naming', 'llm-naming': 'naming',
            'repo-control-flow-extended': 'control flow', 'llm-control-flow': 'control flow',
            'repo-decomposition': 'decomposition', 'llm-decomposition': 'decomposition',
            'repo-duplication': 'duplication', 'llm-duplication': 'duplication'}
ORDER = ['naming', 'control flow', 'decomposition', 'duplication']


def num(x):
    return None if x in ('', None) else float(x)


def rows_of(path, kind, reps):
    """CSV rows of one pair kind -> the row dicts stages/analyze.py works on."""
    out, errors = [], 0
    for r in csv.DictReader(open(path, newline='')):
        if r['kind'] != kind or (reps is not None and int(r['repetition']) >= reps):
            continue
        if r['grading_error']:
            errors += 1
            continue
        truncated = int(r['finish_reason'] == 'length')
        out_tok = num(r['completion_tokens'])
        out.append(dict(task_id=r['task_id'], pair_id=r['pair_id'], task_type=r['task_type'], dataset=r['dataset'],
                        tier='G', base_id=r['base_id'], language='python', direction_group=r['direction_group'],
                        variant=r['variant'], repetition=int(r['repetition']), correct=int(r['passed'] == '1'),
                        qa_score=None, output_tokens=out_tok, prompt_tokens=num(r['prompt_tokens']),
                        answer_tokens=num(r['answer_tokens']), reasoning_tokens=num(r['reasoning_tokens']),
                        output_tokens_untruncated=None if truncated else out_tok,
                        request_seconds=num(r['request_seconds']), truncated=truncated))
    return out, errors


def analyze(rows):
    tasks = task_summaries(rows, OUTCOMES)
    tests = []
    for dg in sorted({t['direction_group'] for t in tasks}, key=lambda g: ORDER.index(PROPERTY[g])):
        sel = [t for t in tasks if t['direction_group'] == dg]
        for o in OUTCOMES:
            tests.append(dict(direction_group=dg, property=PROPERTY[dg], **group_test(sel, o)))
    family = [t for t in tests if t['outcome'] in HOLM_OUTCOMES]
    for t, adj in zip(family, holm([t['p'] for t in family])):
        t['p_holm'] = adj
    for t in tests:
        t.setdefault('p_holm', None)
    rate = {v: statistics.mean(r['correct'] for r in rows if r['variant'] == v) for v in ('v0', 'v1')}
    per_group = {}
    for dg in {r['direction_group'] for r in rows}:
        sel = [r for r in rows if r['direction_group'] == dg]
        per_group[dg] = {v: dict(pass_rate=statistics.mean(r['correct'] for r in sel if r['variant'] == v),
                                 output_tokens=statistics.mean(r['output_tokens'] for r in sel if r['variant'] == v),
                                 prompt_tokens=statistics.mean(r['prompt_tokens'] for r in sel if r['variant'] == v),
                                 answers=sum(r['variant'] == v for r in sel)) for v in ('v0', 'v1')}
    return dict(answers=len(rows), tasks=len(tasks), repetitions=sorted({r['repetition'] for r in rows}),
                truncated=sum(r['truncated'] for r in rows), pass_rate=rate, per_group=per_group, tests=tests)


def f(x, nd=3):
    return '-' if x is None else (f'{x:.{nd}f}' if isinstance(x, float) else str(x))


def markdown(res, reps):
    L = ['# SWE-bench pairs: v1 vs v0, LibCST and Claude Haiku variants, four models', '',
         'Made by `swebench_featbench/analysis/swe_variants.py` from `swebench_featbench/results/answers-*.csv`, with '
         'the study\'s own test code (`stages/analyze.py`). All differences are **v1 - v0** (v1 = the variant, v0 = the '
         'original). One report per model and kind: Holm covers `correct` and `output_tokens` of its four direction '
         'groups (8 tests); `reasoning_tokens` and `output_tokens_untruncated` are secondary (uncorrected p). Groups = '
         'base tasks (one SWE-bench task). LibCST and Haiku are never pooled. Request times are not compared '
         '(throughput mode).', '',
         f'Repetitions: {"0-" + str(reps - 1) + " for every model" if reps else "all of each model (5 for the two Qwen3 MoE models, 3 for Qwen3.8 and gpt-oss)"}.', '']
    L += ['## Overview: pass rate v0 → v1', '', '| Model | LibCST v0 → v1 | Haiku v0 → v1 |', '|---|---|---|']
    for m, label in MODELS:
        cells = []
        for k, _ in KINDS:
            r = res[m][k]
            cells.append(f"{r['pass_rate']['v0']:.3f} → {r['pass_rate']['v1']:.3f}")
        L.append(f'| {label} | ' + ' | '.join(cells) + ' |')
    L += ['', '## Correctness (primary): mean group difference in pass rate, p (Holm)', '',
          '| Model | Kind | ' + ' | '.join(ORDER) + ' |', '|---|---|' + '---|' * len(ORDER)]
    for o, title in (('correct', None), ('output_tokens', 'Output tokens (primary): mean group difference, p (Holm)')):
        if title:
            L += ['', f'## {title}', '', '| Model | Kind | ' + ' | '.join(ORDER) + ' |', '|---|---|' + '---|' * len(ORDER)]
        for m, label in MODELS:
            for k, klabel in KINDS:
                by = {t['property']: t for t in res[m][k]['tests'] if t['outcome'] == o}
                cells = []
                for p in ORDER:
                    t = by.get(p)
                    if not t:
                        cells.append('-')
                        continue
                    star = ' **\\***' if t['p_holm'] is not None and t['p_holm'] < 0.05 else ''
                    cells.append(f"{f(t['mean_group_diff'], 3 if o == 'correct' else 1)} (n={t['groups']}, p={f(t['p_holm'], 3)}){star}")
                L.append(f'| {label} | {klabel} | ' + ' | '.join(cells) + ' |')
    L += ['', '\\* p (Holm) < 0.05.', '']
    L += ['## Input tokens vs output tokens (descriptive)', '',
          'Mean tokens per answer, v1 - v0, per direction group. Input = the prompt (instructions + the file), so the '
          'input difference is how much the variant changes the file length. The answer repeats the whole file, so the '
          'output difference is expected to follow it. Not a test (all answers averaged, not matched).', '',
          '| Model | Kind | ' + ' | '.join(ORDER) + ' |', '|---|---|' + '---|' * len(ORDER)]
    for m, label in MODELS:
        for k, klabel in KINDS:
            g = {PROPERTY[d]: v for d, v in res[m][k]['per_group'].items()}
            cells = []
            for p in ORDER:
                if p not in g:
                    cells.append('-')
                    continue
                di = g[p]['v1']['prompt_tokens'] - g[p]['v0']['prompt_tokens']
                do = g[p]['v1']['output_tokens'] - g[p]['v0']['output_tokens']
                cells.append(f'input {di:+.0f}, output {do:+.0f}')
            L.append(f'| {label} | {klabel} | ' + ' | '.join(cells) + ' |')
    L += ['']
    L += ['## Every test', '', '| Model | Kind | Direction group | Outcome | Groups | Mean group diff | v1 higher / lower | p | p (Holm) | Method |',
          '|---|---|---|---|---|---|---|---|---|---|']
    for m, label in MODELS:
        for k, klabel in KINDS:
            for t in res[m][k]['tests']:
                L.append(f"| {label} | {klabel} | {t['direction_group']} | {t['outcome']} | {t['groups']} | "
                         f"{f(t['mean_group_diff'])} | {t['groups_v1_higher']} / {t['groups_v1_lower']} | {f(t['p'], 4)} | "
                         f"{f(t['p_holm'], 4)} | {t['method']} |")
    L += ['', '## Answers per report', '', '| Model | Kind | Answers | Tasks | Repetitions | Length-capped | Grading errors |',
          '|---|---|---|---|---|---|---|']
    for m, label in MODELS:
        for k, klabel in KINDS:
            r = res[m][k]
            L.append(f"| {label} | {klabel} | {r['answers']} | {r['tasks']} | {len(r['repetitions'])} | {r['truncated']} | {r['grading_errors']} |")
    return '\n'.join(L) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--reps', type=int, help='use only repetitions 0..N-1 (default: all)')
    ap.add_argument('--out', type=Path, default=HERE / 'swe-variants')
    a = ap.parse_args()
    res = {}
    for m, _ in MODELS:
        res[m] = {}
        for k, _ in KINDS:
            rows, errors = rows_of(SF / 'results' / f'answers-{m}.csv', k, a.reps)
            res[m][k] = dict(analyze(rows), grading_errors=errors)
    out = a.out if a.reps is None else a.out.with_name(a.out.name + f'-reps{a.reps}')
    out.mkdir(parents=True, exist_ok=True)
    (out / 'report.json').write_text(json.dumps(res, indent=1) + '\n')
    (out / 'REPORT.md').write_text(markdown(res, a.reps))
    print(f'wrote {out / "REPORT.md"}')


if __name__ == '__main__':
    main()
