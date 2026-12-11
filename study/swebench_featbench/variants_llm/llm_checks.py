"""The five behavior checks for model-made variants (runs on the lab machine, like variants/repo_variants.py).

  PYTHON_WITH_LIBCST llm_checks.py --tasks-root swebench_featbench/tasks --work PROBE_WORK --gen GEN --out OUT [--only ID,ID] [--jobs N]

GEN comes from generate.py. Per task the original is recorded again, twice, exactly as in repo_variants.py. For each
property the model's edits are applied and confirmed against that recording (splice.confirm: every changed function
must be one the tests call, option B), then the same five checks as for the rule-based variants run on the result:
  1. compiles with the task's Python;
  2. test equivalence (hidden test patch applied, the same result per test as the original);
  3. transformed reference: the gold-patched files with the variant's changes carried over (splice.reference) pass
     every FAIL_TO_PASS and checked PASS_TO_PASS test;
  4. no identifier the problem statement names as code disappears from the files;
  5. the differential test (repo_difftest.py); helpers the model reports as inlined are not compared.
Writes OUT/<instance_id>/<property>/{variant.patch, reference.patch, check.json} and OUT/summary.json, in the
format of repo_variants.py plus a `generation` block (tokens, edits proposed, applied, ignored, dropped).
"""
import argparse, concurrent.futures, json, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'variants'))
sys.path.insert(0, str(HERE))
import repo_variants as R  # noqa: E402
import splice  # noqa: E402

D, probe = R.D, R.probe
PROPERTIES = ['naming', 'control_flow', 'decomposition', 'duplication']


def load_generation(gen, iid, prop):
    d = gen / iid / prop
    usage = json.loads((d / 'usage.json').read_text()) if (d / 'usage.json').exists() else {'status': 'missing'}
    if usage.get('status') != 'answered':
        return usage, None
    return usage, splice.parse_answer((d / 'answer.txt').read_text())


