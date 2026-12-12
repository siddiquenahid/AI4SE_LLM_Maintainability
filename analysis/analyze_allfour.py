#!/usr/bin/env python3
"""Combined-change analysis: SWE-bench pairs whose v1 has 2-4 of the four changes together (pairs/*-all-four*),
from data/answers/answers-allfour-<model>.csv, compared with the one-change pairs of the main runs (answers-<model>.csv).

Usage: python3 analysis/analyze_allfour.py [--replace]   (writes results/allfour/TABLES.md and allfour.json)

Method: as analyze_main.py, whose functions are imported (round = one repetition, v0 and v1 share the seed; task
difference = mean over rounds; tasks sharing a base_id averaged into one group; paired sign-flip over groups; 95%
percentile bootstrap over groups). Tested measures as in the task-level analysis (decision B, 2026-12-09): pass,
output tokens, reasoning tokens (reasoning models only). LibCST and Claude Haiku pairs are never pooled.

Analyses
  A  original (v0) vs combined rewrite (v1) per model and method (LibCST, Haiku). Holm per model over
     methods x tested measures. Descriptive: by number of changes (2, 3, 4), answer/input tokens, capped answers.
  B  LibCST vs Haiku combined rewrites of the same base task (byte-identical v0 prompt): difference of effects
     (Haiku - LibCST); Holm per model over the tested measures.
  C  combined vs one change: per base task and method, the combined effect minus the mean effect of the one-change
     pairs of the same base (main run, same model, same method, all properties). Holm per model over methods x tested
     measures. Descriptive: the sum of the one-change effects of exactly the changes v1 contains (additive
     prediction), where every one of them has a one-change pair on that base.
  D  across models (repetitions 0-2: same prompts and seeds for all five models): pass rates, effects, flips;
     pairwise model differences of the pass effect (matched on base; Holm over model pairs x methods).
  E  run-to-run check: the v0 prompts are byte-identical to the v0 prompts of the one-change pairs of the same base
     in the main run, with the same seeds. Per model: v0 verdicts and answer texts of the same (base, repetition) in
     both runs (Qwen3-Coder and Qwen3.6 ran on other GPUs than in their main runs).
  F  combined vs each single rewrite it contains (same base, same original code): combined effect minus the effect of
     the one-change pair for that property; Holm per model over methods x properties x tested measures. Also per-pair
     outcomes (descriptive).
Standard library only; Python 3.8+.
"""
import csv, hashlib, json, random, statistics, sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from analyze_main import (load, tasks_of, task_diff, task_level, group_means, boot_ci, effect, answer_rate,  # noqa: E402
                          sign_flip, holm, SEED, f, fp, ci, REPO)

MODELS = [('qwen3-coder-30b-a3b', 'Qwen3-Coder'), ('qwen3.6-35b-a3b', 'Qwen3.6'),
          ('qwen3.8-27b-medium', 'Qwen3.8-med'), ('gpt-oss-120b-medium', 'gpt-oss-med'),
          ('devstral-small-2-24b', 'Devstral')]
REASONING = {'qwen3.6-35b-a3b', 'qwen3.8-27b-medium', 'gpt-oss-120b-medium'}
METHODS = [('LibCST', 'swe-allfour-libcst', 'swe-libcst'), ('Haiku', 'swe-allfour-haiku', 'swe-llm-haiku')]
CHANGE_DG = {'LibCST': {'naming': 'repo-naming', 'control_flow': 'repo-control-flow-extended',
                        'decomposition': 'repo-decomposition', 'duplication': 'repo-duplication'},
             'Haiku': {'naming': 'llm-naming', 'control_flow': 'llm-control-flow',
                       'decomposition': 'llm-decomposition', 'duplication': 'llm-duplication'}}
AF_DIR = REPO / 'pipeline/pairs'      # combined-change pairs (*-all-four*), next to the one-change pairs
MEAS = {'pass': 'pass', 'output': 'out_tokens', 'reasoning': 'reasoning_tokens'}


