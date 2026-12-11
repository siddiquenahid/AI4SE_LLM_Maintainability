# Models: plugging in a new model

The vLLM environment (`stages/setup/requirements.lock`, vLLM 0.34.0) does not depend on the model. A model is one
tracked file, `models/<name>.json`. To evaluate another model you add that file and download the model; nothing else
changes.

```sh
python3 run.py models                                                        # what is available
python3 run.py add-model --repo Org/Model --name my-model [options]          # 1. pin it (writes models/my-model.json)
python3 run.py setup-server --server mybox --model my-model                  # 2. download + verify on the GPU machine
python3 run.py run --config configs/smoke-reasoning.json --model my-model --server mybox --run-id smoke-my-model
python3 run.py remove-model --server mybox --model my-model                  # 3. delete the download when done
```

## Available models

| Name | Model | Size | GPU budget | Notes |
|---|---|---|---|---|
| `qwen2.5-coder-7b-instruct-awq` | Qwen2.5-Coder-7B-Instruct, AWQ 4-bit | 5.6 GB | 14,680 MiB | the model of the first study runs; no thinking section |
| `qwen3.8-27b-fp8` | Qwen3.8-27B, FP8 | 30.9 GB | 40,960 MiB (48 GB GPU) | reasoning model, thinking on, `reasoning_effort` fixed to `xhigh` |
| `qwen3.5-9b` | Qwen3.5-9B, bf16 | 19.3 GB | 22,528 MiB (24 GB GPU) | reasoning model of the same family; used to test the reasoning pipeline on 24 GB GPUs |

## What `add-model` does

It asks the Hugging Face API (no download of the weights) for:
- the commit sha of `--revision` (default `main`). The file records the sha, never a branch name, so the snapshot cannot change later;
- the list of files with sizes. Weights are stored with Git LFS, whose pointer contains the sha256; small files (config, tokenizer) are downloaded and hashed.

`setup-server --model` later checks every downloaded file against these sizes and hashes, on any machine.
Gated models need `HF_TOKEN` in the environment (on the controller for `add-model`, on the GPU machine for the download).

Options: `--max-model-len N` (context length, default 32768), `--gpu-memory-gib G` (default: weights × 1.3 + 4 GiB),
`--reasoning-parser P` (e.g. `qwen3`; needed for thinking models, so the thinking is returned separately),
`--vllm-arg=...` (repeatable, e.g. `--vllm-arg=--language-model-only` for multimodal checkpoints used for text only),
`--exclude "original/*"` (leave files out), `--force`.

## The model file

```json
{
 "description": "...",
 "repository": "Qwen/Qwen3.8-27B-FP8",
 "revision": "c3a462cc3d38cf351f3b26cbd763469eeb74ef81",
 "serve": {
  "max_model_len": 65536,
  "gpu_memory_mib": 40960,
  "vllm_args": ["--language-model-only", "--reasoning-parser", "qwen3"],
  "env": {}
 },
 "request": {"reasoning_effort": "xhigh", "chat_template_kwargs": {"enable_thinking": true}},
 "recommended": {
  "decoding": {"temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0,
               "presence_penalty": 0.0, "frequency_penalty": 0.0, "repetition_penalty": 1.0},
  "max_output_tokens": 32768,
  "source": "model card ..."
 },
 "files": [{"path": "config.json", "bytes": 51350, "sha256": "74227dd615bf..."}, "..."],
 "bytes": 30879676248
}
```

| Field | Meaning | Check after `add-model` |
|---|---|---|
| `serve.max_model_len` | context length (prompt + output). The generate stage refuses to start if any prompt + `max_output_tokens` does not fit. | longest prompt (~6k tokens) + output budget |
| `serve.gpu_memory_mib` | GPU memory vLLM may use (weights + KV cache), the same on every machine. | the vLLM log (`runs/<id>/logs/vllm-*.log`) reports "GPU KV cache size: N tokens"; N should hold at least a few full-length requests |
| `serve.vllm_args` | launch arguments for this model: quantization, reasoning parser, `--enforce-eager` (saves memory, slower) | the model card / the vLLM recipe for the model |
| `request` | extra fields sent with every request (thinking switch, reasoning effort) | the model card; fix defaults explicitly so they are recorded |
| `recommended` | the model card's sampling settings and output budget | the model card |

## Sampling: from the config or from the model

An experiment config either states the sampling itself (`configs/main-tier-a.json`: temperature 0.2, top-p 0.95,
`max_output_tokens` 2048, as in the first study runs), or takes the model's recommended values:

```json
 "max_output_tokens": "model",
 "decoding": {"use_model_recommended": true, "seed": 17, "seed_policy": "per_repetition"},
```

`configs/smoke-reasoning.json`, `configs/main-tier-a-reasoning.json` and `configs/main-usable-reasoning.json` do this,
so they work for any model (they name no model; pass `--model`). Either way, the run's bundle records the resolved
values and the whole model file, and seeds stay matched across v0/v1 within a round.

Reasoning models write thousands of tokens before answering, so these configs allow 2 hours per request
(`request_timeout_seconds` 7200) and a larger output-token limit.

## Reasoning tokens

With a reasoning parser, vLLM returns the thinking separately (`message.reasoning`). The generate stage saves it as
`reasoning` and splits the output tokens into `token_split.reasoning_tokens` and `answer_tokens` (`docs/PIPELINE.md`).
On vLLM 0.34 this count equals vLLM's own `usage.completion_tokens_details.reasoning_tokens` (checked on 8/8 answers,
`docs/provenance/pipeline-verification.md`).

## Upgrading vLLM itself

Only needed when a new model is not supported by vLLM 0.34. Edit `stages/setup/requirements.in`, re-resolve the lock
(command in the header of `requirements.lock`), build a new environment (`setup_env.sh`; the version is part of its
folder name, so the old one stays), re-run the smoke test with an existing model and compare the answers. The
environment used by the runs before 2026-11-23 (vLLM 0.11.2) is kept in `stages/setup/legacy/`.
