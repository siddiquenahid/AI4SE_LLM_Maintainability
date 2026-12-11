"""Make and check the rule-based variants of the repository tasks on one machine (called by `run.py repo-variants`,
started with swebench_featbench/pipeline/run.py).

  python3 run_variants.py --run-dir RUN --work WORK --uv UV --libcst-env ENV [--only ID,ID] [--jobs N]

Standard library only; runs on the lab machine (CPU only, no model). Three steps, each recorded in RUN/status.json:
  1. libcst_env: the LibCST environment ENV, made with uv (Python 3.13) from construction/variants/requirements.lock
     (hash-checked) if it does not exist yet;
  2. task_envs: each selected task's repository and uv environment in WORK/tasks/<id>/ (selection/probe.py), built
     only when missing. A built task must reproduce again (its FAIL_TO_PASS tests fail before the gold patch and pass
     after it); a task that does not is left out of step 3 and listed in RUN/environments.json;
  3. variants: variants/repo_variants.py (four rules, five checks) on the tasks that are ready -> RUN/variants/.
     --rules swe_bench uses swe_bench/check_variants.py instead: the same checks with the rules of swe_bench/rules.py
     (naming, control_flow_extended, decomposition, duplication); --rule R (repeatable) keeps only those rules.
--envs-only stops after step 2: the task environments that the repo-tests grader needs on a GPU machine.
--tasks-root DIR (default swebench_featbench/tasks) reads DIR/index.json, e.g. swebench_featbench/swe_bench/tasks (the
full SWE-bench run). A ready task whose task.json has no "probe" yet (a task never selected before) gets it from its
probe record in WORK/results.jsonl: step 3 then reads RUN/tasks/, a copy of the ready tasks with the probe filled in.
--llm-gen GEN checks model-made variants instead (variants_llm/generate.py output, uploaded by `run.py repo-variants
--llm-gen`): step 3 runs variants_llm/llm_checks.py, the same five checks on the model's answers; no step 4.
With --rules swe_bench, step 4 (inputs) writes RUN/inputs/<id>.json with variants_llm/prepare.py (the touched files at
the base commit and the called functions), from which swe_bench/make_pairs.py builds the pairs.
Re-running with the same RUN resumes: ready environments are kept; the variants are made again.
The issue texts (tasks/*/*/problem_statement.md, not in git) must be present: selection/fetch_texts.py.
"""
import argparse, concurrent.futures, fcntl, json, shutil, subprocess, sys, threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                      # swebench_featbench/
REPO = ROOT.parent
sys.path.insert(0, str(ROOT / 'selection'))
sys.path.insert(0, str(REPO / 'stages'))
import probe  # noqa: E402
from stagelib import set_status  # noqa: E402

# The LibCST rules (construction/variants/): kept in swebench_featbench/pipeline/; at the repository root only in
# the combined tree that pipeline/run.py builds and copies to the lab machines.
VARIANTS = next((p for p in (REPO / 'construction/variants', ROOT / 'pipeline/construction/variants') if p.exists()),
                ROOT / 'pipeline/construction/variants')
LOCK = VARIANTS / 'requirements.lock'
LIBCST_PYTHON = '3.13'                  # the Python of the LibCST environment used for variants_results/ (2026-11-24)


def probe_task(folder):
    """A task folder (task.json, gold.patch, test.patch, environment.yml) in the form selection/probe.py takes,
    the same fields selection/candidates.py gave it during the selection."""
    t = json.loads((folder / 'task.json').read_text())
    d = {k: t[k] for k in ('benchmark', 'order', 'instance_id', 'repo', 'base_commit', 'version', 'created_at',
                           'FAIL_TO_PASS', 'PASS_TO_PASS') if k in t}
    d['patch'] = (folder / 'gold.patch').read_text()
    d['test_patch'] = (folder / 'test.patch').read_text()
    if t['benchmark'].startswith('swe'):
        d['python'], d['packages'] = t['python'], t['packages']
        d['environment_yml'] = (folder / 'environment.yml').read_text()
    return d


def ready(work, iid):
    """The task's repository and environment exist and its last probe result in WORK/results.jsonl reproduced."""
    tdir = work / 'tasks' / iid
    if not ((tdir / 'repo/.git').exists() and (tdir / 'venv/bin/python').exists()):
        return False
    last = None
    if (work / 'results.jsonl').exists():
        for line in (work / 'results.jsonl').read_text().splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get('instance_id') == iid:
                last = r.get('status')
    return last == 'reproduced'


