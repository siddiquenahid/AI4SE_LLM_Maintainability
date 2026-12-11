#!/usr/bin/env python3
"""Run the grader self-test for repository pairs (grader repo-tests) on a lab machine, in one command.

usage: python3 tools/remote_selftest.py --server NAME --run-id ID [--cohort FILE ...] [--all | --seed N] [--jobs N] [--keep]

Why this exists: `graders/selftest.py` must run where the task environments are (the lab machine), and it expects
pairs/ inside the code folder it runs from. run.py never copies pairs/ to the machine (runs ship frozen bundles), so
this script builds a separate, private copy there:

  1. builds the combined tree (swebench_featbench/pipeline/run.py build);
  2. picks the pairs: every repo-tests pair of the given cohorts (default: the two SWE-bench one-shot cohorts and
     repo-generated), or with the default --seed one pair per task (random.Random(seed).choice, sorted, reproducible);
  3. copies the combined tree's code (without pairs/, runs/, local/) and the chosen pairs to
     <dir of the model folder>/selftest-<ID>/ on the machine (private: umask 077, chmod go-rwx);
  4. runs graders/selftest.py there in tmux (session maint-selftest-<ID>) with MAINT_REPO_WORK = the profile's task
     environment folder, and waits for it;
  5. copies report.json, selftest.log and sample.txt back to swebench_featbench/runs/selftest-<ID>/, checks that the
     report is readable, and only then deletes the copy on the machine (unless --keep).

Exit status 0 only if every verdict was as expected. Needs the task environments (run.py repo-variants --envs-only).
Standard library only. See docs/RUNBOOK.md.
"""
import argparse, json, random, re, shlex, subprocess, sys, time
from collections import defaultdict
from pathlib import Path, PurePosixPath

REPO = Path(__file__).resolve().parents[1]
WRAPPER = REPO / 'swebench_featbench/pipeline/run.py'
BUILD = REPO / 'swebench_featbench/pipeline/.build'
DEFAULT_COHORTS = ['cohorts/swebench-oneshot.txt', 'cohorts/swebench-haiku-oneshot.txt', 'cohorts/repo-generated.txt']
CODE_EXCLUDES = ['/pairs', '/runs', '/local', '.venv/', '__pycache__/', '*.pyc', '.DS_Store', '/swebench_featbench/variants_runs',
                 '/swebench_featbench/variants_llm/work']


def ids_of(path):
    return [l.strip() for l in path.read_text().splitlines() if l.strip() and not l.startswith('#')]


def choose_pairs(cohorts, seed):
    """repo-tests pairs of the cohorts; with a seed, one per task instance (reproducible)."""
    chosen = set()
    for c in cohorts:
        for pid in ids_of(BUILD / c):
            for tj in (BUILD / 'pairs' / pid / 'tasks').glob('*/task.json'):
                if json.loads(tj.read_text())['grader'] == 'repo-tests':
                    chosen.add(pid)
    if seed is None:
        return sorted(chosen)
    by_task = defaultdict(list)
    for pid in chosen:
        rec = json.loads((BUILD / 'pairs' / pid / 'pair.json').read_text())['record']
        by_task[rec['instance_id']].append(pid)
    rng = random.Random(seed)
    return sorted(rng.choice(sorted(v)) for _, v in sorted(by_task.items()))


