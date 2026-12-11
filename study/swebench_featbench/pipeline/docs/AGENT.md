# Agent mode: the model works on the task step by step

> In this repository this file lives in `swebench_featbench/pipeline/docs/`, and the paths below are those of the
> combined tree. Run the commands through `python3 swebench_featbench/pipeline/run.py` instead of `python3 run.py`
> (see `swebench_featbench/pipeline/README.md`).

The proposal (section 4) evaluates a coding agent, not a single answer. In agent mode the model gets the task and a working directory containing the program. It explores, edits and tests by running one shell command per step. The final file is graded exactly like a one-shot answer. The loop follows mini-SWE-agent's design (one bash command per reply; output fed back; a fixed submit command), written with the standard library in `stages/agent.py`.

Enable it with an `"agent"` block in the experiment config. `run.py` then runs `stages/agent.py` in place of `generate`; packaging, serving, grading and analysis are shared with the one-shot mode.

```sh
python3 run.py run --config configs/agent-generated-tight.json    --model qwen3-coder-30b-a3b-awq --server NAME --run-id agent-tight-001 --detach
python3 run.py run --config configs/agent-generated-generous.json --model qwen3-coder-30b-a3b-awq --server NAME --run-id agent-generous-001 --detach
```

## One attempt

1. **Workspace.** A fresh private folder holds one file, `source.py`, with the program of this variant (v0 or v1). The grading material is never in it.
2. **Task message.** The task's prompt, with its code block replaced by a pointer to `source.py`. The message is therefore **identical for v0 and v1**; only the file differs. It is frozen in `bundle/agent-prompts/`.
3. **Steps.** Each reply must contain exactly one ```` ```bash ```` block:
   - The command runs in the workspace inside the same bubblewrap sandbox as grading: no network, read-only system, uid 65534, CPU, file-size and time limits.
   - The model sees `<returncode>` and `<output>`; long output is cut in the middle to `max_observation_chars`.
   - A reply without exactly one command gets a format reminder and counts as a step.
4. **End.** The attempt ends in one of four ways, recorded in `finish_reason`:
   - `submitted`: the model replied with `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`;
   - `step_limit`;
   - `token_limit`: the output-token budget ran out;
   - `context_limit`: the conversation no longer fits the context length.
5. **Grading.** The final `source.py` is graded like a one-shot answer, with the hidden tests and checks. Failed and budget-exhausted attempts stay in the analysis, so stopping early is never counted as efficient (proposal, RQ2).

Seeds: model call k in round r uses seed `seed_r + 1000*k`. v0 and v1 of a task therefore get the same seed sequence in each round. The shuffled, balanced schedule and the sign-flip test with Holm correction are the same as in one-shot mode.

## Budgets (proposal section 5: tight vs generous)

| Config | Steps | Output tokens per attempt | Tokens per model call |
|---|---|---|---|
| `configs/agent-generated-tight.json` | 10 | 16,384 | 4,096 |
| `configs/agent-generated-generous.json` | 30 | 65,536 | 4,096 |

The task message tells the model its step budget (`step_budget_in_prompt`). Both configs run the 68 generated pairs (`cohorts/generated.txt`, docs/VARIANTS.md): 68 tasks × 2 variants × 5 attempts = 680 attempts each. The proposal planned to fix the budgets after a pilot. Run a small pilot first, e.g. a copy of a config with a 3-pair cohort and 1 repetition. If the pilot leads you to change the budgets, put them in **new** config files.

## What is measured

| Outcome | Kind | Meaning |
|---|---|---|
| `correct` | primary (Holm) | the final file passes every hidden check |
| `output_tokens` | primary (Holm) | generated tokens summed over the attempt |
| `input_tokens` | secondary | prompt tokens summed over all calls: the conversation is resent each step, so this is the main cost of an agent |
| `agent_steps` | secondary | model calls in the attempt |
| `agent_wall_seconds` | secondary | wall time of the attempt (in throughput mode it includes waiting for other attempts) |
| `reasoning_tokens` | secondary | thinking tokens (0 for models without a thinking section) |
| descriptive | report table | how attempts ended, Python runs, edits to `source.py`, format errors |

Every model call, command, output and final file is in `trajectories/<attempt_id>.json`. Those are the agent logs the proposal promises.

## Not covered

Repository-scale tasks (SWE-bench, FeatBench) need per-repository container environments. The lab machines have no Docker, Podman or Apptainer. Agent mode therefore runs on the controlled single-file pairs; repository-scale agent runs are future work.