def libcst_env(env, uv, log):
    """Lab machines share the home folder, so two runs may reach this at once: build under a lock, and mark a
    finished build with a file (a half-built folder from a killed run is rebuilt)."""
    py, done = env / 'bin/python', env / '.complete'
    env.parent.mkdir(parents=True, exist_ok=True)
    with open(env.parent / f'.{env.name}.lock', 'w') as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        if not done.exists():
            shutil.rmtree(env, ignore_errors=True)
            for cmd in ([uv, 'venv', '-q', '--python', LIBCST_PYTHON, str(env)],
                        [uv, 'pip', 'install', '-q', '--python', str(py), '--require-hashes', '-r', str(LOCK)]):
                with open(log, 'a') as f:
                    f.write(f'$ {" ".join(cmd)}\n')
                    rc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT).returncode
                if rc:
                    raise SystemExit(f'making the LibCST environment failed: {" ".join(cmd)} (see {log})')
            done.write_text('libcst 1.8.6 from construction/variants/requirements.lock\n')
    v = subprocess.run([str(py), '-c', 'import importlib.metadata as m; print(m.version("libcst"))'],
                       capture_output=True, text=True).stdout.strip()
    if v != '1.8.6':
        raise SystemExit(f'{env} has libcst {v or "missing"}, expected 1.8.6 (delete the folder to rebuild it)')
    return py


PROBE_KEYS = ('python', 'test_command_kind', 'test_files', 'f2p_total', 'p2p_listed', 'p2p_checked', 'exclude_newer',
              'skipped_packages', 'timings')


