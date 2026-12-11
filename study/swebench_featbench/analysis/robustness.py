#!/usr/bin/env python3
"""Robustness analyses of the SWE-bench one-shot runs for the report (all on repetitions 0-2 by default).

1. Equivalence (TOST): is v1 - v0 in pass rate inside +-MARGIN percentage points? Two one-sided tests at alpha 0.05 are
   equivalent to the 90% bootstrap interval (base tasks, 10,000 draws, seed 20261116) lying inside the margin. Per model,
   kind and property, and pooled over the properties of a kind (one group per base task: the mean of its pairs).
2. Fix site: does the variant change a function that the task's reference fix (gold.patch) edits? Per pair, the
   functions whose definition differs between v0.py and v1.py are compared with the functions that contain a line the
   gold patch removes or changes in v0 (v0 is the file at the base commit). The effect is reported separately for
   pairs that touch the fix site and pairs that do not.
3. Flips: rounds (task, repetition) that pass only on v0 vs only on v1.
4. Agreement between models: Spearman correlation of per-task v0 pass rates.
5. LibCST vs Haiku on the same base tasks: per base task and property, Haiku effect - LibCST effect; mean, 95%
   bootstrap interval, sign-flip p (Monte Carlo, 10,000) and Holm over the model x property tests.

Input: swebench_featbench/results/answers-<model>.csv, swe_bench/pairs/, swe_bench/tasks/. Output:
analysis/robustness[-repsN]/REPORT.md and report.json. Standard library only.
usage: python3 swebench_featbench/analysis/robustness.py [--reps 3] [--margin 10]
"""
import argparse, ast, json, random, re, statistics, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import swe_variants as sv  # noqa: E402  (also puts stages/ on the path)
from analyze import holm, task_summaries  # noqa: E402
from confidence import pct  # noqa: E402

SEED = 20261116
PAIRS = sv.SF / 'swe_bench/pairs'
TASKS = sv.SF / 'swe_bench/tasks/swe-bench'


def boot(values, draws, rng, lo, hi):
    vals = list(values)
    means = [statistics.fmean(rng.choices(vals, k=len(vals))) for _ in range(draws)]
    return [pct(means, lo), pct(means, hi)]


def signflip(values, draws, rng):
    vals = [v for v in values if v != 0]
    if not vals:
        return 1.0
    obs = abs(sum(vals))
    hits = sum(abs(sum(v if rng.random() < 0.5 else -v for v in vals)) >= obs - 1e-12 for _ in range(draws))
    return (hits + 1) / (draws + 1)


def base_means(tasks, keep=None):
    g = defaultdict(list)
    for t in tasks:
        if keep is not None and t['pair_id'] not in keep:
            continue
        m = t['diff']['correct']['mean']
        if m is not None:
            g[t['base_id']].append(m)
    return {b: statistics.fmean(v) for b, v in g.items()}


# ---------------------------------------------------------------- fix site
def functions(src):
    """{qualname: (first line, last line, ast dump)} for every function and method."""
    out = {}

    def walk(node, prefix):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                q = f'{prefix}{ch.name}'
                if not isinstance(ch, ast.ClassDef):
                    while q in out:
                        q += '#2'
                    out[q] = (ch.lineno, ch.end_lineno, ast.dump(ch))
                walk(ch, q + '.')
            else:
                walk(ch, prefix)
    walk(ast.parse(src), '')
    return out


def gold_lines(patch, path):
    """v0 line numbers the gold patch removes, or next to which it inserts, in `path`."""
    lines, cur, old = set(), None, 0
    for line in patch.splitlines():
        if line.startswith('--- '):
            cur = line[4:].removeprefix('a/')
        elif line.startswith('@@'):
            old = int(re.match(r'@@ -(\d+)', line).group(1))
        elif cur == path and line.startswith('-') and not line.startswith('---'):
            lines.add(old)
            old += 1
        elif cur == path and line.startswith('+') and not line.startswith('+++'):
            lines.update((old - 1, old))
        elif cur == path and line.startswith(' '):
            old += 1
    return lines


def fix_site(pid):
    d = PAIRS / pid
    rec = json.loads((d / 'pair.json').read_text())['record']
    v0, v1 = (d / 'v0.py').read_text(), (d / 'v1.py').read_text()
    f0, f1 = functions(v0), functions(v1)
    changed = {q for q in f0 if q not in f1 or f0[q][2] != f1[q][2]}
    gold = gold_lines((TASKS / rec['instance_id'] / 'gold.patch').read_text(), rec['file'])
    fixed = {q for q, (a, b, _) in f0.items() if any(a <= n <= b for n in gold)}
    inner = {q for q in fixed if not any(o != q and o.startswith(q + '.') for o in fixed)}
    return dict(changed=sorted(changed), fixed=sorted(inner), touches=bool(changed & inner),
                lines=sum(1 for l in (d / 'change.patch').read_text().splitlines()
                          if l[:1] in '+-' and l[:3] not in ('+++', '---')))


