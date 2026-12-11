#!/usr/bin/env python3
"""Rewrite effects per dataset, rewrite kind and direction, from the task-level record (task_level/).

usage: python3 swebench_featbench/results/task_level/analyze_task_level.py [--replace]
writes SUMMARY.md, summary.json, cells.csv into this folder (refuses to overwrite without --replace). Reads only
task_pairs.csv, task_index.csv and records.json from this folder (run task_level.py first), plus
../analysis/analysis.json for the cross-check with analyze_main.py.

Method (as in analyze_main.py; sign_flip and holm imported from stages/analyze.py):
  * task difference = v1 mean - v0 mean over the task's repetitions (columns <measure>_diff of task_pairs.csv);
    tasks of one cell that share an original (base_id) are averaged, so each original counts once.
  * cell = dataset x kind x direction group (19 cells). Per cell, model and measure: mean over originals, percentile
    bootstrap 95% interval over originals (10,000 resamples), originals up / down, and for the tested measures a
    paired sign-flip p (exact up to 16 nonzero originals, else 10,000-sample Monte Carlo).
  * tested measures (decision B, 2026-12-09): pass rate (percentage points), output tokens, reasoning tokens (not
    Qwen3-Coder and Devstral: no thinking). Holm family per model (decision A): cells with >= 12 originals x tested measures.
    Smaller cells: plain p, descriptive. Total, answer, input tokens, log ratios (geometric mean v1/v0) and means
    without length-cut answers: intervals only.
  * headline measure: reasoning tokens for the three reasoning models (output also counts code the model copies from
    the prompt), pass rate for Qwen3-Coder and Devstral.
  * pooled views (descriptive): per method x dataset and per method x property, rewrites that make the code harder
    to maintain only; LibCST and LLM (Claude Haiku) rewrites are never pooled.
  * agreement between models: Spearman correlation of per-task differences on repetitions 0-2 (same prompts and seeds
    for all five models).
Standard library only; Python 3.8+.
"""
import csv, json, math, random, statistics, sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

TL = Path(__file__).resolve().parent          # swebench_featbench/results/task_level/
HERE = TL.parent                               # swebench_featbench/results/
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / 'stages'))
from analyze import sign_flip, holm, SEED  # noqa: E402

MODELS = [('qwen3-coder-30b-a3b', 'Qwen3-Coder'), ('qwen3.6-35b-a3b', 'Qwen3.6'),
          ('qwen3.8-27b-medium', 'Qwen3.8-med'), ('gpt-oss-120b-medium', 'gpt-oss-med'),
          ('devstral-small-2-24b', 'Devstral')]   # Devstral added 2026-12-11 (no thinking mode, like Qwen3-Coder)
REASONING = {'qwen3.6-35b-a3b', 'qwen3.8-27b-medium', 'gpt-oss-120b-medium'}
LABEL = dict(MODELS)
TOKENS = ['output', 'reasoning', 'total', 'answer', 'input']
TESTED = ['pass', 'output', 'reasoning']
UNCUT = ['output', 'reasoning', 'total', 'answer']
MIN_FAMILY = 12
BOOT = 10000
HARDER = {'study-degradation', 'repo-control-flow', 'repo-control-flow-extended', 'repo-naming', 'repo-decomposition',
          'repo-duplication', 'llm-control-flow', 'llm-naming', 'llm-decomposition', 'llm-duplication'}
METHOD = {'swe-libcst': 'LibCST', 'repo-libcst': 'LibCST', 'swe-llm-haiku': 'LLM (Haiku)', 'old': 'study pairs'}
DATASET_ORDER = ['swe-bench-verified', 'featbench-verified', 'canitedit', 'humanevalfix-python', 'mbpp-plus',
                 'swe-refactor']
KIND_ORDER = ['swe-libcst', 'swe-llm-haiku', 'repo-libcst', 'old']


def prop(dg):
    for p in ('naming', 'control-flow', 'decomposition', 'duplication'):
        if p in dg:
            return p
    return dg


def num(x):
    return None if x == '' else float(x)


