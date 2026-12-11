# Getting started: running the experiment on a lab GPU machine

This is the short path for team members. You do not need to know anything about the machine in advance: one command
inspects it and writes your settings. Details are in `docs/SETUP.md` (machines), `docs/MODELS.md` (models) and
`docs/PAIRS.md` (pairs).

Names in `<angle brackets>` are placeholders. Ask the project owner for the lab machine and gateway names; they are
deliberately not written in this repo (`docs/PRIVACY.md`).

## What you need

- An account on the lab machines (your own login; you cannot use someone else's files: home folders are private).
- A GPU machine with enough free GPU memory for the model you want (`python3 run.py models` lists each model's need;
  Qwen3.8-27B needs a 48 GB GPU, the smaller models fit a 24 GB GPU).
- About 12 GB in your home folder for the vLLM environment (built once, used for every model), and room for models on
  the machine's local `/scratch` disk (chosen automatically).

## Step 1: get the code onto a lab machine and describe the machine

**Recommended: work directly on the lab machine.** No SSH configuration is needed.

```sh
ssh <your-user>@<gateway>             # however you normally log in
ssh <lab-machine>
git clone <repo-url> maintainability-repro && cd maintainability-repro
python3 run.py init-server --name here
```

`init-server` writes your **server profile** `local/servers/here.json`. You never write this file by hand. It only
reads the machine (nothing is installed or changed) and records:

| It finds out | For example |
|---|---|
| OS, a Python for the pipeline, `javac`, `tmux`, `rsync` | `/usr/bin/python3` 3.14 |
| the GPU with the most free memory, the driver | `GPU 0: RTX A5000, 24564 MiB, 23763 MiB free` |
| whether the grading sandbox (bubblewrap) works | |
| a free port for vLLM | 18082 |
| where things go | environment in `~/maintainability-data/envs/`, models in `/scratch/<your-user>/maintainability-models` (private) |

Read its output: `ok` is fine, `WARN` is information (for example "GPU in use right now": someone else is using it),
`FAIL` must be fixed first (usually by an administrator), `TODO` is done by the next step.

`local/` is git-ignored: your profile stays on your machine and is never committed.

<details>
<summary>Alternative: work from your laptop over SSH</summary>

Add an entry to your own `~/.ssh/config` (outside the repo):

```
Host lab1
    HostName <lab-machine>
    User <your-user>
    ProxyJump <your-user>@<gateway>
    ControlMaster auto
    ControlPath ~/.ssh/cm-%r@%h:%p
    ControlPersist 4h
```

If the gateway asks for a password or a second factor, first run `ssh lab1` in another terminal and leave it open
(`run.py` cannot answer prompts; later connections reuse this one). Then, in the repo on your laptop (Python ≥ 3.12):

```sh
python3 run.py init-server --name lab1 --ssh lab1
```

Use `--server lab1` instead of `--server here` below. Runs execute on the lab machine in a tmux session, and results
are copied back to your laptop. Note: the first copy of `pairs/` through the gateway can take ~15 minutes.
</details>

Options you might need: `--gpu N` (machine with several GPUs), `--models-dir DIR` (models somewhere else), `--force`
(regenerate the profile). If a machine is busy, make a second profile for another machine (`--name lab2 ...`).

## Step 2: install vLLM and download a model

```sh
python3 run.py models                                          # available models
python3 run.py setup-server --server here --model qwen3.5-9b   # 1st time: builds the environment (~5 min), then downloads + checks the model
python3 run.py doctor       --server here --model qwen3.5-9b   # every line must say ok
```

`setup-server` is safe to repeat: an existing environment or model is only checked. Every model file is verified
against the sha256 recorded in `models/<name>.json`. If `doctor` says the GPU does not have enough free memory,
someone else is using it: wait, or use another machine. Never squeeze in next to another person's job.

## Step 3: run

```sh
# smoke test: 8 requests, a few minutes (with a reasoning model up to ~15 minutes)
python3 run.py run --config configs/smoke-reasoning.json --model qwen3.5-9b --server here --run-id smoke-<yourname>-001 --detach
python3 run.py status --run-id smoke-<yourname>-001

# the real runs
python3 run.py run --config configs/main-tier-a-reasoning.json --model qwen3.5-9b --server here --run-id tierA-<yourname>-001 --detach
```

- `--detach` runs in a tmux session, so it keeps going after you log out. `status` shows progress.
- The report is `runs/<run-id>/report/REPORT.md` (over SSH: `python3 run.py fetch --run-id <run-id>` first).
- Running the same command again with the same run ID **resumes**; it never redoes saved answers.
- A run ID belongs to one frozen experiment. After changing anything (pairs, config, model), use a new run ID.
- Configs ending in `-reasoning` take the model's recommended sampling and output budget (`docs/MODELS.md`).
  `configs/smoke.json`, `main-tier-a.json`, `main-usable.json` repeat the first study runs (the 7B model, temperature 0.2).

## Step 4: clean up

```sh
python3 run.py remove-model --server here --model qwen3.5-9b   # deletes the downloaded model from the machine
```

The environment stays (it is reused for every model).

## Changing which pairs run, or the pairs themselves

- **Different selection:** write a cohort file `cohorts/<name>.txt` (one pair ID per line), copy a config under a new
  name, and set `"cohort": "cohorts/<name>.txt"`. Never edit the shipped configs.
- **Editing or adding pairs:** follow `docs/PAIRS.md` (layout, rules for prompts, answer keys come from running the
  code, never hand-written). Then always:

  ```sh
  python3 run.py pairs validate      # structure, references, graders, cohorts
  python3 run.py graders selftest    # must print TOTAL 1180/1180 (more if you added controls)
  python3 -m unittest discover -s tests
  ```

## Another model

One command pins any Hugging Face model; the environment does not change:

```sh
python3 run.py add-model --repo <Org/Model> --name <name> [--reasoning-parser qwen3] [--max-model-len 65536]
```

Then check the new `models/<name>.json` against the model card (memory budget, request fields, recommended sampling);
see `docs/MODELS.md`.

## Before you commit

```sh
python3 tools/check_private.py --install-hook    # once per clone: every commit is checked for private data
```

Never commit `local/`, `runs/*/machine.json` or `runs/*/logs/` (they are git-ignored), and never write machine names,
user names or home paths into tracked files.

## If something goes wrong

| Message | What to do |
|---|---|
| `FAIL` in `init-server` / `doctor` | the line says what is missing; ask an administrator if it needs installing |
| `not enough free GPU memory` | someone else is using the GPU: wait or use another machine |
| `model ... is not on this machine` | `setup-server --server here --model <name>` (models on `/scratch` are per machine) |
| `prompts do not fit` | the model's context length is too small for prompt + output budget; nothing was sent |
| a stage says `needs_attention` | `runs/<run-id>/status.json` has the reason; re-run the same command to retry |

More: `docs/REMOTE.md` (troubleshooting table), `CLAUDE.md` (rules for AI coding assistants working in this repo).
