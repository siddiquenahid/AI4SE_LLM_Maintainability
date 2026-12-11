#!/usr/bin/env python3
"""Analysis of the five main runs from the tables in this folder (answers-<model>.csv).

usage: python3 swebench_featbench/results/analyze_main.py [--replace]
writes swebench_featbench/results/analysis/TABLES.md and analysis.json (refuses to overwrite without --replace)

Method (same as stages/analyze.py, whose sign_flip and holm functions are imported):
  * Round = one repetition of a task; v0 and v1 of a round share the seed. Round difference = v1 - v0.
  * Task difference = mean over its rounds. Tasks sharing a baseline (base_id) are averaged into one group, so an
    original used by several pairs counts once. Tests: paired sign-flip over groups (exact up to 16 nonzero groups,
    else 10,000-sample Monte Carlo, seed 20261116). 95% intervals: percentile bootstrap over groups (2,000 resamples).
  * Outcomes: pass (primary view single_fence; differences in percentage points) and output tokens (completion
    tokens = reasoning + answer). Secondary, descriptive: reasoning/answer tokens, input tokens, length-capped answers.

Analyses
  A  original vs rewrite (v1 - v0) per model, kind and direction group. Holm per model over every
     (kind, direction group) x {pass, output tokens}: the primary family. Pooled per new-pair kind: descriptive.
  B  LibCST vs LLM (Claude Haiku) rewrites of the same SWE-bench tasks: per property, the difference of the rewrite
     effects (LLM - LibCST), matched on base task (both kinds start from the byte-identical v0 prompt); Holm per model
     over the 4 properties. Unmatched effects with intervals as context.
  C  across models: pass rates, rewrite effects and tokens per model on repetitions 0-2 (the same prompts and seeds
     for all five models); pairwise model differences in the rewrite effect (matched on task; Holm over all model
     pairs x kinds); agreement of task difficulty (Spearman of per-task v0 pass rates); flips per round.
Standard library only; Python 3.8+.
"""
import csv, json, math, random, statistics, sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / 'stages'))
from analyze import sign_flip, holm, SEED  # noqa: E402

MODELS = [('qwen3-coder-30b-a3b', 'Qwen3-Coder'), ('qwen3.6-35b-a3b', 'Qwen3.6'),
          ('qwen3.8-27b-medium', 'Qwen3.8-med'), ('gpt-oss-120b-medium', 'gpt-oss-med'),
          ('devstral-small-2-24b', 'Devstral')]   # Devstral added 2026-12-11
KINDS = ['swe-libcst', 'swe-llm-haiku', 'repo-libcst', 'old']
NEW_KINDS = KINDS[:3]
PROPS = {'naming': ('repo-naming', 'llm-naming'), 'control-flow': ('repo-control-flow-extended', 'llm-control-flow'),
         'decomposition': ('repo-decomposition', 'llm-decomposition'), 'duplication': ('repo-duplication', 'llm-duplication')}
FENCE_TRAP = {   # source contains ``` so a fenced answer cannot be unfenced by the grader (docs/RUNBOOK.md)
              'repo-naming-huggingface__smolagents-1003', 'repo-control-flow-huggingface__smolagents-1003',
              'repo-naming-openai__openai-agents-python-1080', 'repo-control-flow-openai__openai-agents-python-1080'}
BOOT = 2000


def load(name):
    rows = []
    for r in csv.DictReader(open(HERE / f'answers-{name}.csv')):
        r['repetition'] = int(r['repetition'])
        r['passed'] = int(r['passed'])
        for k in ('completion_tokens', 'reasoning_tokens', 'answer_tokens', 'prompt_tokens'):
            r[k] = float(r[k]) if r[k] != '' else None
        r['capped'] = int(r['finish_reason'] == 'length')
        rows.append(r)
    return rows


