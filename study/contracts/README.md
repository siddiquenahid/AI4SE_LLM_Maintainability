# Stage contracts: the files stages hand to each other

Stages only communicate through files in a run directory, `runs/<run_id>/`. A stage may be rewritten or replaced freely, as long as it reads and writes these files with the fields below. Every file is JSON and is written atomically. No stage imports another stage's code; `stages/stagelib.py` holds only generic file helpers.

```
runs/<run_id>/
  bundle/                 written by package   (frozen; never modified afterwards)
    config.json
    jobs.jsonl
    pairs/<pair_id>/...   copies of the selected pair folders (layout: docs/TASKS.md, docs/GRADERS.md)
    manifest.json
  server.json             written by serve
  preflight.json          written by generate
  calls/<attempt>.json    written by generate (request sent)
  responses/<attempt>.json written by generate (answer saved)
  errors/<attempt>.json   written by generate (request failed; removed when a retry succeeds)
  grades/<attempt>.json   written by grade
  report/                 written by analyze: REPORT.md, report.json, attempts.csv, tasks.csv
  status.json             every stage records its state here
  machine.json            written by package: the PRIVATE server settings (ssh, hostname, paths); git-ignored,
                          copied to the GPU machine but never fetched back or committed
  logs/                   vLLM and pipeline logs (contain machine paths: git-ignored, kept locally)
```

## bundle/config.json (package → all later stages)

