#!/usr/bin/env python3
"""One entry point for the whole experiment.

  Machine setup (once per GPU machine; see docs/SETUP.md):
  python3 run.py init-server  --name mybox --ssh mybox            probe a Linux GPU machine, write local/servers/mybox.json
  python3 run.py init-server  --name here                         ... or this machine (run directly on the GPU machine)
  python3 run.py setup-server --server mybox [--model NAME]       build the vLLM env (once, ~12 GB) and download + verify a model
  python3 run.py doctor       --server mybox [--model NAME]       check everything a run needs

  Models (models/<name>.json; the vLLM environment is model-independent, see docs/MODELS.md):
  python3 run.py models                                          list the model files
  python3 run.py add-model    --repo Org/Model [--name N] ...     pin a Hugging Face model: write models/N.json
  python3 run.py remove-model --server mybox --model NAME         delete a downloaded model from the machine

  Experiments (the experiment config says WHAT to run, --model WHICH model, the server profile WHERE):
  python3 run.py run      --config configs/main-tier-a.json --model NAME --server mybox --run-id tierA-001 [--detach]
  python3 run.py status   --run-id tierA-001
  python3 run.py fetch    --run-id tierA-001                      copy remote results back into runs/<id>/
  python3 run.py stop     --run-id tierA-001                      stop the remote run and its vLLM server
  python3 run.py stage    package|serve|generate|agent|grade|analyze ... run one stage by hand (arguments passed through)
  python3 run.py pairs validate                                  check pairs/ and cohorts/ after adding or dropping pairs
  python3 run.py repo-variants --server mybox --run-id rv-001 [--only ID,ID] [--jobs 6] [--detach] [--rules swe_bench [--rule R]] [--tasks-root DIR] [--llm-gen DIR]
                                                                 rule-based variants + 5 checks for the SWE-bench/FeatBench
                                                                 tasks (CPU only; swebench_featbench/README.md); then
  python3 run.py repo-variants --server mybox --run-id rv-001 --status | --fetch | --stop
  python3 run.py graders selftest                                check every grader against known answers

--server takes a profile name (local/servers/<name>.json) or a path; it can be left out when $MAINT_SERVER is set.
--model takes a model name (models/<name>.json); it can be left out when the config names a "model".
Profiles are private (ssh, hostnames, paths) and live in the git-ignored local/ folder; each run records only the
public settings in its bundle and keeps the private ones in runs/<id>/machine.json (git-ignored; docs/PRIVACY.md).
`run` packages locally (stage 1), then executes
stages 2-5 on the machine named in the server profile:
  - profile with "ssh": copy code + bundle with rsync, start `run.py execute` in a tmux session on the server,
    follow its status, and copy the run directory back when it finishes (or later with `fetch`);
  - profile without "ssh": execute on this machine (with --detach: in a tmux session, so closing the terminal
    does not stop it).
Re-running the same command with the same run ID resumes: saved answers and grades are kept.
Standard library only; needs Python 3.12+ (graders require it).
"""
import argparse, json, os, shlex, shutil, subprocess, sys, time
from pathlib import Path

REPO = Path(__file__).resolve().parent
RUNS = REPO / 'runs'
STAGES = REPO / 'stages'
SERVERS = REPO / 'local/servers'            # private profiles (git-ignored)
EXAMPLES = REPO / 'configs/servers'          # shared templates only
sys.path.insert(0, str(STAGES))
sys.path.insert(0, str(STAGES / 'setup'))
from stagelib import load_config  # noqa: E402
import models  # noqa: E402
CODE_EXCLUDES = ['runs/', 'pairs/', 'docs/', 'construction/', 'local/', '.git/', '__pycache__/', '*.pyc', '.DS_Store',
                 '.venv/', 'swebench_featbench/variants_llm/work/', 'swebench_featbench/variants_runs/',
                 # swebench_featbench/pipeline/run.py runs this file in a combined tree where these three are links;
                 # "runs/" only matches directories, so without these rsync --delete would replace the server's runs/.
                 '/runs', '/local', '/swebench_featbench/variants_runs']
REPO_VARIANT_RUNS = REPO / 'swebench_featbench/variants_runs'   # fetched results of `repo-variants`


def sh(argv, **kw):
    print('+', ' '.join(shlex.quote(str(x)) for x in argv), flush=True)
    return subprocess.run([str(x) for x in argv], **kw)


def stage(name, *args, check=True):
    r = sh([sys.executable, '-B', STAGES / f'{name}.py', *args])
    if check and r.returncode:
        raise SystemExit(f'stage {name} failed (exit {r.returncode})')
    return r.returncode


def load_json(p):
    return json.loads(Path(p).read_text())


def server_path(args):
    """The server profile for a new run: --server, else $MAINT_SERVER, else the config's optional "server_profile"."""
    p = getattr(args, 'server', None) or os.environ.get('MAINT_SERVER')
    if not p and getattr(args, 'config', None):
        p = load_json(args.config).get('server_profile')
    if not p:
        have = ', '.join(sorted(x.stem for x in SERVERS.glob('*.json'))) or 'none yet'
        raise SystemExit(f'which machine? Pass --server <name> (local/servers/<name>.json) or set MAINT_SERVER '
                         f'(your profiles: {have}; create one with `run.py init-server`)')
    p = Path(p)
    if not p.suffix and not p.exists() and len(p.parts) == 1:
        p = SERVERS / f'{p}.json'
    p = p if p.is_absolute() or p.exists() else REPO / p
    if not p.exists():
        raise SystemExit(f'server profile {p} not found (create it with `run.py init-server --name {p.stem} ...`)')
    return p


def profile_of(args):
    if getattr(args, 'server', None) or getattr(args, 'config', None) or not getattr(args, 'run_id', None):
        return load_json(server_path(args))
    run_dir = RUNS / args.run_id
    if not (run_dir / 'machine.json').exists():
        raise SystemExit(f'{run_dir}/machine.json (private machine settings) is missing: this run was packaged on another '
                         'computer. Pass --server <your profile> to reach the machine.')
    return load_config(run_dir)['server']


