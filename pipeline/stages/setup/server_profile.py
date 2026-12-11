"""Create a server profile (local/servers/<name>.json, private and git-ignored) by probing a Linux GPU machine.

Called by `run.py init-server` (the CLI lives there); kept separate so it can be tested without a machine.

A server profile describes ONE machine and nothing about the model: how to reach it, where the code, the vLLM
environment and the model folders are, which GPU to use, and how grading is sandboxed. Experiment configs never
name a machine; the profile is chosen per run with `run.py run --server <name>` (or $MAINT_SERVER), and the model
with the config's "model" or `--model` (models/<name>.json; see stages/setup/models.py). Each run's bundle records
the profile's public settings (GPU type, sandbox: stagelib.PUBLIC_SERVER_KEYS) and the model file; the private
settings (ssh, hostname, paths) stay in the git-ignored runs/<id>/machine.json.

Settings that must not differ between machines live outside the profile:
  - the vLLM stack: one model-independent environment built from requirements.lock (VLLM_VERSION);
  - per model (models/<name>.json): snapshot hashes, launch arguments, context length, and the vLLM memory budget
    (serve.gpu_memory_mib, the same absolute amount on every GPU, so KV cache and batching match across machines).
"""
import json, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
VLLM_VERSION = re.search(r'^vllm==(\S+)', (HERE / 'requirements.in').read_text(), re.M).group(1)
MIN_CUDA = (13, 0)                 # the locked PyTorch 2.14 wheels are built for CUDA 13.0 (NVIDIA driver >= 580)
DEFAULT_PORT = 18082
DEFAULT_ENV = {'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1', 'VLLM_NO_USAGE_STATS': '1',
               'VLLM_WORKER_MULTIPROC_METHOD': 'spawn', 'HF_HUB_DISABLE_TELEMETRY': '1', 'DO_NOT_TRACK': '1',
               'OMP_NUM_THREADS': '4', 'TOKENIZERS_PARALLELISM': 'false'}

# Runs on the target machine with any python3 >= 3.6 (standard library only). argv[1] = JSON of paths to check.
PROBE_SCRIPT = r'''
import json, os, platform, re, shutil, socket, subprocess, sys
want = json.loads(sys.argv[1])
home = os.path.expanduser('~')
def ex(p): return os.path.expanduser(p.replace('$HOME', home)) if p else p
def run(argv, timeout=60):
    try:
        r = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=timeout)
        return r.returncode, r.stdout, r.stderr
    except Exception as e:
        return None, '', str(e)
out = dict(system=platform.system(), machine=platform.machine(), hostname=socket.gethostname(), home=home,
           user=os.environ.get('USER', ''), bwrap_works=False, bwrap_error='', cuda_driver_supports=None, vllm_python_info='')
try:
    out['os'] = dict(l.split('=', 1) for l in open('/etc/os-release').read().splitlines() if '=' in l).get('PRETTY_NAME', '').strip('"')
except Exception:
    out['os'] = ''
pys = []
for name in ['python3', 'python3.14', 'python3.13', 'python3.12']:
    p = shutil.which(name)
    if p:
        c, o, _ = run([p, '-c', 'import sys; print("%d.%d.%d" % sys.version_info[:3])'])
        if c == 0:
            pys.append(dict(name=name, path=p, version=o.strip()))
out['pythons'] = pys
out['tools'] = {t: bool(shutil.which(t)) for t in ['tmux', 'rsync', 'bwrap', 'javac', 'java', 'nvidia-smi', 'uv', 'conda']}
uv = shutil.which('uv') or next((p for p in [home + '/.local/bin/uv', home + '/.cargo/bin/uv'] if os.access(p, os.X_OK)), None)
out['uv'] = uv
if uv and not any(p['version'].startswith('3.12.') for p in pys):
    c, o, _ = run([uv, 'python', 'find', '--no-project', '3.12'])
    if c == 0 and o.strip():
        pys.append(dict(name='uv python 3.12', path=o.strip(), version='3.12'))
c, o, e = run(['javac', '-version']) if out['tools']['javac'] else (None, '', '')
out['javac'] = (o + e).strip()
if out['tools']['bwrap']:
    c, o, e = run(['bwrap', '--unshare-all', '--die-with-parent', '--ro-bind', '/', '/', '--proc', '/proc', '--dev', '/dev', 'true'])
    out['bwrap_works'] = c == 0
    out['bwrap_error'] = e.strip()[-300:]
gpus = []
if out['tools']['nvidia-smi']:
    c, o, e = run(['nvidia-smi', '--query-gpu=index,name,memory.total,memory.free,compute_cap,driver_version',
                   '--format=csv,noheader,nounits'])
    for line in o.strip().splitlines() if c == 0 else []:
        f = [x.strip() for x in line.split(',')]
        gpus.append(dict(index=int(f[0]), name=f[1], total_mib=int(f[2]), free_mib=int(f[3]), compute_cap=f[4], driver=f[5]))
    c, o, e = run(['nvidia-smi'])
    m = re.search(r'CUDA Version:\s*([0-9]+)\.([0-9]+)', o)
    out['cuda_driver_supports'] = [int(m.group(1)), int(m.group(2))] if m else None
out['gpus'] = gpus
root = ex(want['root'])
probe_dir = root
while probe_dir and not os.path.exists(probe_dir):
    probe_dir = os.path.dirname(probe_dir)
out['root'] = root
out['free_disk_gb'] = round(shutil.disk_usage(probe_dir or home).free / 1e9)
vp = ex(want['vllm_python'])
out['vllm_python'] = vp
if os.path.exists(vp):
    c, o, e = run([vp, '-c', 'import sys, importlib.metadata as m; print("%d.%d.%d" % sys.version_info[:3], m.version("vllm"))'])
    out['vllm_python_info'] = o.strip() if c == 0 else 'error: ' + e.strip()[-200:]
out['model_dirs'] = [ex(d) for d in want['model_dirs']]
user = out['user'] or os.path.basename(home)
scratch = '/scratch/' + user
out['scratch'] = scratch if (os.path.isdir(scratch) and os.access(scratch, os.W_OK)) or \
    (os.path.isdir('/scratch') and os.access('/scratch', os.W_OK)) else None
out['scratch_free_gb'] = round(shutil.disk_usage('/scratch').free / 1e9) if out['scratch'] else None
free_ports = []
for port in range(want['port'], want['port'] + 100):
    s = socket.socket()
    try:
        s.bind(('127.0.0.1', port)); free_ports.append(port)
    except OSError:
        pass
    finally:
        s.close()
    if free_ports:
        break
out['free_port'] = free_ports[0] if free_ports else None
print(json.dumps(out))
'''