def tested(model):
    return ['pass', 'output'] + (['reasoning'] if model in REASONING else [])


def changes_of(pair_id):
    rec = json.load(open(AF_DIR / pair_id / 'pair.json'))['record']
    return rec['changes'], rec['changes_count']


def analysis_a(af):
    out = {}
    for name, label in MODELS:
        rng = random.Random(SEED)
        rows, tasks = af[name], list(tasks_of(af[name]).values())
        res, family = dict(units=[], by_changes=[]), []
        for meth, kind, _ in METHODS:
            ts = [t for t in tasks if t['kind'] == kind]
            rs = [r for r in rows if r['kind'] == kind]
            u = dict(method=meth, pairs=len({t['pair'] for t in ts}), answers=len(rs),
                     pass_v0=answer_rate(rs, 'pass', 'v0'), pass_v1=answer_rate(rs, 'pass', 'v1'),
                     out_v0=answer_rate(rs, 'out_tokens', 'v0'), out_v1=answer_rate(rs, 'out_tokens', 'v1'),
                     reasoning_v0=answer_rate(rs, 'reasoning_tokens', 'v0'),
                     reasoning_v1=answer_rate(rs, 'reasoning_tokens', 'v1'),
                     capped_v0=sum(r['capped'] for r in rs if r['variant'] == 'v0'),
                     capped_v1=sum(r['capped'] for r in rs if r['variant'] == 'v1'))
            for m in tested(name):
                u[m] = effect(ts, MEAS[m], rng)
                family.append(u[m])
            for o in ('answer_tokens', 'in_tokens'):
                g = group_means(ts, lambda t, o=o: task_diff(t, o))
                u[o] = statistics.mean(g.values())
            res['units'].append(u)
            for n in (2, 3, 4):
                tn = [t for t in ts if changes_of(t['pair'])[1] == n]
                if tn:
                    res['by_changes'].append(dict(method=meth, changes=n, pairs=len(tn), pass_v0=level(tn, 'v0'),
                                                  pass_v1=level(tn, 'v1'), pass_=effect(tn, 'pass', rng),
                                                  head=effect(tn, MEAS['reasoning' if name in REASONING else 'output'], rng)))
        for e, adj in zip(family, holm([e['p'] for e in family])):
            e['p_holm'] = adj
        res['holm_family_size'] = len(family)
        out[name] = res
    return out


def level(ts, variant):
    v = [task_level(t, 'pass', variant) for t in ts]
    return statistics.mean(v) if v else None


def analysis_b(af):
    out = {}
    for name, label in MODELS:
        rng = random.Random(SEED)
        tasks = list(tasks_of(af[name]).values())
        res, family = [], []
        for m in tested(name):
            gl = group_means([t for t in tasks if t['kind'] == 'swe-allfour-libcst'], lambda t: task_diff(t, MEAS[m]))
            gh = group_means([t for t in tasks if t['kind'] == 'swe-allfour-haiku'], lambda t: task_diff(t, MEAS[m]))
            both = sorted(set(gl) & set(gh))
            d = [gh[b] - gl[b] for b in both]
            sf = sign_flip(d)
            lo, hi = boot_ci(d, rng)
            e = dict(measure=m, bases=len(both), libcst=statistics.mean(gl[b] for b in both),
                     haiku=statistics.mean(gh[b] for b in both), haiku_minus_libcst=statistics.mean(d), ci_low=lo,
                     ci_high=hi, p=sf['p'], method=sf['method'])
            res.append(e)
            family.append(e)
        for e, adj in zip(family, holm([e['p'] for e in family])):
            e['p_holm'] = adj
        out[name] = res
    return out