def one_task(t, folder, work, gen, out):
    iid = t['instance_id']
    tdir = work / 'tasks' / iid
    repo, vpy = tdir / 'repo', str(tdir / 'venv/bin/python')
    log = out / iid / 'tests.log'
    (out / iid).mkdir(parents=True, exist_ok=True)
    log.write_text('')
    gold, testp = folder / 'gold.patch', folder / 'test.patch'
    files = R.touched(gold.read_text())
    problem = (folder / 'problem_statement.md').read_text() if (folder / 'problem_statement.md').exists() else ''
    kind, cmd, parse = R.test_setup(t, repo, vpy)
    summary = dict(instance_id=iid, benchmark=t['benchmark'], repo=t['repo'], touched_files=files, results={})
    gens = {p: load_generation(gen, iid, p) for p in PROPERTIES}
    if not any(ans for _, ans in gens.values()):
        for p, (usage, _) in gens.items():
            summary['results'][p] = dict(transformation=p, status='not_applicable',
                                         reasons=[f'no model answer: {usage.get("reason") or usage.get("status")}'], generation=usage)
            print(f'{iid:40} {p:14} not_applicable  no model answer', flush=True)
        return summary
    R.reset(repo, t['base_commit'])
    original = {f: (repo / f).read_text() if (repo / f).exists() else None for f in files}
    R.apply_patch(repo, testp)
    base = R.run_tests(repo, cmd, parse, log)
    dt_files, dt_info = D.input_test_files(repo, R.git, t['probe']['test_files'], files, kind)
    dt_cmd = D.deterministic(R.test_setup(t, repo, vpy, dt_files)[1], kind)
    targets = [repo / f for f in files if (repo / f).exists()]
    trace_dir = work / 'difftrace-llm' / iid
    orig_a, tests_a, prob_a = D.traced_run(repo, dt_cmd, parse, probe.sh, targets, trace_dir / 'a', log, probe.TEST_TIMEOUT)
    orig_b, tests_b, prob_b = D.traced_run(repo, dt_cmd, parse, probe.sh, targets, trace_dir / 'b', log, probe.TEST_TIMEOUT)
    summary['differential_inputs'] = dict(test_files=dt_files, **dt_info, tests=len(tests_a),
                                          functions_called=sum(1 for r in orig_a.values() if r['calls']),
                                          calls=sum(r['calls'] for r in orig_a.values()), problems=[p for p in (prob_a, prob_b) if p])
    summary['baseline_tests'] = len(base)
    R.reset(repo, t['base_commit'])
    R.apply_patch(repo, gold)
    gold_content = {f: (repo / f).read_text() if (repo / f).exists() else None for f in files}
    called = {f for f, r in orig_a.items() if r['calls']} if not (prob_a or prob_b) else set()
    for name in PROPERTIES:
        t0 = time.monotonic()
        usage, ans = gens[name]
        res = dict(transformation=name, generation=usage)
        try:
            if ans is None:
                res.update(status='not_applicable', reasons=[f'no model answer: {usage.get("reason") or usage.get("status")}'])
                raise StopIteration
            vcontent, kept, kept_removed, info = splice.confirm(files, original, ans['edits'], ans['removed'], called, called)
            proposed = splice.D.changed_functions(files, original, splice.build(original, ans['edits'], ans['removed'])[0])
            res['scope'] = dict(proposed_changed_functions=len(proposed), changed_functions=info['changed_functions'],
                                dropped_functions=info['dropped'], not_called=sorted(set(proposed) - called)[:40],
                                ignored_edits=info['ignored'], inlined=ans['inlined'], removed=kept_removed, notes=ans['notes'])
            if not info['changed_functions']:
                res.update(status='not_applicable',
                           reasons=['the model changed no function the tests call' if proposed else 'the model changed nothing'])
                raise StopIteration
            R.reset(repo, t['base_commit'])
            for f in files:
                if vcontent.get(f) is not None and vcontent[f] != original[f]:
                    (repo / f).write_text(vcontent[f])
            vdiff = R.git(repo, 'diff')
            ok, err = R.compiles(repo, files, vpy)
            checks = {'compiles': ok}
            if ok:
                R.apply_patch(repo, testp)
                vres = R.run_tests(repo, cmd, parse, log)
                diff = {k: (base.get(k), vres.get(k)) for k in set(base) | set(vres) if base.get(k) != vres.get(k)}
                checks['test_equivalence'] = dict(equal=not diff and bool(vres), tests=len(vres), differing=len(diff),
                                                  examples=dict(list(diff.items())[:5]))
                var_rec, tests_v, prob_v = D.traced_run(repo, dt_cmd, parse, probe.sh, targets, trace_dir / name, log,
                                                        probe.TEST_TIMEOUT)
                skip = sorted({q.split('.')[-1].split('#')[0] for _, q in list(ans['inlined']) + list(kept_removed)}) \
                    if name in ('decomposition', 'duplication') else []
                dt = D.compare(orig_a, orig_b, var_rec, tests_a, tests_b, tests_v,
                               D.changed_functions(files, original, vcontent), skip)
                dt['problems'] = [p for p in (prob_a, prob_b, prob_v) if p]
                dt['passes'] = dt['equal'] and not dt['problems']
                checks['differential'] = dt
                # the transformed reference: the fix with the variant's changes carried over
                rcontent, kept_gold = splice.reference(files, original, gold_content, vcontent, kept, kept_removed, ans['inlined'])
                R.reset(repo, t['base_commit'])
                for f in files:
                    if rcontent.get(f) is not None:
                        (repo / f).write_text(rcontent[f])
                R.apply_patch(repo, testp)
                rres = R.run_tests(repo, cmd, parse, log)
                f2p = {n: probe.lookup(rres, n, kind) for n in t['FAIL_TO_PASS']}
                p2p_names = t['PASS_TO_PASS']
                if not t['benchmark'].startswith('swe'):
                    files_t = set(t['probe']['test_files'])
                    p2p_names = [n for n in p2p_names if n.split('::')[0] in files_t]
                p2p = {n: probe.lookup(rres, n, kind) for n in p2p_names}
                bad = {n: v for n, v in {**f2p, **p2p}.items() if v != 'PASSED'}
                checks['transformed_reference'] = dict(passes=not bad, f2p=len(f2p), p2p=len(p2p),
                                                       failing=dict(list(bad.items())[:5]), functions_in_gold_form=kept_gold)
                (out / iid / name).mkdir(parents=True, exist_ok=True)
                (out / iid / name / 'reference.patch').write_text(R.unified(files, vcontent, rcontent))
            gone = splice.removed_identifiers(files, original, vcontent)
            named = sorted(n for n in gone if R.names_code(n, problem))
            checks['request_names_kept'] = not named
            res['checks'] = checks
            reasons = []
            if not ok:
                reasons.append(f'does not compile: {err[-200:]}')
            else:
                if not checks['test_equivalence']['equal']:
                    reasons.append(f'test results differ from the original ({checks["test_equivalence"]["differing"]} tests)')
                if not checks['transformed_reference']['passes']:
                    reasons.append('transformed reference does not pass the task')
                dt = checks['differential']
                if dt['problems']:
                    reasons.append(f'differential test could not run: {"; ".join(dt["problems"])}')
                elif not dt['equal']:
                    reasons.append(f'differential test: {dt["differing_functions"]} functions and '
                                   f'{dt["differing_tests"]} tests behave differently from the original')
            if named:
                reasons.append(f'renames or inlines identifiers the problem statement names: {named}')
            res.update(status='rejected' if reasons else 'accepted', reasons=reasons)
            (out / iid / name).mkdir(parents=True, exist_ok=True)
            (out / iid / name / 'variant.patch').write_text(vdiff)
            res['variant_patch_lines'] = sum(1 for l in vdiff.splitlines() if l[:1] in '+-' and l[:3] not in ('+++', '---'))
        except StopIteration:
            pass
        except Exception as e:
            res.update(status='error', reasons=[f'{type(e).__name__}: {e}'[:400]])
        res['seconds'] = round(time.monotonic() - t0, 1)
        (out / iid / name).mkdir(parents=True, exist_ok=True)
        (out / iid / name / 'check.json').write_text(json.dumps(res, indent=1) + '\n')
        summary['results'][name] = res
        print(f'{iid:40} {name:14} {res["status"]:15} {"; ".join(res.get("reasons", []))[:110]}', flush=True)
    R.reset(repo, t['base_commit'])
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tasks-root', required=True, type=Path)
    ap.add_argument('--work', required=True, type=Path)
    ap.add_argument('--gen', required=True, type=Path)
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--only')
    ap.add_argument('--jobs', type=int, default=1)
    a = ap.parse_args()
    index = json.loads((a.tasks_root / 'index.json').read_text())
    if a.only:
        index = [t for t in index if t['instance_id'] in a.only.split(',')]
    work, out, gen = a.work.resolve(), a.out.resolve(), a.gen.resolve()
    out.mkdir(parents=True, exist_ok=True)

    def run(entry):
        folder = a.tasks_root.resolve() / entry['folder'].split('tasks/', 1)[1]
        t = json.loads((folder / 'task.json').read_text())
        try:
            return one_task(t, folder, work, gen, out)
        except Exception as e:
            print(f'{entry["instance_id"]}: task failed: {e}', flush=True)
            return dict(instance_id=entry['instance_id'], error=f'{type(e).__name__}: {e}'[:400])
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool:
        summaries = list(pool.map(run, index))
    text = json.dumps(summaries, indent=1).replace(str(work), '<work>').replace(str(Path.home()), '<home>')
    (out / 'summary.json').write_text(text + '\n')
    print('llm variants checked')


if __name__ == '__main__':
    main()