# ------------------------------------------------------------------ ssh / rsync

def ssh_base(prof):
    """ssh argv and target. MAINT_SSH_OPTIONS / MAINT_SSH_TARGET override the profile for one user's setup."""
    s = prof['ssh']
    target = os.environ.get('MAINT_SSH_TARGET') or s['target']
    return ['ssh', *s.get('options', []), *shlex.split(os.environ.get('MAINT_SSH_OPTIONS', ''))], target


def target(prof):
    return ssh_base(prof)[1]


def remote(prof, command, check=True, capture=False):
    base, target = ssh_base(prof)
    r = subprocess.run([*base, target, command], text=True, capture_output=capture)
    if check and r.returncode:
        raise SystemExit(f'remote command failed ({r.returncode}): {command}\n{r.stderr if capture else ""}')
    return r


def rsync(prof, src, dst, delete=False, excludes=()):
    base, _ = ssh_base(prof)
    argv = ['rsync', '-a', '--partial', '-e', ' '.join(shlex.quote(x) for x in base)]
    argv += ['--delete'] * delete + [f'--exclude={e}' for e in excludes] + [src, dst]
    r = sh(argv)
    if r.returncode:
        raise SystemExit('rsync failed')


def rpath(prof, *parts):
    return '/'.join([prof['remote_root'].rstrip('/'), *parts])


# ------------------------------------------------------------------ commands

def cmd_execute(args):
    """Stages 2-5 on the GPU machine (called by `run`, locally or inside the remote tmux session)."""
    run_dir = Path(args.run_dir)
    sys.path.insert(0, str(STAGES))
    from stagelib import set_status
    set_status(run_dir, 'pipeline', 'running')
    gen = 'agent' if json.loads((run_dir / 'bundle/config.json').read_text()).get('agent') else 'generate'
    try:
        if args.endpoint:
            stage(gen, '--run-dir', run_dir, '--endpoint', args.endpoint, '--model', args.endpoint_model or 'study-model')
        else:
            stage('serve', 'start', '--run-dir', run_dir)
            try:
                stage(gen, '--run-dir', run_dir)
            finally:
                stage('serve', 'stop', '--run-dir', run_dir, check=False)
        stage('grade', '--run-dir', run_dir)
        stage('analyze', '--run-dir', run_dir)
    except SystemExit as e:
        set_status(run_dir, 'pipeline', 'needs_attention', reason=str(e))
        raise
    set_status(run_dir, 'pipeline', 'complete')
    print(f'pipeline complete: {run_dir / "report/REPORT.md"}')


def cmd_run(args):
    run_dir = RUNS / args.run_id
    stage('package', '--config', args.config, '--server', server_path(args), '--run-dir', run_dir,
          *(['--model', args.model] if args.model else []))
    prof = load_config(run_dir)['server']
    if 'ssh' not in prof:
        if args.detach and not args.endpoint:
            session = 'maint-' + args.run_id
            (run_dir / 'logs').mkdir(parents=True, exist_ok=True)
            inner = (f'cd {shlex.quote(str(REPO))} && {shlex.quote(sys.executable)} -B run.py execute --run-dir '
                     f'{shlex.quote(str(run_dir))} >> {shlex.quote(str(run_dir / "logs/execute.log"))} 2>&1')
            if subprocess.run(['tmux', 'has-session', '-t', session], capture_output=True).returncode:
                sh(['tmux', 'new-session', '-d', '-s', session, inner])
            print(f'running in tmux session {session} on this machine (log: {run_dir / "logs/execute.log"}). '
                  f'Check with: python3 run.py status --run-id {args.run_id}')
            return
        return cmd_execute(argparse.Namespace(run_dir=str(run_dir), endpoint=args.endpoint, endpoint_model=args.endpoint_model))
    root = prof['remote_root']
    remote(prof, f'mkdir -p {shlex.quote(rpath(prof, "runs", args.run_id, "logs"))}')
    rsync(prof, f'{REPO}/', f'{target(prof)}:{root}/', delete=True, excludes=CODE_EXCLUDES)
    rsync(prof, f'{run_dir}/bundle', f'{target(prof)}:{rpath(prof, "runs", args.run_id)}/')
    rsync(prof, f'{run_dir}/machine.json', f'{target(prof)}:{rpath(prof, "runs", args.run_id)}/')
    session = 'maint-' + args.run_id
    py = prof.get('controller_python', 'python3')
    inner = (f'cd {shlex.quote(root)} && {shlex.quote(py)} -B run.py execute --run-dir runs/{shlex.quote(args.run_id)} '
             f'>> runs/{shlex.quote(args.run_id)}/logs/execute.log 2>&1')
    alive = remote(prof, f'tmux has-session -t {shlex.quote(session)} 2>/dev/null', check=False).returncode == 0
    if alive:
        print(f'run {args.run_id} is already executing on the server (tmux session {session}); following it')
    else:
        remote(prof, f'tmux new-session -d -s {shlex.quote(session)} {shlex.quote(inner)}')
        print(f'started on {target(prof)} in tmux session {session}')
    if args.detach:
        print(f'detached. Check with: python3 run.py status --run-id {args.run_id}; then: python3 run.py fetch --run-id {args.run_id}')
        return
    state = follow(prof, args.run_id, session)
    cmd_fetch(args)
    if state != 'complete':
        raise SystemExit(f'run {args.run_id} did not complete (pipeline: {state or "unknown"}); '
                         f'see runs/{args.run_id}/logs/execute.log. Re-run the same command to resume.')


