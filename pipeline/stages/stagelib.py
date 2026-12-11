"""Small file helpers shared by the stages (standard library only).

Stages communicate only through files in the run directory (see contracts/README.md).
This module holds generic helpers; it contains no stage logic, so stages stay independent.
"""
import hashlib, json, os, tempfile, time
from pathlib import Path


def utc():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    return sha256_bytes(Path(path).read_bytes())


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, obj):
    """Atomic write: readers never see a half-written file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.' + path.name + '.')
    with os.fdopen(fd, 'w') as f:
        f.write(json.dumps(obj, indent=1, ensure_ascii=False, default=str) + '\n')
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def read_jsonl(path):
    return [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]


def write_jsonl(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))


def require_keys(obj, keys, what):
    missing = [k for k in keys if k not in obj]
    if missing:
        raise ValueError(f'{what}: missing required fields {missing} (see contracts/README.md)')


def set_status(run_dir, stage, state, **extra):
    """Record progress in <run>/status.json (merged per stage)."""
    p = Path(run_dir) / 'status.json'
    s = read_json(p) if p.exists() else {'stages': {}}
    s['stages'][stage] = dict(state=state, time=utc(), **extra)
    s['updated'] = utc()
    write_json(p, s)


# ------------------------------------------------------------------ public / private server settings
# A server profile (local/servers/<name>.json) mixes two kinds of settings:
#   public  = what can change results and must be recorded with every run (GPU type, port, environment variables,
#             sandbox): stored in <run>/bundle/config.json, which is committed. The model and its vLLM launch settings
#             and memory budget come from models/<name>.json and are recorded in the bundle as "model";
#   private = how to reach and use one person's machine (ssh, hostnames, user names, paths): stored only in
#             <run>/machine.json, which is git-ignored and never fetched back from a remote machine.
# Allowlist: a key not listed here is treated as private, so a new machine-specific field cannot leak by accident.
PUBLIC_SERVER_KEYS = ('served_model_name', 'port', 'startup_timeout_seconds', 'env', 'gpu')
PUBLIC_GRADING_KEYS = ('sandbox', 'jobs', 'timeout_seconds', 'env')


def split_server(profile):
    """profile -> (public, private). Merging them back with merge_server gives the original profile."""
    public = {k: v for k, v in profile.items() if k in PUBLIC_SERVER_KEYS}
    private = {k: v for k, v in profile.items() if k not in PUBLIC_SERVER_KEYS and k != 'grading'}
    if 'gpu' not in public and isinstance(profile.get('setup', {}).get('generated_from'), dict):
        gf = profile['setup']['generated_from']          # profiles written before "gpu" existed
        public['gpu'] = dict(name=gf.get('gpu'), total_mib=gf.get('gpu_total_mib'))
    if 'grading' in profile:
        g = profile['grading']
        public['grading'] = {k: v for k, v in g.items() if k in PUBLIC_GRADING_KEYS}
        private['grading'] = {k: v for k, v in g.items() if k not in PUBLIC_GRADING_KEYS}
    return public, private


def merge_server(public, private):
    s = {**public, **{k: v for k, v in private.items() if k != 'grading'}}
    if 'grading' in public or 'grading' in private:
        s['grading'] = {**public.get('grading', {}), **private.get('grading', {})}
    return s


def repo_work_dir(server):
    """Where a machine keeps the SWE-bench/FeatBench task environments (<dir>/tasks/<instance_id>/{repo,venv}):
    the profile's "repo_work", else next to the first model folder (a local disk), else next to remote_root."""
    from pathlib import PurePosixPath as P
    if server.get('repo_work'):
        return server['repo_work']
    if server.get('model_dirs'):
        return str(P(server['model_dirs'][0]).parent / 'maint-repo-work')
    return str(P(server.get('remote_root', '.')).parent / 'maint-repo-work')


def load_config(run_dir):
    """bundle/config.json with the run's private machine settings (<run>/machine.json) merged into "server"."""
    cfg = read_json(Path(run_dir) / 'bundle/config.json')
    m = Path(run_dir) / 'machine.json'
    if m.exists():
        cfg['server'] = merge_server(cfg['server'], read_json(m)['server'])
    return cfg