This is the experiment config (`configs/*.json`), with:
- `model`: the whole model file (`models/<name>.json`, chosen with `--model` or the config's `"model"`) plus
  `name` and `id` (`repository@revision`): `serve` (`max_model_len`, `gpu_memory_mib`, `vllm_args`, `env`),
  `request` (extra request fields), `recommended`, `files`. If the config asked for the model's recommended
  sampling (`"decoding": {"use_model_recommended": true, ...}`, `"max_output_tokens": "model"`), `decoding` and
  `max_output_tokens` hold the resolved values;
- `server`: the **public** part of the server profile (`local/servers/<name>.json`, chosen with `--server`):
  the fields in `stagelib.PUBLIC_SERVER_KEYS` (`gpu`, `port`, `env`, ...) and `grading` without its `python`;
- `run_id`;
- `config_file` (path relative to the repo, or only the file name for a config outside it).

The private part (ssh, `remote_root`, `controller_python`, `vllm_python`, `model_dirs`, `grading.python`, `setup`,
`description` and any field not on the allowlist) goes to `machine.json`: `{"profile": <path>, "server": {...}}`.
Stages get the merged settings with `stagelib.load_config(run_dir)`. Runs packaged before 2026-11-20 were converted
to this layout (`runs/README.md`). Experiment configs name no machine. Server profiles are written by
`run.py init-server`; their fields are described in `docs/SETUP.md`.

Fields used downstream:

| Field | Used by | Meaning |
|---|---|---|
| `mode` | serve, generate, analyze | `throughput` (several requests at once, prompt caching on) or `timing` (one at a time, no caching) |
| `concurrency` | serve, generate | maximum simultaneous requests (always 1 in timing mode) |
| `decoding` | serve (`seed`) | `temperature`, `top_p`, `top_k`, `min_p`, `seed`, `seed_policy`, penalties |
| `system_message` | generate | the same system message for every request |
| `primary_view` | grade | `strict` or `single_fence` |
| `request_timeout_seconds` | generate | per request |
| `model.*` | serve, generate | `serve.*` = vLLM launch settings and memory budget; `request` = extra fields in every chat request; `repository`/`revision` locate the snapshot in the machine's `model_dirs` |
| `server.*` (merged with `machine.json`) | serve, grade | `vllm_python`, `model_dirs`, port, `env` (incl. `CUDA_VISIBLE_DEVICES`); `grading` = `{sandbox, python, jobs, timeout_seconds, env}`; `ssh`/`remote_root`/`controller_python` are used only by `run.py` |

## bundle/jobs.jsonl (package → generate, grade, analyze)

One line per model request:

| Field | Meaning |
|---|---|
| `attempt_id` | stable ID: hash of run ID, task, variant and repetition. Names every per-request file. |
| `order` | position in the schedule (shuffled per round; v0 and v1 of a task are adjacent) |
| `repetition`, `variant`, `variant_position` | round number; `v0` or `v1`; whether this variant went first (0) or second (1) |
| `pair_id`, `task_id`, `task_type`, `task_dir` | `task_dir` is relative to `bundle/` |
| `grader`, `language`, `dataset`, `tier`, `base_id` | `base_id` groups pairs that share an original |
| `construction_intent`, `direction_group` | what v1 means: `study-degradation`, `upstream-refactoring` or `study-restructuring` |
| `prompt_path` | relative to `bundle/`: the exact user message |
| `sampling` | request parameters, including this request's `seed` (equal for v0 and v1 in a round) |
| `max_tokens` | output cap |

## server.json (serve → generate)

| Field | Meaning |
|---|---|
| `endpoint` | base URL of an OpenAI-compatible server (`/v1/chat/completions`, optionally `/tokenize`) |
| `served_model_name` | value for the request's `model` field |
| `max_model_len` | context length used by the preflight check |
| `model_id`, `vllm_version`, `gpu_memory_mib`, `gpu_memory_utilization` | what was actually served, and the memory share computed for this GPU |
| `state`, `pid`, `start_ticks`, `argv`, `log`, `startup_seconds`, `gpu_before`, `gpu_after` | bookkeeping; `stop` uses `pid` and `start_ticks` to stop only its own process |

To use another server, skip the serve stage: pass `--endpoint`, `--model` and `--max-model-len` to generate (or `run.py run --endpoint URL --endpoint-model NAME`), or write this file yourself.

## responses/&lt;attempt_id&gt;.json (generate → grade, analyze)

| Field | Meaning |
|---|---|
| `attempt_id`, `task_id`, `variant`, `repetition` | as in jobs |
| `text` | the raw answer, exactly as returned |
| `finish_reason` | `stop`, or `length` (hit `max_tokens`) |
| `usage` | `prompt_tokens`, `completion_tokens` (from the server) |
| `reasoning` | the model's separate thinking section (`message.reasoning_content` from a vLLM reasoning parser); `""` if none |
| `token_split` | `{reasoning_tokens, answer_tokens, method}`: `reasoning_tokens` = server tokenizer count of `reasoning` (0 if none); `answer_tokens` = `completion_tokens` − `reasoning_tokens`. Absent in answers saved before 2026-11-20; analyze then uses 0 / `completion_tokens` when the response has no thinking section |
| `prompt_tokens_preflight` | count from `/tokenize` before sending |
| `request_seconds` | HTTP wall time for this request (comparable only in timing mode) |
| `mode`, `concurrency`, `sampling`, `model` | settings in force |
| `resubmitted` | true if a previous attempt was interrupted and this request was sent again |
| `provider_response` | the full server response |

## grades/&lt;attempt_id&gt;.json (grade → analyze)

| Field | Meaning |
|---|---|
| `attempt_id`, `task_id`, `variant`, `repetition` | as in jobs |
| `passed` | verdict of the primary view. `null` if grading itself failed. |
| `grading_error` | message if the grader crashed or failed to run (not a wrong answer); otherwise `null` |
| `primary_view`, `sandbox` | settings in force |
| `views.strict`, `views.single_fence` | `{passed, grader, details, wall_seconds}`; `single_fence.fence_removed` says whether a fence was stripped. Q&A `details` include `parsed` and, when parsed, `case_count`, `wrong_cases`, `extra_cases` (used for `qa_score`) |
| `regraded` | only present after `grade.py --regrade TYPE`: when the answer was graded again (`sandbox` then describes the re-grade) |

## status.json

```json
{"stages": {"package": {...}, "serve": {"state": "running"}, "generate": {"state": "complete", "answers": 390}, "pipeline": {"state": "complete"}}, "updated": "..."}
```

The possible states are `running`, `complete`, `needs_attention` (with a `reason`), and for serve `starting`, `stopped` or `failed`.