def follow(prof, run_id, session):
    last = None
    while True:
        st = remote(prof, f'cat {shlex.quote(rpath(prof, "runs", run_id, "status.json"))} 2>/dev/null', check=False, capture=True).stdout
        alive = remote(prof, f'tmux has-session -t {shlex.quote(session)} 2>/dev/null', check=False).returncode == 0
        try:
            s = json.loads(st)
            line = ', '.join(f'{k}: {v["state"]}' for k, v in s['stages'].items())
        except ValueError:
            s, line = {}, 'starting'
        if line != last:
            print(time.strftime('%H:%M:%S'), line, flush=True)
            last = line
        pipe = s.get('stages', {}).get('pipeline', {}).get('state')
        if pipe in ('complete', 'needs_attention') or not alive:
            if pipe != 'complete':
                print('the remote run stopped before completing')
            return pipe
        time.sleep(30)


def cmd_status(args):
    prof = profile_of(args)
    if 'ssh' not in prof:
        p = RUNS / args.run_id / 'status.json'
        print(p.read_text() if p.exists() else 'no status yet')
        alive = subprocess.run(['tmux', 'has-session', '-t', f'maint-{args.run_id}'], capture_output=True).returncode == 0 \
            if shutil.which('tmux') else False
        print('tmux session:', 'running' if alive else 'not running')
        return
    print(remote(prof, f'cat {shlex.quote(rpath(prof, "runs", args.run_id, "status.json"))}', check=False, capture=True).stdout or 'no status yet')
    alive = remote(prof, f'tmux has-session -t maint-{shlex.quote(args.run_id)} 2>/dev/null', check=False).returncode == 0
    print('remote session:', 'running' if alive else 'not running')


def cmd_fetch(args):
    prof = profile_of(args)
    if 'ssh' not in prof:
        print('local run: nothing to fetch')
        return
    rsync(prof, f'{target(prof)}:{rpath(prof, "runs", args.run_id)}/', f'{RUNS / args.run_id}/', excludes=['bundle/', 'machine.json'])
    rep = RUNS / args.run_id / 'report/REPORT.md'
    print(f'fetched into {RUNS / args.run_id}' + (f'; report: {rep}' if rep.exists() else ''))


def cmd_stop(args):
    prof = profile_of(args)
    if 'ssh' not in prof:
        stage('serve', 'stop', '--run-dir', RUNS / args.run_id, check=False)
        return
    root = prof['remote_root']
    remote(prof, f'tmux kill-session -t maint-{shlex.quote(args.run_id)} 2>/dev/null; cd {shlex.quote(root)} && '
                 f'{shlex.quote(prof.get("controller_python", "python3"))} -B stages/serve.py stop --run-dir runs/{shlex.quote(args.run_id)}',
           check=False)


# ------------------------------------------------------------------ repository-task variants (CPU only)

def repo_variant_paths(prof, args):
    """Where the task environments, the LibCST environment and uv are on the machine. A profile may set
    "repo_work" and "libcst_env"; otherwise the task environments go next to the first model folder (local disk,
    ~0.3 GB per task) and the LibCST environment next to the vLLM environment."""
    from pathlib import PurePosixPath as P
    from stagelib import repo_work_dir
    root = P(prof['remote_root']) if 'remote_root' in prof else REPO
    work = args.work or repo_work_dir(prof)
    env = prof.get('libcst_env') or (str(P(prof['vllm_python']).parents[2] / 'libcst-1.8.6') if prof.get('vllm_python')
                                     else str(P(root).parent / 'maintainability-data/envs/libcst-1.8.6'))
    uv = (prof.get('setup') or {}).get('uv') or 'uv'
    return work, env, uv


def cmd_repo_variants(args):
    prof = load_json(server_path(args))
    session, rid = 'maint-' + args.run_id, args.run_id
    work, env, uv = repo_variant_paths(prof, args)
    driver = ['-B', 'swebench_featbench/variants/run_variants.py', '--work', work, '--uv', uv, '--libcst-env', env,
              '--jobs', str(args.jobs), *(['--only', args.only] if args.only else []), *(['--envs-only'] if args.envs_only else []),
              *(['--rules', args.rules] if args.rules else []), *[x for r in (args.rule or []) for x in ('--rule', r)],
              *(['--tasks-root', args.tasks_root] if args.tasks_root else [])]
    gen = Path(args.llm_gen).resolve() if getattr(args, 'llm_gen', None) else None
    if gen and not args.status and not args.fetch and not args.stop and not gen.is_dir():
        raise SystemExit(f'--llm-gen {gen}: no such folder (variants_llm/generate.py output)')
    if 'ssh' not in prof:
        if gen:
            driver += ['--llm-gen', str(gen)]   # this machine: results go straight to swebench_featbench/variants_runs/<id>/
        run_dir = REPO_VARIANT_RUNS / rid
        if args.status or args.fetch or args.stop:
            p = run_dir / 'status.json'
            print(p.read_text() if p.exists() else 'no status yet')
            return
        return sh([sys.executable, *driver[:2], '--run-dir', run_dir, *driver[2:]], cwd=REPO).returncode
    remote_run = rpath(prof, 'runs', rid)
    if args.status:
        print(remote(prof, f'cat {shlex.quote(remote_run)}/status.json', check=False, capture=True).stdout or 'no status yet')
        alive = remote(prof, f'tmux has-session -t {shlex.quote(session)} 2>/dev/null', check=False).returncode == 0
        print('remote session:', 'running' if alive else 'not running')
        return
    if args.fetch:
        return fetch_repo_variants(prof, rid)
    if args.stop:
        remote(prof, f'tmux kill-session -t {shlex.quote(session)} 2>/dev/null', check=False)
        print(f'stopped tmux session {session} (run it again with the same --run-id to resume)')
        return
    root = prof['remote_root']
    remote(prof, f'mkdir -p {shlex.quote(remote_run)}/logs {shlex.quote(rpath(prof, "construction"))}')
    rsync(prof, f'{REPO}/', f'{target(prof)}:{root}/', delete=True, excludes=CODE_EXCLUDES)
    rsync(prof, f'{REPO}/construction/variants', f'{target(prof)}:{rpath(prof, "construction")}/', delete=True,
          excludes=['.venv/', '__pycache__/', '*.pyc'])
    if gen:     # the model's answers (answer.txt, usage.json per task and property) go into the run folder
        rsync(prof, f'{gen}/', f'{target(prof)}:{remote_run}/gen/', delete=True,
              excludes=['prompt.txt', 'edits.json', 'variant.patch', 'request.json'])
        driver += ['--llm-gen', f'runs/{rid}/gen']
    py = prof.get('controller_python', 'python3')
    inner = (f'cd {shlex.quote(root)} && {shlex.quote(py)} {" ".join(shlex.quote(x) for x in driver[:2])} --run-dir '
             f'runs/{shlex.quote(rid)} {" ".join(shlex.quote(x) for x in driver[2:])} >> runs/{shlex.quote(rid)}/logs/run.log 2>&1')
    if remote(prof, f'tmux has-session -t {shlex.quote(session)} 2>/dev/null', check=False).returncode == 0:
        print(f'{rid} is already running on the server (tmux session {session}); following it')
    else:
        remote(prof, f'tmux new-session -d -s {shlex.quote(session)} {shlex.quote(inner)}')
        print(f'started on {target(prof)} in tmux session {session}: task environments in {work}, LibCST in {env}')
    if args.detach:
        print(f'detached. Check with: python3 run.py repo-variants --server {args.server or "<name>"} --run-id {rid} --status '
              '(then --fetch)')
        return
    state = follow(prof, rid, session)
    fetch_repo_variants(prof, rid)
    if state != 'complete':
        raise SystemExit(f'{rid} did not complete ({state or "unknown"}); the reason is in status.json. '
                         'Re-run the same command to resume.')