OUTCOMES = {'pass': lambda r: 100.0 * r['passed'], 'out_tokens': lambda r: r['completion_tokens'],
            'reasoning_tokens': lambda r: r['reasoning_tokens'], 'answer_tokens': lambda r: r['answer_tokens'],
            'in_tokens': lambda r: r['prompt_tokens'], 'capped': lambda r: 100.0 * r['capped']}


def tasks_of(rows, max_rep=None):
    """-> {(pair_id, task_id): dict(kind, dg, base, rounds={rep: {v0: row, v1: row}})}"""
    t = {}
    for r in rows:
        if max_rep is not None and r['repetition'] > max_rep:
            continue
        k = (r['pair_id'], r['task_id'])
        e = t.setdefault(k, dict(kind=r['kind'], dg=r['direction_group'], base=r['base_id'], pair=r['pair_id'], rounds={}))
        e['rounds'].setdefault(r['repetition'], {})[r['variant']] = r
    return t


def task_diff(task, outcome):
    f = OUTCOMES[outcome]
    d = [f(rd['v1']) - f(rd['v0']) for rd in task['rounds'].values() if 'v0' in rd and 'v1' in rd
         and f(rd['v0']) is not None and f(rd['v1']) is not None]
    return statistics.mean(d) if d else None


def task_level(task, outcome, variant):
    f = OUTCOMES[outcome]
    v = [f(rd[variant]) for rd in task['rounds'].values() if variant in rd and f(rd[variant]) is not None]
    return statistics.mean(v) if v else None


def group_means(tasks, value):
    """tasks -> {base: mean of value(task)} (None values skipped)."""
    g = defaultdict(list)
    for t in tasks:
        v = value(t)
        if v is not None:
            g[t['base']].append(v)
    return {b: statistics.mean(v) for b, v in g.items()}


def boot_ci(vals, rng):
    if len(vals) < 2:
        return (None, None)
    n = len(vals)
    ms = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(BOOT))
    return (ms[int(0.025 * BOOT)], ms[int(0.975 * BOOT) - 1])


def effect(tasks, outcome, rng):
    """Rewrite effect over a set of tasks: group means of task differences, test and interval."""
    g = group_means(tasks, lambda t: task_diff(t, outcome))
    vals = list(g.values())
    if not vals:
        return None
    sf = sign_flip(vals)
    lo, hi = boot_ci(vals, rng)
    return dict(groups=len(vals), tasks=len(tasks), mean=statistics.mean(vals), ci_low=lo, ci_high=hi,
                v1_higher=sum(v > 0 for v in vals), v1_lower=sum(v < 0 for v in vals), p=sf['p'], method=sf['method'])


def level(tasks, outcome, variant):
    vals = [task_level(t, outcome, variant) for t in tasks]
    vals = [v for v in vals if v is not None]
    return statistics.mean(vals) if vals else None


def answer_rate(rows, outcome, variant):
    v = [OUTCOMES[outcome](r) for r in rows if r['variant'] == variant and OUTCOMES[outcome](r) is not None]
    return statistics.mean(v) if v else None


