# Task-level record of the five main runs

Built by `task_level.py` (this folder) from `swebench_featbench/results/answers-<model>.csv` and the pair folders.
Rebuild everything in this folder (standard library only, about 2 minutes):

```sh
python3 swebench_featbench/results/task_level/task_level.py --replace          # the record (CSV + records.json)
python3 swebench_featbench/results/task_level/analyze_task_level.py --replace  # SUMMARY.md, summary.json, cells.csv
```

## Units

- **task** = one rewrite (v1) compared with its original (v0), for one task type. 507 tasks in 503 pairs; 4 old
  SWE-Refactor pairs have two task types (`qa` and `masked_completion`). `task_id` is the key in every file.
- **original group** = `base_id` + `task_type`: all tasks built from the same original. 206 groups; 88 of them have
  2-11 rewrites (389 tasks). Inside every group the original code (`code_v0_sha`) and the v0 prompt (`prompt_v0_sha`)
  are identical, but each rewrite has **its own v0 runs** (same prompt, same seeds, separate requests). So every
  rewrite is compared with the original runs made for it; `other_rewrites_of_base` lists the other tasks of the group.
- **model** (short name): `qwen3-coder-30b-a3b` (5 repetitions per task and variant), `qwen3.6-35b-a3b` (5),
  `qwen3.8-27b-medium` (3), `gpt-oss-120b-medium` (3). Seeds are 17 + repetition in every run.
- **v0 / v1**: v0 = the original code, v1 = the rewrite. Direction depends on `direction_group`: all new pairs
  (`swe-libcst`, `swe-llm-haiku`, `repo-libcst`) and old `study-degradation` make v1 harder to maintain;
  `study-restructuring` (1 task) makes it easier; in `upstream-refactoring` (SWE-Refactor) v1 is the developers'
  "after" version, so its direction is not established (see docs/PIPELINE.md).

## Token measures

| name | meaning |
|---|---|
| `input` | prompt tokens (server count). Constant over the repetitions of a task and variant (`input_varies` = 0 everywhere) |
| `output` | completion tokens (server count) = reasoning + answer |
| `total` | input + output |
| `reasoning` | thinking tokens. Always 0 for Qwen3-Coder and Devstral (no thinking mode) |
| `answer` | output - reasoning (the visible answer) |

The reasoning/answer split was made at run time by re-tokenizing the reasoning text with the server's tokenizer.
On 2 Qwen3.8 answers (both cut at the 32,768 limit, empty answer) that gave reasoning 32,769 and answer -1; here
reasoning is capped at the output count and answer set to 0 (`token_split_clamped` = 1, `n_split_clamped`).
The answers tables keep the original values.

Answers cut at the output limit (`finish_reason` = length: Qwen3.6 53, Devstral 12, Qwen3-Coder 5, Qwen3.8 3, gpt-oss 0) have
capped token counts; the `*_uncut` columns repeat the means without them.

## task_index.csv (one row per task)

| column | meaning |
|---|---|
| `task_id`, `pair_id`, `task_type` | keys; task types: bug_repair, qa, feature_edit, masked_completion |
| `kind` | who made the rewrite: `swe-libcst` (LibCST rules), `swe-llm-haiku` (Claude Haiku), `repo-libcst` (LibCST, repo-generated cohort), `old` (study pairs) |
| `in_tier_a` | old pairs only: 1 if in cohorts/tier-a.txt |
| `dataset` | swe-bench-verified, featbench-verified, canitedit, humanevalfix-python, mbpp-plus, swe-refactor |
| `base_id` | the original problem; tasks with the same `base_id` and `task_type` share the original |
| `direction_group`, `construction_intent`, `factor` | which property was changed and how (see docs/RUNS.md, docs/PAIRS.md) |
| `language`, `tier` | from pair.json |
| `pair_dir` | pair folder (repo-relative) |
| `code_v0`, `code_v1` | the full original and rewritten file |
| `context_v0`, `context_v1` | the code shown in the prompt; empty for 13 old `qa` tasks (mbpp-plus, swe-refactor) whose code is inside the prompt |
| `prompt_v0`, `prompt_v1` | the exact prompts sent |
| `change_patch` | diff v0 -> v1 |
| `code_v0_sha`, `code_v1_sha`, `prompt_v0_sha`, `prompt_v1_sha` | first 16 hex of sha256, to find identical files |
| `n_rewrites_of_base`, `other_rewrites_of_base` | size of the original group and the other task ids in it (`;`-separated) |
| `same_v0_prompt_tasks` | other tasks whose v0 prompt is byte-identical |

