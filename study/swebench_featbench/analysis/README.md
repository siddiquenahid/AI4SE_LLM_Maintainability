# Analysis: SWE-bench pairs, v1 vs v0 (LibCST and Claude Haiku variants)

Does changing one maintainability property of a SWE-bench file (v0 → v1, same behavior) change whether a model fixes
the bug (correctness) or how many tokens it uses (effort)? This folder answers that for our two kinds of SWE-bench
pairs, for all four models of the main runs (`docs/RUNS.md`).

```sh
python3 swebench_featbench/analysis/swe_variants.py            # -> swe-variants/REPORT.md, report.json (all repetitions)
python3 swebench_featbench/analysis/swe_variants.py --reps 3   # -> swe-variants-reps3/ (repetitions 0-2 for every model)
```

Input: `swebench_featbench/results/answers-<model>.csv` (one row per answer, built from the run folders by
`results/build_tables.py`). It takes about 10 seconds and uses only the standard library.

## Method (the study's own, unchanged)

The script imports the test code from `stages/analyze.py`; nothing is reimplemented:
- **Matching.** v0 and v1 of a task are compared within each repetition, which gives both the same seed. Per task, the mean of the v1 - v0 differences.
- **Groups.** Tasks of the same SWE-bench task form one group, so a task with several changed files counts once.
- **Test.** A seeded paired sign-flip test over the groups: exact up to 16 nonzero groups, otherwise 10,000 Monte Carlo draws (seed 20261116).
- **One report per model and kind**, as one pipeline run report would be. Holm correction covers the primary outcomes `correct` and `output_tokens` of the four direction groups (8 tests).
  - `reasoning_tokens` and `output_tokens_untruncated` are secondary: their p is not corrected.
- **Never pooled.** LibCST groups (`repo-*`) and Haiku groups (`llm-*`) are kept apart, and so are the four properties.
- **Request times are not compared:** the runs used throughput mode.

**Check:** for Qwen3-Coder (the only model whose runs are one pipeline run per kind), the script reproduces the
pipeline's own reports (`runs/swe-oneshot-001/report/`, `runs/swe-haiku-oneshot-001/report/`): all 32 tests identical.

## Results (2026-12-05)

Pairs: 152 LibCST (79 tasks), 195 Haiku (80 tasks).
Repetitions: 5 per variant for Qwen3-Coder and Qwen3.6; 3 for Qwen3.8 and gpt-oss.

**Pass rate, v0 → v1:**

| Model | LibCST | Haiku |
|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | 0.343 → 0.347 | 0.320 → 0.330 |
| Qwen3.6-35B-A3B (thinking) | 0.584 → 0.566 | 0.575 → 0.592 |
| Qwen3.8-27B (reasoning medium) | 0.662 → 0.658 | 0.658 → 0.656 |
| gpt-oss-120b (reasoning medium) | 0.498 → 0.504 | 0.504 → 0.504 |

1. **Correctness: no significant effect.**
   - In all 32 correctness tests (4 models × 2 kinds × 4 properties), Holm p = 1.0. With repetitions 0-2 only, the smallest p is 0.31.
   - Group differences are between -0.10 and +0.09, in both directions, with no pattern by property or kind.
   - So these variants did not measurably change whether the models fix the bug.
2. **Output tokens: mostly the file length.** The answer repeats the whole file, so the answer length follows the length of v1.
   - LibCST naming makes files about 103 tokens longer (`v1`, `v2` names); Haiku naming makes them about 50 shorter.
   - Haiku duplication makes files about 350 tokens longer.
   - The answer-token differences follow these numbers closely. The significant results (Qwen3-Coder: LibCST naming +123 and control flow +79; Haiku duplication +364 with repetitions 0-2; Qwen3.6: LibCST naming +865) are therefore expected from the file length. They are not evidence of more effort.
3. **Reasoning tokens (thinking models; secondary, uncorrected, exploratory only).**
   - Qwen3.6 thinks more on LibCST naming (+775 tokens, p = 0.001).
   - gpt-oss thinks more on Haiku naming (+112, p = 0.001).
   - Qwen3.8 thinks less on Haiku control flow (-270, p = 0.03).
   - Across the 24 reasoning tests there is no consistent direction. These are hypotheses for later, not findings.