def fetch_repo_variants(prof, rid):
    """Copy results back, without logs (they hold machine paths) and without the per-task test logs."""
    dst = REPO_VARIANT_RUNS / rid
    dst.mkdir(parents=True, exist_ok=True)
    rsync(prof, f'{target(prof)}:{rpath(prof, "runs", rid)}/', f'{dst}/', excludes=['logs/', 'tests.log', 'gen/'])
    print(f'fetched into {dst}; summary: {dst / "variants/summary.json"}. Run `python3 tools/check_private.py` before committing.')


DOCTOR_SCRIPT = r'''
import json, os, shutil, subprocess, sys
p = json.loads(sys.argv[1]); out = []
def check(name, ok, info=''): out.append((name, bool(ok), info))
check('python >= 3.12 (controller)', sys.version_info >= (3, 12), sys.version.split()[0])
g = p.get('grading', {})
gp = g.get('python', 'python3')
v = subprocess.run([gp, '-c', 'import sys;print(sys.version_info>=(3,12), sys.version.split()[0])'], capture_output=True, text=True)
check('grading python >= 3.12', v.stdout.startswith('True'), (gp + ' ' + v.stdout.strip()).strip())
if g.get('sandbox') == 'bwrap':
    bw = shutil.which('bwrap') and subprocess.run(['bwrap', '--unshare-all', '--die-with-parent', '--ro-bind', '/', '/', '--proc', '/proc',
                                                   '--dev', '/dev', 'true'], capture_output=True, text=True)
    check('bwrap sandbox works', bw and bw.returncode == 0, 'not installed' if bw is None else (bw.stderr.strip()[-200:] if bw else 'not installed'))
else:
    check('grading sandbox', True, 'NONE - only for trusted answers')
jv = subprocess.run(['javac', '-version'], capture_output=True, text=True) if shutil.which('javac') else None
check('javac (Java graders)', jv and jv.returncode == 0, (jv.stdout + jv.stderr).strip() if jv else 'not found')
m = json.loads(sys.argv[2])
if 'vllm_python' in p:
    vp = subprocess.run([p['vllm_python'], '-c', 'import importlib.metadata as m; print(m.version("vllm"))'], capture_output=True, text=True) \
        if os.path.exists(p['vllm_python']) else None
    v = vp.stdout.strip() if vp and vp.returncode == 0 else None
    check('vLLM environment', v == m['vllm_version'], p['vllm_python'] + (' (vllm ' + v + ', expected ' + m['vllm_version'] + ')' if v
          else ' - missing: run.py setup-server'))
    if m.get('dir'):
        where = [d for d in p.get('model_dirs', []) if os.path.isfile(os.path.join(os.path.expanduser(d), m['dir'], 'config.json'))]
        check('model ' + m['name'], where, (os.path.join(where[0], m['dir']) if where else 'not downloaded: run.py setup-server --model ' + m['name']))
    try:
        r = subprocess.run(['nvidia-smi', '--query-gpu=index,name,memory.total,memory.free', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=20)
        rows = [[x.strip() for x in l.split(',')] for l in r.stdout.strip().splitlines()]
        dev = p.get('env', {}).get('CUDA_VISIBLE_DEVICES')
        if dev is not None:
            rows = [x for x in rows if x[0] == str(dev).split(',')[0]]
        total, free = int(rows[0][2]), int(rows[0][3])
        info = f'GPU {rows[0][0]} {rows[0][1]}: {free} of {total} MiB free'
        if m.get('budget'):
            check('GPU large enough for ' + m['name'], m['budget'] <= 0.95 * total, f'model needs {m["budget"]} MiB, GPU has {total}')
            check('GPU free memory', free >= m['budget'] + 1024, info + f' (need {m["budget"] + 1024}; if busy: wait or use another GPU)')
        else:
            check('GPU', True, info)
    except Exception as e:
        check('GPU (nvidia-smi)', False, str(e))
root = p.get('remote_root') or '.'
os.makedirs(root, exist_ok=True)
check('free disk >= 10 GB', shutil.disk_usage(root).free > 10e9, f'{shutil.disk_usage(root).free / 1e9:.0f} GB at {root}')
for tool in ['tmux', 'rsync']:
    if 'remote_root' in p: check(tool, shutil.which(tool))
print(json.dumps(out))
'''


