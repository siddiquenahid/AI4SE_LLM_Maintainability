"""Stage 5 - analyze: bundle/jobs.jsonl + responses/ + grades/  ->  <run>/report/

usage: python3 stages/analyze.py --run-dir runs/<id> [--view strict|single_fence]

--view other than the run's primary_view writes a SECONDARY report to report-<view>/ (the primary report in
report/ is untouched): "correct" then means passing that grading view. Both views are always graded, so
this needs no new model calls.

Outputs: report/REPORT.md, report/report.json, report/attempts.csv (one row per answer), report/tasks.csv.

Outcomes, each compared as v1 - v0:
  correct            primary-view pass (1/0); per task this becomes a pass rate over the samples
  output_tokens      completion tokens: the main effort measure
  request_seconds    only interpreted in timing mode (in throughput mode it includes batching delays)
  reasoning_tokens   tokens in the model's separate thinking section (0 for models without one); the rest of the
                     output is answer_tokens. Secondary outcome (added 2026-11-20), not in the Holm family.
  output_tokens_untruncated
                     output_tokens, leaving out every round in which either variant hit max_output_tokens.
                     Sensitivity check (added 2026-11-20): a few runaway answers cannot drive the result.
  qa_score           Q&A only: partial credit = share of answer-key cases (top-level keys) answered correctly,
                     in the same grading view as "correct"; 0 if the answer does not parse; 1 if it passes.
                     Secondary outcome (added 2026-11-20): tested and reported, but not in the Holm family.

How v1 - v0 is aggregated:
  1. per task: rounds are matched (same seed for v0 and v1 in a round); each round gives a difference.
     The task's difference is the mean over rounds. Its spread and sign consistency (share of rounds
     agreeing with the mean's sign) show whether the effect is stable or a fluke.
  2. per group: tasks that share a baseline (base_id) are averaged into one group, so a reused original
     is not counted twice.
  3. test: exact paired sign-flip over groups (seeded 10,000-sample Monte Carlo above 16 nonzero groups).
     Holm correction over all primary tests (direction groups x outcomes).
Direction groups are never pooled: in "study-degradation" pairs v1 is a deliberate degradation; in
"upstream-refactoring" pairs v1 is the developers' after-version, whose direction is not established.
Strata (tier, dataset, task type) are descriptive and not corrected for multiplicity.
"""
import argparse, csv, itertools, json, math, random, statistics, sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stagelib import read_json, read_jsonl, set_status, utc, write_json  # noqa: E402

SEED = 20261116
HOLM_OUTCOMES = ('correct', 'output_tokens', 'request_seconds')   # the pre-specified primary outcomes


def qa_score(view, task_type):
    """Partial credit for a Q&A answer in one grading view; None for other task types or missing detail."""
    if task_type != 'qa':
        return None
    d = view.get('details') or {}
    if view.get('passed'):
        return 1.0
    if not d.get('parsed'):
        return 0.0
    n = d.get('case_count')
    if not n:
        return None   # grade predates per-case details: re-grade with stages/grade.py --regrade qa
    return (n - len(d.get('wrong_cases', []))) / n


def sign_flip(diffs):
    d = [x for x in diffs if x != 0]
    n = len(d)
    if n == 0:
        return dict(method='no nonzero differences', p=1.0, nonzero=0)
    obs = abs(sum(d))
    if n <= 16:
        hits = sum(abs(sum(s * x for s, x in zip(signs, d))) >= obs - 1e-12 for signs in itertools.product((-1, 1), repeat=n))
        return dict(method='exact paired sign-flip', p=hits / 2 ** n, nonzero=n)
    rng = random.Random(SEED)
    hits = sum(abs(sum(rng.choice((-1, 1)) * x for x in d)) >= obs - 1e-12 for _ in range(10000))
    return dict(method='Monte Carlo paired sign-flip (10,000, seed %d, plus-one)' % SEED, p=(hits + 1) / 10001, nonzero=n)


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, running = [None] * len(ps), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(ps) - rank) * ps[i]))
        adj[i] = running
    return adj