## task_variant.csv (one row per model x task x variant; 4 x 507 x 2 = 4,056 rows)

| column | meaning |
|---|---|
| `model`, `task_id`, `variant` | keys |
| `n` | repetitions (5 or 3) |
| `n_passed`, `pass_rate`, `n_passed_strict` | passes in the primary view (single_fence) and in the strict view |
| `n_length_cut`, `n_empty`, `n_split_clamped` | cut at the output limit, empty answers, capped token splits |
| `input_varies` | 1 if prompt tokens differ between repetitions (never) |
| `<measure>_{mean,median,sd,min,max}` | over the repetitions; measure = input, output, total, reasoning, answer |
| `n_uncut`, `<measure>_mean_uncut` | without cut answers (output, total, reasoning, answer); empty if all were cut |
| `request_seconds_mean` | mean wall time per request (depends on server load; not comparable across runs) |
| `passed_by_rep` | pass/fail per repetition in order, e.g. `10110` |
| `attempt_ids`, `response_files` | the answers, in repetition order (`;`-separated, repo-relative paths) |

## task_pairs.csv (one row per model x task; 4 x 507 = 2,028 rows)

| column | meaning |
|---|---|
| `model`, `task_id`, `pair_id`, `task_type`, `dataset`, `kind`, `direction_group`, `base_id` | keys and grouping |
| `n_v0`, `n_v1`, `n_passed_v0`, `n_passed_v1` | repetitions and passes per variant (exact pass rates: n_passed / n) |
| `pass_rate_v0`, `pass_rate_v1`, `pass_rate_diff` | rates rounded to 4 decimals; diff = v1 - v0 from the exact counts, rounded to 6 |
| `n_length_cut_v0`, `n_length_cut_v1` | cut answers per variant |
| `<measure>_mean_v0`, `<measure>_mean_v1` | mean over the repetitions |
| `<measure>_diff` | v1 - v0 of the means |
| `<measure>_ratio`, `<measure>_log_ratio` | v1 / v0 and ln(v1 / v0); empty when a mean is 0 (reasoning for Qwen3-Coder and Devstral) |
| `<measure>_diff_uncut` | v1 - v0 of the means without cut answers |

## task_diffs.csv (one row per task; quick lookup)

`task_id`, `pair_id`, `task_type`, `dataset`, `kind`, `direction_group`, `base_id`, then for each model
`<model>__pass_rate_diff` and `<model>__{input,output,total,reasoning,answer}_diff` (v1 - v0 of the means; same
values as task_pairs.csv).

**Rounding:** token means in the CSV files are rounded to 2 decimals and pass rates to 4. For tests, use the exact
values: pass counts (`n_passed_*`) or the per-repetition differences in records.json (what
`analyze_task_level.py` does); rounded values can turn a true zero difference into +-0.0001.

## records.json

`{task_id: {"meta": <task_index row>, "models": {model: {"v0"|"v1": {"stats": <task_variant row>,
"answers": [one entry per repetition: repetition, seed, passed, passed_strict, finish_reason, answer_empty,
prompt_tokens, completion_tokens, reasoning_tokens, answer_tokens, token_split_clamped, request_seconds,
attempt_id, response_file, grade_file]}, "diff": {"mean": {pass_rate, input, output, total, reasoning, answer}, "by_repetition": [{repetition, seed, passed, input, output, total, reasoning, answer} = v1 - v0 of the two answers with the same seed]}}}}}`

Example (Python): `rec = json.load(open('records.json'))`, then `rec[task_id]['models']['qwen3.8-27b-medium']['v1']`
or `rec[task_id]['models']['qwen3.8-27b-medium']['diff']`.

Analysis built on this record: `analyze_task_level.py` -> `SUMMARY.md`, `summary.json`, `cells.csv` (one row per
model x cell or pooled scope x measure: originals, v0, v1, mean difference, 95% interval, up/down, ratio, p, p_holm).

## Checks done when built (2026-12-09)

- Every task and variant has exactly the expected repetitions (0..n-1) for every model; metadata agrees across tables.
- Totals reconcile with the answers tables for each model: answers, passes, cut answers, input, output and
  reasoning token sums (reasoning differs by -2 for Qwen3.8 = the 2 capped splits).
- 3 tasks (one each of swe-llm-haiku, repo-libcst, old) checked against the raw response and grade files of every
  model and variant: counts, mean output, total, reasoning tokens and passes all match.