# ---- per-task values ---------------------------------------------------------------------------------------------
def diff_fn(measure):
    # pass and token differences: exact, the mean of the per-repetition differences from records.json (the CSV
    # columns are rounded); uncut means and log ratios: from task_pairs.csv (descriptive only)
    if measure == 'pass':
        return lambda r: r['_exact']['pass']
    if measure in TOKENS:
        return lambda r, m=measure: r['_exact'][m]
    if measure.endswith('_uncut'):
        return lambda r, m=measure[:-6]: num(r[f'{m}_diff_uncut'])
    if measure.endswith('_logratio'):
        return lambda r, m=measure[:-9]: num(r[f'{m}_log_ratio'])
    return lambda r, m=measure: float(r[f'{m}_diff'])


def level_fn(measure, v):
    if measure == 'pass':
        return lambda r: 100 * float(r[f'pass_rate_{v}'])
    return lambda r, m=measure: float(r[f'{m}_mean_{v}'])


def by_original(rows, fn):
    g = defaultdict(list)
    for r in rows:
        x = fn(r)
        if x is not None:
            g[r['base_id']].append(x)
    return [statistics.fmean(v) for _, v in sorted(g.items())]


def boot_ci(vals, rng):
    if len(vals) < 2:
        return None, None
    n = len(vals)
    ms = sorted(sum(rng.choices(vals, k=n)) / n for _ in range(BOOT))
    return ms[int(0.025 * BOOT)], ms[int(0.975 * BOOT) - 1]


def effect(rows, measure, key, test):
    vals = by_original(rows, diff_fn(measure))
    if not vals:
        return None
    rng = random.Random(f'{SEED}|{key}|{measure}')
    lo, hi = boot_ci(vals, rng)
    e = dict(measure=measure, originals=len(vals), tasks=len(rows), mean=statistics.fmean(vals), ci_low=lo, ci_high=hi,
             up=sum(v > 0 for v in vals), down=sum(v < 0 for v in vals))
    if measure.endswith('_logratio'):
        e.update(ratio=math.exp(e['mean']), ratio_low=math.exp(lo) if lo is not None else None,
                 ratio_high=math.exp(hi) if hi is not None else None)
    elif measure in TOKENS or measure == 'pass':
        e['v0'] = statistics.fmean(by_original(rows, level_fn(measure, 'v0')))
        e['v1'] = statistics.fmean(by_original(rows, level_fn(measure, 'v1')))
    if test:
        sf = sign_flip(vals)
        e.update(p=sf['p'], method=sf['method'])
    return e


def measures_for(model):
    toks = [m for m in TOKENS if m != 'reasoning' or model in REASONING]
    tested = [m for m in TESTED if m != 'reasoning' or model in REASONING]
    logr = [f'{m}_logratio' for m in toks]
    unc = [f'{m}_uncut' for m in UNCUT if m != 'reasoning' or model in REASONING]
    return tested, ['pass'] + toks + logr + unc


# ---- loading ------------------------------------------------------------------------------------------------------
def load():
    pairs = list(csv.DictReader(open(TL / 'task_pairs.csv', newline='')))
    index = {r['task_id']: r for r in csv.DictReader(open(TL / 'task_index.csv', newline=''))}
    rec = json.load(open(TL / 'records.json'))
    for r in pairs:
        br = rec[r['task_id']]['models'][r['model']]['diff']['by_repetition']
        r['_exact'] = {'pass': 100 * statistics.fmean(x['passed'] for x in br),
                       **{m: statistics.fmean(x[m] for x in br) for m in TOKENS}}
    return pairs, index, rec


def cells_of(index):
    c = defaultdict(list)
    for t, r in index.items():
        c[(r['dataset'], r['kind'], r['direction_group'])].append(t)
    order = lambda k: (DATASET_ORDER.index(k[0]), KIND_ORDER.index(k[1]), k[2])
    return {k: c[k] for k in sorted(c, key=order)}