def spearman(x, y):
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2
            i = j + 1
        return r
    rx, ry = ranks(x), ranks(y)
    mx, my = statistics.fmean(rx), statistics.fmean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else float('nan')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--reps', type=int, default=3)
    ap.add_argument('--margin', type=float, default=10.0, help='equivalence margin in percentage points')
    ap.add_argument('--draws', type=int, default=10000)
    a = ap.parse_args()
    rng = random.Random(SEED)
    M = a.margin / 100
    res = dict(reps=a.reps, margin_pp=a.margin, seed=SEED, draws=a.draws, equivalence=[], fix_site=[], flips=[],
               spearman=[], llm_vs_libcst=[])
    sites, v0rate = {}, {}
    for m, mlabel in sv.MODELS:
        by_kind = {}
        for k, klabel in sv.KINDS:
            rows, _ = sv.rows_of(sv.SF / 'results' / f'answers-{m}.csv', k, a.reps)
            tasks = task_summaries(rows, ['correct'])
            by_kind[k] = tasks
            # 1. equivalence
            groups = [(sv.PROPERTY[dg], {dg}) for dg in sorted({t['direction_group'] for t in tasks},
                                                                key=lambda g: sv.ORDER.index(sv.PROPERTY[g]))]
            groups.append(('all properties', {t['direction_group'] for t in tasks}))
            for prop, dgs in groups:
                gm = base_means([t for t in tasks if t['direction_group'] in dgs])
                ci90 = boot(gm.values(), a.draws, rng, 0.05, 0.95)
                res['equivalence'].append(dict(model=m, kind=k, property=prop, groups=len(gm),
                                               estimate=statistics.fmean(gm.values()), ci90=ci90,
                                               equivalent=-M < ci90[0] and ci90[1] < M))
            # 2. fix site
            for t in tasks:
                if t['pair_id'] not in sites:
                    sites[t['pair_id']] = fix_site(t['pair_id'])
            for touch in (True, False):
                keep = {t['pair_id'] for t in tasks if sites[t['pair_id']]['touches'] == touch}
                gm = base_means(tasks, keep)
                if gm:
                    res['fix_site'].append(dict(model=m, kind=k, touches=touch, pairs=len(keep), groups=len(gm),
                                                estimate=statistics.fmean(gm.values()),
                                                ci95=boot(gm.values(), a.draws, rng, 0.025, 0.975),
                                                p=signflip(list(gm.values()), a.draws, rng)))
            # 3. flips
            cell = defaultdict(dict)
            for r in rows:
                cell[(r['task_id'], r['repetition'])][r['variant']] = r['correct']
            only0 = sum(1 for c in cell.values() if c.get('v0') == 1 and c.get('v1') == 0)
            only1 = sum(1 for c in cell.values() if c.get('v0') == 0 and c.get('v1') == 1)
            res['flips'].append(dict(model=m, kind=k, only_v0=only0, only_v1=only1, rounds=len(cell)))
            # 4. per-task v0 pass rate (pairs of one task share the v0 file: key by task_id)
            per = defaultdict(list)
            for r in rows:
                if r['variant'] == 'v0':
                    per[r['task_id']].append(r['correct'])
            for tid, v in per.items():
                v0rate.setdefault(m, {})[tid] = statistics.fmean(v)
        # 5. LibCST vs Haiku on the same base tasks, per property
        for prop in ('naming', 'control flow'):
            eff = {}
            for k in ('swe-libcst', 'swe-llm-haiku'):
                eff[k] = base_means([t for t in by_kind[k] if sv.PROPERTY[t['direction_group']] == prop])
            common = sorted(set(eff['swe-libcst']) & set(eff['swe-llm-haiku']))
            d = [eff['swe-llm-haiku'][b] - eff['swe-libcst'][b] for b in common]
            res['llm_vs_libcst'].append(dict(model=m, property=prop, groups=len(common), estimate=statistics.fmean(d),
                                             ci95=boot(d, a.draws, rng, 0.025, 0.975), p=signflip(d, a.draws, rng)))
    for t, adj in zip(res['llm_vs_libcst'], holm([t['p'] for t in res['llm_vs_libcst']])):
        t['p_holm'] = adj
    names = [m for m, _ in sv.MODELS]
    for i, x in enumerate(names):
        for y in names[i + 1:]:
            common = sorted(set(v0rate[x]) & set(v0rate[y]))
            res['spearman'].append(dict(a=x, b=y, tasks=len(common),
                                        rho=spearman([v0rate[x][t] for t in common], [v0rate[y][t] for t in common])))
    res['fix_site_pairs'] = dict(pairs=len(sites), touches=sum(s['touches'] for s in sites.values()),
                                 by_kind={k: [sum(1 for p, s in sites.items() if s['touches'] and ('haiku' in p) == (k == 'haiku')),
                                              sum(1 for p in sites if ('haiku' in p) == (k == 'haiku'))]
                                          for k in ('libcst', 'haiku')},
                                 median_changed_lines=statistics.median(s['lines'] for s in sites.values()))
    out = HERE / f'robustness-reps{a.reps}'
    out.mkdir(exist_ok=True)
    (out / 'report.json').write_text(json.dumps(res, indent=1) + '\n')
    (out / 'REPORT.md').write_text(markdown(res))
    print(f'wrote {out / "REPORT.md"}')


