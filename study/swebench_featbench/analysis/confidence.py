#!/usr/bin/env python3
"""95% uncertainty intervals for v1 - v0 on the SWE-bench pairs (proposal section 5: hierarchical bootstrap).

The estimate is exactly the one the tests in swe_variants.py use (stages/analyze.py group_test): per task the mean
v1 - v0 difference over the matched rounds, then the mean per base task (one SWE-bench task = one group), then the mean
over groups. The interval comes from a seeded hierarchical bootstrap, as the proposal describes:
1. resample the repositories (django, sympy, ...) with replacement;
2. within each drawn repository, resample its base tasks with replacement;
3. a base task keeps all its tasks and both variants together (its group mean is resampled as one unit).
95% percentile interval over 10,000 draws. A one-level bootstrap over base tasks is reported beside it: with few
repositories the hierarchical interval is wide and uneven, and the proposal says precision is then limited.

One analysis per model, pair kind and direction group: LibCST (`repo-*`) and Haiku (`llm-*`) groups are never pooled.
Input: swebench_featbench/results/answers-<model>.csv. Output: analysis/swe-variants-ci/REPORT.md and report.json.

usage: python3 swebench_featbench/analysis/confidence.py [--reps N] [--draws 10000]
Standard library only.
"""
import argparse, json, random, statistics, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import swe_variants as sv  # noqa: E402  (also puts stages/ on the path)
from analyze import task_summaries  # noqa: E402

SEED = 20261116
OUTCOMES = ['correct', 'output_tokens']


def repo_of(base_id):
    """'swe-bench-verified/django__django-13809' -> 'django__django'."""
    return base_id.split('/', 1)[1].rsplit('-', 1)[0]


def group_means(tasks, outcome):
    g = defaultdict(list)
    for t in tasks:
        m = t['diff'][outcome]['mean']
        if m is not None:
            g[t['base_id']].append(m)
    return {b: statistics.mean(v) for b, v in g.items()}