def model_info(name):
    """What doctor/setup need to know about a model on the remote side (JSON-serializable)."""
    import server_profile as sp
    info = dict(vllm_version=sp.VLLM_VERSION)
    if name:
        spec = models.load(name)
        info.update(name=spec['name'], dir=models.dir_name(spec), budget=spec['serve']['gpu_memory_mib'], gb=round(spec['bytes'] / 1e9, 1))
    return info


def model_arg(args):
    if getattr(args, 'model', None):
        return args.model
    if getattr(args, 'config', None):
        m = load_json(args.config).get('model')
        return m if isinstance(m, str) else None
    return None


def cmd_doctor(args):
    prof = profile_of(args)
    minfo = json.dumps(model_info(model_arg(args)))
    print(f'local: python {sys.version.split()[0]}', '(ok)' if sys.version_info >= (3, 12) else '(NEED >= 3.12)')
    if 'ssh' in prof:
        for tool in ['ssh', 'rsync']:
            print(f'local: {tool}', 'ok' if subprocess.run(['which', tool], capture_output=True).returncode == 0 else 'MISSING')
        py = prof.get('controller_python', 'python3')
        r = remote(prof, f'{shlex.quote(py)} -c {shlex.quote(DOCTOR_SCRIPT)} {shlex.quote(json.dumps(prof))} {shlex.quote(minfo)}',
                   check=False, capture=True)
        where = f'remote {target(prof)}'
    else:
        r = subprocess.run([sys.executable, '-c', DOCTOR_SCRIPT, json.dumps(prof), minfo], capture_output=True, text=True)
        where = 'this machine'
    if r.returncode:
        raise SystemExit(f'doctor could not run on {where}:\n{r.stderr}')
    bad = 0
    for name, ok, info in json.loads(r.stdout):
        print(f'{where}: {"ok  " if ok else "FAIL"} {name}  {info}')
        bad += not ok
    print('doctor: all checks passed' if not bad else f'doctor: {bad} check(s) failed')
    sys.exit(1 if bad else 0)


# ------------------------------------------------------------------ machine setup

def ssh_prof(ssh, options):
    return {'ssh': {'target': ssh, 'options': options}}


def cmd_init_server(args):
    """Probe a Linux GPU machine (over ssh, or this machine) and write local/servers/<name>.json (private, git-ignored)."""
    sys.path.insert(0, str(STAGES / 'setup'))
    import server_profile as sp
    out = SERVERS / f'{args.name}.json'
    if out.exists() and not args.force:
        raise SystemExit(f'{out.relative_to(REPO)} exists; pass --force to overwrite it')
    paths = sp.default_paths(model_dirs=args.models_dir, data_dir=args.data_dir, code_dir=args.code_dir)
    if args.vllm_python:
        paths['vllm_python'] = args.vllm_python
    want = json.dumps(dict(paths, port=args.port or sp.DEFAULT_PORT))
    ssh = None
    if args.ssh:
        ssh = ssh_prof(args.ssh, args.ssh_option or [])['ssh']
        r = remote({'ssh': ssh}, f'python3 -c {shlex.quote(sp.PROBE_SCRIPT)} {shlex.quote(want)}', check=False, capture=True)
    else:
        r = subprocess.run(['python3', '-c', sp.PROBE_SCRIPT, want], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f'could not probe {"" if not ssh else ssh["target"]} (needs ssh access and python3):\n{r.stderr[-2000:]}')
    probe = json.loads(r.stdout)
    prof, findings = sp.build_profile(args.name, probe, ssh=ssh, gpu=args.gpu, port=args.port, model_dirs_given=bool(args.models_dir))
    print(f'machine: {probe["hostname"]}' + (f' (via ssh {args.ssh})' if args.ssh else ' (this machine)'))
    mark = dict(ok='ok  ', warn='WARN', fail='FAIL', todo='TODO')
    for level, msg in findings:
        print(f'  {mark[level]} {msg}')
    SERVERS.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(prof, indent=1) + '\n')
    print(f'\nwrote {out.relative_to(REPO)} (private: git-ignored; runs record only its public settings)')
    rel = args.name
    if any(l == 'fail' for l, _ in findings):
        print('Fix the FAIL items on the machine (or edit the profile), then check again with:\n'
              f'  python3 run.py doctor --server {rel}')
    elif any(l == 'todo' for l, _ in findings):
        print(f'Next: python3 run.py setup-server --server {rel} --model <name>   (builds the vLLM env once, ~12 GB, and '
              f'downloads the model; names: python3 run.py models)')
    else:
        print(f'Next: python3 run.py setup-server --server {rel} --model <name>   (downloads the model if needed), then '
              f'python3 run.py doctor --server {rel} --model <name>')