def analysis_c(af, main):
    out = {}
    for name, label in MODELS:
        rng = random.Random(SEED)
        at, mt = list(tasks_of(af[name]).values()), list(tasks_of(main[name]).values())
        res, family = dict(tests=[], additive=[]), []
        for meth, kind, one_kind in METHODS:
            ats = [t for t in at if t['kind'] == kind]
            for m in tested(name):
                ga = group_means(ats, lambda t: task_diff(t, MEAS[m]))
                g1 = group_means([t for t in mt if t['kind'] == one_kind], lambda t: task_diff(t, MEAS[m]))
                both = sorted(set(ga) & set(g1))
                d = [ga[b] - g1[b] for b in both]
                sf = sign_flip(d)
                lo, hi = boot_ci(d, rng)
                e = dict(method=meth, measure=m, bases=len(both), combined=statistics.mean(ga[b] for b in both),
                         one_change=statistics.mean(g1[b] for b in both), combined_minus_one=statistics.mean(d),
                         ci_low=lo, ci_high=hi, p=sf['p'], method_test=sf['method'])
                res['tests'].append(e)
                family.append(e)
            # additive prediction: sum of the one-change effects of exactly the changes in v1 (pass)
            by_dg = defaultdict(dict)
            for t in mt:
                if t['kind'] == one_kind:
                    by_dg[t['base']].setdefault(t['dg'], []).append(task_diff(t, 'pass'))
            obs, pred = [], []
            for t in ats:
                chg, _ = changes_of(t['pair'])
                dgs = [CHANGE_DG[meth][c] for c in chg]
                if all(dg in by_dg[t['base']] for dg in dgs):
                    obs.append(task_diff(t, 'pass'))
                    pred.append(sum(statistics.mean(by_dg[t['base']][dg]) for dg in dgs))
            if obs:
                d = [o - p for o, p in zip(obs, pred)]
                res['additive'].append(dict(method=meth, tasks=len(obs), observed=statistics.mean(obs),
                                            predicted=statistics.mean(pred), observed_minus_predicted=statistics.mean(d),
                                            p=sign_flip(d)['p']))
        for e, adj in zip(family, holm([e['p'] for e in family])):
            e['p_holm'] = adj
        res['holm_family_size'] = len(family)
        out[name] = res
    return out


PROPS = ['naming', 'control_flow', 'decomposition', 'duplication']


