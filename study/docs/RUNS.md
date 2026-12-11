# Recorded runs

Where every recorded model run is, what it covers, and how to use it for analysis. Each run folder has the frozen
`bundle/` (config, jobs, prompts), one JSON per answer in `responses/` and per grade in `grades/`.

## Main runs (all pairs)

All four main runs answer the **same 1,014 tasks** (390 new pairs + 113 old usable pairs, both variants) with
**byte-identical prompts**; repetition *r* always uses seed 17 + *r*. Repetitions 0-2 therefore match one to one
across all four models (join on `task_id`, `variant`, `repetition`).

| model | run folder(s) under `swebench_featbench/runs/` | repetitions | decoding | max output | serving | analysis table |
|---|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B-Instruct-AWQ (no thinking) | `swe-oneshot-001`, `swe-haiku-oneshot-001`, `repo-oneshot-001` (new pairs); `usable-qwen3coder-001` (old pairs) | 5 | new pairs: T 0.2, top_p 0.95 (teammate configs); **old pairs: T 0.7, top_p 0.8, top_k 20, repetition penalty 1.05** (model-recommended, `*-reasoning` configs) | 16,384 | 1x RTX A5000 | `answers-qwen3-coder-30b-a3b.csv` |
| Qwen3.6-35B-A3B-FP8 (thinking) | `q36-main-001` (run-a/b/c new, run-usable old) | 5 | T 0.6, top_p 0.95, top_k 20 | 65,536 | RTX 5000 Ada, PP 8 then PP 2 (see its README) | `answers-qwen3.6-35b-a3b.csv` |
| Qwen3.8-27B-FP8, reasoning_effort medium | `q38-main-med-001` (36 bundles) | 3 | T 1.0, top_p 0.95, top_k 20 | 32,768 | 6x RTX 5000 Ada, PP 6 | `answers-qwen3.8-27b-medium.csv` |
| gpt-oss-120b, reasoning_effort medium | `goss-main-med-001` (40 bundles) | 3 | T 1.0, top_p 1.0 | 32,768 | 10x RTX A4000, PP 10 | `answers-gpt-oss-120b-medium.csv` |

Tables are in `swebench_featbench/results/` (one row per answer; columns documented in `build_tables.py`, which
rebuilds them from the run folders). All 16,224 answers are graded; 0 request errors, 0 grading errors.
Analysis of these runs (original vs rewrite, LibCST vs LLM, across models): `swebench_featbench/results/ANALYSIS.md`,
all tables in `swebench_featbench/results/analysis/TABLES.md` (`analyze_main.py`).
Task-level record and per-dataset analysis (every task's original and rewrite side by side, each model's token use
and pass rate, differences per repetition; effects per dataset x rewrite kind x property, reasoning tokens as the main
effort measure): `swebench_featbench/results/task_level/` (start with its `README.md` and `SUMMARY.md`).

### Pair kinds (column `kind`)
| kind | pairs | cohort file | variant made by | direction groups |
|---|---|---|---|---|
| `swe-libcst` | 152 | `swebench_featbench/swe_bench/cohorts/swebench-oneshot.txt` | LibCST rules | `repo-naming`, `repo-control-flow-extended`, `repo-decomposition`, `repo-duplication` |
| `swe-llm-haiku` | 195 | `swebench_featbench/swe_bench/cohorts/swebench-haiku-oneshot.txt` | Claude Haiku 5.5 | `llm-naming`, `llm-control-flow`, `llm-decomposition`, `llm-duplication` |
| `repo-libcst` | 43 | `swebench_featbench/pipeline/cohorts/repo-generated.txt` | LibCST rules (SWE-bench + FeatBench) | `repo-naming`, `repo-control-flow`, `repo-decomposition`, `repo-duplication` |
| `old` | 113 | `cohorts/usable.txt` (`in_tier_a` marks the 37 tier-A pairs) | study pairs | `study-degradation`, `study-restructuring`, `upstream-refactoring` |

LibCST and LLM variants of the same SWE-bench task share `base_id`: 75 base tasks have both kinds (per property: 61
naming, 69 control flow, 3 decomposition, 1 duplication). LLM and LibCST groups are never pooled.

### Differences to keep in mind
- Decoding, output limit and repetitions differ by model (the reasoning models use their recommended settings);
  compare models on repetitions 0-2 when the same number of samples is needed. Qwen3-Coder is the only model whose
  decoding differs between new pairs (T 0.2) and old pairs (T 0.7): do not compare its old-pair and new-pair pass
  rates as if decoded the same way (v0 vs v1 within each is unaffected). The commit message of `ea0f8dd` wrongly
  says T 0.2 for all its runs.
- Length-capped answers (`finish_reason = length`, graded as failures): Qwen3.6 53 (all still thinking, empty answer),
  Qwen3.8 3, Qwen3-Coder 5 (plus 1 in the duplicate tier-A run), gpt-oss 0. Qwen3.8 has 42 empty answers in total.
- Qwen3.6 changed serving setup during the run (column `setup`: 1,253 answers `8ada-pp8`, the rest `2ada-pp2`); same
  seeds do not give identical text across setups.
- Qwen3-Coder also has `tierA-qwen3coder-001` (tier A again, same prompts and seeds as the tier-A part of the usable
  run); it is not in the table.
- Grade files: test output paths of the lab task environments are written as `/scratch/USER/maint-repo-work`.

## Earlier and other runs
| run | what |
|---|---|
| `runs/tierA-001`, `runs/usable-001`, `runs/timing-tierA-001` | Qwen2.5-Coder-7B-Instruct-AWQ, old pairs only (2026-11-18), T 0.2, 5 repetitions; primary view was `strict` (0% pass: the model fences almost every answer), see `report-single_fence/` |
| `swebench_featbench/runs/tierA-qwen35-9b-001` | Qwen3.5-9B, tier A only (teammate run) |
| `swebench_featbench/runs/tierA-qwen3coder-001` | Qwen3-Coder tier A (duplicate of part of the usable run) |
| `swebench_featbench/runs/q38-t10-test-001` | Qwen3.8 at reasoning_effort xhigh, 64 new pairs x 2 variants, 1 repetition (test 3d, 2026-12-02): half of the answers hit the 32,768-token limit, which led to the medium-effort main run; length evidence only |
| `swebench_featbench/runs/repo-demo-001`, `agent-demo-10-001`, `smoke-*`, `runs/smoke-*`, `selftest-sample-001` | demos, smoke tests and grader self-tests |