def setup_script(prof, py312, minfo, model_file=None, remove=False):
    """Shell commands run on the GPU machine (idempotent):
      - create the vLLM environment at the profile's vllm_python unless it exists (CPython 3.12: py312 if given,
        else python3.12 on PATH, else one installed by uv next to the env);
      - with a model: find it in the profile's model_dirs and verify it, or download it into the first model_dir
        and verify it (remove=True: delete it instead).
    Everything is created private (umask 077). Download caches (uv, Hugging Face) go to temporary folders that are
    removed at the end, so nothing large is left behind."""
    env_dir = Path(prof['vllm_python']).parent.parent
    envs_root = env_dir.parent
    tmp_env = envs_root / '.setup-cache'
    q = lambda p: shlex.quote(str(p))
    find_py = (f'PY312={q(py312)}' if py312 else
               'PY312=$(command -v python3.12 || true); '
               'if [ -z "$PY312" ]; then [ -n "$UV" ] || { echo "need CPython 3.12 or uv on this machine"; exit 1; }; '
               '"$UV" python install 3.12 && PY312=$("$UV" python find --no-project 3.12); fi; echo "using $PY312"')
    dirs = ' '.join(q(d) for d in prof.get('model_dirs', []))
    lines = ['set -e', 'umask 077',
             'UV=$(command -v uv || ls "$HOME/.local/bin/uv" "$HOME/.cargo/bin/uv" 2>/dev/null | head -n 1 || true); export UV']
    if remove:
        rel = minfo['dir']
        lines += [f'FOUND=0; for d in {dirs}; do P="$d/{rel}"; if [ -d "$P" ]; then '
                  f'if pgrep -u "$(id -u)" -f -- "$P" >/dev/null; then echo "model in use by a running vLLM: $P"; exit 1; fi; '
                  f'rm -rf -- "$P"; rmdir -- "$(dirname "$P")" 2>/dev/null || true; echo "removed $P"; FOUND=1; fi; done',
                  f'{{ [ "$FOUND" = 1 ] || echo "model {minfo["name"]} was not downloaded on this machine"; }}', 'echo SETUP-OK']
        return ' && '.join(lines)
    lines += [
        f'mkdir -p {q(envs_root)}',
        f'export PIP_NO_CACHE_DIR=1 UV_CACHE_DIR={q(tmp_env / "uv")} UV_PYTHON_INSTALL_DIR={q(envs_root / ".uv-python")} '
        'HF_HUB_DISABLE_TELEMETRY=1',
        f'if [ -x {q(prof["vllm_python"])} ]; then echo "vLLM env exists: {env_dir}"; '
        f'else {find_py}; bash stages/setup/setup_env.sh "$PY312" {q(env_dir)}; fi',
        f'rm -rf {q(tmp_env)}',
        f'{q(prof["vllm_python"])} -c "import vllm, torch; print(\'vllm\', vllm.__version__, \'| torch\', torch.__version__, \'| CUDA:\', torch.cuda.is_available())"']
    if model_file:
        first = prof['model_dirs'][0]
        rel = minfo['dir']
        lines += [
            f'DEST=""; for d in {dirs}; do if [ -f "$d/{rel}/config.json" ]; then DEST="$d/{rel}"; break; fi; done',
            f'if [ -n "$DEST" ]; then V=--verify-only; echo "model found: $DEST (verifying)"; else V=; DEST={q(first)}/{rel}; '
            f'mkdir -p "$DEST"; echo "downloading {minfo["name"]} ({minfo["gb"]} GB) to $DEST"; fi',
            f'HF_HOME={q(first)}/.setup-cache/hf {q(prof["vllm_python"])} stages/setup/fetch_model.py --spec {q(model_file)} --dest "$DEST" $V',
            f'rm -rf {q(first)}/.setup-cache']
    return ' && '.join(lines + ['echo SETUP-OK'])


def run_setup(args, prof, script, what):
    if 'ssh' not in prof:
        r = subprocess.run(['bash', '-c', script], cwd=REPO)
        if r.returncode:
            raise SystemExit(f'{what} failed (exit {r.returncode})')
        return
    root = prof['remote_root']
    remote(prof, f'mkdir -p {shlex.quote(root)}')
    rsync(prof, f'{REPO}/', f'{target(prof)}:{root}/', delete=True, excludes=CODE_EXCLUDES)
    session, log = 'maint-setup', f'{root}/setup.log'
    if remote(prof, f'tmux has-session -t {session} 2>/dev/null', check=False).returncode:
        inner = f'cd {shlex.quote(root)} && ( {script} ) > {shlex.quote(log)} 2>&1'
        remote(prof, f'tmux new-session -d -s {session} {shlex.quote(inner)}')
        print(f'{what} started on {target(prof)} (tmux session {session}, log {log}); this can take 5-30 minutes')
    else:
        print(f'setup already running on {target(prof)} (tmux session {session}); following it')
    last = ''
    while remote(prof, f'tmux has-session -t {session} 2>/dev/null', check=False).returncode == 0:
        line = remote(prof, f'tail -n 1 {shlex.quote(log)} 2>/dev/null', check=False, capture=True).stdout.strip()
        if line and line != last:
            print(time.strftime('%H:%M:%S'), line[:160], flush=True)
            last = line
        time.sleep(20)
    tail = remote(prof, f'tail -n 25 {shlex.quote(log)}', check=False, capture=True).stdout
    print(tail)
    if 'SETUP-OK' not in tail:
        raise SystemExit(f'{what} did not finish; see {log} on the server')


def cmd_setup_server(args):
    """Build the model-independent vLLM environment (once) and download + verify a model on the profile's machine."""
    prof = profile_of(args)
    if 'vllm_python' not in prof:
        raise SystemExit('this profile has no vLLM settings ("vllm_python", "model_dirs"); regenerate it with run.py init-server')
    py312 = args.python312 or prof.get('setup', {}).get('python312')
    minfo = model_info(args.model)
    model_file = f'models/{minfo["name"]}.json' if args.model else None
    run_setup(args, prof, setup_script(prof, py312, minfo, model_file), 'setup')
    name = args.server or os.environ.get('MAINT_SERVER')
    print(f'setup complete. Next: python3 run.py doctor --server {name}' + (f' --model {args.model}' if args.model else
          '   (then download a model: python3 run.py setup-server --server ' + str(name) + ' --model <name>)'))


def cmd_remove_model(args):
    """Delete a downloaded model snapshot from the machine (only <model_dir>/<Repo>/<revision>; the model file stays)."""
    prof = profile_of(args)
    minfo = model_info(args.model)
    if not args.yes:
        if not sys.stdin.isatty() or input(f'delete {minfo["dir"]} ({minfo["gb"]} GB) from {prof.get("model_dirs")} '
                                           f'on {prof.get("ssh", {}).get("target", "this machine")}? [y/N] ').strip().lower() != 'y':
            raise SystemExit('not deleted (pass --yes to skip this question)')
    run_setup(args, prof, setup_script(prof, None, minfo, remove=True), 'remove-model')