def pct(xs, q):
    xs = sorted(xs)
    i = q * (len(xs) - 1)
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def intervals(gm, draws, rng):
    by_repo = defaultdict(list)
    for b, m in gm.items():
        by_repo[repo_of(b)].append(m)
    repos = sorted(by_repo)
    allm = list(gm.values())
    hier, flat = [], []
    for _ in range(draws):
        s = []
        for r in rng.choices(repos, k=len(repos)):
            s += rng.choices(by_repo[r], k=len(by_repo[r]))
        hier.append(statistics.fmean(s))
        flat.append(statistics.fmean(rng.choices(allm, k=len(allm))))
    return dict(estimate=statistics.fmean(allm), groups=len(allm), repositories=len(repos),
                per_repository={r: len(v) for r, v in sorted(by_repo.items())},
                hier=[pct(hier, 0.025), pct(hier, 0.975)], flat=[pct(flat, 0.025), pct(flat, 0.975)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--reps', type=int, help='use only repetitions 0..N-1 (default: all)')
    ap.add_argument('--draws', type=int, default=10000)
    a = ap.parse_args()
    rng = random.Random(SEED)
    res = []
    for m, mlabel in sv.MODELS:
        for k, klabel in sv.KINDS:
            rows, _ = sv.rows_of(sv.SF / 'results' / f'answers-{m}.csv', k, a.reps)
            tasks = task_summaries(rows, OUTCOMES)
            for dg in sorted({t['direction_group'] for t in tasks}, key=lambda g: sv.ORDER.index(sv.PROPERTY[g])):
                sel = [t for t in tasks if t['direction_group'] == dg]
                for o in OUTCOMES:
                    res.append(dict(model=m, model_label=mlabel, kind=k, kind_label=klabel, direction_group=dg,
                                    property=sv.PROPERTY[dg], outcome=o, **intervals(group_means(sel, o), a.draws, rng)))
    out = HERE / ('swe-variants-ci' + (f'-reps{a.reps}' if a.reps else ''))
    out.mkdir(parents=True, exist_ok=True)
    (out / 'report.json').write_text(json.dumps(dict(seed=SEED, draws=a.draws, reps=a.reps, results=res), indent=1) + '\n')
    (out / 'REPORT.md').write_text(markdown(res, a))
    print(f'wrote {out / "REPORT.md"}')


def markdown(res, a):
    def cell(r, scale, nd):
        e, (hl, hh), (fl, fh) = r['estimate'] * scale, r['hier'], r['flat']
        return f"{e:+.{nd}f} [{hl * scale:+.{nd}f}, {hh * scale:+.{nd}f}]"
    L = ['# SWE-bench pairs: 95% intervals for v1 - v0 (hierarchical bootstrap)', '',
         'Made by `swebench_featbench/analysis/confidence.py`. Estimate = the mean over base tasks of the per-task mean '
         'v1 - v0 difference over matched rounds (the same number as in `swe-variants/REPORT.md`). Interval = 95% '
         f'percentile interval of a seeded hierarchical bootstrap ({a.draws:,} draws, seed {SEED}): repositories are '
         'resampled, then base tasks within them. LibCST and Haiku are never pooled.', '',
         f'Repetitions: {"0-" + str(a.reps - 1) if a.reps else "all of each model"}.', '']
    for o, scale, nd, title in (('correct', 100, 1, 'Pass rate, percentage points'),
                                ('output_tokens', 1, 0, 'Output tokens per answer')):
        L += [f'## {title}: estimate [95% interval]', '', '| Model | Kind | ' + ' | '.join(sv.ORDER) + ' |',
              '|---|---|' + '---|' * len(sv.ORDER)]
        for m, mlabel in sv.MODELS:
            for k, klabel in sv.KINDS:
                by = {r['property']: r for r in res if r['model'] == m and r['kind'] == k and r['outcome'] == o}
                L.append(f'| {mlabel} | {klabel} | ' + ' | '.join(cell(by[p], scale, nd) if p in by else '-' for p in sv.ORDER) + ' |')
        L.append('')
    corr = [r for r in res if r['outcome'] == 'correct']
    main = [r for r in corr if r['property'] in ('naming', 'control flow')]
    bound = lambda rs, key: max(max(abs(x) for x in r[key]) for r in rs) * 100
    width = lambda rs, key: statistics.median((r[key][1] - r[key][0]) * 100 for r in rs)
    excl = lambda key: sum(r[key][0] > 0 or r[key][1] < 0 for r in corr)
    L += ['## Reading', '',
          f'- Pass-rate intervals that exclude 0: {excl("hier")} of {len(corr)} (hierarchical), '
          f'{excl("flat")} of {len(corr)} (base tasks only).',
          f'- Naming and control flow (66 to 76 base tasks each): every 95% interval lies within '
          f'±{bound(main, "flat"):.1f} percentage points with the base-task bootstrap (median width '
          f'{width(main, "flat"):.1f} points), and within ±{bound(main, "hier"):.1f} with the hierarchical one (median '
          f'width {width(main, "hier"):.1f}). Effects larger than that are unlikely for these properties.',
          '- The hierarchical intervals are wider and uneven because the tasks come from only six repositories, most '
          'from django and sympy, and some repositories have a single task: a draw that repeats such a repository '
          'swings the mean. The proposal expected this ("with only eight repositories, precision remains limited").',
          '- Decomposition and duplication have few base tasks (LibCST 7 and 4, Haiku 19 and 28): their intervals are '
          'wide and rule out little.', '',
          '## Every interval', '',
          '| Model | Kind | Direction group | Outcome | Base tasks | Repositories | Estimate | 95% (hierarchical) | 95% (base tasks only) |',
          '|---|---|---|---|---|---|---|---|---|']
    for r in res:
        s, nd = (100, 2) if r['outcome'] == 'correct' else (1, 1)
        L.append(f"| {r['model_label']} | {r['kind_label']} | {r['direction_group']} | {r['outcome']} | {r['groups']} | "
                 f"{r['repositories']} | {r['estimate'] * s:+.{nd}f} | [{r['hier'][0] * s:+.{nd}f}, {r['hier'][1] * s:+.{nd}f}] | "
                 f"[{r['flat'][0] * s:+.{nd}f}, {r['flat'][1] * s:+.{nd}f}] |")
    L += ['', 'Pass-rate rows are in percentage points; token rows in tokens per answer.', '']
    return '\n'.join(L)


if __name__ == '__main__':
    main()