def markdown(r):
    lab = dict(sv.MODELS)
    kl = dict(sv.KINDS)
    pp = lambda x: f'{x * 100:+.1f}'
    L = ['# Robustness analyses of the SWE-bench one-shot runs', '',
         f'Made by `swebench_featbench/analysis/robustness.py`. Repetitions 0-{r["reps"] - 1}; bootstrap over base tasks '
         f'({r["draws"]:,} draws, seed {r["seed"]}). Differences are v1 - v0 in percentage points.', '',
         f'## 1. Equivalence (TOST, margin ±{r["margin_pp"]:g} pp): 90% interval inside the margin?', '',
         '| Model | Kind | Property | Base tasks | Estimate | 90% interval | Equivalent |', '|---|---|---|---|---|---|---|']
    for e in r['equivalence']:
        L.append(f"| {lab[e['model']]} | {kl[e['kind']]} | {e['property']} | {e['groups']} | {pp(e['estimate'])} | "
                 f"[{pp(e['ci90'][0])}, {pp(e['ci90'][1])}] | {'yes' if e['equivalent'] else 'no'} |")
    fs = r['fix_site_pairs']
    L += ['', '## 2. Fix site', '',
          f"Pairs whose variant changes a function the reference fix edits: {fs['touches']} of {fs['pairs']} "
          f"(LibCST {fs['by_kind']['libcst'][0]} of {fs['by_kind']['libcst'][1]}, Haiku {fs['by_kind']['haiku'][0]} of "
          f"{fs['by_kind']['haiku'][1]}); median changed lines per pair {fs['median_changed_lines']}.", '',
          '| Model | Kind | Variant touches fix site | Pairs | Base tasks | Estimate | 95% interval | p (sign-flip) |',
          '|---|---|---|---|---|---|---|---|']
    for e in r['fix_site']:
        L.append(f"| {lab[e['model']]} | {kl[e['kind']]} | {'yes' if e['touches'] else 'no'} | {e['pairs']} | {e['groups']} | "
                 f"{pp(e['estimate'])} | [{pp(e['ci95'][0])}, {pp(e['ci95'][1])}] | {e['p']:.3f} |")
    L += ['', '## 3. Flips (rounds that pass on only one variant)', '', '| Model | Kind | only v0 | only v1 | rounds |',
          '|---|---|---|---|---|']
    for e in r['flips']:
        L.append(f"| {lab[e['model']]} | {kl[e['kind']]} | {e['only_v0']} | {e['only_v1']} | {e['rounds']} |")
    L += ['', '## 4. Agreement between models (Spearman, per-task v0 pass rate)', '', '| Model A | Model B | Tasks | rho |',
          '|---|---|---|---|']
    for e in r['spearman']:
        L.append(f"| {lab[e['a']]} | {lab[e['b']]} | {e['tasks']} | {e['rho']:.2f} |")
    L += ['', '## 5. Haiku effect - LibCST effect on the same base tasks', '',
          '| Model | Property | Base tasks | Estimate | 95% interval | p | p (Holm, 8 tests) |', '|---|---|---|---|---|---|---|']
    for e in r['llm_vs_libcst']:
        L.append(f"| {lab[e['model']]} | {e['property']} | {e['groups']} | {pp(e['estimate'])} | "
                 f"[{pp(e['ci95'][0])}, {pp(e['ci95'][1])}] | {e['p']:.3f} | {e['p_holm']:.3f} |")
    return '\n'.join(L) + '\n'


if __name__ == '__main__':
    main()