def cmd_models(args):
    for n in models.names():
        m = models.load(n)
        rec = m.get('recommended', {})
        print(f'{n:34s} {m["repository"]}@{m["revision"][:10]}  {m["bytes"] / 1e9:5.1f} GB  needs {m["serve"]["gpu_memory_mib"]:>6} MiB GPU  '
              f'context {m["serve"]["max_model_len"]}' + (f'  recommended: T={rec["decoding"]["temperature"]}, '
                                                         f'max_output_tokens={rec.get("max_output_tokens")}' if 'decoding' in rec else ''))


def cmd_add_model(args):
    """Pin a Hugging Face model: resolve the revision, record every file's size and sha256 -> models/<name>.json."""
    name = args.name or args.repo.split('/')[-1].lower()
    serve = {}
    if args.max_model_len:
        serve['max_model_len'] = args.max_model_len
    if args.gpu_memory_gib:
        serve['gpu_memory_mib'] = int(args.gpu_memory_gib * 1024)
    serve['vllm_args'] = list(args.vllm_arg or []) + (['--reasoning-parser', args.reasoning_parser] if args.reasoning_parser else [])
    print(f'asking {models.HF} for {args.repo}@{args.revision} ...')
    spec = models.build_spec(args.repo, args.revision, token=os.environ.get('HF_TOKEN'), serve=serve, exclude=args.exclude or ())
    out = models.write(spec, name, force=args.force)
    print(f'\nwrote {out.relative_to(REPO)}: {len(spec["files"])} files, {spec["bytes"] / 1e9:.1f} GB, commit {spec["revision"]}')
    print(f'GPU memory budget {spec["serve"]["gpu_memory_mib"]} MiB, context {spec["serve"]["max_model_len"]}, vLLM args {spec["serve"]["vllm_args"]}')
    print('Check the model card and edit the file if needed: "serve" (context length, memory budget, reasoning parser),\n'
          '"request" (e.g. reasoning_effort) and "recommended" (sampling settings, output budget). See docs/MODELS.md.\n'
          f'Then: python3 run.py setup-server --server <profile> --model {name}')


def cmd_pairs_validate(args):
    problems, n_tasks = [], 0
    pairs = sorted(p for p in (REPO / 'pairs').iterdir() if p.is_dir())
    ids = {p.name for p in pairs}
    for p in pairs:
        if not (p / 'pair.json').exists():
            problems.append(f'{p.name}: missing pair.json')
            continue
        pj = load_json(p / 'pair.json')
        if pj['pair_id'] != p.name:
            problems.append(f'{p.name}: pair.json pair_id is {pj["pair_id"]}')
        for v in ('v0', 'v1'):
            if not (p / pj['record']['variant_paths'][v]).exists():
                problems.append(f'{p.name}: missing {pj["record"]["variant_paths"][v]}')
        for k in ('dataset', 'tier', 'tasks'):
            if k not in pj:
                problems.append(f'{p.name}: pair.json lacks "{k}"')
        for tdir in sorted(x for x in (p / 'tasks').iterdir() if x.is_dir()):   # skip .DS_Store and other files
            n_tasks += 1
            if not (tdir / 'task.json').exists():
                problems.append(f'{tdir}: missing task.json')
                continue
            t = load_json(tdir / 'task.json')
            for f in ('prompt.v0.txt', 'prompt.v1.txt', 'grading/spec.json'):
                if not (tdir / f).exists():
                    problems.append(f'{tdir.relative_to(REPO)}: missing {f}')
            if not (REPO / 'graders' / t['grader'] / 'adapter.py').exists():
                problems.append(f'{tdir.relative_to(REPO)}: unknown grader {t["grader"]}')

            def walk(o):
                if isinstance(o, dict):
                    for x in o.values():
                        yield from walk(x)
                elif isinstance(o, list):
                    for x in o:
                        yield from walk(x)
                elif isinstance(o, str) and (o.startswith('grading/') or o.startswith(('prompt.', 'context.', 'contract.'))):
                    yield o
            for rel in set(walk(t['record'])) | set(walk(load_json(tdir / 'grading/spec.json'))):
                if not (tdir / rel).exists():
                    problems.append(f'{tdir.relative_to(REPO)}: referenced file {rel} is missing')
    for c in sorted((REPO / 'cohorts').glob('*.txt')):
        for line in c.read_text().splitlines():
            if line.strip() and not line.startswith('#') and line.strip() not in ids:
                problems.append(f'cohorts/{c.name}: unknown pair {line.strip()}')
    for p in problems[:50]:
        print('PROBLEM', p)
    print(f'pairs validate: {len(pairs)} pairs, {n_tasks} tasks, {len(problems)} problem(s)')
    sys.exit(1 if problems else 0)