def stats(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return dict(n=0, mean=None, sd=None, median=None)
    return dict(n=len(xs), mean=statistics.mean(xs), sd=statistics.stdev(xs) if len(xs) > 1 else None, median=statistics.median(xs))


def split_tokens(r, completion_tokens):
    """(reasoning_tokens, answer_tokens) of one response; see stages/generate.py."""
    ts = r.get('token_split')
    if ts is not None:
        return ts.get('reasoning_tokens'), ts.get('answer_tokens')
    msg = (((r.get('provider_response') or {}).get('choices') or [{}])[0].get('message') or {})
    if r.get('reasoning') or msg.get('reasoning_content') or msg.get('reasoning'):
        return None, None          # a thinking section that was never counted
    return 0, completion_tokens    # saved before token_split existed, and no thinking section


def load(run_dir):
    jobs = read_jsonl(run_dir / 'bundle/jobs.jsonl')
    rows, missing = [], 0
    for j in jobs:
        rp = run_dir / 'responses' / f'{j["attempt_id"]}.json'
        gp = run_dir / 'grades' / f'{j["attempt_id"]}.json'
        if not rp.exists() or not gp.exists():
            missing += 1
            continue
        r, g = read_json(rp), read_json(gp)
        if g.get('grading_error'):
            missing += 1
            continue
        u = r.get('usage') or {}
        reasoning_tokens, answer_tokens = split_tokens(r, u.get('completion_tokens'))
        ag = r.get('agent')   # agent mode (stages/agent.py): one attempt = many model calls
        truncated = int(r.get('finish_reason') in (('step_limit', 'token_limit', 'context_limit') if ag else ('length',)))
        rows.append(dict(attempt_id=j['attempt_id'], pair_id=j['pair_id'], task_id=j['task_id'], task_type=j['task_type'],
                         dataset=j['dataset'], tier=j['tier'], base_id=j['base_id'], language=j['language'],
                         direction_group=j['direction_group'], variant=j['variant'], repetition=j['repetition'],
                         seed=j['sampling'].get('seed'), correct=int(bool(g['passed'])),
                         correct_strict=int(bool(g['views']['strict'].get('passed'))),
                         correct_single_fence=int(bool(g['views']['single_fence'].get('passed'))),
                         fence_removed=int(bool(g['views']['single_fence'].get('fence_removed'))),
                         qa_score_strict=qa_score(g['views']['strict'], j['task_type']),
                         qa_score_single_fence=qa_score(g['views']['single_fence'], j['task_type']),
                         output_tokens=u.get('completion_tokens'), prompt_tokens=u.get('prompt_tokens'),
                         answer_tokens=answer_tokens, reasoning_tokens=reasoning_tokens,
                         output_tokens_untruncated=None if truncated else u.get('completion_tokens'),
                         request_seconds=r.get('request_seconds'), truncated=truncated,
                         resubmitted=int(bool(r.get('resubmitted'))),
                         **({} if not ag else dict(input_tokens=u.get('prompt_tokens'), agent_steps=ag['steps'],
                                                   agent_submitted=int(ag['finish'] == 'submitted'),
                                                   agent_finish=ag['finish'], agent_wall_seconds=ag['wall_seconds'],
                                                   agent_python_runs=ag['python_runs'],
                                                   agent_source_changes=ag['source_changes'],
                                                   agent_format_errors=ag['format_errors']))))
    return jobs, rows, missing


def task_summaries(rows, outcomes):
    by = defaultdict(dict)
    for r in rows:
        by[r['task_id']][(r['variant'], r['repetition'])] = r
    out = []
    for tid, cells in sorted(by.items()):
        any_row = next(iter(cells.values()))
        reps = sorted({k[1] for k in cells})
        matched = [rep for rep in reps if ('v0', rep) in cells and ('v1', rep) in cells]
        t = {k: any_row[k] for k in ('task_id', 'pair_id', 'task_type', 'dataset', 'tier', 'base_id', 'language', 'direction_group')}
        t['rounds'] = len(matched)
        for v in ('v0', 'v1'):
            vs = [cells[(v, rep)] for rep in matched]
            t[v] = dict(pass_rate=stats([x['correct'] for x in vs])['mean'], qa_score=stats([x['qa_score'] for x in vs])['mean'],
                        output_tokens=stats([x['output_tokens'] for x in vs]),
                        input_tokens=stats([x['prompt_tokens'] for x in vs])['mean'],
                        answer_tokens=stats([x['answer_tokens'] for x in vs])['mean'],
                        reasoning_tokens=stats([x['reasoning_tokens'] for x in vs])['mean'],
                        request_seconds=stats([x['request_seconds'] for x in vs]), truncated=sum(x['truncated'] for x in vs))
        t['diff'] = {}
        for o in outcomes:
            d = [cells[('v1', rep)][o] - cells[('v0', rep)][o] for rep in matched
                 if cells[('v1', rep)][o] is not None and cells[('v0', rep)][o] is not None]
            s = stats(d)
            if s['mean'] not in (None, 0):
                s['sign_consistency'] = sum((x > 0) == (s['mean'] > 0) and x != 0 for x in d) / len(d)
            else:
                s['sign_consistency'] = None
            t['diff'][o] = s
        out.append(t)
    return out


def group_test(tasks, outcome):
    groups = defaultdict(list)
    for t in tasks:
        m = t['diff'][outcome]['mean']
        if m is not None:
            groups[t['base_id']].append(m)
    means = [statistics.mean(v) for v in groups.values()]
    res = sign_flip(means)
    return dict(outcome=outcome, groups=len(means), tasks=sum(len(v) for v in groups.values()),
                mean_group_diff=statistics.mean(means) if means else None,
                groups_v1_higher=sum(m > 0 for m in means), groups_v1_lower=sum(m < 0 for m in means), **res)


def token_table(rows):
    """Main token result: mean tokens per answer, per direction group and variant."""
    out = []
    for dg in sorted({r['direction_group'] for r in rows}):
        line = dict(direction_group=dg)
        for v in ('v0', 'v1'):
            sel = [r for r in rows if r['direction_group'] == dg and r['variant'] == v]
            line[v] = dict(answers=len(sel), truncated=sum(r['truncated'] for r in sel),
                           **{k: stats([r[k] for r in sel])['mean']
                              for k in ('prompt_tokens', 'output_tokens', 'answer_tokens', 'reasoning_tokens')})
        out.append(line)
    return out


def agent_table(rows):
    """Agent mode: how attempts ended and what they cost, per direction group and variant."""
    out = []
    for dg in sorted({r['direction_group'] for r in rows}):
        line = dict(direction_group=dg)
        for v in ('v0', 'v1'):
            sel = [r for r in rows if r['direction_group'] == dg and r['variant'] == v]
            ends = defaultdict(int)
            for r in sel:
                ends[r['agent_finish']] += 1
            line[v] = dict(attempts=len(sel), finish=dict(ends),
                           **{k: stats([r[k] for r in sel])['mean'] for k in
                              ('agent_steps', 'input_tokens', 'output_tokens', 'agent_wall_seconds', 'agent_python_runs',
                               'agent_source_changes', 'agent_format_errors')})
        out.append(line)
    return out


def fmt(x, nd=3):
    if x is None:
        return '-'
    if isinstance(x, float):
        return f'{x:.{nd}f}'
    return str(x)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run-dir', required=True, type=Path)
    ap.add_argument('--view', choices=['strict', 'single_fence'], help='grading view for "correct" (default: the run\'s primary_view)')
    a = ap.parse_args()
    run_dir = a.run_dir
    cfg = read_json(run_dir / 'bundle/config.json')
    jobs, rows, missing = load(run_dir)
    if not rows:
        raise SystemExit('no graded answers to analyze')
    secondary = bool(a.view and a.view != cfg['primary_view'])
    if secondary:
        for r in rows:
            r['correct'] = r[f'correct_{a.view}']
        cfg = dict(cfg, primary_view=a.view)
    for r in rows:
        r['qa_score'] = r[f'qa_score_{cfg["primary_view"]}']
    qa_rows = [r for r in rows if r['task_type'] == 'qa']
    qa_missing = sum(r['qa_score'] is None for r in qa_rows)
    if qa_missing:
        print(f'analyze: WARNING {qa_missing} Q&A grades have no per-case details; qa_score leaves them out '
              '(re-grade with: python3 stages/grade.py --run-dir RUN --regrade qa)')
    agent = bool(cfg.get('agent'))
    outcomes = (['correct', 'output_tokens'] + (['request_seconds'] if cfg['mode'] == 'timing' else [])
                + ['reasoning_tokens', 'output_tokens_untruncated'] + (['qa_score'] if qa_rows else [])
                + (['input_tokens', 'agent_steps', 'agent_wall_seconds'] if agent else []))   # agent outcomes: secondary
    tasks = task_summaries(rows, outcomes)
    primary = []
    for dg in sorted({t['direction_group'] for t in tasks}):
        for o in outcomes:
            primary.append(dict(direction_group=dg, **group_test([t for t in tasks if t['direction_group'] == dg], o)))
    family = [p for p in primary if p['outcome'] in HOLM_OUTCOMES]
    for p, adj in zip(family, holm([p['p'] for p in family])):
        p['p_holm'] = adj
    for p in primary:
        p.setdefault('p_holm', None)
    strata = []
    for key in ('tier', 'dataset', 'task_type', 'language'):
        for dg in sorted({t['direction_group'] for t in tasks}):
            for val in sorted({t[key] for t in tasks if t['direction_group'] == dg}):
                sel = [t for t in tasks if t['direction_group'] == dg and t[key] == val]
                for o in outcomes:
                    strata.append(dict(stratum=key, value=val, direction_group=dg, **group_test(sel, o)))
    out = run_dir / (f'report-{a.view}' if secondary else 'report')
    out.mkdir(exist_ok=True)
    s = cfg['server']
    summary = dict(run_id=cfg['run_id'], created=utc(), model=cfg.get('model', {}).get('id') or s.get('model_id', '(not recorded)'), served_model_name=s['served_model_name'],
                   mode=cfg['mode'], concurrency=cfg['concurrency'], decoding=cfg['decoding'], repetitions=cfg['repetitions'],
                   primary_view=cfg['primary_view'], jobs=len(jobs), analyzed_answers=len(rows), missing_or_error=missing,
                   pass_rate={v: statistics.mean([r['correct'] for r in rows if r['variant'] == v]) for v in ('v0', 'v1')},
                   truncated_answers=sum(r['truncated'] for r in rows), resubmitted=sum(r['resubmitted'] for r in rows),
                   fenced_answers=sum(r['fence_removed'] for r in rows),
                   qa_score={v: (statistics.mean(xs) if xs else None) for v in ('v0', 'v1')
                             for xs in [[r['qa_score'] for r in qa_rows if r['variant'] == v and r['qa_score'] is not None]]},
                   qa_answers=len(qa_rows), qa_score_missing=qa_missing,
                   tokens=token_table(rows),
                   agent=agent_table(rows) if agent else None, agent_config=cfg.get('agent'),
                   secondary_view=secondary)
    write_json(out / 'report.json', dict(summary=summary, primary_tests=primary, strata=strata, tasks=tasks))
    with (out / 'attempts.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with (out / 'tasks.csv').open('w', newline='') as f:
        per_variant = ['input_tokens', 'answer_tokens', 'reasoning_tokens', 'truncated']
        cols = (['task_id', 'direction_group', 'tier', 'dataset', 'task_type', 'rounds', 'v0_pass_rate', 'v1_pass_rate',
                 'v0_tokens_mean', 'v1_tokens_mean'] + [f'{v}_{k}' for k in per_variant for v in ('v0', 'v1')]
                + [f'{o}_diff_{k}' for o in outcomes for k in ('mean', 'sd', 'sign_consistency')])
        w = csv.writer(f)
        w.writerow(cols)
        for t in tasks:
            w.writerow([t['task_id'], t['direction_group'], t['tier'], t['dataset'], t['task_type'], t['rounds'],
                        t['v0']['pass_rate'], t['v1']['pass_rate'], t['v0']['output_tokens']['mean'], t['v1']['output_tokens']['mean']]
                       + [t[v][k] for k in per_variant for v in ('v0', 'v1')]
                       + [t['diff'][o][k] for o in outcomes for k in ('mean', 'sd', 'sign_consistency')])
    write_markdown(out / 'REPORT.md', summary, primary, strata, tasks, outcomes, cfg)
    if not secondary:
        set_status(run_dir, 'analyze', 'complete', answers=len(rows), missing_or_error=missing)
    print(f'analyze: {len(rows)} answers, {len(tasks)} tasks -> {out / "REPORT.md"}')


def write_markdown(path, s, primary, strata, tasks, outcomes, cfg):
    d = s['decoding']
    L = [f'# Run report: {s["run_id"]}' + (f' (SECONDARY view: {s["primary_view"]})' if s.get('secondary_view') else ''), '']
    if s.get('secondary_view'):
        L += [f'> **Secondary analysis.** "correct" here means passing the `{s["primary_view"]}` grading view, not the run\'s '
              'pre-specified primary view. Output tokens and request times are identical to the primary report.', '']
    L += [
         f'- Model: `{s["served_model_name"]}` ({s["model"]})',
         f'- Mode: **{s["mode"]}** (concurrency {s["concurrency"]}); decoding: temperature {d["temperature"]}, top-p {d["top_p"]}, '
         f'seed {d["seed"]} ({d["seed_policy"]}); {s["repetitions"]} answer(s) per variant',
         f'- Answers analyzed: {s["analyzed_answers"]} of {s["jobs"]} (missing or grading error: {s["missing_or_error"]}); '
         f'truncated at max tokens: {s["truncated_answers"]}; resubmitted after interruption: {s["resubmitted"]}',
         f'- Overall pass rate ({s["primary_view"]} view): v0 {fmt(s["pass_rate"]["v0"])}, v1 {fmt(s["pass_rate"]["v1"])}; '
         f'answers wrapped in a single Markdown fence: {s["fenced_answers"]} of {s["analyzed_answers"]}',
         f'- Q&A partial credit (qa_score, share of cases right): v0 {fmt(s["qa_score"]["v0"])}, v1 {fmt(s["qa_score"]["v1"])} '
         f'over {s["qa_answers"]} Q&A answers (without per-case detail: {s["qa_score_missing"]})' if s['qa_answers'] else '', '',
         'All differences are **v1 - v0**. Direction groups are analyzed separately: in `study-degradation` pairs v1 is a '
         'deliberate degradation; in `upstream-refactoring` pairs v1 is the developers\' after-version (direction not established); '
         'in `generated-<property>` pairs v1 is the original with one property degraded by construction/variants/.',
         '' if s['mode'] == 'timing' else 'Throughput mode: request times include batching delays and are not compared.', '',
         '## Tokens (main result)', '',
         'Mean tokens per answer. Input = the whole prompt (system message, instructions, code); it is fixed by the prompt, '
         'so it is the same in every round. Output = answer + reasoning. Reasoning = the model\'s separate thinking section '
         '(0 for a model without one). Capped = answers that hit `max_output_tokens`.', '',
         '| Direction group | Answers v0 / v1 | Input v0 / v1 | Output v0 / v1 | Answer v0 / v1 | Reasoning v0 / v1 | Capped v0 / v1 |',
         '|---|---|---|---|---|---|---|']
    for g in s['tokens']:
        a, b = g['v0'], g['v1']
        L.append(f'| {g["direction_group"]} | {a["answers"]} / {b["answers"]} | {fmt(a["prompt_tokens"], 1)} / {fmt(b["prompt_tokens"], 1)} | '
                 f'{fmt(a["output_tokens"], 1)} / {fmt(b["output_tokens"], 1)} | {fmt(a["answer_tokens"], 1)} / {fmt(b["answer_tokens"], 1)} | '
                 f'{fmt(a["reasoning_tokens"], 1)} / {fmt(b["reasoning_tokens"], 1)} | {a["truncated"]} / {b["truncated"]} |')
    if s.get('agent'):
        ag = s['agent_config']
        L += ['', '## Agent attempts', '',
              f'Each answer is one agent attempt (at most {ag["max_steps"]} commands, {ag["max_output_tokens_total"]} output '
              'tokens in total). Input = prompt tokens summed over all model calls of the attempt (the conversation is '
              'resent at every step). Capped above = attempts that ran out of steps, tokens or context. '
              '`input_tokens`, `agent_steps` and `agent_wall_seconds` are secondary outcomes (not in the Holm family).', '',
              '| Direction group | Attempts v0 / v1 | Steps v0 / v1 | Input tokens v0 / v1 | Output tokens v0 / v1 | '
              'Python runs v0 / v1 | Edits v0 / v1 | Format errors v0 / v1 | Wall s v0 / v1 | How attempts ended v0 / v1 |',
              '|---|---|---|---|---|---|---|---|---|---|']
        for g in s['agent']:
            a, b = g['v0'], g['v1']
            ends = lambda x: ', '.join(f'{k} {n}' for k, n in sorted(x['finish'].items()))
            L.append(f'| {g["direction_group"]} | {a["attempts"]} / {b["attempts"]} | {fmt(a["agent_steps"], 1)} / '
                     f'{fmt(b["agent_steps"], 1)} | {fmt(a["input_tokens"], 0)} / {fmt(b["input_tokens"], 0)} | '
                     f'{fmt(a["output_tokens"], 0)} / {fmt(b["output_tokens"], 0)} | {fmt(a["agent_python_runs"], 1)} / '
                     f'{fmt(b["agent_python_runs"], 1)} | {fmt(a["agent_source_changes"], 1)} / {fmt(b["agent_source_changes"], 1)} | '
                     f'{fmt(a["agent_format_errors"], 1)} / {fmt(b["agent_format_errors"], 1)} | '
                     f'{fmt(a["agent_wall_seconds"], 0)} / {fmt(b["agent_wall_seconds"], 0)} | {ends(a)} / {ends(b)} |')
    L += ['',
         '## Primary tests (groups = shared baselines; Holm-corrected)', '',
         'Holm correction covers `correct`, `output_tokens` and (timing mode) `request_seconds`. `reasoning_tokens`, '
         '`output_tokens_untruncated` (a sensitivity check without capped rounds) and `qa_score` are secondary outcomes: '
         'their p is shown uncorrected and p (Holm) is "-".', '',
         '| Direction group | Outcome | Groups | Mean group diff | v1 higher / lower | p | p (Holm) | Method |', '|---|---|---|---|---|---|---|---|']
    for p in primary:
        L.append(f'| {p["direction_group"]} | {p["outcome"]} | {p["groups"]} | {fmt(p["mean_group_diff"])} | '
                 f'{p["groups_v1_higher"]} / {p["groups_v1_lower"]} | {fmt(p["p"], 4)} | {fmt(p["p_holm"], 4)} | {p["method"]} |')
    L += ['', '## Strata (descriptive, not corrected)', '', '| Stratum | Value | Direction group | Outcome | Groups | Mean group diff | p |',
          '|---|---|---|---|---|---|---|']
    for p in strata:
        L.append(f'| {p["stratum"]} | {p["value"]} | {p["direction_group"]} | {p["outcome"]} | {p["groups"]} | '
                 f'{fmt(p["mean_group_diff"])} | {fmt(p["p"], 4)} |')
    L += ['', '## Per task', '', 'Mean tokens per answer over the matched rounds. Output = answer + reasoning; the reasoning '
          'columns show the effort spent before answering, without the answer itself (which, for bug repair and feature edit, '
          'repeats the whole program). Sign consistency: share of rounds whose v1 - v0 difference has the same sign as the '
          'task mean (1.0 = every round agrees). A large mean with low consistency is likely noise.', '',
          '| Task | Group | Tier | Rounds | Pass v0 / v1 | Input v0 / v1 | Output v0 / v1 | Answer v0 / v1 | Reasoning v0 / v1 | '
          'Capped v0 / v1 | Output diff (sd) | Consistency | Reasoning diff (sd) |',
          '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for t in sorted(tasks, key=lambda t: (t['direction_group'], t['task_id'])):
        td, rd, a, b = t['diff']['output_tokens'], t['diff']['reasoning_tokens'], t['v0'], t['v1']
        L.append(f'| `{t["task_id"]}` | {t["direction_group"]} | {t["tier"]} | {t["rounds"]} | {fmt(a["pass_rate"], 2)} / '
                 f'{fmt(b["pass_rate"], 2)} | {fmt(a["input_tokens"], 0)} / {fmt(b["input_tokens"], 0)} | '
                 f'{fmt(a["output_tokens"]["mean"], 0)} / {fmt(b["output_tokens"]["mean"], 0)} | '
                 f'{fmt(a["answer_tokens"], 0)} / {fmt(b["answer_tokens"], 0)} | {fmt(a["reasoning_tokens"], 0)} / {fmt(b["reasoning_tokens"], 0)} | '
                 f'{a["truncated"]} / {b["truncated"]} | {fmt(td["mean"], 1)} ({fmt(td["sd"], 1)}) | {fmt(td["sign_consistency"], 2)} | '
                 f'{fmt(rd["mean"], 1)} ({fmt(rd["sd"], 1)}) |')
    L += ['', 'Files: `attempts.csv` (every answer), `tasks.csv` (per task), `report.json` (everything above).']
    path.write_text('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
