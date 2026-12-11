# SWE-bench and FeatBench experiments (repository-scale tasks)

This folder holds the repository-scale part of the study that the proposal describes (sections 4–5):
- **bug repairs** from SWE-bench Verified;
- **feature additions** from FeatBench-Verified;
- each on the original repository and on variants that change one maintainability property;
- solved by an agent.

The single-file study in the rest of the repo (`pairs/`, `stages/`) is separate and unchanged.

**Everything new lives in this folder**, so it never collides with the main repository's files. What the main
pipeline needs to run it (new pairs, the `repo-tests` grader, agent mode, configs, the generated single-file
variants) is in `pipeline/`, at the same paths as in the main repository. `python3 swebench_featbench/pipeline/run.py`
takes the usual `run.py` arguments and runs them on the main repository plus these additions; see `pipeline/README.md`.
Runs go to `runs/` here.

> **Full SWE-bench (all 299 eligible tasks): see [`swe_bench/README.md`](swe_bench/README.md).** 508 pairs made
> with four LibCST rules, 300 accepted by the five behavior checks, 231 ready to run (152 one-shot:
> `configs/swebench-oneshot.json`). Claude Haiku 5.5 made the same four properties as a comparison: 609 pairs,
> 410 accepted, 315 ready (195 one-shot). That guide explains how to run them and how they were made.

| Step | Folder | Status |
|---|---|---|
| 1. Choose 25 SWE-bench + 25 FeatBench tasks that run without Docker | `selection/` | **done** (2026-11-23): `tasks/` |
| 2. Rule-based variants (LibCST) + behavior checks, including a differential test; only changes the tests call are kept | `variants/` (file level, **chosen**); `variants_function_level/` (alternative, and the scoping code); results in `variants_results/`, pilots in `pilot/` | **done for all 50 tasks** (2026-11-24): 74 of 200 variants accepted, 38 tasks have at least one; see `variants_results/README.md`. Run it with `pipeline/run.py repo-variants` (below) |
| 3. LLM-made variants under the same checks; compare with the rule-based ones | `variants/` | planned (generator model not decided) |
| 4. Model runs on the original and on each variant | `pipeline/`: `pairs/repo-*`, `configs/repo-oneshot.json` | **one-shot ready** (2026-11-24): 43 accepted variants as pairs, graded by the benchmark tests (`pipeline/README.md`, "Repository tasks"); the other 31 need agent mode (planned) |
| 5. Analysis | `analysis/` | planned |

## Step 1: task selection

The lab machines have no Docker, so every task runs in a plain `uv` virtual environment:
- **SWE-bench:** the official per-task `environment.yml` (exact Python version and pinned packages).
- **FeatBench:** it publishes no recipe, so the repository's own `pyproject.toml` is installed. Dependencies are resolved as of the task's creation date (`uv --exclude-newer`), with its optional extras and requirements files.

**A task is usable when it reproduces.** After the task's test patch is applied:
- every `FAIL_TO_PASS` test fails before the gold patch and passes after it;
- every checked `PASS_TO_PASS` test passes both times.

Notes on the checks:
- **SWE-bench** checks the test files changed by the test patch, as the SWE-bench harness does.
- **FeatBench** lists its whole test suite as `PASS_TO_PASS`, up to 3,300 tests. Only the ones in the files that contain the `FAIL_TO_PASS` tests are checked. The number checked is recorded.
- Some SWE-bench `FAIL_TO_PASS` entries already pass before the fix. That is a known artifact of SWE-bench's log parser. Such an entry is recorded, and the task still counts when the other entries flip.

**Selection rule**, fixed before any agent run:
1. Each benchmark's eligible tasks are put in a seeded random order (seed 20261123). The 30 tasks of the first feasibility probe stay at the front.
2. Walk that order and accept a task if it reproduces and its repository is below the cap: at most **10 per repository for SWE-bench** and **6 per repository for FeatBench**.
3. Stop at **25 per benchmark**.

The result depends only on the order and the reproduction outcomes, not on timing.

**Documented exclusions**, before probing:

| Excluded | Reason |
|---|---|
| SWE-bench astropy, matplotlib, scikit-learn | they need compiled extensions built from old sources |
| SWE-bench Django < 4.0 (113 tasks) | they need Python 3.6, which `uv` cannot install |
| FeatBench conan tasks whose `FAIL_TO_PASS` tests are under `test/functional/` (10) | they need external build tools (`cmake`, `meson`) |

Tasks that don't reproduce are recorded with the reason. For example:
- SWE-bench xarray needs the system library ecCodes;
- smolagents needs Apple's `mlx`.

**Data revisions** used for the selection:

| Source | Revision |
|---|---|
| `princeton-nlp/SWE-bench_Verified` (Hugging Face) | `c104f840cc67f8b6eec6f759ebc8b2693d585d4a` |
| `PGCodeLLM/FeatBench-Verified` (Hugging Face) | `6c4cc1cec3b85e07ca23d6bc41d8a9a20e5eaa90` |
| `SWE-bench/SWE-bench` (environment.yml recipes) | `02e7a74ffd0b707aab73d203fe87bdc7c76afc8e` |