def default_paths(model_dirs=None, data_dir='$HOME/maintainability-data', code_dir='$HOME/maintainability-repro'):
    """Where things go on a new machine unless the user says otherwise ($HOME is expanded by the probe)."""
    return dict(root=code_dir, vllm_python=f'{data_dir}/envs/vllm-{VLLM_VERSION}/bin/python',
                model_dirs=list(model_dirs or [f'{data_dir}/models']), model_dirs_given=bool(model_dirs))


def version_tuple(v):
    return tuple(int(x) for x in re.findall(r'\d+', v)[:3])


def build_profile(name, probe, ssh=None, gpu=None, port=None, model_dirs_given=False):
    """probe = PROBE_SCRIPT output. Returns (profile, findings); findings = [(level, message)], level in ok/warn/fail."""
    found = []
    ok = lambda m: found.append(('ok', m))
    warn = lambda m: found.append(('warn', m))
    fail = lambda m: found.append(('fail', m))

    if probe['system'] != 'Linux':
        fail(f'{probe["system"]} is not supported for serving and sandboxed grading (needs Linux)')
    else:
        ok(f'{probe["os"] or "Linux"} ({probe["machine"]}) on {probe["hostname"]}')
    if probe['machine'] not in ('x86_64', 'AMD64'):
        warn(f'requirements.lock was resolved for x86_64; {probe["machine"]} needs a different vLLM build')

    # controller / grading python: any CPython >= 3.12 (standard library only); fall back to the vLLM env's 3.12
    pys = [p for p in probe['pythons'] if version_tuple(p['version']) >= (3, 12)]
    vinfo = probe.get('vllm_python_info', '')
    if pys:
        controller = pys[0]['path']
        ok(f'Python {pys[0]["version"]} for the pipeline and graders: {controller}')
    elif vinfo and not vinfo.startswith('error'):
        controller = probe['vllm_python']
        warn('no system python >= 3.12; using the vLLM environment\'s python for the pipeline and graders')
    else:
        controller = 'python3'
        fail('no python >= 3.12 found (needed by the pipeline and graders); install one, e.g. `uv python install 3.12`')
    py312 = next((p['path'] for p in probe['pythons'] if p['version'].startswith('3.12')), None)

    gpus = probe['gpus']
    if not gpus:
        fail('no NVIDIA GPU found (nvidia-smi). For a machine without a GPU, use configs/servers/local-dev.json with --endpoint')
        g = dict(index=0, name='(none)', total_mib=0, free_mib=0, compute_cap='0.0', driver='')
    else:
        if gpu is None:
            g = max(gpus, key=lambda x: x['free_mib'])
        else:
            g = next((x for x in gpus if x['index'] == gpu), None)
            if g is None:
                fail(f'GPU {gpu} not found; available: {[x["index"] for x in gpus]}')
                g = gpus[0]
        others = f' (of {len(gpus)} GPUs; pick another with --gpu)' if len(gpus) > 1 else ''
        ok(f'GPU {g["index"]}: {g["name"]}, {g["total_mib"]} MiB total, {g["free_mib"]} MiB free now{others}')
        cc = version_tuple(g['compute_cap'])
        if cc < (7, 5):
            fail(f'compute capability {g["compute_cap"]} is too old for this vLLM (needs >= 7.5)')
        elif cc < (8, 0):
            warn(f'compute capability {g["compute_cap"]}: many quantized models (AWQ-Marlin, FP8) need >= 8.0')
        cuda = probe.get('cuda_driver_supports')
        if cuda and tuple(cuda) < MIN_CUDA:
            fail(f'NVIDIA driver supports CUDA {cuda[0]}.{cuda[1]}; the locked PyTorch needs {MIN_CUDA[0]}.{MIN_CUDA[1]} (driver >= 580)')
        elif cuda:
            ok(f'driver {g["driver"]} supports CUDA {cuda[0]}.{cuda[1]}')

    used = g['total_mib'] - g['free_mib']
    if gpus and used > 2048:
        warn(f'GPU {g["index"]} has {used} MiB in use right now (someone else may be using it); each model needs its '
             'serve.gpu_memory_mib free (see `run.py models`)')

    if not probe['tools'].get('bwrap'):
        sandbox = 'bwrap'
        fail('bubblewrap (bwrap) is not installed; grading executes model-written code and needs it (sudo apt install bubblewrap)')
    elif not probe.get('bwrap_works'):
        sandbox = 'bwrap'
        fail(f'bwrap is installed but cannot create a sandbox (unprivileged user namespaces disabled?): {probe.get("bwrap_error", "")}')
    else:
        sandbox = 'bwrap'
        ok('bubblewrap sandbox works')
    if probe['tools'].get('javac'):
        ok(probe['javac'])
    else:
        fail('javac not found; the Java (SWE-Refactor) graders need a JDK 17+ (sudo apt install openjdk-17-jdk-headless)')
    if ssh:
        for t in ('tmux', 'rsync'):
            (ok if probe['tools'].get(t) else fail)(f'{t} {"found" if probe["tools"].get(t) else "not found (needed for remote runs)"}')
    if probe['free_disk_gb'] < 20:
        warn(f'{probe["free_disk_gb"]} GB free disk near {probe["root"]}; the vLLM env needs about 12 GB')
    model_dirs = list(probe['model_dirs'])
    if probe.get('scratch') and not model_dirs_given:
        model_dirs.insert(0, probe['scratch'] + '/maintainability-models')
        ok(f'models will be downloaded to {model_dirs[0]} (local disk, {probe.get("scratch_free_gb")} GB free, created private; '
           'not backed up - models are re-downloadable and hash-checked)')
    else:
        ok(f'models will be downloaded to {model_dirs[0]}')

    if vinfo and not vinfo.startswith('error'):
        pv, vv = vinfo.split()
        (ok if vv == VLLM_VERSION else warn)(f'vLLM {vv} (python {pv}) at {probe["vllm_python"]}'
                                             + ('' if vv == VLLM_VERSION else f'; the study uses {VLLM_VERSION}'))
    else:
        how = (f'from {py312}' if py312 else 'with a CPython 3.12 that uv installs' if probe.get('uv')
               else '- but first install CPython 3.12 or uv (https://docs.astral.sh/uv/) on the machine')
        found.append(('todo', f'vLLM environment not found at {probe["vllm_python"]} -> `run.py setup-server` creates it {how}'))

    port_ = port or probe.get('free_port') or DEFAULT_PORT
    profile = dict(
        description=f'{probe["hostname"]}: {g["name"]} ({g["total_mib"]} MiB). Generated by `run.py init-server`; '
                    'edit paths or GPU here, then check with `run.py doctor --server <this file>`.',
        **({'ssh': ssh} if ssh else {}),
        **({'remote_root': probe['root']} if ssh else {}),
        controller_python=controller,
        vllm_python=probe['vllm_python'],
        model_dirs=model_dirs,
        gpu=dict(name=g['name'], total_mib=g['total_mib'], compute_cap=g['compute_cap']),
        served_model_name='study-model',
        port=port_,
        startup_timeout_seconds=1800,
        env=dict(DEFAULT_ENV, CUDA_VISIBLE_DEVICES=str(g['index'])),
        grading=dict(sandbox=sandbox, python=controller, jobs=8, timeout_seconds=600, env={}),
        setup=dict(python312=py312, uv=probe.get('uv'), generated_from=dict(hostname=probe['hostname'], gpu=g['name'], gpu_total_mib=g['total_mib'])),
    )
    return profile, found
