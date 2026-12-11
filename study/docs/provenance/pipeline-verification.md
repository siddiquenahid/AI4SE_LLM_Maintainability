# Pipeline verification record (2026-11-16)

These checks of the five-stage pipeline (`stages/`, `run.py`) made **no model calls**.

| Check | Where | Result |
|---|---|---|
| End-to-end tests with a fake OpenAI-compatible server (`tests/test_pipeline.py`): package → generate → grade → analyze; resume makes no new requests; changing a packaged bundle is refused; prompts too long for the context stop generation before any request; seeds matched across v0/v1 within a round; single-fence rule; orchestrator `run.py execute`; `run.py pairs validate` | macOS, Python 3.12 | 7/7 tests pass |
| `run.py doctor` against the GPU server | lab-blackwell-2 | all checks pass: Python 3.14, bwrap, javac 25, vLLM env, model, 47,995 MiB GPU free, 78 GB disk, tmux, rsync |
| Sandboxed grading of known answers (`tests/fake_responses.py`): all 117 recommended tasks, v0 = reference (must pass), v1 = wrong control or empty (must fail) | lab-blackwell-2, bwrap | 234/234 verdicts as expected, 0 grading errors |
| Sandbox containment probe, using the same bwrap settings as grading | lab-blackwell-2 | blocked: outbound network, the local vLLM port, writes to graders and `/usr`, reading `/home`. Allowed: private `/tmp`, child processes. Runs as uid 65534. |
| Replay of the 24 real Qwen answers saved by the earlier launcher (8-pair pilot plus 2 validation runs), graded by the new grade stage | lab-blackwell-2, bwrap | strict 24/24 and single-fence 24/24 verdicts identical to the earlier launcher's own (independently implemented) grader |
| `stages/setup/fetch_model.py --verify-only` on the installed model | lab-blackwell-2 | 12/12 files match the recorded sha256 |

**Not yet verified (as of 2026-11-16):** serving and generation against the real vLLM server. Closed by the live smoke run below.

## Live smoke run (2026-11-17)

Run `smoke-001`: `configs/smoke.json`, 3 pairs, 4 tasks, 8 greedy requests, Qwen2.5-Coder-7B-Instruct-AWQ on vLLM 0.11.2. It ran on lab-blackwell-1 (RTX PRO 5000, 48 GB, Ubuntu 26.04), because lab-blackwell-2's GPU was mostly in use by another user.

| Check | Result |
|---|---|
| `/tokenize` preflight | all 8 prompts counted (largest 5,671 tokens), none too long for `max_model_len` 32768 |
| serve | vLLM ready after about 2 min; stopped cleanly afterwards; GPU memory back to idle, no tmux session left |
| generate | 8/8 answers in 16.6 s, 0 errors, 0 truncated |
| grade (bwrap) | 8/8 graded, 0 grading errors |
| analyze + fetch | report written and copied back |

All 8 answers failed. Each failure was inspected and is a genuine model error, not a pipeline fault:
- Markdown fences despite the instructions (fails `strict`);
- Python set literals inside JSON (not parseable);
- `NullPointerException` predicted for most SWE Q&A cases;
- a Java completion using a non-existent `TokenTypes.PRIVATE` and an undefined `classDesc`;
- the Python feature edit failing the dataset test.

## Machine-independent server profiles (2026-11-18)

| Check | Where | Result |
|---|---|---|
| Profile builder tests (`tests/test_server_profile.py`, fake probes): validated settings reproduced; same memory budget on 24/48/80 GB GPUs; GPU choice; Linux/GPU/driver/compute-capability/bwrap/JDK/Python problems reported; missing env and model become setup steps; the real probe runs | macOS, Python 3.12 | 9/9 pass (17/17 with the pipeline tests) |
| `run.py init-server` over SSH | lab-blackwell-1, lab-blackwell-2 | profiles equal to the hand-written ones except the intended changes: absolute controller python, `min_free_gpu_mib` 24000 → 15705 (budget + 1 GiB) |
| `run.py init-server` with default paths, nothing installed | lab-blackwell-1 | env and model reported as setup steps; no changes made on the machine |
| `run.py setup-server` with env and model already present | lab-blackwell-1 | env checked (vllm 0.11.2, torch 2.9.0+cu128, CUDA available), model 12/12 files verified, nothing installed |
| `run.py doctor --server` | lab-blackwell-1 | all checks pass, including that bwrap actually creates a sandbox and free memory on the profile's GPU |
| `run.py run` with `--server` (run `smoke-002`) | lab-blackwell-1 | refused to start vLLM: another user's job left 11.7 GB free (needs 15.7 GB); `run` now exits non-zero in this case |

## Second GPU type, private permissions (2026-11-18)

