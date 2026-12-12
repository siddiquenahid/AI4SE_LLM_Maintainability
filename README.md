# How Does Code Maintainability Affect LLM Performance?

Md Nahid Siddique and Quan Vo, William & Mary (CSCI 680, AI for Software Engineering, Fall 2026).

We give code LLMs the same task twice: once on the original code (v0) and once on a rewrite (v1) that behaves
exactly the same but is harder to maintain in one way: worse identifier names, more complex control flow, worse
decomposition, or duplicated code. 507 tasks from SWE-bench Verified, FeatBench, HumanEvalFix, MBPP+, CanItEdit and
SWE-Refactor; five open-weight models; 21,294 graded answers. A further 136 SWE-bench pairs degrade two to four
properties in the same file (5,712 more answers).

Main results: no rewrite changes pass rates significantly; reasoning models spend more reasoning tokens on the
rewritten code (about 11% more on renamed SWE-bench code for gpt-oss and Qwen3.6); and the models do not agree on
which tasks a rewrite makes harder. Degrading several properties at once is no harder for the models than degrading
one.

## Repository

| Folder | Contents |
|---|---|
| `data/answers/` | One table per model, one row per graded answer: task, version (v0/v1), repetition, seed, passed, token counts (`answers-<model>.csv`; combined-change runs: `answers-allfour-<model>.csv`) |
| `data/raw/` | Every prompt, model response and grade of the five models (compressed run folders) |
| `analysis/` | The scripts that turn the answers into the result tables |
| `results/` | The result tables (made by `analysis/`) |
| `pipeline/` | The code that built the tasks, ran the models and graded the answers, with all tasks in `pipeline/pairs/` |
| `reproduce.py` | Rebuilds every result table and checks it against the committed one |

## What you need

No Python packages are needed for any task: all code uses the Python standard library only.

| Task | Machine | What to install |
|---|---|---|
| Reproduce the result tables (`python3 reproduce.py`) | any computer | Python 3.12 or newer |
| Rebuild the answer tables from the raw data (`python3 reproduce.py --raw`) | any computer | Python 3.12 or newer, 1.5 GB of free disk |
| Check the pipeline without a GPU (unit tests, `pairs validate`) | any computer | Python 3.12 and Java 17 or newer |
| Rerun the models | your computer + a Linux GPU machine | see [`pipeline/README.md`](pipeline/README.md#requirements) |

## Reproduce the results

```sh
python3 reproduce.py
```

This reruns all analysis scripts on `data/answers/` and compares every file in `results/` with the
committed version. Expected last line: `ALL RESULTS REPRODUCED`. Tiny rounding differences between computers are
allowed.

To also rebuild the answer tables from the raw model responses and grades (needs 1.5 GB of free disk):

```sh
python3 reproduce.py --raw
```

## Data

**Tasks.** Each pair is a folder in `pipeline/pairs/` with the original code (`v0.*`), the rewrite (`v1.*`), the
difference (`change.patch`), metadata (`pair.json`) and, per task, the exact prompts (`tasks/<type>/prompt.v0.txt`,
`prompt.v1.txt`). The pairs of the study are listed in `pipeline/cohorts/`:
`swebench-oneshot.txt` (SWE-bench, rule-based LibCST rewrites), `swebench-haiku-oneshot.txt` (SWE-bench, Claude
Haiku 5.5 rewrites), `repo-generated.txt` (SWE-bench and FeatBench, LibCST) and `usable.txt` (single-function and Java
tasks). Every rewrite passed behavior checks: same tests pass, same inputs give the same outputs.

**Combined-change pairs.** `swebench-all-four-oneshot.txt` (71 LibCST pairs) and
`swebench-haiku-all-four-oneshot.txt` (65 Claude Haiku pairs) list SWE-bench pairs (`pipeline/pairs/*-all-four*`)
whose v1 has 2, 3 or 4 of the four changes in the same file, under the same checks. They share their original code
with the one-change pairs, so `analysis/analyze_allfour.py` compares each combined rewrite with the single rewrites
of the same code (`results/allfour/`).

**Answers.** The columns of `data/answers/answers-<model>.csv` are described at the top of
`analysis/build_tables.py`.

**Models.** All served with vLLM 0.34.0. Repetition *r* uses seed 17 + *r*; v0 and v1 always share the seed.

| Model | Thinking | Repetitions | Decoding | Raw run folders |
|---|---|---|---|---|
| Qwen3-Coder-30B-A3B-Instruct (AWQ) | no | 5 | SWE-bench/FeatBench: T 0.2, top_p 0.95; others: T 0.7, top_p 0.8, top_k 20 | `swe-oneshot-001`, `swe-haiku-oneshot-001`, `repo-oneshot-001`, `usable-qwen3coder-001` |
| Qwen3.6-35B-A3B (FP8) | yes | 5 | T 0.6, top_p 0.95, top_k 20 | `q36-main-001` |
| Qwen3.8-27B (FP8), reasoning effort medium | yes | 3 | T 1.0, top_p 0.95, top_k 20 | `q38-main-med-001` |
| gpt-oss-120b, reasoning effort medium | yes | 3 | T 1.0, top_p 1.0 | `goss-main-med-001` |
| Devstral-Small-2-24B-Instruct-2512 (FP8) | no | 5 | T 0.15, top_p 1.0 | `devstral-main-001` |

The combined-change pairs were answered by every model with the settings of its main run (same decoding, output
limit, repetitions and seeds; v0 answered again): `allfour-qwen3coder-001`, `allfour-q36-001`, `allfour-q38-med-001`,
`allfour-goss-med-001`, `allfour-devstral-001`.

Each raw run folder has a `README.md` with its exact settings and hardware, and `bundle/config.json` with the frozen
configuration.

## Rerun the models

See [`pipeline/README.md`](pipeline/README.md). This needs a Linux machine with NVIDIA GPUs. A rerun can differ by a
few percentage points from ours, because batched GPU inference is not bit-exact; the study's comparisons are always
v0 against v1 within the same run.

## License

MIT (see `LICENSE`). Code and tasks taken from the benchmarks and their open-source projects keep their original
licenses.