def main():
    if sys.version_info < (3, 12):
        raise SystemExit(f'Python 3.12+ required (this is {sys.version.split()[0]})')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('doctor'); p.add_argument('--server'); p.add_argument('--config'); p.add_argument('--run-id'); p.add_argument('--model')
    p = sub.add_parser('init-server', help='probe a Linux GPU machine and write local/servers/<name>.json')
    p.add_argument('--name', required=True, help='profile name (file local/servers/<name>.json, private)')
    p.add_argument('--ssh', help='ssh host or alias of the GPU machine; leave out to describe this machine')
    p.add_argument('--ssh-option', action='append', help='extra ssh option, e.g. --ssh-option=-J --ssh-option=gateway (repeatable)')
    p.add_argument('--code-dir', default='$HOME/maintainability-repro', help='where the code is copied on a remote machine')
    p.add_argument('--data-dir', default='$HOME/maintainability-data', help='where the vLLM env goes (and models, if no /scratch)')
    p.add_argument('--vllm-python', help='an existing env python with the locked vLLM (default: <data-dir>/envs/vllm-<version>/bin/python)')
    p.add_argument('--models-dir', action='append', help='where models are looked for; the first is where downloads go (repeatable; '
                   'default: /scratch/$USER/maintainability-models if /scratch exists, then <data-dir>/models)')
    p.add_argument('--gpu', type=int, help='GPU index (default: the one with the most free memory now)')
    p.add_argument('--port', type=int, help='vLLM port (default: first free port from 18082)')
    p.add_argument('--force', action='store_true', help='overwrite an existing profile')
    p = sub.add_parser('setup-server'); p.add_argument('--server'); p.add_argument('--python312', help='CPython 3.12 on the machine')
    p.add_argument('--model', help='also download + verify this model (models/<name>.json)')
    p = sub.add_parser('remove-model'); p.add_argument('--server'); p.add_argument('--model', required=True); p.add_argument('--yes', action='store_true')
    sub.add_parser('models', help='list models/*.json')
    p = sub.add_parser('add-model', help='pin a Hugging Face model into models/<name>.json')
    p.add_argument('--repo', required=True, help='Hugging Face repository, e.g. Qwen/Qwen3.8-27B-FP8')
    p.add_argument('--revision', default='main', help='branch, tag or commit (recorded as the commit sha)')
    p.add_argument('--name', help='model name (default: the repository name in lower case)')
    p.add_argument('--max-model-len', type=int, help='context length (default 32768)')
    p.add_argument('--gpu-memory-gib', type=float, help='GPU memory budget for vLLM (default: weights x 1.3 + 4 GiB)')
    p.add_argument('--reasoning-parser', help='vLLM reasoning parser for thinking models, e.g. qwen3')
    p.add_argument('--vllm-arg', action='append', help='extra vLLM argument (repeatable), e.g. --vllm-arg=--language-model-only')
    p.add_argument('--exclude', action='append', help='file pattern to leave out, e.g. "original/*" (repeatable)')
    p.add_argument('--force', action='store_true')
    p = sub.add_parser('run'); p.add_argument('--config', required=True); p.add_argument('--run-id', required=True)
    p.add_argument('--model', help='models/<name>.json (default: the config\'s "model")')
    p.add_argument('--server'); p.add_argument('--detach', action='store_true')
    p.add_argument('--endpoint', help='use an already running OpenAI-compatible server instead of starting vLLM')
    p.add_argument('--endpoint-model', help='model name at --endpoint')
    p = sub.add_parser('execute'); p.add_argument('--run-dir', required=True); p.add_argument('--endpoint'); p.add_argument('--endpoint-model')
    for name in ('status', 'fetch', 'stop'):
        p = sub.add_parser(name); p.add_argument('--run-id', required=True)
    p = sub.add_parser('repo-variants', help='rule-based variants + checks for the SWE-bench/FeatBench tasks (CPU only)')
    p.add_argument('--server'); p.add_argument('--run-id', required=True)
    p.add_argument('--only', help='comma-separated instance IDs (default: all 50 tasks)')
    p.add_argument('--jobs', type=int, default=6, help='tasks at a time (default 6)')
    p.add_argument('--work', help='task environments on the machine (default: the profile\'s "repo_work", else next to the models)')
    p.add_argument('--detach', action='store_true')
    p.add_argument('--envs-only', action='store_true', help='only build the task environments (needed for grading repo-* pairs)')
    p.add_argument('--rules', choices=['swe_bench'], help='swe_bench: the rules of swebench_featbench/swe_bench/rules.py '
                   '(naming, control_flow_extended, decomposition, duplication); default: the original four')
    p.add_argument('--rule', action='append', help='with --rules: only this rule (repeatable)')
    p.add_argument('--llm-gen', help='check model-made variants: a variants_llm/generate.py output folder (uploaded)')
    p.add_argument('--tasks-root', help='task list folder (with index.json), relative to the repository; default '
                   'swebench_featbench/tasks (the 50 selected tasks); swebench_featbench/swe_bench/tasks = full SWE-bench')
    g = p.add_mutually_exclusive_group()
    g.add_argument('--status', action='store_true'); g.add_argument('--fetch', action='store_true'); g.add_argument('--stop', action='store_true')
    p = sub.add_parser('stage'); p.add_argument('name', choices=['package', 'serve', 'generate', 'agent', 'grade', 'analyze'])
    p.add_argument('rest', nargs=argparse.REMAINDER)
    p = sub.add_parser('pairs'); p.add_argument('action', choices=['validate'])
    p = sub.add_parser('graders'); p.add_argument('action', choices=['selftest']); p.add_argument('rest', nargs=argparse.REMAINDER)
    a = ap.parse_args()
    if a.cmd in ('run', 'repo-variants') and not a.run_id.replace('-', '').replace('_', '').replace('.', '').isalnum():
        raise SystemExit('run IDs may contain only letters, digits, "-", "_" and "."')
    if a.cmd == 'stage':
        sys.exit(stage(a.name, *a.rest, check=False))
    if a.cmd == 'graders':
        sys.exit(sh([sys.executable, '-B', REPO / 'graders/selftest.py', *a.rest]).returncode)
    if a.cmd == 'pairs':
        return cmd_pairs_validate(a)
    if a.cmd == 'init-server' and not a.name.replace('-', '').replace('_', '').replace('.', '').isalnum():
        raise SystemExit('profile names may contain only letters, digits, "-", "_" and "."')
    dict(doctor=cmd_doctor, run=cmd_run, execute=cmd_execute, status=cmd_status, fetch=cmd_fetch, stop=cmd_stop, models=cmd_models,
         **{'init-server': cmd_init_server, 'setup-server': cmd_setup_server, 'remove-model': cmd_remove_model,
            'add-model': cmd_add_model, 'repo-variants': cmd_repo_variants})[a.cmd](a)


if __name__ == '__main__':
    main()
