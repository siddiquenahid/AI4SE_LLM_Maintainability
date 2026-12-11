# Replication package: How Does Code Maintainability Affect LLM Performance?

Md Nahid Siddique and Quan Vo. CSCI 680 (AI for Software Engineering) final report, William & Mary, Fall 2026.

**Question.** If code is rewritten to be harder to maintain, but still behaves the same, do code LLMs solve it less
often, or spend more effort on it? We pose each of 507 one-shot tasks twice, once on the original code (v0) and once on
a behavior-preserving rewrite (v1) that degrades one of: identifier naming, control flow, decomposition, duplication.
Four open-weight models answered both versions with matched seeds: 16,224 graded answers.

**Main findings** (Section 4 of the report):
1. No rewrite changes pass rates significantly after Holm correction.
2. Renaming raises reasoning tokens on SWE-bench by about 11% for gpt-oss and Qwen3.6 (significant after Holm);
   on human-reviewed single-function degradations all three reasoning models spend 8-23% more reasoning tokens
   (exploratory, pooled).
3. The models do not agree on which tasks a rewrite makes harder.

---

## Purpose

This package lets anyone check every number in the report and rerun the study. It contains the code, the 507 tasks
(original and rewritten code, prompts, graders), every model answer with its grade, and the scripts that turn the
answers into the report's tables.

Badges we aim for (ACM Artifact Review and Badging v1.1):
- **Available:** the package is public with a permanent DOI.
- **Functional / Reusable:** documented, complete, and exercisable: one command rebuilds all tables and compares
  them with the shipped ones (Level 1 below, about 2 minutes on a laptop); the pipeline that produced the data is
  included with its tests and documentation.

## Provenance

- Code and data come from the project repository at the state the report was written (December 2026). The folder
  [`study/`](study/) keeps that repository's layout, so all paths in its documentation work unchanged.
