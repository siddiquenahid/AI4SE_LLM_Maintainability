# Pipeline: build the tasks, run the models, grade the answers

This is the code that produced `data/raw/`. Run every command from this folder.

## Requirements

No Python packages are needed: the pipeline uses the Python standard library only.

| Machine | What to install | Used for |
|---|---|---|
| Your computer | Python 3.12 or newer | every `run.py` command |
| Your computer | Python 3.12 and Java 17 or newer | the unit tests |
| Your computer | `ssh`, `rsync` | sending the code to the GPU machine and fetching results |
| GPU machine | Linux, NVIDIA GPUs with driver 580 or newer and enough memory for the model | serving the model |
| GPU machine | Python 3.12 or newer, `tmux`, `rsync` | running the pipeline in the background |
| GPU machine | `bubblewrap` (`bwrap`) | grading every answer in a sandbox |
| GPU machine | Java 17 or newer | grading the Java tasks |
| GPU machine | disk: the model (up to tens of GB), about 12 GB for vLLM, about 20 GB for the SWE-bench/FeatBench task repositories | |

`setup-server` installs vLLM 0.34.0 itself (versions locked in `stages/setup/requirements.lock`); `doctor` checks
everything in this table before a run.

We used 1x RTX A5000 for Qwen3-Coder, 2 to 8x RTX 5000 Ada for Qwen3.6, 6x RTX 5000 Ada for Qwen3.8 and 10x RTX A4000
for gpt-oss.

## Steps

```sh
# checks that need no GPU
python3 -m unittest discover -s tests        # unit tests: expect "Ran 46 tests ... OK" (needs python3.12 and Java)
python3 run.py pairs validate                # every pair and cohort is well formed

# 1. describe the GPU machine (writes local/servers/NAME.json, which stays on your computer)
python3 run.py init-server --name NAME --ssh HOST        # or, on the GPU machine itself: --name here

# 2. install vLLM and download a model (pinned revision, every file checked by sha256)
python3 run.py models                                    # the model files in models/
python3 run.py setup-server --server NAME --model qwen3-coder-30b-a3b-awq
python3 run.py doctor       --server NAME --model qwen3-coder-30b-a3b-awq

# 3. the task repositories for the SWE-bench and FeatBench pairs (CPU only, about 20 GB)
IDS=$(python3 -c "import re;print(','.join(sorted({re.match(r'swebench-(.+?-\d+)-',l).group(1) for f in ('swebench-oneshot.txt','swebench-haiku-oneshot.txt') for l in open('cohorts/'+f) if l.startswith('swebench-')})))")
python3 run.py repo-variants --server NAME --run-id envs-swe --envs-only --tasks-root swebench_featbench/swe_bench/tasks --only "$IDS" --detach
IDS=$(python3 -c "import json,glob;print(','.join(sorted({json.load(open(p))['record']['instance_id'] for p in glob.glob('pairs/repo-*/pair.json')})))")
python3 run.py repo-variants --server NAME --run-id envs-repo --envs-only --only "$IDS" --detach
python3 run.py repo-variants --server NAME --run-id envs-swe --status         # expect: ready 84, left_out 0

# 4. run a model on a set of pairs, then copy the results back
python3 run.py run --config configs/swebench-oneshot.json --model qwen3-coder-30b-a3b-awq --server NAME --run-id my-run-001 --detach
python3 run.py status --run-id my-run-001
python3 run.py fetch  --run-id my-run-001                                      # -> runs/my-run-001/

# 5. free the disk
python3 run.py remove-model --server NAME --model qwen3-coder-30b-a3b-awq
```

## What to run

| Config (`configs/`) | Pairs (`cohorts/`) |
|---|---|
| `swebench-oneshot.json` | 152 SWE-bench pairs, LibCST rewrites |
| `swebench-haiku-oneshot.json` | 195 SWE-bench pairs, Claude Haiku 5.5 rewrites |
| `repo-oneshot.json` | 43 SWE-bench and FeatBench pairs, LibCST rewrites |
| `main-usable-reasoning.json` | 113 single-function and Java pairs |
| `swebench-all-four-oneshot.json` | 71 SWE-bench pairs with 2 to 4 changes in one file, LibCST rewrites |
| `swebench-haiku-all-four-oneshot.json` | 65 SWE-bench pairs with 2 to 4 changes in one file, Claude Haiku 5.5 rewrites |

| Model | Model file (`models/`) |
|---|---|
| Qwen3-Coder-30B-A3B-Instruct (AWQ) | `qwen3-coder-30b-a3b-awq.json` |
| Qwen3.6-35B-A3B (FP8) | `qwen3.6-35b-a3b-fp8.json` |
| Qwen3.8-27B (FP8), reasoning effort medium | `qwen3.8-27b-fp8-medium.json` |
| gpt-oss-120b, reasoning effort medium | `gpt-oss-120b.json` |
| Devstral-Small-2-24B-Instruct-2512 (FP8) | `devstral-small-2-24b-fp8.json` |

The configs above hold the Qwen3-Coder settings (the `-reasoning` copies of the two combined-change configs hold the
Qwen3.8 settings). Devstral used its recommended decoding (temperature 0.15). The three reasoning models used each model's recommended decoding,
more output tokens and 3 or 5 repetitions; the exact values of every run are in its frozen
`bundle/config.json` inside `../data/raw/`. To repeat one of those runs, copy a config and set the same values.

To analyse a new run the same way as ours, put its run folder in `../data/runs/` and add it to `MODELS` in
`../analysis/build_tables.py`.

## Rules the pipeline enforces

One request per answer; v0 and v1 of a task get the same seed in each repetition; the order of requests is shuffled,
with v0 and v1 next to each other and each first equally often; answers are graded only in the sandbox; rule-based and
LLM rewrites are analysed separately.

## Folders

| Folder | Contents |
|---|---|
| `run.py` | the single entry point (`python3 run.py --help`) |
| `stages/` | package, serve, generate, grade, analyze |
| `graders/` | how each kind of task is graded (`repo-tests`: the benchmark's tests on the task repository) |
| `pairs/`, `cohorts/` | the tasks and the lists of pairs per run |
| `configs/`, `models/` | what to run and which model (pinned revision and file hashes) |
| `construction/` | how the single-function pairs and the repository pairs were built |
| `swebench_featbench/` | SWE-bench and FeatBench task records, the LibCST rewrite rules, the Claude Haiku rewrite generator and the behavior checks |
| `tests/`, `tools/` | unit tests; a check that no private information is committed |
