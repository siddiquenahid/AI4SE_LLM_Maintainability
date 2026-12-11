"""Stage 2 - serve: start / stop the vLLM OpenAI-compatible server for a run (Linux + NVIDIA GPU).

usage: python3 stages/serve.py start  --run-dir runs/<id>    -> writes <run>/server.json
       python3 stages/serve.py stop   --run-dir runs/<id>    -> stops only the server this run started
       python3 stages/serve.py status --run-dir runs/<id>

Reads bundle/config.json ("model", "server", "mode", "concurrency", "decoding.seed") plus the private machine
settings in <run>/machine.json (vLLM python, model folders). server.json records the vLLM command with those paths
replaced by <python> and <model_path>, plus the vLLM version and the memory share actually used.
Any other stage that speaks the OpenAI HTTP API can replace this one: generate only needs an endpoint URL.

Model-specific launch settings (context length, quantization, reasoning parser, memory budget) come from the model
file recorded in the bundle (models/<name>.json); machine-specific ones (GPU index, port) from the server profile.
The memory budget is absolute (model "serve.gpu_memory_mib"): this stage converts it into vLLM's
--gpu-memory-utilization for the GPU it finds, and refuses to start unless budget + 1 GiB is free.
"""
import argparse, json, math, os, signal, socket, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stagelib import load_config, read_json, set_status, utc, write_json  # noqa: E402


def gpu():
    out = subprocess.check_output(['nvidia-smi', '--query-gpu=index,memory.total,memory.used,memory.free,utilization.gpu',
                                   '--format=csv,noheader,nounits'], text=True, timeout=15)
    return [dict(zip(['index', 'total_mib', 'used_mib', 'free_mib', 'utilization_percent'], map(int, r.split(','))))
            for r in out.strip().splitlines()]


def start_ticks(pid):
    """Process start time (clock ticks since boot): identifies a process even if its PID is reused."""
    try:
        return int(Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[19])
    except (OSError, IndexError, ValueError):
        return None


def owned(info):
    """True only if the recorded PID is still the exact vLLM process this run started."""
    pid = info['pid']
    if start_ticks(pid) != info['start_ticks']:
        return False
    cmd = Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
    return info['served_model_name'].encode() in cmd and (b'vllm.entrypoints.cli.main' in cmd or b'vllm.entrypoints.openai.api_server' in cmd)


def model_path(cfg):
    """The model snapshot on this machine: the first of the profile's model_dirs that holds <Repo>/<revision>."""
    m, s = cfg['model'], cfg['server']
    rel = f'{m["repository"].split("/")[-1]}/{m["revision"]}'
    for d in s.get('model_dirs', []):
        p = os.path.join(os.path.expanduser(d), rel)
        if os.path.isfile(os.path.join(p, 'config.json')):
            return p
    raise SystemExit(f'model {m["name"]} ({rel}) is not on this machine (looked in {s.get("model_dirs")}). '
                     f'Download it with: python3 run.py setup-server --server <profile> --model {m["name"]}')


def memory_share(cfg, total_mib):
    """Absolute budget (MiB) -> vLLM's fraction of this GPU, rounded up to 0.01."""
    budget = cfg['model']['serve']['gpu_memory_mib']
    util = math.ceil(budget / total_mib * 100) / 100
    if util > 0.95:
        raise SystemExit(f'model {cfg["model"]["name"]} needs {budget} MiB of GPU memory; this GPU has {total_mib} MiB '
                         '(more than 95% would be needed). Use a GPU with more memory.')
    return util, budget + 1024


def vllm_version(python):
    r = subprocess.run([python, '-c', 'import importlib.metadata as m; print(m.version("vllm"))'], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f'no vLLM in {python}: build the environment with `run.py setup-server` ({r.stderr.strip()[-300:]})')
    return r.stdout.strip()


def argv_for(cfg, path, util):
    s, m = cfg['server'], cfg['model']
    a = [s['vllm_python'], '-m', 'vllm.entrypoints.cli.main', 'serve', path, '--tokenizer', path,   # = `vllm serve`
         '--served-model-name', s['served_model_name'], '--host', '127.0.0.1', '--port', str(s['port']),
         '--max-model-len', str(m['serve']['max_model_len']), '--gpu-memory-utilization', str(util),
         '--max-num-seqs', str(cfg['concurrency']), '--seed', str(cfg['decoding']['seed']), '--generation-config', 'vllm']
    if cfg['mode'] == 'timing':
        a.append('--disable-prefix-caching')  # each request pays its full prompt cost: comparable timings
    return a + list(m['serve'].get('vllm_args', []))


