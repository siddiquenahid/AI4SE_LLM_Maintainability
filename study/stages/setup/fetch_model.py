"""Download a pinned model snapshot and verify every file's size and sha256 (runs on the GPU machine).

usage: <vllm-env>/bin/python stages/setup/fetch_model.py --spec models/<name>.json --dest DIR [--verify-only]

Called by `run.py setup-server --model <name>`. Repository, revision and expected hashes come from the model file
(models/<name>.json, written by `run.py add-model`). Uses huggingface_hub from the vLLM environment; a token for
gated models is read from $HF_TOKEN as usual. Download metadata (DIR/.cache) is removed after verification.
"""
import argparse, hashlib, json, shutil, sys
from pathlib import Path


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 22), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--spec', required=True, type=Path)
    ap.add_argument('--dest', required=True, type=Path)
    ap.add_argument('--verify-only', action='store_true')
    a = ap.parse_args()
    r = json.loads(a.spec.read_text())
    if not a.verify_only:
        from huggingface_hub import snapshot_download
        snapshot_download(repo_id=r['repository'], revision=r['revision'], local_dir=str(a.dest),
                          allow_patterns=[f['path'] for f in r['files']])
    shutil.rmtree(a.dest / '.cache', ignore_errors=True)
    bad = 0
    for f in r['files']:
        p = a.dest / f['path']
        ok = p.exists() and p.stat().st_size == f['bytes'] and sha256(p) == f['sha256']
        bad += not ok
        print('ok  ' if ok else 'FAIL', f['path'], flush=True)
    print(f'{r["repository"]}@{r["revision"]}: {len(r["files"]) - bad}/{len(r["files"])} files verified '
          f'({r["bytes"] / 1e9:.1f} GB)')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