def analysis_f(af, main):
    """Combined rewrite vs each single rewrite it contains, on the same base task (same original code).

    F1: for every combined pair and every change p it contains that has a one-change pair of the same method on the
    same base (main run), d = combined effect - effect of the one-change pair(s) for p. Unit: base (d averaged over the
    combined pairs of that base). Holm per model over methods x properties x tested measures.
    F2 (descriptive, pass): per combined pair whose changes all have a one-change pair on that base, whether the
    combined rewrite lowers the pass rate (effect < 0) and whether any of its single changes did. "Any single change
    down" becomes more likely with more changes (more noisy estimates), so these counts are not a test. (A comparison
    with the worst single change was dropped: the minimum of noisy effects is biased downwards.)"""
    out = {}
    for name, label in MODELS:
        rng = random.Random(SEED)
        at, mt = list(tasks_of(af[name]).values()), list(tasks_of(main[name]).values())
        res, fam1 = dict(per_property=[], outcomes=[]), []
        for meth, kind, one_kind in METHODS:
            ats = [t for t in at if t['kind'] == kind]
            one = defaultdict(lambda: defaultdict(list))    # base -> dg -> one-change tasks
            for t in mt:
                if t['kind'] == one_kind:
                    one[t['base']][t['dg']].append(t)

            def single(base, prop, m):
                ts = one[base].get(CHANGE_DG[meth][prop])
                return statistics.mean(task_diff(t, MEAS[m]) for t in ts) if ts else None

            for p in PROPS:
                for m in tested(name):
                    per_base = defaultdict(list)
                    comb, sing = defaultdict(list), defaultdict(list)
                    for t in ats:
                        if p not in changes_of(t['pair'])[0]:
                            continue
                        s = single(t['base'], p, m)
                        if s is None:
                            continue
                        c = task_diff(t, MEAS[m])
                        per_base[t['base']].append(c - s)
                        comb[t['base']].append(c)
                        sing[t['base']].append(s)
                    bases = sorted(per_base)
                    if not bases:
                        continue
                    d = [statistics.mean(per_base[b]) for b in bases]
                    sf = sign_flip(d)
                    lo, hi = boot_ci(d, rng)
                    e = dict(method=meth, property=p, measure=m, bases=len(bases),
                             combined=statistics.mean(statistics.mean(comb[b]) for b in bases),
                             single=statistics.mean(statistics.mean(sing[b]) for b in bases),
                             combined_minus_single=statistics.mean(d), ci_low=lo, ci_high=hi, p=sf['p'],
                             method_test=sf['method'])
                    res['per_property'].append(e)
                    fam1.append(e)
            # F2 (pass, descriptive)
            out_rows = defaultdict(list)
            for t in ats:
                chg = changes_of(t['pair'])[0]
                ss = [single(t['base'], c, 'pass') for c in chg]
                if any(s is None for s in ss):
                    continue
                c = task_diff(t, 'pass')
                out_rows[t['base']].append((c < 0, any(s < 0 for s in ss)))
            bases = sorted(out_rows)
            if bases:
                cnt = defaultdict(int)
                for b in bases:
                    for x in out_rows[b]:
                        cnt[x] += 1
                res['outcomes'].append(dict(method=meth, pairs=sum(cnt.values()),
                                            combined_down_single_down=cnt[(True, True)],
                                            combined_down_no_single_down=cnt[(True, False)],
                                            combined_not_down_single_down=cnt[(False, True)],
                                            neither=cnt[(False, False)]))
        for e, adj in zip(fam1, holm([e['p'] for e in fam1])):
            e['p_holm'] = adj
        res['holm_family_size'] = len(fam1)
        out[name] = res
    return out


def analysis_d(af):
    rng = random.Random(SEED)
    tasks = {n: tasks_of(af[n], max_rep=2) for n, _ in MODELS}
    res = dict(levels=[], pairwise=[])
    for name, label in MODELS:
        rows = [r for r in af[name] if r['repetition'] <= 2]
        for meth, kind, _ in METHODS:
            rs = [r for r in rows if r['kind'] == kind]
            ts = [t for t in tasks[name].values() if t['kind'] == kind]
            fl = defaultdict(int)
            for t in ts:
                for rd in t['rounds'].values():
                    fl[(rd['v0']['passed'], rd['v1']['passed'])] += 1
            res['levels'].append(dict(model=label, method=meth, answers=len(rs), pass_v0=answer_rate(rs, 'pass', 'v0'),
                                      pass_v1=answer_rate(rs, 'pass', 'v1'), effect=effect(ts, 'pass', rng),
                                      both_pass=fl[(1, 1)], both_fail=fl[(0, 0)], v0_only=fl[(1, 0)], v1_only=fl[(0, 1)]))
    family = []
    for meth, kind, _ in METHODS:
        for (n1, l1), (n2, l2) in combinations(MODELS, 2):
            g1 = group_means([t for t in tasks[n1].values() if t['kind'] == kind], lambda t: task_diff(t, 'pass'))
            g2 = group_means([t for t in tasks[n2].values() if t['kind'] == kind], lambda t: task_diff(t, 'pass'))
            both = sorted(set(g1) & set(g2))
            d = [g1[b] - g2[b] for b in both]
            sf = sign_flip(d)
            e = dict(method=meth, model_a=l1, model_b=l2, groups=len(d), a_minus_b=statistics.mean(d), p=sf['p'])
            family.append(e)
            res['pairwise'].append(e)
    for e, adj in zip(family, holm([e['p'] for e in family])):
        e['p_holm'] = adj
    return res


TEXT_SHA = None