def start(run_dir):
    cfg = load_config(run_dir)
    s = cfg['server']
    info_path = run_dir / 'server.json'
    if info_path.exists() and read_json(info_path).get('state') == 'running' and owned(read_json(info_path)):
        print('server already running for this run')
        return read_json(info_path)
    if 'model' not in cfg:
        raise SystemExit('this bundle was packaged before models/ existed (vLLM 0.11.2); serve it with that version of the code')
    path = model_path(cfg)
    version = vllm_version(s['vllm_python'])
    g = gpu()
    dev = s.get('env', {}).get('CUDA_VISIBLE_DEVICES')
    mine = [x for x in g if dev is None or str(x['index']) == str(dev).split(',')[0]]
    if not mine:
        raise SystemExit(f'GPU {dev} not found on this machine: {[x["index"] for x in g]}')
    util, need = memory_share(cfg, mine[0]['total_mib'])
    if mine[0]['free_mib'] < need:
        raise SystemExit(f'not enough free GPU memory: model {cfg["model"]["name"]} needs {need} MiB free on GPU {mine[0]["index"]}, '
                         f'have {mine[0]["free_mib"]} MiB (someone else is using it). Wait, or use another GPU/machine')
    with socket.socket() as sock:
        try:
            sock.bind(('127.0.0.1', s['port']))
        except OSError:
            raise SystemExit(f'port {s["port"]} is in use; change "port" in the server profile')
    argv = argv_for(cfg, path, util)
    env = {**os.environ, **{k: str(v) for k, v in {**s.get('env', {}), **cfg['model']['serve'].get('env', {})}.items()}}
    (run_dir / 'logs').mkdir(parents=True, exist_ok=True)
    log = (run_dir / 'logs' / f'vllm-{int(time.time())}.log').open('wb')
    set_status(run_dir, 'serve', 'starting')
    t0 = time.monotonic()
    proc = subprocess.Popen(argv, stdout=log, stderr=subprocess.STDOUT, env=env, start_new_session=True)
    private = {s['vllm_python']: '<python>', path: '<model_path>'}   # server.json is committed: no machine paths
    info = dict(state='starting', pid=proc.pid, start_ticks=start_ticks(proc.pid), served_model_name=s['served_model_name'],
                endpoint=f'http://127.0.0.1:{s["port"]}', max_model_len=cfg['model']['serve']['max_model_len'],
                model_id=f'{cfg["model"]["repository"]}@{cfg["model"]["revision"]}', vllm_version=version,
                gpu_memory_mib=cfg['model']['serve']['gpu_memory_mib'], gpu_memory_utilization=util,
                argv=[private.get(x, x) for x in argv], log=os.path.relpath(log.name, run_dir),
                started=utc(), gpu_before=g)
    write_json(info_path, info)
    deadline = t0 + s.get('startup_timeout_seconds', 900)
    while True:
        if proc.poll() is not None:
            set_status(run_dir, 'serve', 'failed', log=info['log'])
            raise SystemExit(f'vLLM exited during startup (code {proc.returncode}); see {info["log"]} in the run directory')
        try:
            with urllib.request.urlopen(info['endpoint'] + '/v1/models', timeout=3) as r:
                models = [m['id'] for m in json.load(r).get('data', [])]
            if s['served_model_name'] not in models:
                stop(run_dir)
                raise SystemExit('unexpected service on the port (served model name differs)')
            break
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if time.monotonic() > deadline:
                stop(run_dir)
                raise SystemExit('vLLM startup timed out')
            time.sleep(2)
    info.update(state='running', startup_seconds=round(time.monotonic() - t0, 1))
    write_json(info_path, info)
    set_status(run_dir, 'serve', 'running', startup_seconds=info['startup_seconds'])
    print(f'vLLM ready at {info["endpoint"]} after {info["startup_seconds"]} s (pid {proc.pid})')
    return info


def stop(run_dir):
    info_path = run_dir / 'server.json'
    if not info_path.exists():
        print('no server recorded for this run')
        return
    info = read_json(info_path)
    if info.get('state') == 'stopped':
        print('server already stopped')
        return
    if owned(info):
        os.killpg(info['pid'], signal.SIGTERM)
        for _ in range(60):
            if start_ticks(info['pid']) != info['start_ticks']:
                break
            time.sleep(0.5)
        else:
            os.killpg(info['pid'], signal.SIGKILL)
    info.update(state='stopped', stopped=utc())
    try:
        info['gpu_after'] = gpu()
    except Exception:
        info['gpu_after'] = None
    write_json(info_path, info)
    set_status(run_dir, 'serve', 'stopped')
    print('server stopped')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('action', choices=['start', 'stop', 'status'])
    ap.add_argument('--run-dir', required=True, type=Path)
    a = ap.parse_args()
    if a.action == 'start':
        start(a.run_dir)
    elif a.action == 'stop':
        stop(a.run_dir)
    else:
        p = a.run_dir / 'server.json'
        info = read_json(p) if p.exists() else {}
        print(json.dumps(dict(state=info.get('state'), alive=bool(info) and owned(info), endpoint=info.get('endpoint'))))


if __name__ == '__main__':
    main()
