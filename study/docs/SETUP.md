# Setup: your computer and a GPU machine

An experiment uses two machines. They can be the same machine.

| Machine | Job | Needs |
|---|---|---|
| **Controller** (your laptop, or the GPU machine itself) | packages the run, starts it, copies results back | Python ≥ 3.12, `ssh`, `rsync` (standard library only, no `pip install`) |
| **GPU machine** (Linux) | serves the model with vLLM, generates answers, grades them in a sandbox, writes the report | NVIDIA GPU, Linux x86_64 (glibc ≥ 2.35, e.g. Ubuntu 22.04+), Python ≥ 3.12, `bwrap`, a JDK ≥ 17, `tmux`, `rsync`, about 12 GB disk for the vLLM environment plus room for models |

Three things are kept apart, so each can change without touching the others:

| What | Where | Chosen per run with |
|---|---|---|
| **what** runs: cohort, sampling, repetitions | experiment config `configs/*.json` | `--config` |
| **which model**: snapshot, launch settings, memory budget | model file `models/<name>.json` (`docs/MODELS.md`) | `--model` (or the config's `"model"`) |
| **where** it runs: ssh, paths, GPU, sandbox | server profile `local/servers/<name>.json` (private) | `--server` (or `$MAINT_SERVER`) |

The vLLM environment is **model-independent**: it is built once per machine (or once per shared home directory) and every model in `models/` runs in it. Trying another model means adding one model file and downloading the model; nothing is reinstalled.

Profiles are private: `local/` is git-ignored. Every run's bundle records the profile's **public** settings (GPU type, port, sandbox) and the whole model file, so it's always clear what a run ran on. The private settings (ssh, hostname, paths) stay in the run's git-ignored `machine.json`. See `docs/PRIVACY.md`.

## The short version

```sh
python3 run.py init-server  --name mybox --ssh mybox                     # inspect the machine, write local/servers/mybox.json
python3 run.py setup-server --server mybox --model qwen3.8-27b-fp8       # build the vLLM env (first time only) + download the model
python3 run.py doctor       --server mybox --model qwen3.8-27b-fp8       # everything ok? (GPU free, model present, sandbox works)
python3 run.py run --config configs/smoke-reasoning.json --model qwen3.8-27b-fp8 --server mybox --run-id smoke-001
python3 run.py remove-model --server mybox --model qwen3.8-27b-fp8       # free the disk space when you are done with a model
```

Working directly on the GPU machine (no SSH setup at all): clone the repo there and use `--name here` without `--ssh`; add `--detach` to `run` so the run continues in a tmux session after you log out.

## 1. Controller

```sh
python3 --version                  # must be 3.12 or newer; otherwise use e.g. python3.12 everywhere below
python3 -m unittest discover -s tests       # about 30 s, no GPU and no model needed
python3 run.py graders selftest             # 1180/1180 verdicts as expected (needs a JDK >= 17 for the Java graders)
```

On macOS, tests and grader self-tests work, but serving and sandboxed grading need Linux.

## 2. GPU machine: what to ask an administrator for

Most lab servers already have these. If one is missing, `init-server` names it.

| Requirement | Why | Ubuntu package |
|---|---|---|
| NVIDIA driver ≥ 580 (CUDA 13.0) | the locked PyTorch 2.14 wheels are built for CUDA 13.0 | — |
| GPU compute capability ≥ 7.5 (≥ 8.0 recommended) | vLLM 0.34; AWQ-Marlin and FP8 kernels need 8.0+ | — |
| enough GPU memory for the model | each model file states its budget (`run.py models`) | — |
| `bwrap` that can create sandboxes (unprivileged user namespaces) | grading runs model-written code | `bubblewrap` |
| JDK ≥ 17 (`javac`) | SWE-Refactor Java graders | `openjdk-17-jdk-headless` |
| Python ≥ 3.12 | pipeline and graders (standard library only) | `python3` (Ubuntu 24.04+) |
| CPython **3.12** or [`uv`](https://docs.astral.sh/uv/) | only to build the vLLM environment (the lock file is for 3.12) | `python3.12`, or `uv` in `~/.local/bin` |
| `tmux`, `rsync` | remote runs keep going after you disconnect | `tmux`, `rsync` |

## 3. Create a server profile

Make sure `ssh <host>` works without a password prompt first (an SSH key, plus a `~/.ssh/config` entry if you go through a jump host; see `docs/REMOTE.md`). Then, from the controller:

```sh
python3 run.py init-server --name mybox --ssh mybox
```

This logs in, **inspects the machine without changing anything**, prints what it found, and writes `local/servers/mybox.json` (private, git-ignored). Example output (a lab server, 2026-11-23):

```
machine: gpu-box (via ssh mybox)
  ok   Ubuntu 26.04 LTS (x86_64) on gpu-box
  ok   Python 3.14.4 for the pipeline and graders: /usr/bin/python3
  ok   GPU 0: NVIDIA RTX PRO 5000 Blackwell, 48935 MiB total, 10803 MiB free now
  ok   driver 595.91.07 supports CUDA 13.2
  WARN GPU 0 has 38132 MiB in use right now (someone else may be using it); each model needs its serve.gpu_memory_mib free
  ok   bubblewrap sandbox works
  ok   javac 25.0.5.1
  ok   tmux found
  ok   rsync found
  ok   models will be downloaded to /scratch/me/maintainability-models (local disk, 556 GB free, created private; ...)
  TODO vLLM environment not found at /home/me/maintainability-data/envs/vllm-0.34.0/bin/python -> `run.py setup-server` creates it ...

wrote local/servers/mybox.json (private: git-ignored; runs record only its public settings)
```

`FAIL` lines must be fixed on the machine first (see the table above). `WARN` lines are worth reading: "in use right now" means someone else is using that GPU.

Useful options:

| Option | Default | Use it when |
|---|---|---|
| `--ssh HOST` | (none: this machine) | Leave it out when you run `init-server` **on** the GPU machine; runs then execute locally, without SSH. |
| `--ssh-option=-J --ssh-option=gateway` | none | extra ssh arguments (repeatable). A `~/.ssh/config` entry is usually simpler. |
| `--gpu N` | the GPU with the most free memory | multi-GPU machines |
| `--code-dir DIR` | `$HOME/maintainability-repro` | where the code is copied on the remote machine (`$HOME` is expanded there) |
| `--data-dir DIR` | `$HOME/maintainability-data` | where the vLLM environment goes (`<data-dir>/envs/vllm-0.34.0`) |
| `--models-dir DIR` | `/scratch/$USER/maintainability-models` if the machine has a writable `/scratch`, then `<data-dir>/models` | where models are looked for; the first is where downloads go (repeatable) |
| `--vllm-python PATH` | under `--data-dir` | reuse an environment you already built (e.g. on a shared home directory) |
| `--port N` | first free port from 18082 | |
| `--force` | | overwrite an existing profile |

**Disk.** Models are large (Qwen3.8-27B-FP8: 31 GB). On machines with a local `/scratch` disk, `init-server` puts downloads there by default: it is fast, does not count against a home-directory quota, and is created private (`umask 077`). It is usually not backed up, which is fine: models are re-downloadable and hash-checked. The vLLM environment (about 12 GB) goes into your home directory; when several machines share the home directory over NFS, one environment serves all of them.

Profiles are per person and per machine, so they live in `local/servers/`, which git ignores. Only the templates `configs/servers/example-remote.json` (an annotated example; copy it to `local/servers/<name>.json` to write a profile by hand) and `configs/servers/local-dev.json` (tests) are shared.

## 4. Build the vLLM environment and download a model

```sh
python3 run.py setup-server --server mybox --model qwen3.8-27b-fp8
```

On the GPU machine, in a `tmux` session (safe to disconnect; re-running it just follows the session), this:
1. creates the vLLM environment from `stages/setup/requirements.lock` **unless it already exists**: vLLM 0.34.0, PyTorch 2.14.0+cu130, Transformers 5.22.2, all 199 packages pinned by sha256, binary wheels only. CPython 3.12 comes from `python3.12` on the machine, or `uv python install 3.12` if only `uv` is there. With `uv` it takes about 5 minutes;
2. with `--model`: looks for the model in the profile's `model_dirs`; if it is there it is re-verified, otherwise it is downloaded into the first one. Every file is checked against the size and sha256 in the model file.

It is idempotent. Download caches (uv, Hugging Face) are kept in temporary folders and removed at the end. A uv-installed Python stays in `<data-dir>/envs/.uv-python`, because the env links to it. The log is in `<code-dir>/setup.log` on the machine. Without `--model`, only the environment is built and checked.

To delete a downloaded model (only `<model_dir>/<Repo>/<revision>`; the model file in the repo stays): `python3 run.py remove-model --server mybox --model NAME`. It refuses while a vLLM server is using the model.

Manual equivalent, on the GPU machine:
```sh
bash stages/setup/setup_env.sh /path/to/python3.12 ~/maintainability-data/envs/vllm-0.34.0
~/maintainability-data/envs/vllm-0.34.0/bin/python stages/setup/fetch_model.py --spec models/qwen3.8-27b-fp8.json \
    --dest /scratch/$USER/maintainability-models/Qwen3.8-27B-FP8/c3a462cc3d38cf351f3b26cbd763469eeb74ef81
```

## 5. Check everything

```sh
python3 run.py doctor --server mybox --model qwen3.8-27b-fp8
```

Every line must say `ok`. Doctor checks: Python versions, that bwrap can **actually** create a sandbox, `javac`, that the vLLM env has the locked vLLM version, that the model is downloaded, that the GPU is large enough for the model's memory budget and has that much **free right now**, disk, `tmux` and `rsync`. Then run the smoke test (8 requests, a few minutes): see `docs/REMOTE.md`.

## What's in a profile, and what you may change

"Recorded" says where the value ends up for each run: **bundle** = `runs/<id>/bundle/config.json` (committed), **private** = `runs/<id>/machine.json` (git-ignored).

| Field | Meaning | Change it? | Recorded |
|---|---|---|---|
| `ssh.target`, `ssh.options` | how to reach the machine (absent = run on this machine) | yes | private |
| `remote_root` | code + run directories on the machine | yes | private |
| `controller_python`, `grading.python` | Python ≥ 3.12 on the machine (standard library only) | yes | private |
| `vllm_python` | python of the vLLM environment | yes (path only; keep the version) | private |
| `model_dirs` | folders searched for models; downloads go to the first | yes | private |
| `description`, `setup` | notes written by `init-server` (hostname, uv path) | yes | private |
| `gpu` | GPU name, memory, compute capability (written by `init-server`) | only if you change GPU | bundle |
| `port`, `env.CUDA_VISIBLE_DEVICES` | vLLM port, which GPU | yes | bundle |
| `startup_timeout_seconds` | how long vLLM may take to load (large models: minutes) | yes | bundle |
| `grading.jobs` | parallel grading processes | yes (CPU count) | bundle |
| `served_model_name`, other `env` | runtime settings shared by every machine | **no** | bundle |
| `grading.sandbox` | `bwrap`; `none` only for trusted answers (tests) | no | bundle |

Any field not listed here is treated as private (allowlist in `stages/stagelib.py`). Model settings (context length, launch arguments, memory budget) are not in the profile; they are in `models/<name>.json`.

**Memory.** Each model file states an absolute GPU memory budget for vLLM (`serve.gpu_memory_mib`, weights + KV cache). The serve stage converts it into vLLM's `--gpu-memory-utilization` for the GPU it finds (14,680 MiB = 0.30 of a 48 GB GPU, 0.60 of a 24 GB GPU), so the KV cache, and with it how requests are batched, is about the same on every machine. It refuses to start unless the budget plus 1 GiB is free, instead of crashing someone else's job.