def text_hash(r):
    """sha256 of the answer text, from data/answers/answer-text-sha256.csv (made by build_tables.py from the raw runs)."""
    global TEXT_SHA
    if TEXT_SHA is None:
        TEXT_SHA = {(h['run'], h['bundle'], h['attempt_id']): h['answer_sha256']
                    for h in csv.DictReader(open(REPO / 'data/answers/answer-text-sha256.csv', newline=''))}
    return TEXT_SHA[(r['run'], r['bundle'], r['attempt_id'])]


def prompt_hash(r, af_side):
    pair = r['pair_id']
    base = (AF_DIR if af_side else REPO / 'pipeline/pairs') / pair / 'tasks/bug_repair/prompt.v0.txt'
    return hashlib.sha256(base.read_bytes()).hexdigest() if base.exists() else None


def analysis_e(af, main):
    out = []
    for name, label in MODELS:
        m0 = defaultdict(list)    # (prompt hash, repetition) -> main-run v0 rows
        for r in main[name]:
            if r['variant'] == 'v0' and r['kind'] in ('swe-libcst', 'swe-llm-haiku') and r['task_type'] == 'bug_repair':
                h = prompt_hash(r, False)
                if h:
                    m0[(h, r['repetition'])].append(r)
        same_verdict = n = same_text = 0
        v0_af, v0_main = [], []
        for r in af[name]:
            if r['variant'] != 'v0':
                continue
            ms = m0.get((prompt_hash(r, True), r['repetition']))
            if not ms:
                continue
            m = ms[0]      # main-run v0 answers of one (prompt, seed) can differ between pairs; compare with the first
            n += 1
            same_verdict += r['passed'] == m['passed']
            same_text += text_hash(r) == text_hash(m)
            v0_af.append(r['passed'])
            v0_main.append(m['passed'])
        out.append(dict(model=label, compared=n, same_verdict=same_verdict, same_text=same_text,
                        pass_allfour_run=100 * statistics.mean(v0_af) if v0_af else None,
                        pass_main_run=100 * statistics.mean(v0_main) if v0_main else None))
    return out


