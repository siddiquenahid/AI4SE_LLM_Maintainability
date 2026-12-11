# Pipeline: from config to report

```
configs/<experiment>.json ─┐
local/servers/<machine>.json ───┤ 1 package ─► bundle/ ─► 2 serve ─► 3 generate ─► 4 grade ─► 5 analyze ─► report/
cohorts/<cohort>.txt ──────┤   (controller)           (GPU machine: vLLM)  (sandbox)
pairs/ ────────────────────┘
```

Each stage is one script in `stages/`, and stages only talk through files in `runs/<run_id>/`. `contracts/README.md` lists every file and field, so a stage can be rewritten or replaced (for example, `generate` against any OpenAI-compatible API) without touching the others. `run.py` only orchestrates.

| Stage | Script | Reads → writes |
|---|---|---|
| 1 package | `stages/package.py` | config, server profile, cohort, `pairs/` → `bundle/` (config with profile inlined, `jobs.jsonl`, copied pairs, `manifest.json` with sha256 of every file) |
| 2 serve | `stages/serve.py` | `bundle/config.json` → `server.json`; starts/stops vLLM on `127.0.0.1` |
| 3 generate | `stages/generate.py` | `jobs.jsonl`, endpoint → `preflight.json`, `calls/`, `responses/`, `errors/` |
| 4 grade | `stages/grade.py` | `responses/` → `grades/` (each answer graded by `graders/grade.py` inside bwrap) |
| 5 analyze | `stages/analyze.py` | jobs, responses, grades → `report/REPORT.md`, `report.json`, `attempts.csv`, `tasks.csv` |

## Experiment configs

An experiment config says **what** to run. It names no machine. The machine comes from `--server` (`docs/SETUP.md`).

| Config | Cohort | Answers per variant | Mode | Purpose |
|---|---|---|---|---|
| `smoke.json` | `smoke.txt` (3 pairs) | 1, greedy | throughput, 4 at a time | check the plumbing |
| `main-tier-a.json` | `tier-a.txt` (37 pairs) | 5 | throughput, 16 at a time | primary evidence |
| `main-usable.json` | `usable.txt` (113 pairs, tiers A+B+C) | 5 | throughput, 16 at a time | all recommended pairs |
| `timing-tier-a.json` | `tier-a.txt` | 5 | timing (1 at a time, no prefix cache) | comparable request times |

| Field | Meaning |
|---|---|
| `cohort` | file listing pair IDs (one per line, `#` comments) |
| `tasks` | `recommended` (only tasks with `"recommended": true`, see `docs/TIERS.md`) or `all` |
| `task_types` | `null` or a list, e.g. `["qa"]` |
| `repetitions` | answers per variant (1–20) |
| `decoding` | `temperature`, `top_p`, `top_k`, `min_p`, penalties, `seed`, `seed_policy` (`fixed` or `per_repetition`) |
| `order_seed` | seeds the request schedule |
| `max_output_tokens` | 2048 |
| `system_message` | the same for every request: "You are a careful software engineer. Follow the instructions in the user message exactly." |
| `mode`, `concurrency` | `throughput` (up to N requests at once, prefix caching on) or `timing` (concurrency must be 1, prefix caching off) |
| `primary_view` | `strict` or `single_fence` (both are always graded) |
| `request_timeout_seconds`, `limits` | per-request timeout; maximum requests and worst-case output tokens, checked at packaging |
| `server_profile` | optional default machine; `--server` overrides it. The shared configs leave it out. |

Packaging validates all of this and refuses inconsistent settings. For example, it rejects sampling with repetitions > 1 and a fixed seed, which would just repeat the same answer.

## Design decisions (and why)

The goal is to show that v0/v1 differences in correctness and effort are not a fluke. These choices protect that, and none of them should be weakened.

- **One request per answer, each with its own seed.** vLLM's `n>1` is never used, so every sample is an independent, seeded draw that can be replayed.
- **Matched seeds.** In round *r*, v0 and v1 of a task get the same seed (`seed + r`; seeds 17–21 in the main configs). The analysis pairs answers by round.
- **Schedule.** Each round is shuffled with `order_seed`. The two variants of a task sit next to each other in the queue. Which variant goes first is balanced across tasks and alternates between rounds, so neither variant systematically benefits from a warmer cache or a quieter server. `variant_position` is recorded for every request.
- **Sampling.** temperature 0.2, top-p 0.95, 5 answers per variant in the main configs. The smoke test uses greedy decoding with 1 answer.
- **Nothing is silently truncated.** Before any request, `generate` counts every prompt with the server's own tokenizer (`POST /tokenize`). If any prompt + `max_output_tokens` exceeds `max_model_len` (32768), it stops with nothing sent. Answers that hit `max_output_tokens` are counted and reported.
- **Frozen bundles.** A run directory belongs to exactly one bundle; re-packaging with different content is refused. Resuming never re-requests a saved answer. An interrupted request is re-sent with the same seed and marked `resubmitted`.
- **Grading is sandboxed.** Answers are code. Each grading call runs under bubblewrap with no network, a read-only filesystem except a private `/tmp`, uid 65534, all capabilities dropped, and CPU and wall-time limits. A crash inside grader code is a `grading_error`, never a wrong answer.

