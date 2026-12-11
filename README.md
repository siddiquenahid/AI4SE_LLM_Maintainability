# How Does Code Maintainability Affect LLM Performance?

Md Nahid Siddique and Quan Vo, William & Mary (CSCI 680, AI for Software Engineering, Fall 2026).

We give code LLMs the same task twice: once on the original code (v0) and once on a rewrite (v1) that behaves
exactly the same but is harder to maintain in one way: worse identifier names, more complex control flow, worse
decomposition, or duplicated code. 507 tasks from SWE-bench Verified, FeatBench, HumanEvalFix, MBPP+, CanItEdit and
SWE-Refactor; four open-weight models; 16,224 graded answers.

Main results: no rewrite changes pass rates significantly; reasoning models spend more reasoning tokens on the
rewritten code (about 11% more on renamed SWE-bench code for gpt-oss and Qwen3.6); and the models do not agree on
which tasks a rewrite makes harder.

## Repository

| Folder | Contents |
|---|---|
| `data/answers/` | One table per model, one row per graded answer: task, version (v0/v1), repetition, seed, passed, token counts |
| `data/raw/` | Every prompt, model response and grade of the four models (compressed run folders) |
| `analysis/` | The scripts that turn the answers into the result tables |
| `results/` | The result tables (made by `analysis/`) |
| `pipeline/` | The code that built the tasks, ran the models and graded the answers, with all tasks in `pipeline/pairs/` |
| `reproduce.py` | Rebuilds every result table and checks it against the committed one |

## Reproduce the results

Needs only Python 3.12 or newer (standard library, no packages to install).

```sh
python3 reproduce.py
```

This reruns all analysis scripts on `data/answers/` (about 2 minutes) and compares every file in `results/` with the
committed version. Expected last line: `ALL RESULTS REPRODUCED`.

To also rebuild the answer tables from the raw model responses and grades (about 5 minutes, 1.5 GB of free disk):

```sh
python3 reproduce.py --raw
```

## Where each result comes from

| Result in the report | File |
|---|---|
| Table 1: the 507 tasks | `results/task_level/task_index.csv` (one row per task) |
| Table 2, panel A: pass rate on the original code | `results/main/TABLES.md`, section C |
| Table 2, panels B and C: pooled change in pass rate and reasoning tokens | `results/task_level/SUMMARY.md`, section 2 |
| Table 3: main tested groups (Holm-corrected) | `results/task_level/SUMMARY.md`, section 1 |
| Table 4: Claude Haiku vs LibCST rewrites of the same problems | `results/main/TABLES.md`, section B |
| Answers that pass on only one version (flips) | `results/robustness-reps3/REPORT.md`, section 3 |
| Rewrites that touch the function being fixed | `results/robustness-reps3/REPORT.md`, section 2 |
| Output length follows input length (Qwen3-Coder) | `results/task_level/SUMMARY.md`, section 4 |
| Models disagree on which tasks get harder | `results/task_level/SUMMARY.md`, section 4 |
| Rewrite effect does not differ between models | `results/main/TABLES.md`, section C |
| SWE-bench effects with 95% intervals | `results/swe-variants-ci/`, `results/swe-variants-ci-reps3/` |

## Data

**Tasks.** Each pair is a folder in `pipeline/pairs/` with the original code (`v0.*`), the rewrite (`v1.*`), the
difference (`change.patch`), metadata (`pair.json`) and, per task, the exact prompts (`tasks/<type>/prompt.v0.txt`,
`prompt.v1.txt`). The pairs of the study are listed in `pipeline/cohorts/`:
`swebench-oneshot.txt` (SWE-bench, rule-based LibCST rewrites), `swebench-haiku-oneshot.txt` (SWE-bench, Claude
Haiku 5.5 rewrites), `repo-generated.txt` (SWE-bench and FeatBench, LibCST) and `usable.txt` (single-function and Java
tasks). Every rewrite passed behavior checks: same tests pass, same inputs give the same outputs.

**Answers.** The columns of `data/answers/answers-<model>.csv` are described at the top of
`analysis/build_tables.py`.

**Models.** All served with vLLM 0.34.0. Repetition *r* uses seed 17 + *r*; v0 and v1 always share the seed.

| Model | Thinking | Repetitions | Decoding | Raw run folders |
|---|---|---|---|---|
| Qwen3-Coder-30B-A3B-Instruct (AWQ) | no | 5 | SWE-bench/FeatBench: T 0.2, top_p 0.95; others: T 0.7, top_p 0.8, top_k 20 | `swe-oneshot-001`, `swe-haiku-oneshot-001`, `repo-oneshot-001`, `usable-qwen3coder-001` |
| Qwen3.6-35B-A3B (FP8) | yes | 5 | T 0.6, top_p 0.95, top_k 20 | `q36-main-001` |
| Qwen3.8-27B (FP8), reasoning effort medium | yes | 3 | T 1.0, top_p 0.95, top_k 20 | `q38-main-med-001` |
| gpt-oss-120b, reasoning effort medium | yes | 3 | T 1.0, top_p 1.0 | `goss-main-med-001` |

Each raw run folder has a `README.md` with its exact settings and hardware, and `bundle/config.json` with the frozen
configuration.

## Rerun the models

See [`pipeline/README.md`](pipeline/README.md). This needs a Linux machine with NVIDIA GPUs. A rerun can differ by a
few percentage points from ours, because batched GPU inference is not bit-exact; the study's comparisons are always
v0 against v1 within the same run.

## License

MIT (see `LICENSE`). Code and tasks taken from the benchmarks and their open-source projects keep their original
licenses.