### Result (2026-11-23)

| Benchmark | Walked | Accepted | Did not reproduce | Skipped (repository at cap) | Repositories of the 25 |
|---|---|---|---|---|---|
| SWE-bench Verified | 73 | **25** | 20 | 28 | sympy 10, django 10, sphinx 2, xarray 2, flask 1 |
| FeatBench-Verified | 40 | **25** | 7 | 8 | conan 6, aiogram 4, mesa 3, smolagents 3, PyBaMM 2, starlette 2, openai-agents 1, xarray 1, datasets 1, instructlab 1, dvc 1 |

The proposal asked for eight repositories per benchmark. FeatBench reaches 11. SWE-bench reaches 5: the pure-Python repositories that run without Docker are few, and Django and SymPy hit the cap of 10. Report this deviation.

Files:

| File | Contents |
|---|---|
| `tasks/index.json` | the 50 tasks: benchmark, id, repository, rank in the selection, folder |
| `tasks/<swe-bench|featbench>/<id>/` | one folder per task: `task.json` (repository, base commit, `FAIL_TO_PASS`, `PASS_TO_PASS`, Python version, pinned packages, and what the probe saw: test files, `PASS_TO_PASS` tests checked, install notes, timings), `gold.patch`, `test.patch` (hidden from the agent), `environment.yml` (SWE-bench recipe) |
| `selection/candidate-order.json` | seed, caps, data revisions and the full candidate order |
| `selection/results/selection.json` | the walk: accepted, rejected (with reason) or skipped, for every candidate up to the stopping point |
| `selection/results/results.jsonl` | every probe result |
| `selection/results/results-earlier-rounds.jsonl` | the three feasibility rounds before the probe fixes (kept as a record) |

Probe fixes made during the feasibility rounds, before the selection; all are in `probe.py`:
- add the final newline that FeatBench patches lack;
- install the recipe's pinned `setuptools`/`wheel`;
- install dependencies the recipe leaves out, under its pins;
- resolve FeatBench dependencies as of the task date;
- install optional extras and requirements files;
- read Django results that share a line;
- match parametrized and truncated test names;
- accept the SWE-bench "passes before too" artifact.

```sh
# on the controller: ordered candidates (downloads public benchmark metadata)
python3 swebench_featbench/selection/candidates.py candidates.json --first first-probe-tasks.json
# on the GPU machine (CPU only; put the work folder on a local scratch disk):
python3 probe.py --select candidates.json --work WORK --jobs 6     # -> WORK/results.jsonl, WORK/selection.json
```

Both scripts use only the standard library; the probe needs `git`, `uv` and network access to GitHub and PyPI. The probe runs benchmark code (trusted repositories), not model output. Results written here replace paths with `<work>` / `<home>`.

## Step 2: making the rule-based variants (one command)

`pipeline/run.py repo-variants` makes and checks the four LibCST variants of every task on one lab machine. It uses the CPU only: no GPU, no model.

```sh
python3 swebench_featbench/selection/fetch_texts.py                  # once per clone: the issue texts (not in git)
python3 swebench_featbench/pipeline/run.py repo-variants --server NAME --run-id rv-001 --detach   # all 50 tasks; --only ID,ID
python3 swebench_featbench/pipeline/run.py repo-variants --server NAME --run-id rv-001 --status
python3 swebench_featbench/pipeline/run.py repo-variants --server NAME --run-id rv-001 --fetch    # -> swebench_featbench/variants_runs/rv-001/
```

What it does on the machine (`variants/run_variants.py`). Each step is recorded in `runs/<id>/status.json` there:

1. **LibCST environment.** LibCST 1.8.6 on Python 3.13, installed by `uv` from `pipeline/construction/variants/requirements.lock`, with every file's hash checked. It is built once, next to the vLLM environment. Lab machines share the home folder, so all of them use one copy.
2. **Task environments.** Each task's repository and `uv` environment, built by `selection/probe.py` from the task folder, only when missing.
   - A newly built task must reproduce again: its `FAIL_TO_PASS` tests fail before the gold patch and pass after it.
   - A task that does not reproduce is left out and listed in `environments.json`.
   - The environments go on the local disk, next to the model folder, about 0.3 GB per task. A profile can point elsewhere with `"repo_work"`.
3. **Variants.** `variants/repo_variants.py`: the four rules and the five checks, with the same settings for every task.

Re-running the same command resumes. Ready environments are kept, and the variants are made again. The fetched results leave out logs and per-task test output, which hold machine paths.

**Needed on the machine:** `git`, `uv` (`init-server` records it), Python ≥ 3.12, and network access to GitHub and PyPI for the first build.

**Checked on 2026-11-24.** Two small runs were made with this command:

| Run | Machine | What it shows | Result |
|---|---|---|---|
| `rv-check-existing` | the machine that made `variants_results/` | django-14792, reusing its environment | 4 of 4 variants identical to `variants_results/` |
| `rv-check-fresh` | a lab machine with nothing set up | flask-5014, building the environment from scratch | environment reproduced; 2 of 2 variants identical, 2 not applicable as before |