## Two grading views

| View | Graded text |
|---|---|
| `strict` | the answer exactly as returned |
| `single_fence` (primary) | if the whole answer is one Markdown code block with nothing around it, the code inside; otherwise the same as strict |

`single_fence` is the primary view (decided 2026-11-20): an answer that is correct once a single surrounding Markdown fence is removed counts as correct, and nothing else is repaired. `strict` is always graded too and shows how often the model ignores the "no fences" instruction.

Timeline, for transparency: the first main runs (`tierA-001`, `usable-001`, `timing-tierA-001`) were packaged with `strict` as primary. They showed that the 7B model fences almost every answer (strict pass rate 0% for every answer), so a `single_fence` report was added. It was adopted as the primary view on 2026-11-20, after those runs' v1−v0 results had been seen; no correctness difference was significant under either view. Their bundles stay frozen, so their primary-view report is `report-single_fence/` (see `runs/README.md`).

## Analysis

All differences are **v1 − v0**. Outcomes:
- `correct`: the pass rate.
- `output_tokens`: completion tokens, the main effort measure. The report's main token table shows, per direction group and variant, the mean input tokens (the whole prompt), output tokens, and how output splits into **answer** and **reasoning** tokens, plus how many answers hit `max_output_tokens`.
- `reasoning_tokens` (secondary, added 2026-11-20): tokens in the model's separate thinking section, i.e. the effort spent before answering, without the answer itself. For bug repair and feature edit the answer repeats the whole program, so output tokens partly measure code length; reasoning tokens do not. A model without a thinking section (such as Qwen2.5-Coder-7B-Instruct) has 0. To record it, serve a reasoning model with a vLLM reasoning parser (e.g. `--reasoning-parser qwen3` in the profile's `vllm_args`) and leave room for long traces in `max_output_tokens`. Per-task answer and reasoning tokens are in the report's per-task table.
- `output_tokens_untruncated` (secondary, added 2026-11-20): `output_tokens` without the rounds in which either variant hit `max_output_tokens`, so a few runaway answers cannot drive the result.
- `request_seconds`: only interpreted in timing mode, because in throughput mode it includes batching delays.
- `qa_score` (Q&A only, secondary, added 2026-11-20): partial credit, the share of answer-key cases (top-level keys) answered correctly, in the same grading view as `correct`. An answer that does not parse scores 0; a passing answer scores 1. It is tested like the other outcomes but kept out of the Holm family, so adding it did not change the primary p-values.

1. **Per task:** each round gives one matched difference. The task's difference is the mean over rounds. The report also shows its spread and **sign consistency**: the share of rounds whose difference has the same sign as the mean. A large mean with low consistency is likely noise.
2. **Per group:** tasks whose pairs share an original (`base_id`) are averaged into one group, so a reused original isn't counted twice.
3. **Test:** an exact paired sign-flip test over groups. Above 16 nonzero groups it switches to a seeded 10,000-sample Monte Carlo. A Holm correction is applied over all primary tests.
4. **Direction groups are never pooled.**
   - In `study-degradation` pairs, the study deliberately made v1 worse.
   - In `upstream-refactoring` pairs (SWE-Refactor), v1 is the developers' "after" version, so its direction is not established.
   - Each group is tested on its own.
5. **Strata** (tier, dataset, task type, language) are descriptive only, with no multiplicity correction.

## Running stages by hand

```sh
python3 stages/package.py  --config configs/smoke.json --server local/servers/mybox.json --run-dir runs/x
python3 stages/serve.py    start --run-dir runs/x          # on the GPU machine
python3 stages/generate.py --run-dir runs/x                 # endpoint from server.json
python3 stages/serve.py    stop  --run-dir runs/x
python3 stages/grade.py    --run-dir runs/x
python3 stages/analyze.py  --run-dir runs/x
```

To use an already-running OpenAI-compatible server instead of the serve stage:
```sh
python3 run.py run --config configs/smoke.json --server configs/servers/local-dev.json --run-id ext-1 \
    --endpoint http://127.0.0.1:8000 --model my-model
```
`local-dev.json` grades **without a sandbox**, so only use it with trusted answers. For untrusted model output, grade on Linux with a bwrap profile.

## Changing things

| Change | How | Comparable with earlier runs? |
|---|---|---|
| Different machine | new profile (`init-server`), `--server`, new run ID | yes: same model file (launch args, memory budget) and vLLM stack |
| Different pairs | edit or create a cohort file (`docs/PAIRS.md`) | yes, for the shared pairs |
| More/fewer answers per variant | `repetitions` in a copy of the config | yes (seeds 17, 18, … are shared) |
| Sampling settings | `decoding` in a copy of the config | no: a different experiment |
| **Another model** | `run.py add-model` writes `models/<name>.json`; `setup-server --model <name>` downloads it; `run --model <name>` (`docs/MODELS.md`). The vLLM environment stays the same | no: a separate set of results |
| Newer vLLM | new `requirements.lock`, new environment, smoke test compared with an existing model (`docs/MODELS.md`) | check: the 7B smoke answers were byte-identical on vLLM 0.11.2 and 0.34.0 |

Always copy a config rather than editing a shipped one, and give the copy its own name. The bundle records the config file name and its full content.
