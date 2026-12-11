"""Model files: models/<name>.json (tracked). One file = one pinned model snapshot + how to serve and query it.

The vLLM environment is model-independent, so trying another model means adding one file here, not rebuilding
anything:  python3 run.py add-model --repo Org/Model [--revision SHA] [--name N] [--reasoning-parser P] ...
That command asks the Hugging Face API for the revision and file list and records every file's sha256 (from the
Git LFS pointer for weights; small files are downloaded and hashed), so `setup-server --model N` can verify the
download byte for byte on any machine.

Fields (see docs/MODELS.md):
  repository, revision        the exact snapshot (revision is a commit sha, never a branch name)
  serve.max_model_len         context length (prompt + output) given to vLLM
  serve.gpu_memory_mib        GPU memory vLLM may use (weights + KV cache), the same on every machine for comparable
                              batching; the serve stage turns it into --gpu-memory-utilization for the GPU it finds
  serve.vllm_args, serve.env  extra vLLM launch arguments / environment for this model (quantization, reasoning parser)
  request                     extra fields sent with every chat request (e.g. reasoning_effort, chat_template_kwargs)
  recommended                 the model card's sampling settings and output budget; an experiment config uses them
                              with "decoding": {"use_model_recommended": true, ...} and "max_output_tokens": "model"
  files, bytes                every file of the snapshot with its size and sha256
Standard library only (runs on the controller); fetch_model.py does the download on the GPU machine.
"""
import hashlib, json, math, os, re, urllib.parse, urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MODELS = REPO / 'models'
HF = os.environ.get('HF_ENDPOINT', 'https://huggingface.co').rstrip('/')
NAME_RE = re.compile(r'^[a-z0-9][a-z0-9._-]*$')
SERVE_KEYS = {'max_model_len', 'gpu_memory_mib', 'vllm_args', 'env'}


def names():
    return sorted(p.stem for p in MODELS.glob('*.json'))


def load(name):
    """models/<name>.json (or a path to a model file) -> spec dict with "name"."""
    p = Path(name)
    if p.suffix != '.json':
        p = MODELS / f'{name}.json'
    if not p.exists():
        raise SystemExit(f'unknown model "{name}". Known: {", ".join(names()) or "none"}. '
                         'Add one with: python3 run.py add-model --repo Org/Model')
    spec = json.loads(p.read_text())
    spec['name'] = p.stem
    validate(spec)
    return spec


def validate(spec):
    for k in ('repository', 'revision', 'serve', 'files'):
        if k not in spec:
            raise SystemExit(f'model {spec.get("name")}: missing "{k}"')
    if not re.fullmatch(r'[0-9a-f]{40}', spec['revision']):
        raise SystemExit(f'model {spec["name"]}: revision must be a 40-character commit sha, not "{spec["revision"]}"')
    s = spec['serve']
    if set(s) - SERVE_KEYS or not {'max_model_len', 'gpu_memory_mib'} <= set(s):
        raise SystemExit(f'model {spec["name"]}: "serve" needs max_model_len and gpu_memory_mib (allowed keys: {sorted(SERVE_KEYS)})')
    rec = spec.get('recommended', {})
    if set(rec) - {'decoding', 'max_output_tokens', 'source'}:
        raise SystemExit(f'model {spec["name"]}: "recommended" may contain only decoding, max_output_tokens, source')


def model_id(spec):
    return f'{spec["repository"]}@{spec["revision"]}'


def dir_name(spec):
    """Relative directory of the snapshot inside a models folder: <RepoName>/<revision>."""
    return f'{spec["repository"].split("/")[-1]}/{spec["revision"]}'


def weights_bytes(spec):
    return sum(f['bytes'] for f in spec['files'] if f['path'].endswith(('.safetensors', '.bin', '.pt', '.gguf')))


def default_gpu_memory_mib(spec):
    """Weights + 30% + 4 GiB (KV cache, activations), rounded up to 1 GiB. A starting point: check the KV cache size
    vLLM reports at startup (logs/vllm-*.log) and adjust serve.gpu_memory_mib in the model file."""
    return int(math.ceil((weights_bytes(spec) / 2**20 * 1.3 + 4096) / 1024) * 1024)


# ------------------------------------------------------------------ Hugging Face API (add-model)

def _get(url, token, raw=False):
    req = urllib.request.Request(url, headers={'User-Agent': 'maintainability-repro'} | ({'Authorization': f'Bearer {token}'} if token else {}))
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
        return (data, r.headers) if raw else (json.loads(data), r.headers)


def resolve_revision(repo, revision, token=None):
    info, _ = _get(f'{HF}/api/models/{repo}/revision/{urllib.parse.quote(revision, safe="")}', token)
    return info['sha'], info


def list_files(repo, sha, token=None):
    """[(path, size, lfs_sha256 or None)] for every file at the commit (follows API pagination)."""
    url, out = f'{HF}/api/models/{repo}/tree/{sha}?recursive=true', []
    while url:
        items, headers = _get(url, token)
        out += [(x['path'], x.get('lfs', {}).get('size', x['size']), x.get('lfs', {}).get('oid'))
                for x in items if x['type'] == 'file']
        m = re.search(r'<([^>]+)>;\s*rel="next"', headers.get('Link', ''))
        url = m.group(1) if m else None
    return sorted(out)


def build_spec(repo, revision='main', token=None, serve=None, request=None, recommended=None, exclude=(), log=print):
    sha, info = resolve_revision(repo, revision, token)
    files = []
    for path, size, lfs in list_files(repo, sha, token):
        if any(re.fullmatch(pat.replace('.', r'\.').replace('*', '.*'), path) for pat in exclude):
            continue
        if lfs:
            digest = lfs
        else:                                  # small (non-LFS) file: download and hash it
            data, _ = _get(f'{HF}/{repo}/resolve/{sha}/{urllib.parse.quote(path)}', token, raw=True)
            if len(data) != size:
                raise SystemExit(f'{path}: downloaded {len(data)} bytes, API says {size}')
            digest = hashlib.sha256(data).hexdigest()
        files.append(dict(path=path, bytes=size, sha256=digest))
        log(f'  {path:60s} {size:>14,d}  {"LFS sha256" if lfs else "hashed"}')
    spec = dict(description=f'{repo} at commit {sha[:12]}. Created by `run.py add-model`.',
                repository=repo, revision=sha, last_modified=info.get('lastModified'),
                architectures=(info.get('config') or {}).get('architectures'),
                serve=dict(max_model_len=32768, gpu_memory_mib=0, vllm_args=[], env={}),
                request=request or {}, files=files, bytes=sum(f['bytes'] for f in files))
    if recommended:
        spec['recommended'] = recommended
    spec['serve'].update(serve or {})
    if not spec['serve']['gpu_memory_mib']:
        spec['serve']['gpu_memory_mib'] = default_gpu_memory_mib(spec)
    return spec


def write(spec, name, force=False):
    if not NAME_RE.match(name):
        raise SystemExit('model names: lowercase letters, digits, ".", "_" and "-"')
    p = MODELS / f'{name}.json'
    if p.exists() and not force:
        raise SystemExit(f'{p.relative_to(REPO)} exists; pass --force to replace it')
    MODELS.mkdir(exist_ok=True)
    spec = {k: v for k, v in spec.items() if k != 'name'}
    p.write_text(json.dumps(spec, indent=1) + '\n')
    return p