def repo_work_dir(prof):
    """Same rule as stages/stagelib.py repo_work_dir (combined tree): "repo_work", else next to the first model folder."""
    if prof.get('repo_work'):
        return prof['repo_work']
    if prof.get('model_dirs'):
        return str(PurePosixPath(prof['model_dirs'][0]).parent / 'maint-repo-work')
    return str(PurePosixPath(prof.get('remote_root', '.')).parent / 'maint-repo-work')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--server', required=True, help='profile name (local/servers/<name>.json)')
    ap.add_argument('--run-id', required=True, help='name for this self-test (letters, digits, - _ .)')
    ap.add_argument('--cohort', action='append', help=f'cohort file in the combined tree (default: {DEFAULT_COHORTS})')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--all', action='store_true', help='every repo-tests pair of the cohorts')
    g.add_argument('--seed', type=int, default=20261129, help='one pair per task, chosen with this seed (default 20261129)')
    ap.add_argument('--jobs', type=int, default=8)
    ap.add_argument('--keep', action='store_true', help='keep the copy on the machine')
    a = ap.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9._-]+', a.run_id):
        raise SystemExit('run IDs may contain only letters, digits, "-", "_" and "."')
    out_dir = REPO / 'swebench_featbench/runs' / f'selftest-{a.run_id}'
    if out_dir.exists():
        raise SystemExit(f'{out_dir.relative_to(REPO)} exists; choose another --run-id')

    r = subprocess.run([sys.executable, str(WRAPPER), 'build'], cwd=REPO, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f'building the combined tree failed:\n{r.stdout}{r.stderr}')
    prof = json.loads((REPO / 'local/servers' / f'{a.server}.json').read_text())
    if 'ssh' not in prof:
        raise SystemExit('this script is for remote profiles (with "ssh"); on the GPU machine itself run graders/selftest.py')
    pairs = choose_pairs(a.cohort or DEFAULT_COHORTS, None if a.all else a.seed)
    if not pairs:
        raise SystemExit('no repo-tests pairs in the given cohorts')
    work = repo_work_dir(prof)
    folder = str(PurePosixPath(work).parent / f'selftest-{a.run_id}')
    ssh = ['ssh', *prof['ssh']['options'], prof['ssh']['target']]
    rsh = ' '.join(shlex.quote(x) for x in ['ssh', *prof['ssh']['options']])
    tgt = prof['ssh']['target']
    py = prof.get('controller_python', 'python3')
    session = f'maint-selftest-{a.run_id}'
    print(f'{len(pairs)} pairs ({"all" if a.all else f"one per task, seed {a.seed}"}); machine folder {folder}')

    def remote(cmd, check=True):
        p = subprocess.run(ssh + [cmd], capture_output=True, text=True)
        if check and p.returncode:
            raise SystemExit(f'remote command failed ({p.returncode}): {cmd}\n{p.stderr[-800:]}')
        return p.stdout

    def rsync(*args):
        p = subprocess.run(['rsync', '-a', '-e', rsh, *args], capture_output=True, text=True)
        if p.returncode:
            raise SystemExit(f'rsync failed ({p.returncode}): {p.stderr[-800:]}')

    if remote(f'test -e {shlex.quote(folder)} && echo EXISTS || true').strip() == 'EXISTS':
        raise SystemExit(f'{folder} already exists on the machine; choose another --run-id or delete it')
    remote(f'umask 077; mkdir -p {shlex.quote(folder)}/pairs && chmod 700 {shlex.quote(folder)}')
    print('copying code ...', flush=True)
    rsync(*[f'--exclude={x}' for x in CODE_EXCLUDES], f'{BUILD}/', f'{tgt}:{folder}/')
    print('copying pairs ...', flush=True)
    listing = '\n'.join(pairs) + '\n'
    p = subprocess.run(['rsync', '-a', '-r', '-e', rsh, '--files-from=-', f'{BUILD}/pairs/', f'{tgt}:{folder}/pairs/'],
                       input=listing, capture_output=True, text=True)
    if p.returncode:
        raise SystemExit(f'rsync of pairs failed: {p.stderr[-800:]}')
    header = f'# remote_selftest.py --run-id {a.run_id}: ' + ('all repo-tests pairs' if a.all else f'one pair per task, seed {a.seed}')
    remote(f'umask 077; printf %s {shlex.quote(header + chr(10) + listing)} > {shlex.quote(folder)}/sample.txt; '
           f'chmod -R go-rwx {shlex.quote(folder)}')
    inner = (f'umask 077; cd {shlex.quote(folder)} && MAINT_REPO_WORK={shlex.quote(work)} {shlex.quote(py)} -B graders/selftest.py '
             f'--cohort sample.txt --grader repo-tests --jobs {a.jobs} --out report.json > selftest.log 2>&1; '
             f'echo EXIT=$? >> selftest.log')
    remote(f'tmux new-session -d -s {shlex.quote(session)} {shlex.quote(inner)}')
    print(f'self-test started in tmux session {session}; waiting ...', flush=True)
    while remote(f'tmux has-session -t {shlex.quote(session)} 2>/dev/null && echo ALIVE || echo GONE', check=False).strip() == 'ALIVE':
        time.sleep(30)

    out_dir.mkdir(parents=True)
    for name in ('report.json', 'selftest.log', 'sample.txt'):     # one remote file per rsync call
        rsync(f'{tgt}:{folder}/{name}', f'{out_dir}/')
    try:
        report = json.loads((out_dir / 'report.json').read_text())
    except (OSError, ValueError) as e:
        raise SystemExit(f'the report did not arrive or is unreadable ({e}); the machine copy is kept: {folder}')
    tail = (out_dir / 'selftest.log').read_text().strip().splitlines()[-3:]
    print('\n'.join(tail))
    print(f'report: {out_dir.relative_to(REPO)}/report.json  ({report["total"]} checks, {report["mismatches"]} mismatches)')
    if a.keep:
        print(f'kept on the machine: {folder}')
    else:
        remote(f'rm -rf -- {shlex.quote(folder)}')
        print(f'deleted the machine copy {folder}')
    return 0 if report['mismatches'] == 0 and report['total'] > 0 else 1


if __name__ == '__main__':
    sys.exit(main())
