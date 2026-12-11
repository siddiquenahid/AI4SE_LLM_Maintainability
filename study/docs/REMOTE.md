# Running on a remote GPU machine

This assumes a working server profile (`docs/SETUP.md`). In the examples it is `local/servers/mybox.json`, passed as `--server mybox`. To avoid typing it every time:

```sh
export MAINT_SERVER=mybox      # then --server can be left out
```

## Smoke test first

```sh
python3 run.py run --config configs/smoke.json --server mybox --run-id smoke-001                                     # the 7B model of the first runs
python3 run.py run --config configs/smoke-reasoning.json --model qwen3.8-27b-fp8 --server mybox --run-id smoke-002  # any model
```

3 pairs, 8 requests, 1 answer per variant. It exercises every stage: vLLM startup, the prompt-length preflight, generation, sandboxed grading and the report. **Expect most answers to fail**: the 7B model usually wraps answers in Markdown fences and gets the Java traces wrong. The smoke test checks the plumbing (`8/8 requests finished (0 errors)`, `8/8 graded (0 grading errors)`), not the model. `configs/smoke.json` takes about 3 minutes; with a reasoning model expect 5-15 minutes (each answer has thousands of thinking tokens).

## What `run` does

```
controller                                       GPU machine (remote_root)
──────────                                       ─────────────────────────
1 package: config + profile + pairs
  -> runs/<id>/bundle/ (frozen, hashed; public settings)
  -> runs/<id>/machine.json (private)
2 rsync code (no pairs/, docs/, runs/, local/) ──► maintainability-repro/
  rsync bundle + machine.json             ──►    runs/<id>/
3 tmux new-session maint-<id>             ──►    run.py execute: serve -> generate -> grade -> analyze
4 every 30 s: read status.json            ◄──    runs/<id>/status.json
5 rsync results back (not bundle, machine.json) ◄── runs/<id>/{responses,grades,report,logs,...}
```

The run lives in the tmux session on the GPU machine, not in your terminal. Closing the laptop or losing the connection does not stop it.

| Command | Does |
|---|---|
| `run ... --detach` | start the run and return immediately |
| `status --run-id ID` | the remote `status.json` and whether the session is still alive |
| `fetch --run-id ID` | copy results back now (safe at any time; partial results are fine) |
| `stop --run-id ID` | kill the session and stop **only** the vLLM server this run started |
| `run ...` again, same `--run-id` | resume: saved answers and grades are kept; only missing work is done |

`run` exits non-zero if the pipeline did not complete; the reason is in `runs/<id>/logs/execute.log` and `status.json`.

**Run IDs are permanent.** A run directory belongs to exactly one frozen bundle. Re-running with the same ID but a changed config, cohort, pair, model file or public profile setting (GPU type, sandbox) is refused ("already exists with different content"). Use a new ID. Private settings (ssh, paths) may change between resumes.

## SSH setups

`run.py` calls plain `ssh` and `rsync -e ssh`, with the profile's `ssh.target` and `ssh.options`. Anything `ssh` can do works. Usually that means a `~/.ssh/config` entry:

```
Host mybox
    HostName gpu1.cs.example.edu
    User me
    ProxyJump me@bastion.example.edu        # if the server is only reachable through a gateway
    ControlMaster auto                      # reuse one connection (fewer 2FA prompts)
    ControlPath ~/.ssh/cm-%r@%h:%p
    ControlPersist 4h
```

Then `--ssh mybox` is all `init-server` needs. With 2FA or a password, open one connection first (`ssh mybox`, keep it open) so `ControlMaster` lets later connections reuse it. `run.py` cannot answer prompts.

Two environment variables override the profile for one shell, for unusual setups: `MAINT_SSH_TARGET` (replaces `ssh.target`) and `MAINT_SSH_OPTIONS` (extra options, shell-quoted).

**Running directly on the GPU machine.** Clone the repo there and run `init-server --name here` without `--ssh`. The profile then has no `ssh` block, so `run` executes on that machine: in your terminal, or with `--detach` in a tmux session `maint-<run-id>` that keeps going after you log out (`status --run-id ID` shows whether it is still running).

## Shared GPUs

Lab GPUs are shared. Before starting:
- `doctor --model NAME` checks that the profile's GPU has the model's memory budget free right now. `init-server` warns if the GPU is in use.
- The serve stage refuses to start unless the model's budget (`serve.gpu_memory_mib`) plus 1 GiB is free ("not enough free GPU memory ... Wait, or use another GPU/machine"). It never squeezes in next to someone else's job.
- If one machine is busy, create a profile for another one (`init-server --name other --ssh other`) and pass `--server` for that run. A packaged bundle is tied to its profile, so use a new run ID on the other machine.
- On a multi-GPU machine, `init-server --gpu N` selects the GPU (`CUDA_VISIBLE_DEVICES`).

The vLLM server listens on `127.0.0.1` only and is stopped when the run ends, fails, or is stopped. `stop` only kills a process whose PID **and** start time match what this run recorded, so it never touches other users' processes.

## How long and how big

The figures below were measured with vLLM 0.34 on lab GPUs (2026-11-23):
- vLLM startup: about 2 minutes (7B AWQ and 9B bf16, both with `--enforce-eager`).
- Smoke generation: 8 requests in 14 s (Qwen2.5-Coder-7B-AWQ, RTX A5000), 320 s (Qwen3.5-9B with thinking, 650-11,000 thinking tokens per answer, RTX A5000).
- Grading: about 0.05 s per Python answer and a few seconds per Java answer, run 8 at a time.

Request counts per config:

| Config | Pairs | Tasks | Requests |
|---|---|---|---|
| `smoke`, `smoke-reasoning` | 3 | 4 | 8 |
| `main-tier-a`, `main-tier-a-reasoning` and `timing-tier-a` | 37 | 39 | 390 |
| `main-usable`, `main-usable-reasoning` | 113 | 117 | 1,170 |

Each config has 5 answers per variant, except the smoke configs, which have 1. Every config has `limits` (maximum requests, maximum output tokens) that packaging checks before anything starts. Timing mode sends one request at a time, so it takes much longer than throughput mode.

## Troubleshooting

| Symptom | Where to look / what to do |
|---|---|
| `could not probe` / `remote command failed (255)` | `ssh <target> true` must work non-interactively; check keys, `ProxyJump`, an open ControlMaster |
| `not enough free GPU memory` | someone else is using the GPU: wait, `--gpu`, or another machine |
| `model ... is not on this machine` | `run.py setup-server --server NAME --model MODEL` downloads it (models on `/scratch` are per machine) |
| `needs ... MiB of GPU memory; this GPU has ...` | the model is too large for this GPU (`run.py models` lists each model's budget) |
| `port ... is in use` | another vLLM (possibly yours) is running: `stop` the old run, or change `port` in the profile |
| `vLLM exited during startup` | `runs/<id>/logs/vllm-*.log` (after `fetch`; logs stay on your computer and are not committed); typical causes: CUDA/driver mismatch, not enough memory |
| `prompts do not fit` | the preflight found prompt + `max_output_tokens` > the model's `serve.max_model_len`; nothing was sent |
| `grading.sandbox is "bwrap" but ...` / doctor `bwrap sandbox works` FAIL | install bubblewrap; the kernel must allow unprivileged user namespaces |
| stage `needs_attention` | `status.json` has the reason; failed requests are in `errors/`; re-run the same command to retry only those |