# ---- analyses -----------------------------------------------------------------------------------------------------
def cell_effects(pairs, cells):
    by = defaultdict(list)
    for r in pairs:
        by[(r['model'], r['dataset'], r['kind'], r['direction_group'])].append(r)
    out = {}
    for model, _ in MODELS:
        tested, allm = measures_for(model)
        res, family = [], []
        for cell in cells:
            rows = by[(model,) + cell]
            originals = len({r['base_id'] for r in rows})
            u = dict(dataset=cell[0], kind=cell[1], dg=cell[2], originals=originals, tasks=len(rows),
                     in_family=originals >= MIN_FAMILY, effects={})
            for m in allm:
                e = effect(rows, m, f'cell|{model}|{"|".join(cell)}', m in tested)
                u['effects'][m] = e
                if e and m in tested and u['in_family']:
                    family.append(e)
            res.append(u)
        for e, adj in zip(family, holm([e['p'] for e in family])):
            e['p_holm'] = adj
        out[model] = dict(cells=res, holm_family_size=len(family))
    return out


def pooled_effects(pairs):
    scopes = []
    harder = [r for r in pairs if r['direction_group'] in HARDER]
    for meth in ('LibCST', 'LLM (Haiku)', 'study pairs'):
        rs = [r for r in harder if METHOD[r['kind']] == meth]
        scopes.append((f'{meth}, all datasets', rs))
        for ds in DATASET_ORDER:
            sub = [r for r in rs if r['dataset'] == ds]
            if sub and len({r['dataset'] for r in rs}) > 1:
                scopes.append((f'{meth}, {ds}', sub))
    for meth in ('LibCST', 'LLM (Haiku)'):
        for p in ('naming', 'control-flow', 'decomposition', 'duplication'):
            sub = [r for r in harder if METHOD[r['kind']] == meth and prop(r['direction_group']) == p]
            scopes.append((f'{meth}, {p} (all datasets)', sub))
    out = {}
    for model, _ in MODELS:
        ms = ['pass', 'output', 'total'] + (['reasoning', 'reasoning_logratio'] if model in REASONING else [])
        res = []
        for name, rs in scopes:
            rs = [r for r in rs if r['model'] == model]
            res.append(dict(scope=name, effects={m: effect(rs, m, f'pool|{model}|{name}', False) for m in ms}))
        out[model] = res
    return out


def swe_refactor(pairs, index):
    out = {}
    for model, _ in MODELS:
        rows = [r for r in pairs if r['model'] == model and r['dataset'] == 'swe-refactor']
        ms = ['pass', 'output', 'total', 'input'] + (['reasoning', 'reasoning_logratio'] if model in REASONING else [])
        res = dict(by_task_type={})
        for tt in sorted({r['task_type'] for r in rows}):
            sub = [r for r in rows if r['task_type'] == tt]
            res['by_task_type'][tt] = {m: effect(sub, m, f'swr|{model}|{tt}', m in TESTED) for m in ms}
        key = 'reasoning_diff' if model in REASONING else 'pass_rate_diff'
        top = sorted(rows, key=lambda r: abs(float(r[key])), reverse=True)[:6]
        res['largest'] = [dict(task_id=r['task_id'], task_type=r['task_type'], factor=index[r['task_id']]['factor'],
                               pass_v0=float(r['pass_rate_v0']), pass_v1=float(r['pass_rate_v1']),
                               reasoning_v0=float(r['reasoning_mean_v0']), reasoning_v1=float(r['reasoning_mean_v1']),
                               input_diff=float(r['input_diff'])) for r in top]
        out[model] = res
    return out