def markdown(A, B, C, D, E, F=None):
    L = ['# All-four pairs: analysis tables', '',
         'Generated by `analyze_allfour.py` from `answers-allfour-<model>.csv` (and `answers-<model>.csv` for the '
         'one-change pairs). v1 has 2-4 of the four changes (naming, control flow, decomposition, duplication) in the same '
         'file. Pass rates in %, effects in percentage points (pp) or tokens as v1 - v0 (negative = lower on the rewrite). '
         'Intervals: 95% bootstrap over base-task groups; p: paired sign-flip; p_holm: Holm within the family named.', '']
    L += ['## A. Original (v0) vs combined rewrite (v1), all repetitions', '',
          'Holm family per model: methods x tested measures (pass, output tokens, reasoning tokens for the reasoning models).', '',
          '| model | method | pairs | answers | pass v0 | pass v1 | pass effect [95% CI] | p | p_holm | output v1-v0 [95% CI] | p_holm | reasoning v1-v0 [95% CI] | p_holm | input v1-v0 | capped v0/v1 |',
          '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for name, label in MODELS:
        for u in A[name]['units']:
            e, o, r = u['pass'], u['output'], u.get('reasoning')
            L.append(f'| {label} | {u["method"]} | {u["pairs"]} | {u["answers"]} | {f(u["pass_v0"])} | {f(u["pass_v1"])} | '
                     f'{f(e["mean"], 1, True)} {ci(e)} | {fp(e["p"])} | {fp(e["p_holm"])} | {f(o["mean"], 0, True)} {ci(o, 0)} | {fp(o["p_holm"])} | '
                     + (f'{f(r["mean"], 0, True)} {ci(r, 0)} | {fp(r["p_holm"])} | ' if r else '- | - | ')
                     + f'{f(u["in_tokens"], 0, True)} | {u["capped_v0"]}/{u["capped_v1"]} |')
    L += ['', 'By number of changes in v1 (descriptive; headline tokens = reasoning for reasoning models, output otherwise):', '',
          '| model | method | changes | pairs | pass v0 | pass v1 | pass effect [95% CI] | headline tokens v1-v0 [95% CI] |', '|---|---|---|---|---|---|---|---|']
    for name, label in MODELS:
        for b in A[name]['by_changes']:
            L.append(f'| {label} | {b["method"]} | {b["changes"]} | {b["pairs"]} | {f(b["pass_v0"])} | {f(b["pass_v1"])} | '
                     f'{f(b["pass_"]["mean"], 1, True)} {ci(b["pass_"])} | {f(b["head"]["mean"], 0, True)} {ci(b["head"], 0)} |')
    L += ['', '## B. LibCST vs Haiku combined rewrites of the same base task (same v0 prompt), all repetitions', '',
          'Holm per model over the tested measures.', '',
          '| model | measure | bases | LibCST effect | Haiku effect | Haiku - LibCST [95% CI] | p | p_holm |', '|---|---|---|---|---|---|---|---|']
    for name, label in MODELS:
        for e in B[name]:
            nd = 1 if e['measure'] == 'pass' else 0
            L.append(f'| {label} | {e["measure"]} | {e["bases"]} | {f(e["libcst"], nd, True)} | {f(e["haiku"], nd, True)} | '
                     f'{f(e["haiku_minus_libcst"], nd, True)} {ci(e, nd)} | {fp(e["p"])} | {fp(e["p_holm"])} |')
    L += ['', '## C. Combined rewrite vs one change (same model, same method, same base task)', '',
          'Combined = effect of the all-four pair; one change = mean effect of the one-change pairs of that base (main run, '
          'all properties). Holm per model over methods x tested measures.', '',
          '| model | method | measure | bases | combined effect | one-change effect | combined - one change [95% CI] | p | p_holm |',
          '|---|---|---|---|---|---|---|---|---|']
    for name, label in MODELS:
        for e in C[name]['tests']:
            nd = 1 if e['measure'] == 'pass' else 0
            L.append(f'| {label} | {e["method"]} | {e["measure"]} | {e["bases"]} | {f(e["combined"], nd, True)} | {f(e["one_change"], nd, True)} | '
                     f'{f(e["combined_minus_one"], nd, True)} {ci(e, nd)} | {fp(e["p"])} | {fp(e["p_holm"])} |')
    L += ['', 'Additive prediction (descriptive, pass): sum of the one-change effects of exactly the changes in v1, on tasks where '
          'each of those changes has a one-change pair on the same base.', '',
          '| model | method | tasks | observed combined effect | sum of one-change effects | observed - sum | p |', '|---|---|---|---|---|---|---|']
    for name, label in MODELS:
        for e in C[name]['additive']:
            L.append(f'| {label} | {e["method"]} | {e["tasks"]} | {f(e["observed"], 1, True)} | {f(e["predicted"], 1, True)} | '
                     f'{f(e["observed_minus_predicted"], 1, True)} | {fp(e["p"])} |')
    L += ['', '## D. Across models (repetitions 0-2: same prompts and seeds for all five models)', '',
          '| model | method | answers | pass v0 | pass v1 | effect [95% CI] | both pass | both fail | v0 only | v1 only |',
          '|---|---|---|---|---|---|---|---|---|---|']
    for x in D['levels']:
        L.append(f'| {x["model"]} | {x["method"]} | {x["answers"]} | {f(x["pass_v0"])} | {f(x["pass_v1"])} | {f(x["effect"]["mean"], 1, True)} {ci(x["effect"])} | '
                 f'{x["both_pass"]} | {x["both_fail"]} | {x["v0_only"]} | {x["v1_only"]} |')
    sig = [e for e in D['pairwise'] if e['p_holm'] < 0.05]
    L += ['', f'Pairwise model differences of the pass effect (matched on base; Holm over {len(D["pairwise"])} model pairs x methods): '
          + ('; '.join(f'{e["method"]} {e["model_a"]} - {e["model_b"]} {f(e["a_minus_b"], 1, True)} pp, p_holm {fp(e["p_holm"])}' for e in sig)
             if sig else f'none with p_holm < 0.05 (smallest p_holm {fp(min(e["p_holm"] for e in D["pairwise"]))}).')]
    L += ['', '## E. Run-to-run check: v0 answers vs the main run (byte-identical prompt, same seed)', '',
          '| model | v0 answers compared | same verdict | same answer text | v0 pass, all-four run | v0 pass, main run |', '|---|---|---|---|---|---|']
    for x in E:
        L.append(f'| {x["model"]} | {x["compared"]} | {x["same_verdict"]} ({100 * x["same_verdict"] / x["compared"]:.1f}%) | '
                 f'{x["same_text"]} ({100 * x["same_text"] / x["compared"]:.1f}%) | {f(x["pass_allfour_run"])} | {f(x["pass_main_run"])} |')
    if F is not None:
        L += ['', '## F. Combined rewrite vs each single rewrite it contains (same base task, same original code)', '',
              'For each change in v1 that also has a one-change pair of the same method on the same base (main run): '
              'combined effect minus the effect of that single change (both v1 - v0 within their own run). Unit: base task. '
              'Holm per model over methods x properties x tested measures.', '',
              '| model | method | property | measure | bases | combined effect | single effect | combined - single [95% CI] | p | p_holm |',
              '|---|---|---|---|---|---|---|---|---|---|']
        for name, label in MODELS:
            for e in F[name]['per_property']:
                nd = 1 if e['measure'] == 'pass' else 0
                L.append(f'| {label} | {e["method"]} | {e["property"].replace("_", " ")} | {e["measure"]} | {e["bases"]} | '
                         f'{f(e["combined"], nd, True)} | {f(e["single"], nd, True)} | {f(e["combined_minus_single"], nd, True)} {ci(e, nd)} | '
                         f'{fp(e["p"])} | {fp(e["p_holm"])} |')
        L += ['', 'Outcomes per combined pair (descriptive, pass effect averaged over repetitions; "down" = effect < 0; pairs whose '
              'changes all have a one-change pair on the base). Not a test: "a single change down" is more likely the more '
              'changes a pair has, because each single effect is a noisy estimate.', '',
              '| model | method | pairs | combined down, a single change down | combined down, no single change down | '
              'combined not down, a single change down | neither down |', '|---|---|---|---|---|---|---|']
        for name, label in MODELS:
            for e in F[name]['outcomes']:
                L.append(f'| {label} | {e["method"]} | {e["pairs"]} | {e["combined_down_single_down"]} | '
                         f'{e["combined_down_no_single_down"]} | {e["combined_not_down_single_down"]} | {e["neither"]} |')
    return '\n'.join(L) + '\n'


def main():
    out_dir = REPO / 'results/allfour'
    targets = [out_dir / 'TABLES.md', out_dir / 'allfour.json']
    if any(p.exists() for p in targets) and '--replace' not in sys.argv:
        raise SystemExit(f'{out_dir} already has results; use --replace')
    af = {n: load(f'allfour-{n}') for n, _ in MODELS}
    main_rows = {n: load(n) for n, _ in MODELS}
    A, B, C, D, E = analysis_a(af), analysis_b(af), analysis_c(af, main_rows), analysis_d(af), analysis_e(af, main_rows)
    F = analysis_f(af, main_rows)
    out_dir.mkdir(exist_ok=True)
    for p, text in ((targets[0], markdown(A, B, C, D, E, F)),
                    (targets[1], json.dumps(dict(A=A, B=B, C=C, D=D, E=E, F=F), indent=1, default=str))):
        tmp = p.with_name(p.name + '.tmp')
        with open(tmp, 'x') as fh:
            fh.write(text)
        tmp.replace(p)
    print('wrote', *[str(p.relative_to(REPO)) for p in targets])


if __name__ == '__main__':
    main()