def with_probe(dst, work, folders, index):
    """A copy of the ready tasks in dst/ with task.json -> probe filled from the last reproduced probe record (the same
    fields the selected tasks carry); returns dst. Tasks that already have a probe are copied unchanged."""
    last = {}
    for line in (work / 'results.jsonl').read_text().splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get('status') == 'reproduced':
            last[r['instance_id']] = r
    shutil.rmtree(dst, ignore_errors=True)
    entries = []
    for e in index:
        iid = e['instance_id']
        if iid not in folders:
            continue
        rel = e['folder'].split('tasks/', 1)[1]
        shutil.copytree(folders[iid], dst / rel)
        tj = dst / rel / 'task.json'
        t = json.loads(tj.read_text())
        if 'probe' not in t:
            r = last[iid]
            t['probe'] = {k: r.get(k) for k in PROBE_KEYS}
            t['probe'].update(note=r.get('reason') or '', f2p_passing_before=r.get('f2p_passing_before') or [])
            tj.write_text(json.dumps(t, indent=1) + '\n')
        entries.append(dict(e, folder=f'tasks/{rel}'))
    (dst / 'index.json').write_text(json.dumps(entries, indent=1) + '\n')
    return dst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run-dir', required=True, type=Path)
    ap.add_argument('--work', required=True, type=Path)
    ap.add_argument('--uv', required=True)
    ap.add_argument('--libcst-env', required=True, type=Path)
    ap.add_argument('--only')
    ap.add_argument('--jobs', type=int, default=6)
    ap.add_argument('--envs-only', action='store_true', help='steps 1-2 only: the environments repo-tests grading needs')
    ap.add_argument('--rules', choices=['swe_bench'], help='swe_bench: the rules of swe_bench/rules.py')
    ap.add_argument('--tasks-root', type=Path, default=ROOT / 'tasks', help='folder with index.json (default: tasks/)')
    ap.add_argument('--rule', action='append', help='with --rules: only this rule (repeatable)')
    ap.add_argument('--llm-gen', type=Path, help='check the model-made variants in this generate.py folder')
    a = ap.parse_args()
    if a.llm_gen and (a.rules or a.rule):
        ap.error('--llm-gen checks model-made variants: it cannot be combined with --rules/--rule')
    run, work = a.run_dir.resolve(), a.work.expanduser().resolve()
    (run / 'logs').mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    troot = a.tasks_root.resolve()
    index = json.loads((troot / 'index.json').read_text())
    if a.only:
        index = [e for e in index if e['instance_id'] in a.only.split(',')]
    folders = {e['instance_id']: troot / e['folder'].split('tasks/', 1)[1] for e in index}
    missing_texts = sorted(i for i, f in folders.items() if not (f / 'problem_statement.md').exists())
    set_status(run, 'pipeline', 'running')
    try:
        if missing_texts:
            raise SystemExit(f'{len(missing_texts)} tasks have no problem_statement.md (not in git): run '
                             'python3 swebench_featbench/selection/fetch_texts.py first')

        set_status(run, 'libcst_env', 'running')
        py = libcst_env(a.libcst_env.expanduser(), a.uv, run / 'logs/libcst_env.log')
        set_status(run, 'libcst_env', 'complete')

        todo = [i for i in folders if not ready(work, i)]
        set_status(run, 'task_envs', 'running', to_build=len(todo), ready=len(folders) - len(todo))
        lock, results = threading.Lock(), {}

        def build(iid):
            try:
                r = probe.run_task(probe_task(folders[iid]), work, a.uv)
            except Exception as e:
                r = dict(instance_id=iid, status='error', reason=f'probe crashed: {type(e).__name__}: {e}')
            r = probe.sanitize(r, work, str(Path.home()))
            with lock:
                with open(work / 'results.jsonl', 'a') as f:
                    f.write(json.dumps(r) + '\n')
                results[iid] = r
                print(f'environment {r["status"]:15} {iid}  {r.get("reason", "")[:100]}', flush=True)
        with concurrent.futures.ThreadPoolExecutor(max(1, min(a.jobs, 4))) as pool:
            list(pool.map(build, todo))
        ok = [i for i in folders if ready(work, i)]
        envs = dict(ready=ok, built={i: results[i].get('status') for i in todo},
                    left_out={i: results.get(i, {}).get('reason', 'not ready') for i in folders if i not in ok})
        (run / 'environments.json').write_text(json.dumps(envs, indent=1) + '\n')
        set_status(run, 'task_envs', 'complete', ready=len(ok), left_out=len(folders) - len(ok))
        if not ok:
            raise SystemExit('no task environment is ready')
        if a.envs_only:
            set_status(run, 'pipeline', 'complete')
            print(f'task environments ready: {len(ok)} of {len(folders)}', flush=True)
            return

        vroot = troot
        if any('probe' not in json.loads((folders[i] / 'task.json').read_text()) for i in ok):
            vroot = with_probe(run / 'tasks', work, {i: folders[i] for i in ok}, index)
        set_status(run, 'variants', 'running', tasks=len(ok))
        script = (ROOT / 'variants_llm/llm_checks.py' if a.llm_gen else
                  ROOT / 'swe_bench/check_variants.py' if a.rules == 'swe_bench' else HERE / 'repo_variants.py')
        extra = [x for r in (a.rule or []) for x in ('--rule', r)] if a.rules else []
        if a.llm_gen:
            extra = ['--gen', str(a.llm_gen.resolve())]
        cmd = [str(py), '-B', str(script), *extra, '--tasks-root', str(vroot), '--work', str(work),
               '--out', str(run / 'variants'), '--jobs', str(a.jobs), '--only', ','.join(ok)]
        with open(run / 'logs/variants.log', 'a') as f:
            rc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT).returncode
        if rc:
            raise SystemExit(f'{script.name} failed (exit {rc}); see logs/variants.log')
        s = json.loads((run / 'variants/summary.json').read_text())
        counts = {}
        for t in s:
            for r in t.get('results', {}).values():
                counts[r.get('status')] = counts.get(r.get('status'), 0) + 1
        set_status(run, 'variants', 'complete', **{k or 'unknown': v for k, v in counts.items()})
        if a.rules == 'swe_bench':
            set_status(run, 'inputs', 'running')
            cmd = [sys.executable, '-B', str(ROOT / 'variants_llm/prepare.py'), '--tasks-root', str(vroot), '--work',
                   str(work), '--rule-summary', str(run / 'variants/summary.json'), '--out', str(run / 'inputs')]
            with open(run / 'logs/inputs.log', 'a') as f:
                rc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT).returncode
            if rc:
                raise SystemExit(f'prepare.py failed (exit {rc}); see logs/inputs.log')
            set_status(run, 'inputs', 'complete', tasks=len(list((run / 'inputs').glob('*.json'))))
        set_status(run, 'pipeline', 'complete')
        print('repo variants complete:', counts, flush=True)
    except SystemExit as e:
        set_status(run, 'pipeline', 'needs_attention', reason=str(e))
        raise
    except Exception as e:
        set_status(run, 'pipeline', 'needs_attention', reason=f'{type(e).__name__}: {e}'[:400])
        raise


if __name__ == '__main__':
    main()