def ranks(x):
    o = sorted(range(len(x)), key=lambda i: x[i])
    r = [0.0] * len(x)
    i = 0
    while i < len(o):
        j = i
        while j + 1 < len(o) and x[o[j + 1]] == x[o[i]]:
            j += 1
        for k in range(i, j + 1):
            r[o[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(x, y):
    if len(x) < 3:
        return None
    rx, ry = ranks(x), ranks(y)
    mx, my = statistics.fmean(rx), statistics.fmean(ry)
    sxy = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    sxx, syy = sum((a - mx) ** 2 for a in rx), sum((b - my) ** 2 for b in ry)
    return sxy / math.sqrt(sxx * syy) if sxx and syy else None


def task_views(pairs, index, rec):
    P = {(r['model'], r['task_id']): r for r in pairs}
    tasks = list(index)
    # agreement on pass: every model's pass rate lower (higher) on v1
    agree = dict(all_lower=[], all_higher=[])
    for t in tasks:
        d = [float(P[(m, t)]['pass_rate_diff']) for m, _ in MODELS]
        if all(x < 0 for x in d):
            agree['all_lower'].append(t)
        if all(x > 0 for x in d):
            agree['all_higher'].append(t)
    # per-task differences on repetitions 0-2
    def d02(m, t, k):
        br = [x for x in rec[t]['models'][m]['diff']['by_repetition'] if x['repetition'] <= 2]
        return statistics.fmean(x[k] for x in br)
    corr = []
    for scope, ts in (('all tasks', tasks),
                      ('swe-bench-verified', [t for t in tasks if index[t]['dataset'] == 'swe-bench-verified'])):
        for k, models in (('passed', [m for m, _ in MODELS]), ('output', [m for m, _ in MODELS]),
                          ('reasoning', [m for m, _ in MODELS if m in REASONING])):
            for a, b in combinations(models, 2):
                corr.append(dict(scope=scope, measure='pass' if k == 'passed' else k, a=a, b=b, n=len(ts),
                                 rho=spearman([d02(a, t, k) for t in ts], [d02(b, t, k) for t in ts])))
    # does a longer rewrite (more input tokens) go with more reasoning / output?
    length = []
    for m, _ in MODELS:
        for k in (['reasoning'] if m in REASONING else []) + ['output', 'pass_rate']:
            col = 'pass_rate_diff' if k == 'pass_rate' else f'{k}_diff'
            for scope in ('all tasks', 'swe-bench-verified'):
                rs = [P[(m, t)] for t in tasks if scope == 'all tasks' or index[t]['dataset'] == scope]
                length.append(dict(model=m, measure=k, scope=scope, n=len(rs),
                                   rho=spearman([float(r['input_diff']) for r in rs], [float(r[col]) for r in rs])))
    # largest changes per model on the headline measure
    top = {}
    for m, _ in MODELS:
        key = 'reasoning_diff' if m in REASONING else 'pass_rate_diff'
        rs = sorted((P[(m, t)] for t in tasks), key=lambda r: float(r[key]))
        pick = lambda r: dict(task_id=r['task_id'], dataset=r['dataset'], kind=r['kind'], dg=r['direction_group'],
                              value=float(r[key]), v0=float(r[key.replace('_diff', '_mean_v0')] if m in REASONING
                                                            else r['pass_rate_v0']),
                              v1=float(r[key.replace('_diff', '_mean_v1')] if m in REASONING else r['pass_rate_v1']))
        top[m] = dict(measure=key, lowest=[pick(r) for r in rs[:8]], highest=[pick(r) for r in rs[::-1][:8]])
    return dict(agree=agree, correlations=corr, length=length, top=top)


def cross_check(cells_out):
    """Cells identical to analyze_main.py analysis A units (swe-libcst, swe-llm-haiku): means must match."""
    a = json.load(open(HERE / 'analysis/analysis.json'))['A']
    checks = []
    for model, _ in MODELS:
        units = {(u['kind'], u['dg']): u for u in a[model]['units']}
        for c in cells_out[model]['cells']:
            if c['kind'] not in ('swe-libcst', 'swe-llm-haiku'):
                continue
            u = units[(c['kind'], c['dg'])]
            for mine, theirs in (('pass', 'pass'), ('output', 'out_tokens')):
                e, f = c['effects'][mine], u[theirs]
                # exact sign-flip p must agree exactly; Monte Carlo p differs by sampling order (originals are
                # visited in another order than in analyze_main.py), so allow 0.03
                exact = e['method'].startswith('exact') and f['method'].startswith('exact')
                p_ok = abs(e['p'] - f['p']) < (1e-12 if exact else 0.03)
                checks.append(dict(model=model, kind=c['kind'], dg=c['dg'], measure=mine, mean=e['mean'],
                                   mean_main=f['mean'], p=e['p'], p_main=f['p'], p_exact=exact,
                                   ok=abs(e['mean'] - f['mean']) < 1e-9 and e['originals'] == f['groups'] and p_ok))
    return checks


# ---- output -------------------------------------------------------------------------------------------------------
def f(x, nd=0, sign=False):
    if x is None:
        return '-'
    return f'{x:+,.{nd}f}' if sign else f'{x:,.{nd}f}'


def fp(p):
    return '-' if p is None else ('<0.001' if p < 0.001 else f'{p:.3f}')


def ci(e, nd=0):
    return '-' if e is None or e['ci_low'] is None else f'[{f(e["ci_low"], nd, True)}, {f(e["ci_high"], nd, True)}]'


def ratio(e):
    if e is None:
        return '-'
    s = f'x{e["ratio"]:.2f}'
    return s + (f' [{e["ratio_low"]:.2f}, {e["ratio_high"]:.2f}]' if e['ratio_low'] is not None else '')


def cell_name(c):
    return f'{c["dataset"]} / {c["kind"]} / {c["dg"]}'


def sig(e):
    if e is None or e.get('p_holm') is None:
        return ''
    return ' **' if e['p_holm'] < 0.05 else ''


def markdown(C, Pool, S, T, X):
    L = ['# Rewrite effects per dataset, kind and direction (task-level record)', '',
         'Built by `analyze_task_level.py` (this folder) from the task-level record (see README.md). '
         'All differences are rewrite (v1) - original (v0). Each value is a mean over originals: tasks of a cell '
         'that share an original are averaged first. 95% intervals: percentile bootstrap over originals (10,000). '
         'p: paired sign-flip over originals. p_holm: Holm within the model\'s family = cells with >= 12 originals '
         'x {pass, output, reasoning} (Qwen3-Coder, Devstral: pass, output). Cells with fewer originals: plain p only '
         '(descriptive). `**` = p_holm < 0.05. x-ratio = geometric mean of v1/v0 per original.', '',
         'Headline measure: **reasoning tokens** for the reasoning models (output tokens also count code copied '
         'from the prompt), **pass rate** for Qwen3-Coder and Devstral (no thinking).', '',
         'Direction: every new-pair kind and `study-degradation` make the code harder to maintain; '
         '`study-restructuring` (1 task) makes it easier; `upstream-refactoring` (SWE-Refactor) is the developers\' '
         'own refactoring, direction not established.', '']
    # 1 cells
    L += ['## 1. Effect per cell', '']
    for model, label in MODELS:
        out = C[model]
        L += [f'### {label} (Holm family: {out["holm_family_size"]} tests)', '']
        if model in REASONING:
            L += ['| cell | orig. | reasoning v0 -> v1 | diff [95% CI] | x-ratio [CI] | up/down | p | p_holm | '
                  'pass diff pp [CI] | p_holm | output diff | p_holm |', '|' + '---|' * 12]
            for c in out['cells']:
                e, lr, pa, o = (c['effects'].get(k) for k in ('reasoning', 'reasoning_logratio', 'pass', 'output'))
                L.append(f'| {cell_name(c)} | {c["originals"]} | {f(e["v0"])} -> {f(e["v1"])} | '
                         f'{f(e["mean"], 0, True)} {ci(e)}{sig(e)} | {ratio(lr)} | {e["up"]}/{e["down"]} | {fp(e["p"])} | '
                         f'{fp(e.get("p_holm"))} | {f(pa["mean"], 1, True)} {ci(pa, 1)}{sig(pa)} | '
                         f'{fp(pa.get("p_holm"))} | {f(o["mean"], 0, True)}{sig(o)} | {fp(o.get("p_holm"))} |')
        else:
            L += ['| cell | orig. | pass % v0 -> v1 | diff pp [95% CI] | up/down | p | p_holm | output diff [CI] | '
                  'p_holm | x-ratio output |', '|' + '---|' * 10]
            for c in out['cells']:
                pa, o, lr = (c['effects'].get(k) for k in ('pass', 'output', 'output_logratio'))
                L.append(f'| {cell_name(c)} | {c["originals"]} | {f(pa["v0"], 1)} -> {f(pa["v1"], 1)} | '
                         f'{f(pa["mean"], 1, True)} {ci(pa, 1)}{sig(pa)} | {pa["up"]}/{pa["down"]} | {fp(pa["p"])} | '
                         f'{fp(pa.get("p_holm"))} | {f(o["mean"], 0, True)} {ci(o)}{sig(o)} | {fp(o.get("p_holm"))} | '
                         f'{ratio(lr)} |')
        L.append('')
    # 1b descriptive token table
    L += ['### Token differences, descriptive (mean over originals; intervals in summary.json / cells.csv)', '',
          '| cell | model | input | output | output w/o cut | total | answer | reasoning | reasoning w/o cut |',
          '|' + '---|' * 9]
    for i in range(len(C[MODELS[0][0]]['cells'])):
        for model, label in MODELS:
            c = C[model]['cells'][i]
            g = lambda k: f(c['effects'][k]['mean'], 0, True) if c['effects'].get(k) else '-'
            L.append(f'| {cell_name(c) if model == MODELS[0][0] else ""} | {label} | {g("input")} | {g("output")} | '
                     f'{g("output_uncut")} | {g("total")} | {g("answer")} | {g("reasoning")} | {g("reasoning_uncut")} |')
    L.append('')
    # 2 pooled
    L += ['## 2. Pooled views (harder-to-maintain rewrites only; descriptive)', '',
          '| scope | model | orig. | pass diff pp [CI] | reasoning diff [CI] | reasoning x-ratio | output diff [CI] | '
          'total diff |', '|' + '---|' * 8]
    for i in range(len(Pool[MODELS[0][0]])):
        for model, label in MODELS:
            s = Pool[model][i]
            e = s['effects']
            if e['pass'] is None:
                continue
            r = e.get('reasoning')
            L.append(f'| {s["scope"] if model == MODELS[0][0] else ""} | {label} | {e["pass"]["originals"]} | '
                     f'{f(e["pass"]["mean"], 1, True)} {ci(e["pass"], 1)} | '
                     f'{(f(r["mean"], 0, True) + " " + ci(r)) if r else "-"} | {ratio(e.get("reasoning_logratio"))} | '
                     f'{f(e["output"]["mean"], 0, True)} {ci(e["output"])} | {f(e["total"]["mean"], 0, True)} |')
    L.append('')
    # 3 swe-refactor
    L += ['## 3. SWE-Refactor (upstream refactoring; developers\' own before/after code)', '',
          '| model | task type | orig. | pass % v0 -> v1 | pass diff pp [CI] | p | reasoning v0 -> v1 | '
          'reasoning diff [CI] | p | x-ratio | input diff | output diff |', '|' + '---|' * 12]
    for model, label in MODELS:
        for tt, e in S[model]['by_task_type'].items():
            r = e.get('reasoning')
            L.append(f'| {label} | {tt} | {e["pass"]["originals"]} | {f(e["pass"]["v0"], 1)} -> {f(e["pass"]["v1"], 1)} | '
                     f'{f(e["pass"]["mean"], 1, True)} {ci(e["pass"], 1)} | {fp(e["pass"]["p"])} | '
                     f'{(f(r["v0"]) + " -> " + f(r["v1"])) if r else "-"} | '
                     f'{(f(r["mean"], 0, True) + " " + ci(r)) if r else "-"} | {fp(r["p"]) if r else "-"} | '
                     f'{ratio(e.get("reasoning_logratio"))} | {f(e["input"]["mean"], 0, True)} | '
                     f'{f(e["output"]["mean"], 0, True)} |')
    L += ['', 'Largest per-task changes on the headline measure (reasoning tokens; Qwen3-Coder, Devstral: pass rate):', '',
          '| model | task | type | factor | pass v0 -> v1 | reasoning v0 -> v1 | input diff |', '|' + '---|' * 7]
    for model, label in MODELS:
        for x in S[model]['largest']:
            L.append(f'| {label} | {x["task_id"]} | {x["task_type"]} | {x["factor"]} | '
                     f'{x["pass_v0"]:.2f} -> {x["pass_v1"]:.2f} | {f(x["reasoning_v0"])} -> {f(x["reasoning_v1"])} | '
                     f'{f(x["input_diff"], 0, True)} |')
    L.append('')
    # 4 task-level
    L += ['## 4. Task-level views', '',
          f'Tasks where **every** model passes less often on the rewrite: {len(T["agree"]["all_lower"])}; '
          f'where every model passes more often: {len(T["agree"]["all_higher"])} (of 507).', '']
    for k in ('all_lower', 'all_higher'):
        if T['agree'][k]:
            L.append(f'- {k.replace("_", " ")}: ' + ', '.join(f'`{t}`' for t in T['agree'][k]))
    L += ['', 'Agreement between models on per-task differences (Spearman, repetitions 0-2):', '',
          '| scope | measure | model pair | n | rho |', '|---|---|---|---|---|']
    for c in T['correlations']:
        L.append(f'| {c["scope"]} | {c["measure"]} | {LABEL[c["a"]]} vs {LABEL[c["b"]]} | {c["n"]} | '
                 f'{f(c["rho"], 2) if c["rho"] is not None else "-"} |')
    L += ['', 'Longer rewrite vs change in effort (Spearman of input-token difference with the measure\'s difference):',
          '', '| model | measure | scope | n | rho |', '|---|---|---|---|---|']
    for c in T['length']:
        L.append(f'| {LABEL[c["model"]]} | {c["measure"]} | {c["scope"]} | {c["n"]} | '
                 f'{f(c["rho"], 2) if c["rho"] is not None else "-"} |')
    L += ['', 'Largest per-task changes on the headline measure:', '',
          '| model | direction | task | cell | v0 | v1 | diff |', '|' + '---|' * 7]
    for model, label in MODELS:
        tp = T['top'][model]
        nd = 0 if model in REASONING else 2
        for side in ('highest', 'lowest'):
            for x in tp[side][:5]:
                L.append(f'| {label} | {side} | {x["task_id"]} | {x["dataset"]} / {x["kind"]} / {x["dg"]} | '
                         f'{f(x["v0"], nd)} | {f(x["v1"], nd)} | {f(x["value"], nd, True)} |')
    L += ['', '## 5. Checks', '',
          f'Cells identical to analyze_main.py analysis A (swe-libcst, swe-llm-haiku; pass and output): '
          f'{sum(c["ok"] for c in X)}/{len(X)} agree (means within 1e-9, same number of originals; exact sign-flip p '
          f'identical ({sum(c["p_exact"] for c in X)} cases); Monte Carlo p within 0.03, largest gap '
          f'{max(abs(c["p"] - c["p_main"]) for c in X if not c["p_exact"]):.3f}).', '']
    return '\n'.join(L) + '\n'


def write(path, text, replace):
    if path.exists() and not replace:
        raise SystemExit(f'{path.relative_to(REPO)} exists; use --replace to rebuild it')
    tmp = path.with_name(path.name + '.tmp')
    with open(tmp, 'x', newline='') as fh:
        fh.write(text)
    path.with_name(path.name + '.tmp').replace(path)
    print(path.relative_to(REPO))


def main():
    replace = '--replace' in sys.argv
    pairs, index, rec = load()
    cells = cells_of(index)
    C = cell_effects(pairs, cells)
    Pool = pooled_effects(pairs)
    S = swe_refactor(pairs, index)
    T = task_views(pairs, index, rec)
    X = cross_check(C)
    if not all(c['ok'] for c in X):
        raise SystemExit('cross-check with analysis A failed: ' + json.dumps([c for c in X if not c['ok']])[:2000])
    rows = []
    for model, _ in MODELS:
        for c in C[model]['cells']:
            for m, e in c['effects'].items():
                if e:
                    rows.append(dict(model=model, scope='cell', dataset=c['dataset'], kind=c['kind'], dg=c['dg'],
                                     in_family=int(c['in_family']), **{k: e.get(k, '') for k in
                                     ('measure', 'originals', 'tasks', 'v0', 'v1', 'mean', 'ci_low', 'ci_high', 'up',
                                      'down', 'ratio', 'ratio_low', 'ratio_high', 'p', 'p_holm')}))
        for s in Pool[model]:
            for m, e in s['effects'].items():
                if e:
                    rows.append(dict(model=model, scope=s['scope'], dataset='', kind='', dg='', in_family=0,
                                     **{k: e.get(k, '') for k in ('measure', 'originals', 'tasks', 'v0', 'v1', 'mean',
                                        'ci_low', 'ci_high', 'up', 'down', 'ratio', 'ratio_low', 'ratio_high', 'p',
                                        'p_holm')}))
    import io
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    write(TL / 'cells.csv', buf.getvalue(), replace)
    write(TL / 'summary.json', json.dumps(dict(cells=C, pooled=Pool, swe_refactor=S, task_views=T, cross_check=X),
                                          indent=1), replace)
    write(TL / 'SUMMARY.md', markdown(C, Pool, S, T, X), replace)


if __name__ == '__main__':
    main()