Run `smoke-003`: same config as `smoke-001`, on lab-a5000-1 (RTX A5000, 24 GB, Ampere). It used the profile written by `init-server` (`gpu_memory_utilization` 0.6 = the same ~14.7 GB budget) and the new `--server` flow. The home directory was already owner-only (`chmod 700`, `umask 077`), and the answers being graded were in private temp directories.

| Check | Result |
|---|---|
| pipeline | complete; vLLM ready after 44 s; 8/8 answers in 17.4 s; 8/8 graded, 0 grading errors; vLLM stopped and GPU memory freed |
| cross-GPU reproducibility (greedy, seed 17) | **all 8 answers byte-identical to `smoke-001`** (RTX PRO 5000, Blackwell): same text, same token counts, same verdicts |
| re-grading `smoke-001` under the private permissions (lab-blackwell-1) | same verdicts; the only difference is the random `/tmp/...` directory name inside Java compiler messages |
| files written by the run | owner-only (`drwx------`) |

## `setup-server` from scratch (2026-11-18)

This was tested on lab-a5000-2 (RTX A5000), on a temporary profile whose code, env and model all pointed to an empty `/scratch/<user>/maint-setup-test`. The machine has no `python3.12` on PATH, so the uv path was exercised.

| Check | Result |
|---|---|
| Python | uv installed CPython 3.12.16 next to the env (`UV_PYTHON_INSTALL_DIR`) |
| vLLM env | built from `requirements.lock` with `--require-hashes`: vLLM 0.11.2, torch 2.9.0+cu128, transformers 4.57.1, CUDA available |
| model | downloaded; 12/12 files match `model-receipt.json` |
| time | about 2.5 minutes (the lab network is fast) |
| caches | pip, uv and Hugging Face caches were kept in temporary folders next to the env and model and removed at the end; the home directory was unchanged (`~/.cache` 5 MB, `~/.local/share/uv` 64 MB before and after) |
| `doctor` | all checks pass with the new env |
| smoke run `smoke-004-fresh-env` | complete; **8/8 answers byte-identical to `smoke-001`** |
| cleanup | the 16 GB test folder was deleted afterwards |

## vLLM 0.34 environment and model files (2026-11-23)

The pinned vLLM 0.11.2 could not load the next model (Qwen3.8 uses `Qwen3_5ForConditionalGeneration`, which 0.11.2
does not have). The environment was moved to vLLM 0.34.0, made model-independent, and models became plug-in files
(`models/<name>.json`, `docs/MODELS.md`).

| Check | Result |
|---|---|
| lock file | `uv pip compile` for CPython 3.12, Linux x86_64, glibc ≥ 2.35: 199 packages with hashes; vLLM 0.34.0, torch 2.14.0+cu130, transformers 5.22.2 |
| environment build | `setup_env.sh` with uv on lab-a5000-2, into the NFS home directory: about 5 minutes; imports vLLM, CUDA available. The same environment is found by `init-server` on lab-blackwell-1/2 (shared home), so it is built once for all lab machines |
| launch flags | `--no-enable-prefix-caching` (timing mode) became `--disable-prefix-caching`; `VLLM_ATTENTION_BACKEND` no longer exists (dropped; vLLM picks the backend); `python -m vllm.entrypoints.openai.api_server` is deprecated, replaced by `python -m vllm.entrypoints.cli.main serve` (= `vllm serve`); `--disable-log-requests` dropped (off by default) |
| `smoke-005-vllm034` (lab-a5000-2, 7B AWQ, `configs/smoke.json`) | complete; **8/8 answers byte-identical to `smoke-003`** (vLLM 0.11.2, same GPU type): same text, token counts, prompt token counts and verdicts |
| `smoke-007-vllm034-serve` (same, after switching to `vllm serve`) | complete; **8/8 answers byte-identical to `smoke-001`** |
| `smoke-006-qwen35-9b` (lab-a5000-2, Qwen3.5-9B bf16, `configs/smoke-reasoning.json`: T 0.6, top-k 20, 32,768 output tokens, `--reasoning-parser qwen3`) | complete, 0 errors, 320 s for 8 answers; every answer has a separate thinking section (647-11,025 tokens), none truncated; 1/8 passed (Q&A traces wrong, feature edit fails the study check, one Java compile error: model errors, not pipeline errors) |
| reasoning-token count | `token_split.reasoning_tokens` (our `/tokenize` count of the thinking text) equals vLLM's own `usage.completion_tokens_details.reasoning_tokens` on 8/8 answers |
| model download | Qwen3.5-9B (19.3 GB, 16 files) downloaded into a private `/scratch` folder and verified against the model file's sha256 values in about 30 s; deleted afterwards with `remove-model` |
| tests | 23/23 (new: model-recommended sampling, request fields, model-independent profiles, `/scratch` default) |