def spearman(x, y):
    def ranks(a):
        order = sorted(range(len(a)), key=lambda i: a[i])
        r = [0.0] * len(a)
        i = 0
        while i < len(a):
            j = i
            while j + 1 < len(a) and a[order[j + 1]] == a[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2 + 1
            i = j + 1
        return r
    rx, ry = ranks(x), ranks(y)
    mx, my = statistics.mean(rx), statistics.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else None


def analysis_a(rows_by_model):
    out = {}
    for name, label in MODELS:
        rng = random.Random(SEED)
        rows = rows_by_model[name]
        tasks = list(tasks_of(rows).values())
        res = dict(units=[], pooled=[], secondary=[])
        family = []
        for kind in KINDS:
            for dg in sorted({t['dg'] for t in tasks if t['kind'] == kind}):
                ts = [t for t in tasks if t['kind'] == kind and t['dg'] == dg]
                rs = [r for r in rows if r['kind'] == kind and r['direction_group'] == dg]
                u = dict(kind=kind, dg=dg, pairs=len({t['pair'] for t in ts}), answers=len(rs),
                         pass_v0=answer_rate(rs, 'pass', 'v0'), pass_v1=answer_rate(rs, 'pass', 'v1'),
                         out_v0=answer_rate(rs, 'out_tokens', 'v0'), out_v1=answer_rate(rs, 'out_tokens', 'v1'))
                for o in ('pass', 'out_tokens'):
                    u[o] = effect(ts, o, rng)
                    family.append(u[o])
                res['units'].append(u)
                sec = dict(kind=kind, dg=dg)
                for o in ('reasoning_tokens', 'answer_tokens', 'in_tokens', 'capped'):
                    e = group_means(ts, lambda t, o=o: task_diff(t, o))
                    sec[o] = statistics.mean(e.values()) if e else None
                sec['capped_v0'] = sum(r['capped'] for r in rs if r['variant'] == 'v0')
                sec['capped_v1'] = sum(r['capped'] for r in rs if r['variant'] == 'v1')
                res['secondary'].append(sec)
        for e, adj in zip(family, holm([e['p'] for e in family])):
            e['p_holm'] = adj
        res['holm_family_size'] = len(family)
        for kind in NEW_KINDS + ['repo-libcst (without the 4 fence-trap pairs)']:
            if kind.startswith('repo-libcst ('):
                ts = [t for t in tasks if t['kind'] == 'repo-libcst' and t['pair'] not in FENCE_TRAP]
                rs = [r for r in rows if r['kind'] == 'repo-libcst' and r['pair_id'] not in FENCE_TRAP]
            else:
                ts = [t for t in tasks if t['kind'] == kind]
                rs = [r for r in rows if r['kind'] == kind]
            p = dict(kind=kind, pairs=len({t['pair'] for t in ts}), answers=len(rs), pass_v0=answer_rate(rs, 'pass', 'v0'),
                     pass_v1=answer_rate(rs, 'pass', 'v1'))
            for o in ('pass', 'out_tokens'):
                p[o] = effect(ts, o, rng)
            res['pooled'].append(p)
        if name == 'qwen3.6-35b-a3b':   # sensitivity: rounds whose v0 and v1 came from the same serving setup
            same = [r for r in rows]
            keep = set()
            by = defaultdict(dict)
            for r in rows:
                by[(r['pair_id'], r['task_id'], r['repetition'])][r['variant']] = r['setup']
            for k, v in by.items():
                if v.get('v0') == v.get('v1'):
                    keep.add(k)
            same = [r for r in rows if (r['pair_id'], r['task_id'], r['repetition']) in keep]
            ts = list(tasks_of(same).values())
            res['sensitivity_same_setup'] = dict(rounds_kept=len(keep), rounds_total=len(by), pooled=[
                dict(kind=k, pass_=effect([t for t in ts if t['kind'] == k], 'pass', rng)) for k in NEW_KINDS])
        if name in ('qwen3-coder-30b-a3b', 'qwen3.6-35b-a3b', 'devstral-small-2-24b'):   # sensitivity: repetitions 0-2 only
            ts = list(tasks_of(rows, max_rep=2).values())
            res['sensitivity_reps_0_2'] = [dict(kind=k, pass_=effect([t for t in ts if t['kind'] == k], 'pass', rng))
                                           for k in NEW_KINDS]
        out[name] = res
    return out


def analysis_b(rows_by_model):
    out = {}
    for name, label in MODELS:
        rng = random.Random(SEED)
        tasks = [t for t in tasks_of(rows_by_model[name]).values() if t['kind'] in ('swe-libcst', 'swe-llm-haiku')]
        res = dict(props=[])
        family = []
        allmatched = defaultdict(list)
        for prop, (dg_l, dg_h) in PROPS.items():
            row = dict(property=prop)
            for side, kind, dg in (('libcst', 'swe-libcst', dg_l), ('llm', 'swe-llm-haiku', dg_h)):
                ts = [t for t in tasks if t['kind'] == kind and t['dg'] == dg]
                row[side] = dict(pairs=len({t['pair'] for t in ts}), effect=effect(ts, 'pass', rng),
                                 out_effect=effect(ts, 'out_tokens', rng),
                                 in_tokens_change=statistics.mean(group_means(ts, lambda t: task_diff(t, 'in_tokens')).values()))
            gl = group_means([t for t in tasks if t['kind'] == 'swe-libcst' and t['dg'] == dg_l], lambda t: task_diff(t, 'pass'))
            gh = group_means([t for t in tasks if t['kind'] == 'swe-llm-haiku' and t['dg'] == dg_h], lambda t: task_diff(t, 'pass'))
            both = sorted(set(gl) & set(gh))
            d = [gh[b] - gl[b] for b in both]
            for b in both:
                allmatched[b].append(gh[b] - gl[b])
            if d:
                sf = sign_flip(d)
                lo, hi = boot_ci(d, rng)
                row['matched'] = dict(bases=len(both), llm_minus_libcst=statistics.mean(d), ci_low=lo, ci_high=hi,
                                      llm_effect=statistics.mean(gh[b] for b in both),
                                      libcst_effect=statistics.mean(gl[b] for b in both), p=sf['p'], method=sf['method'])
                family.append(row['matched'])
            res['props'].append(row)
        for e, adj in zip(family, holm([e['p'] for e in family])):
            e['p_holm'] = adj
        d = [statistics.mean(v) for v in allmatched.values()]
        sf = sign_flip(d)
        lo, hi = boot_ci(d, rng)
        res['all_properties_matched'] = dict(bases=len(d), llm_minus_libcst=statistics.mean(d), ci_low=lo, ci_high=hi,
                                             p=sf['p'], method=sf['method'])
        out[name] = res
    return out


def analysis_c(rows_by_model):
    rng = random.Random(SEED)
    tasks = {name: tasks_of(rows_by_model[name], max_rep=2) for name, _ in MODELS}
    res = dict(levels=[], effects=[], pairwise=[], spearman=[], flips=[], tokens=[])
    for name, label in MODELS:
        rows = [r for r in rows_by_model[name] if r['repetition'] <= 2]
        for kind in KINDS:
            rs = [r for r in rows if r['kind'] == kind]
            ts = [t for t in tasks[name].values() if t['kind'] == kind]
            res['levels'].append(dict(model=label, kind=kind, answers=len(rs), pass_v0=answer_rate(rs, 'pass', 'v0'),
                                      pass_v1=answer_rate(rs, 'pass', 'v1'), effect=effect(ts, 'pass', rng) if kind != 'old' else None))
            fl = defaultdict(int)
            for t in ts:
                for rd in t['rounds'].values():
                    fl[(rd['v0']['passed'], rd['v1']['passed'])] += 1
            res['flips'].append(dict(model=label, kind=kind, both_pass=fl[(1, 1)], both_fail=fl[(0, 0)],
                                     v0_only=fl[(1, 0)], v1_only=fl[(0, 1)]))
            res['tokens'].append(dict(model=label, kind=kind,
                                      out_v0=answer_rate(rs, 'out_tokens', 'v0'), out_v1=answer_rate(rs, 'out_tokens', 'v1'),
                                      reasoning_v0=answer_rate(rs, 'reasoning_tokens', 'v0'),
                                      reasoning_v1=answer_rate(rs, 'reasoning_tokens', 'v1'),
                                      answer_v0=answer_rate(rs, 'answer_tokens', 'v0'), answer_v1=answer_rate(rs, 'answer_tokens', 'v1'),
                                      out_effect=effect(ts, 'out_tokens', rng)))
    family = []
    for kind in NEW_KINDS:
        for (n1, l1), (n2, l2) in combinations(MODELS, 2):
            g1 = group_means([t for t in tasks[n1].values() if t['kind'] == kind], lambda t: task_diff(t, 'pass'))
            g2 = group_means([t for t in tasks[n2].values() if t['kind'] == kind], lambda t: task_diff(t, 'pass'))
            both = sorted(set(g1) & set(g2))
            d = [g1[b] - g2[b] for b in both]
            sf = sign_flip(d)
            e = dict(kind=kind, model_a=l1, model_b=l2, groups=len(d), a_minus_b=statistics.mean(d), p=sf['p'], method=sf['method'])
            family.append(e)
            res['pairwise'].append(e)
    for e, adj in zip(family, holm([e['p'] for e in family])):
        e['p_holm'] = adj
    keys = sorted(set.intersection(*[set(tasks[n]) for n, _ in MODELS]))
    for kind_set, label in ((NEW_KINDS, 'new pairs'), (['old'], 'old pairs')):
        ks = [k for k in keys if tasks[MODELS[0][0]][k]['kind'] in kind_set]
        seen, uniq = set(), []
        for k in ks:   # one task per (base, task_id suffix): v0 prompts repeat across pairs sharing a base
            t = tasks[MODELS[0][0]][k]
            key = (t['base'], k[1].split('/')[-1])
            if key not in seen:
                seen.add(key)
                uniq.append(k)
        lv = {n: [task_level(tasks[n][k], 'pass', 'v0') for k in uniq] for n, _ in MODELS}
        for (n1, l1), (n2, l2) in combinations(MODELS, 2):
            res['spearman'].append(dict(pairs=label, model_a=l1, model_b=l2, tasks=len(uniq), rho=spearman(lv[n1], lv[n2])))
    return res


def f(x, nd=1, sign=False):
    if x is None:
        return '-'
    return (f'{x:+.{nd}f}' if sign else f'{x:.{nd}f}')


def fp(p):
    return '-' if p is None else ('<0.001' if p < 0.001 else f'{p:.3f}')


def ci(e, nd=1):
    return '-' if not e or e['ci_low'] is None else f'[{e["ci_low"]:+.{nd}f}, {e["ci_high"]:+.{nd}f}]'


def markdown(A, B, C):
    L = ['# Main-run analysis: tables', '',
         'Generated by `analyze_main.py` from `answers-<model>.csv`. Pass rates in %, effects in percentage points (pp) '
         'as v1 - v0 (negative = the rewrite hurts). Intervals: 95% bootstrap over base-task groups. p: paired '
         'sign-flip over groups; p_holm: Holm-adjusted within the family named in each section.', '']
    L += ['## A. Original (v0) vs rewrite (v1), all repetitions', '',
          'Holm family per model: every (kind, direction group) x {pass, output tokens} '
          f'({A[MODELS[0][0]]["holm_family_size"]} tests).', '']
    for name, label in MODELS:
        L += [f'### {label}', '', '| kind | direction group | pairs | answers | pass v0 | pass v1 | effect pp [95% CI] | groups v1 >/< | p | p_holm | output tokens v1-v0 | p_holm |',
              '|---|---|---|---|---|---|---|---|---|---|---|---|']
        for u in A[name]['units']:
            e, o = u['pass'], u['out_tokens']
            L.append(f'| {u["kind"]} | {u["dg"]} | {u["pairs"]} | {u["answers"]} | {f(u["pass_v0"])} | {f(u["pass_v1"])} | '
                     f'{f(e["mean"], 1, True)} {ci(e)} | {e["v1_higher"]}/{e["v1_lower"]} of {e["groups"]} | {fp(e["p"])} | {fp(e["p_holm"])} | '
                     f'{f(o["mean"], 0, True)} | {fp(o["p_holm"])} |')
        L += ['', 'Pooled per new-pair kind (descriptive, not Holm-corrected):', '',
              '| kind | pairs | answers | pass v0 | pass v1 | effect pp [95% CI] | p | output tokens v1-v0 [95% CI] | p |', '|---|---|---|---|---|---|---|---|---|']
        for p in A[name]['pooled']:
            e, o = p['pass'], p['out_tokens']
            L.append(f'| {p["kind"]} | {p["pairs"]} | {p["answers"]} | {f(p["pass_v0"])} | {f(p["pass_v1"])} | {f(e["mean"], 1, True)} {ci(e)} | {fp(e["p"])} | '
                     f'{f(o["mean"], 0, True)} {ci(o, 0)} | {fp(o["p"])} |')
        L += ['', 'Secondary (descriptive): mean v1 - v0 per group of reasoning, answer and input tokens; length-capped answers v0 / v1.', '',
              '| kind | direction group | reasoning tokens | answer tokens | input tokens | capped v0 / v1 |', '|---|---|---|---|---|---|']
        for s in A[name]['secondary']:
            L.append(f'| {s["kind"]} | {s["dg"]} | {f(s["reasoning_tokens"], 0, True)} | {f(s["answer_tokens"], 0, True)} | {f(s["in_tokens"], 0, True)} | {s["capped_v0"]} / {s["capped_v1"]} |')
        for key, title in (('sensitivity_same_setup', 'Sensitivity: only rounds whose v0 and v1 came from the same serving setup'),
                           ('sensitivity_reps_0_2', 'Sensitivity: repetitions 0-2 only')):
            if key in A[name]:
                s = A[name][key]
                items = s['pooled'] if isinstance(s, dict) else s
                extra = f' ({s["rounds_kept"]} of {s["rounds_total"]} rounds)' if isinstance(s, dict) else ''
                L += ['', f'{title}{extra}: ' + '; '.join(f'{i["kind"]} {f(i["pass_"]["mean"], 1, True)} pp {ci(i["pass_"])}' for i in items)]
        L.append('')
    L += ['## B. LibCST vs LLM (Claude Haiku) rewrites of the same SWE-bench tasks, all repetitions', '',
          'Matched: base tasks that have both a LibCST and a Haiku pair for the property (same v0 prompt); difference = '
          'LLM effect - LibCST effect (negative = the LLM rewrite hurts more). Holm per model over the properties. '
          'Input tokens v1 - v0 (how much the rewrite lengthens the prompt) as context.', '']
    for name, label in MODELS:
        L += [f'### {label}', '', '| property | LibCST pairs | LibCST effect [95% CI] | LLM pairs | LLM effect [95% CI] | matched bases | LibCST / LLM effect on matched | LLM - LibCST [95% CI] | p | p_holm | input tokens v1-v0 LibCST / LLM |',
              '|---|---|---|---|---|---|---|---|---|---|---|']
        for r in B[name]['props']:
            m = r.get('matched')
            L.append(f'| {r["property"]} | {r["libcst"]["pairs"]} | {f(r["libcst"]["effect"]["mean"], 1, True)} {ci(r["libcst"]["effect"])} | '
                     f'{r["llm"]["pairs"]} | {f(r["llm"]["effect"]["mean"], 1, True)} {ci(r["llm"]["effect"])} | '
                     + (f'{m["bases"]} | {f(m["libcst_effect"], 1, True)} / {f(m["llm_effect"], 1, True)} | {f(m["llm_minus_libcst"], 1, True)} {ci(m)} | {fp(m["p"])} | {fp(m["p_holm"])} | '
                        if m else '0 | - | - | - | - | ')
                     + f'{f(r["libcst"]["in_tokens_change"], 0, True)} / {f(r["llm"]["in_tokens_change"], 0, True)} |')
        a = B[name]['all_properties_matched']
        L += ['', f'All properties, matched on base task ({a["bases"]} bases): LLM - LibCST {f(a["llm_minus_libcst"], 1, True)} pp {ci(a)}, p {fp(a["p"])} (descriptive).', '']
    L += ['## C. Across models (repetitions 0-2: same prompts and seeds for all five models)', '',
          '### Pass rates and rewrite effect', '', '| kind | ' + ' | '.join(l for _, l in MODELS) + ' |', '|---|' + '---|' * len(MODELS)]
    for kind in KINDS:
        cells = []
        for _, l in MODELS:
            x = next(v for v in C['levels'] if v['model'] == l and v['kind'] == kind)
            eff = f'; {f(x["effect"]["mean"], 1, True)} pp {ci(x["effect"])}' if x['effect'] else ''
            cells.append(f'{f(x["pass_v0"])} -> {f(x["pass_v1"])}{eff}')
        L.append(f'| {kind} | ' + ' | '.join(cells) + ' |')
    L += ['', 'Cell: pass v0 -> v1 (%); rewrite effect pooled over the kind with 95% CI (old pairs: not pooled, see A).', '',
          '### Does the rewrite effect differ between models? (pairwise, matched on base task; Holm over all pairs x kinds)', '',
          '| kind | model A | model B | groups | effect A - effect B (pp) | p | p_holm |', '|---|---|---|---|---|---|---|']
    for e in C['pairwise']:
        L.append(f'| {e["kind"]} | {e["model_a"]} | {e["model_b"]} | {e["groups"]} | {f(e["a_minus_b"], 1, True)} | {fp(e["p"])} | {fp(e["p_holm"])} |')
    L += ['', '### Flips per round (v0 / v1 verdicts of the same round)', '',
          '| model | kind | both pass | both fail | v0 only | v1 only |', '|---|---|---|---|---|---|']
    for x in C['flips']:
        L.append(f'| {x["model"]} | {x["kind"]} | {x["both_pass"]} | {x["both_fail"]} | {x["v0_only"]} | {x["v1_only"]} |')
    L += ['', '### Output tokens (means per answer; effect = v1 - v0 per group with 95% CI)', '',
          '| model | kind | output v0 | output v1 | reasoning v0 / v1 | answer v0 / v1 | output effect [95% CI] |', '|---|---|---|---|---|---|---|']
    for x in C['tokens']:
        L.append(f'| {x["model"]} | {x["kind"]} | {f(x["out_v0"], 0)} | {f(x["out_v1"], 0)} | {f(x["reasoning_v0"], 0)} / {f(x["reasoning_v1"], 0)} | '
                 f'{f(x["answer_v0"], 0)} / {f(x["answer_v1"], 0)} | {f(x["out_effect"]["mean"], 0, True)} {ci(x["out_effect"], 0)} |')
    L += ['', '### Agreement on task difficulty (Spearman of per-task v0 pass rates; one task per base and task type)', '',
          '| pairs | model A | model B | tasks | rho |', '|---|---|---|---|---|']
    for x in C['spearman']:
        L.append(f'| {x["pairs"]} | {x["model_a"]} | {x["model_b"]} | {x["tasks"]} | {f(x["rho"], 2)} |')
    return '\n'.join(L) + '\n'


def main():
    out_dir = HERE / 'analysis'
    targets = [out_dir / 'TABLES.md', out_dir / 'analysis.json']
    if any(p.exists() for p in targets) and '--replace' not in sys.argv:
        raise SystemExit(f'{out_dir} already has results; use --replace')
    rows = {name: load(name) for name, _ in MODELS}
    A, B, C = analysis_a(rows), analysis_b(rows), analysis_c(rows)
    out_dir.mkdir(exist_ok=True)
    for p, text in ((targets[0], markdown(A, B, C)), (targets[1], json.dumps(dict(A=A, B=B, C=C), indent=1, default=str))):
        tmp = p.with_name(p.name + '.tmp')
        with open(tmp, 'x') as fh:
            fh.write(text)
        tmp.replace(p)
    print('wrote', *[str(p.relative_to(REPO)) for p in targets])


if __name__ == '__main__':
    main()