- Each model answer is stored with the exact request, seed, server-reported token counts and grade
  (`data/raw/`, see [Data](#data)).

## Data

| What | Where | Size |
|---|---|---|
| Tasks: 503 pairs behind the 507 tasks (original v0, rewrite v1, change patch, metadata) | `study/pairs/` (113 single-function and Java pairs), `study/swebench_featbench/swe_bench/pairs/` (347 SWE-bench pairs), `study/swebench_featbench/pipeline/pairs/repo-*` (43 SWE-bench and FeatBench pairs) | ~90 MB |
| SWE-bench / FeatBench task records (issue text, gold and test patches, environment spec) | `study/swebench_featbench/swe_bench/tasks/` | 9 MB |
| Which pairs form each task set (cohorts) | `study/cohorts/usable.txt`, `study/swebench_featbench/swe_bench/cohorts/`, `study/swebench_featbench/pipeline/cohorts/` | small |
| **Answer tables**: one row per graded answer (model, task, variant, repetition, seed, pass, token counts) | `study/swebench_featbench/results/answers-<model>.csv` | 8 MB |
| Analysis outputs the report cites | `study/swebench_featbench/results/analysis/`, `.../results/task_level/`, `study/swebench_featbench/analysis/` | 25 MB |
| **Raw runs** of the four main models: frozen prompts (`bundle/`), every response, every grade | `data/raw/<run>.tar.gz` (parts of 90 MB; unpack with `tools/verify.py unpack`) | see `data/raw/` |

Column definitions of the answer tables are at the top of
[`study/swebench_featbench/results/build_tables.py`](study/swebench_featbench/results/build_tables.py). The run
folders and their settings are described in [`study/docs/RUNS.md`](study/docs/RUNS.md).

Model runs (all served with vLLM 0.34.0):

| Model | Thinking | Repetitions | Decoding | Raw run folders |
|---|---|---|---|---|
| Qwen3-Coder-30B-A3B-Instruct (AWQ) | no | 5 | new pairs T 0.2, top_p 0.95; old pairs T 0.7, top_p 0.8, top_k 20 | `swe-oneshot-001`, `swe-haiku-oneshot-001`, `repo-oneshot-001`, `usable-qwen3coder-001` |
| Qwen3.6-35B-A3B (FP8) | yes | 5 | T 0.6, top_p 0.95, top_k 20 | `q36-main-001` |
| Qwen3.8-27B (FP8), reasoning effort medium | yes | 3 | T 1.0, top_p 0.95, top_k 20 | `q38-main-med-001` |
| gpt-oss-120b, reasoning effort medium | yes | 3 | T 1.0, top_p 1.0 | `goss-main-med-001` |

Repetition *r* uses seed 17 + *r* for every model, and v0 and v1 of a task always share the seed.

`answers-devstral-small-2-24b.csv` is a fifth model run after the report's analysis (follow-up; not in the report's
tables). It is included because the current analysis scripts read it; the four-model results do not depend on it.

## Setup

| Level | What it checks | Needs | Time |
|---|---|---|---|
| **1. Tables** | every table and number in the report, rebuilt from the answer tables | Python ≥ 3.11 (standard library only), any OS, 300 MB disk | ~2 min |
| **2. Answer tables** | the answer tables, rebuilt from the raw responses and grades | Level 1 + 2 GB free disk | ~5 min |
| **3. Grading** | re-grade answers by running the benchmarks' tests in a sandbox | Linux, bubblewrap, JDK ≥ 17, about 20 GB for the SWE-bench/FeatBench task environments | hours |
| **4. Model runs** | rerun the models | Linux GPU machine(s), NVIDIA driver ≥ 580, vLLM 0.34.0 (hash-locked); we used 1x RTX A5000 (Qwen3-Coder), 2-8x RTX 5000 Ada (Qwen3.6), 6x RTX 5000 Ada (Qwen3.8), 10x RTX A4000 (gpt-oss) | days |

Levels 1 and 2 need nothing but Python. Optional container (Python 3.12; it also runs the pipeline's unit tests):

```sh
docker build -t maint-llm .
docker run --rm maint-llm                       # runs Level 1
```

## Usage

### Level 1: rebuild every table (start here)

```sh
python3 tools/verify.py manifest     # all files present and unchanged (sha256)
python3 tools/verify.py tables       # rerun the 8 analysis steps, compare every output with the shipped one
```

Expected end of the output: `ALL OUTPUTS REPRODUCED`. Each output is reported as one of:
- `identical`: byte for byte;
- `same content (only the order of keys differs)`: JSON files whose key order follows Python's hash seed;
- `same up to float rounding`: values differ only beyond the 9th significant digit;
- `same content, except N Monte Carlo p-value(s) ...`: with Python 3.12 or newer, two sign-flip p-values in
  `analysis.json` move by one or two of 10,000 draws (a floating-point tie breaks the other way; the shipped outputs
  were made with Python 3.11). All Markdown tables are byte-identical either way.

`tools/verify.py tables` restores the shipped outputs afterwards; add `--keep` to keep the rebuilt ones. The same
steps by hand, from `study/`:

```sh
cd study
python3 swebench_featbench/results/analyze_main.py --replace                 # -> results/analysis/TABLES.md
python3 swebench_featbench/results/task_level/task_level.py --replace        # -> results/task_level/*.csv, records.json
python3 swebench_featbench/results/task_level/analyze_task_level.py --replace # -> results/task_level/SUMMARY.md
python3 swebench_featbench/analysis/swe_variants.py [--reps 3]                # -> analysis/swe-variants[-reps3]/
python3 swebench_featbench/analysis/confidence.py [--reps 3]                  # -> analysis/swe-variants-ci[-reps3]/
python3 swebench_featbench/analysis/robustness.py --reps 3                    # -> analysis/robustness-reps3/
```

### Where each result of the report comes from

Paths are under `study/swebench_featbench/`.

| Report | File and section |
|---|---|
| Table 1 (507 tasks by benchmark) | `results/task_level/task_index.csv` (one row per task) and `results/task_level/README.md` |
| Table 2, panel A (pass rate on the original code) | `results/analysis/TABLES.md`, section C "Pass rates and rewrite effect" |
| Table 2, panels B and C (pooled pass-rate change, reasoning-token ratio) | `results/task_level/SUMMARY.md`, section 2 "Pooled views" |
| Table 3 (main tested groups, Holm-corrected) | `results/task_level/SUMMARY.md`, section 1 "Effect per cell" (`**` = significant after Holm) |
| Table 4 (Haiku vs LibCST on the same 75 problems) | `results/analysis/TABLES.md`, section B; `analysis/robustness-reps3/REPORT.md`, section 5 |
| RQ1: flips per round (e.g. gpt-oss 63 vs 66) | `analysis/robustness-reps3/REPORT.md`, section 3 |
| RQ1: rewrites that touch the fixed function | `analysis/robustness-reps3/REPORT.md`, section 2 |
| RQ2: Qwen3-Coder output growth tracks input length (Spearman 0.84) | `results/task_level/SUMMARY.md`, section 4 "Longer rewrite vs change in effort" |
| RQ3: models disagree on which tasks get harder (abs ρ ≤ 0.11; 0 of 507 tasks worse for every model) | `results/task_level/SUMMARY.md`, section 4 "Agreement between models" |
| RQ3: rewrite effect does not differ between models | `results/analysis/TABLES.md`, section C "Does the rewrite effect differ between models?" |
| Truncated answers and grading errors (Threats) | `study/docs/RUNS.md`, "Differences to keep in mind"; `results/task_level/SUMMARY.md`, section 5 "Checks" |

### Level 2: rebuild the answer tables from the raw runs

```sh
python3 tools/verify.py unpack       # data/raw/*.tar.gz -> study/swebench_featbench/runs/ (about 1.3 GB)
python3 tools/verify.py answers      # rebuild the four answer tables, compare row by row
```

Expected: `ALL ANSWER TABLES REPRODUCED`. Each run folder has a `README.md` with its exact settings, and
`bundle/config.json` holds the frozen configuration (model revision, sampling, limits).

### Level 3 and 4: grading and model runs

The pipeline in `study/` produced all data. Its documentation is complete and is the reference for these levels:

- [`study/README.md`](study/README.md) and [`study/GETTING_STARTED.md`](study/GETTING_STARTED.md): overview and
  step-by-step use;
- [`study/docs/RUNBOOK.md`](study/docs/RUNBOOK.md): every command we ran for the main runs, in order, with times;
- [`study/docs/SETUP.md`](study/docs/SETUP.md), [`study/docs/MODELS.md`](study/docs/MODELS.md): machine and model
  setup (pinned model revisions and file hashes in `study/models/` and `study/swebench_featbench/pipeline/models/`);
- [`study/docs/GRADERS.md`](study/docs/GRADERS.md): how answers are graded (sandboxed with bubblewrap);
- [`study/docs/PIPELINE.md`](study/docs/PIPELINE.md), [`study/docs/PAIRS.md`](study/docs/PAIRS.md): stages, pair
  format, behavior checks.

Quick checks that need no GPU (from `study/`):

```sh
python3 -m unittest discover -s tests        # unit tests of the pipeline (~10 s; needs `python3.12` on PATH)
python3 run.py pairs validate                # pair format and cohorts
python3 run.py graders selftest              # graders accept known-good and reject known-bad answers (Linux + bwrap)
```

SWE-bench and FeatBench pairs run through `python3 swebench_featbench/pipeline/run.py`, which takes the same
arguments as `run.py` and adds the repository-task support (see
[`study/swebench_featbench/pipeline/README.md`](study/swebench_featbench/pipeline/README.md)).

Rules the pipeline enforces, and that a rerun must keep: one request per answer (never vLLM `n>1`); the same seed for
v0 and v1 within a round; a shuffled schedule with v0 and v1 adjacent and balanced first position; grading only in
the sandbox; LibCST and LLM rewrites and the direction groups never pooled.

## Package layout

```
README.md            this file
LICENSE              code license
LICENSE-DATA         data license and upstream sources
MANIFEST.sha256      sha256 of every file (tools/verify.py manifest)
Dockerfile           optional container for Levels 1-2
Makefile             make verify | make unpack | make answers | make test
data/raw/            compressed raw runs of the four main models
tools/verify.py      the checks above (standard library only)
study/               the project at the time of the report (code, tasks, answer tables, analysis outputs)
  run.py stages/ graders/ configs/ models/ ...    pipeline: package, serve, generate, grade, analyze
  pairs/ cohorts/                                  single-function and Java pairs (HumanEvalFix, MBPP+, CanItEdit, SWE-Refactor)
  docs/                                            pipeline documentation
  swebench_featbench/
    swe_bench/       SWE-bench pairs, task records, rewrite rules (LibCST) and checks
    pipeline/        repository-task additions (FeatBench and SWE-bench repo pairs, repo-tests grader)
    variants/, variants_llm/   rewrite generation and behavior-trace checks (LibCST rules, Claude Haiku)
    results/         answer tables and the main analyses (analysis/, task_level/)
    analysis/        SWE-bench robustness analyses (confidence intervals, equivalence, fix site, flips)
```

## Known limitations

- Only Levels 1 and 2 are fully self-contained. Level 3 downloads the SWE-bench/FeatBench repositories and builds
  their Python environments; Level 4 needs GPUs and downloads the models from Hugging Face at pinned revisions.
- Batched GPU inference is not bit-exact: a rerun with the same prompt and seed can give a different answer, so
  rerun pass rates can differ by a few percentage points. The study's comparisons are always v0 vs v1 within one run.
- Claude Haiku 5.5 rewrites came from a hosted API; regenerating them needs an API key and may not give the same
  text. The rewrites used in the report are included as files.
- The Qwen3-Coder runs used two decodings (see the table above); compare its new-pair and old-pair results only
  within each group.

## License

Code: MIT (see [`LICENSE`](LICENSE)). Data we created (rewrites, answers, grades, analysis outputs): CC BY 4.0 (see
[`LICENSE-DATA`](LICENSE-DATA)). Files derived from existing benchmarks and open-source repositories keep their
original licenses; `LICENSE-DATA` lists the sources.
