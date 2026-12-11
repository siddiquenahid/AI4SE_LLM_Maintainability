# Code maintainability and LLM effort: reproduction package

Does less maintainable code make a code LLM work harder or fail more often, even when the code's behavior is the same?

Each **pair** in this repo is two versions of one program, `v0` and `v1`. They behave the same but differ in one maintainability factor, for example naming, nesting, indirection, extracted or inlined methods, or duplication. The model gets the same task on both versions. The experiment compares **v1 − v0** in:
- correctness;
- output tokens, the main effort measure;
- request time.

Everything needed to rerun the experiment is here: the pairs, prompts, graders, a five-stage pipeline, and setup scripts for a Linux GPU machine.

| | |
|---|---|
| Pairs / tasks | 167 pairs, 189 tasks, from CanItEdit, HumanEvalFix, HumanEval+, MBPP+, SWE-Refactor (Java) |
| Recommended | 113 pairs in tiers A (37) / B (66) / C (10): see `docs/TIERS.md` (a recommendation, with a disclaimer) |
| Task types | Q&A by tracing, bug repair, feature edit, masked completion |
| Models | plug-in files `models/<name>.json` (pinned revision and file hashes): Qwen2.5-Coder-7B-Instruct-AWQ (first runs), Qwen3.8-27B-FP8 and Qwen3.5-9B (reasoning); add more with `run.py add-model` (`docs/MODELS.md`) |
| Inference | one model-independent vLLM 0.34.0 environment, hash-locked (`stages/setup/requirements.lock`) |
| Requirements | controller: Python ≥ 3.12, standard library only. GPU machine: Linux, NVIDIA GPU with driver ≥ 580 and enough memory for the model, bubblewrap, JDK ≥ 17 |

## Quick start

**Team members: start with `GETTING_STARTED.md`** (step by step on a lab GPU machine, including the one-command machine setup).

```sh
# 0. on your computer: tests and grader self-check (no GPU needed)
python3 -m unittest discover -s tests
python3 run.py graders selftest

# 1. describe your GPU machine (inspects it, writes the private profile local/servers/mybox.json)
python3 run.py init-server --name mybox --ssh mybox
python3 tools/check_private.py --install-hook        # once per clone: commits are checked for private data

# 2. build the vLLM environment there (once, ~12 GB) and download a model, then check everything
python3 run.py models                                # the available models
python3 run.py setup-server --server mybox --model qwen3.8-27b-fp8
python3 run.py doctor       --server mybox --model qwen3.8-27b-fp8

# 3. smoke test (8 requests, a few minutes), then the real run
python3 run.py run --config configs/smoke-reasoning.json      --model qwen3.8-27b-fp8 --server mybox --run-id smoke-001
python3 run.py run --config configs/main-tier-a-reasoning.json --model qwen3.8-27b-fp8 --server mybox --run-id tierA-001 --detach
python3 run.py status --run-id tierA-001
python3 run.py fetch  --run-id tierA-001             # -> runs/tierA-001/report/REPORT.md

# 4. free the disk when done with a model
python3 run.py remove-model --server mybox --model qwen3.8-27b-fp8
```

The experiment config says **what** runs, `--model` **which model** (`models/<name>.json`), and the server profile (`--server`, or `$MAINT_SERVER`) **where**. A new model needs only a new model file, not a new environment (`docs/MODELS.md`). Profiles are private: they live in the git-ignored `local/` folder, and runs record only their public settings (`docs/PRIVACY.md`).

Working directly on a lab GPU machine needs no SSH setup: clone the repo there, `python3 run.py init-server --name here`, then the same commands with `--server here` (add `--detach` to `run` so it survives logging out).

## Documentation

| Document | Covers |
|---|---|
| `GETTING_STARTED.md` | step-by-step guide for team members: machine profile, setup, runs, cleanup, editing pairs |
| `docs/SETUP.md` | controller and GPU machine requirements, `init-server`, `setup-server`, `doctor`, profile fields |
| `docs/MODELS.md` | model files, adding a model (`add-model`), recommended sampling, upgrading vLLM |
| `docs/REMOTE.md` | running over SSH, status/fetch/stop/resume, shared GPUs, troubleshooting |
| `docs/PRIVACY.md` | where private settings live (`local/`), what runs record, the commit check |
| `docs/PIPELINE.md` | the five stages, experiment configs, design decisions (seeds, schedule, sandbox), analysis |
| `docs/PAIRS.md` | pair layout, cohorts, adding or dropping pairs |
| `docs/TASKS.md` | what each task type asks and what the model must return |
| `docs/GRADERS.md` | how answers are graded; dataset tests vs study-added checks |
| `docs/TIERS.md` | the tier recommendation per pair, with reasons |
| `contracts/README.md` | every file the stages exchange, field by field |
| `docs/provenance/` | verification records (graders, pipeline, live runs) and the review files behind the tiers |
| `CLAUDE.md` | rules for AI coding agents working in this repo |

## Layout

```
run.py              single entry point (run.py --help)
stages/             package, serve, generate, grade, analyze (+ setup/: profile builder, vLLM lock file, model download)
models/             one file per model: pinned snapshot + file hashes, vLLM launch settings, recommended sampling
configs/            experiment configs; configs/servers/ = profile templates only
local/              YOUR private settings (server profiles in local/servers/); git-ignored, never committed
cohorts/            pair lists (tier-a, tier-ab, usable, all, smoke)
pairs/              167 pairs: code, prompts, private grading material
graders/            10 grader families (vendored study code) + self-test
tests/              pipeline tests with a fake OpenAI server; profile-builder tests
tools/              build_tiers.py (tiers + cohorts from the review files), check_private.py (commit check)
construction/       one-time scripts that exported pairs and graders from the original study workspace
docs/               documentation and provenance
runs/               recorded run directories (committed; see runs/README.md)
```

## Status (2026-11-23)

| Verified | Record |
|---|---|
| Graders: 1180/1180 known-answer verdicts; identical verdicts to the original study graders; macOS + Linux, Python 3.12–3.14, JDK 17/25 | `docs/provenance/grader-verification.md` |
| Pipeline without a model: end-to-end tests, sandboxed grading of all 117 recommended tasks (234/234), sandbox containment, replay of 24 real answers | `docs/provenance/pipeline-verification.md` |
| Live smoke run on a lab GPU server: 8/8 answers, 0 errors, vLLM started and stopped cleanly | `docs/provenance/pipeline-verification.md` |
| Main runs with Qwen2.5-Coder-7B-AWQ (Tier A, usable, timing; 2026-11-18) | `runs/README.md` |
| vLLM 0.34 environment: 7B smoke answers byte-identical to vLLM 0.11.2; reasoning pipeline (Qwen3.5-9B, thinking) end to end | `docs/provenance/pipeline-verification.md` |

Not done yet: runs with Qwen3.8-27B-FP8 (needs a free 48 GB GPU).