4. **LibCST vs Haiku.** Neither kind of variant changes correctness. The token differences between the two kinds come mainly from how much each one changes the file length.

## 95% intervals (proposal section 5)

```sh
python3 swebench_featbench/analysis/confidence.py            # -> swe-variants-ci/REPORT.md, report.json
python3 swebench_featbench/analysis/confidence.py --reps 3   # -> swe-variants-ci-reps3/
```

The estimate is the same number the tests use. The interval is the 95% percentile interval of a seeded hierarchical
bootstrap (10,000 draws, seed 20261116), as the proposal describes: repositories are resampled, then base tasks within
them, and a base task keeps all its tasks and both variants together. A one-level bootstrap over base tasks is shown
beside it.

- **No pass-rate interval excludes 0** (0 of 32 with either bootstrap).
  - With repetitions 0-2 only, one of 32 base-task intervals just excludes 0: Qwen3.6, LibCST naming, +5.1 [+1.0, +9.6]. Its hierarchical interval includes 0, its Holm-corrected test is p = 0.31, and about 1.6 of 32 uncorrected intervals are expected to miss 0 by chance.
- **How large an effect is ruled out.** For naming and control flow (66 to 76 base tasks each), every interval lies within ±14.6 percentage points with the base-task bootstrap (median width 10.5 points). With the hierarchical bootstrap the bound is ±26.3 (median width 17.2). Larger effects are unlikely for these properties.
- **The hierarchical intervals are wider and uneven** because the tasks come from only six repositories, mostly django and sympy, and some repositories have a single task. The proposal expected this: "with only eight repositories, precision remains limited".
- **Decomposition and duplication have few base tasks** (LibCST 7 and 4, Haiku 19 and 28), so their intervals are wide.
- **Output tokens:** the intervals show the same results as the tests. For example, Qwen3-Coder LibCST naming is +123 [+80, +169] tokens, which follows the longer file.

## Combined variants (all four properties in the same file)

```sh
python3 swebench_featbench/analysis/combined.py --reps 3   # -> combined-reps3/REPORT.md, report.json (primary)
python3 swebench_featbench/analysis/combined.py            # -> combined/ (all five repetitions)
```

- **Pairs.**
  - `repo-combined`: LibCST applies decomposition, duplication, control_flow_extended and naming, one after the other.
  - `llm-combined`: Claude Haiku 5.5 makes all four changes in one request.
  - Both are built by `swe_bench/make_combined_pairs.py` and checked with the same five checks.
  - The two groups are never pooled.
- **Runs** (Qwen3-Coder, the same settings as `swebench-oneshot.json`):
  - `swe-combined-oneshot-001` and `swe-haiku-combined-oneshot-001`: the first 84 tasks, 62 + 62 pairs.
  - `swe-combined-rest-oneshot-001`: the 1 LibCST and 5 Haiku pairs that were accepted later.
- **Same statistics as above:** `task_summaries`, `group_test` and `holm` from `stages/analyze.py`, `intervals` from `confidence.py`, and `boot` and `fix_site` from `robustness.py`.
  - Holm is applied per generator over correct and output_tokens.
  - TOST uses a ±10 pp margin; the 90% interval must lie inside it.
- **Validation:** `combined.py --check swe-oneshot-001 --group repo-naming --reps 3` reproduces the Qwen3-Coder LibCST naming row of `swe-variants-ci-reps3`: +2.53 [-7.34, +9.93] hierarchical, [-4.55, +10.10] flat, and 90% [-3.5, +8.6] as in `robustness-reps3`.

## Caveats
- **Small groups.** decomposition and duplication have few LibCST groups (7 and 4), so those tests have very little power.
- **Decoding differs by model:** each model uses its own recommended settings (`docs/RUNS.md`). Compare v0 with v1 within a model, not pass rates across models.
- **Qwen3.6 changed its serving setup during the run.** 31 of 1,735 matched v0/v1 pairs ran under different setups. The same seed does not give the same text across setups.
- **Length-capped answers count as failures:** Qwen3.6 has many (`docs/RUNS.md`).
- **Only one-shot,** whole-file answers to SWE-bench Verified tasks that reproduce without Docker (214 of 500; see `../swe_bench/README.md`).
