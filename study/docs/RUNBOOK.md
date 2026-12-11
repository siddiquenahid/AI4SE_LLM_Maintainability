# Runbook: run every experiment (old pairs and the SWE-bench/FeatBench pairs) on a lab machine

The exact sequence, in order, with what each step is for, what to expect and how long it took on 2026-11-29
(lab-a5000-4: one RTX A5000 24 GB, 16 CPUs). Placeholders: `<host>` = the machine's hostname, `NAME` = its profile
name in `local/servers/`, `<scratch>` = your private folder on the machine's local disk.

## Rules

1. **Use `swebench_featbench/pipeline/run.py` for every command that talks to a machine**, for old and new pairs
   alike. It merges the main code and the `swebench_featbench/` additions into `swebench_featbench/pipeline/.build/`
   and copies that to the machine. The plain `run.py` copies main-only code to the **same** machine folder with
   `rsync --delete`, which removes the additions (the `repo-tests` grader) there until the wrapper copies again.
2. **One run at a time per GPU.** Each run starts its own vLLM server.
3. **Do not start two wrapper commands at the same moment.** Each call rebuilds `.build/` locally first.
4. **`/scratch` is local to each machine.** The vLLM environment is on the shared home folder (works everywhere);
   the model and the task environments are on the machine's `/scratch` and must be prepared again on another machine.
5. **Never squeeze next to another user's GPU job.** `doctor` checks free GPU memory; if it fails, wait or pick
   another machine.
6. Fetched results land in `swebench_featbench/runs/<id>/` (the wrapper links `runs/` there), also for old pairs.

## What runs where

```
laptop: merge (.build/) -> package (runs/<id>/bundle: frozen prompts + grading files) -> rsync code + bundle
machine (tmux maint-<id>): serve (vLLM) -> generate -> grade (bwrap sandbox) -> analyze
laptop: fetch -> swebench_featbench/runs/<id>/{responses,grades,report}
```

Old pairs (`pairs/`) are graded by self-contained graders. SWE-bench/FeatBench pairs (`swebench-*`, `repo-*`) are
graded by `repo-tests`: the answer replaces one file in the task's real repository (temporary overlay), the
benchmark's test patch is applied and its FAIL_TO_PASS + PASS_TO_PASS tests must all pass. That needs the task
environments on the machine (step 4).

## 1. Once per clone (laptop)

```sh
python3 swebench_featbench/selection/fetch_texts.py     # issue texts of the 50 selected tasks (git-ignored)
python3 swebench_featbench/swe_bench/make_tasks.py      # issue texts of all 299 SWE-bench tasks (git-ignored)
git status                                              # expect no changes: make_tasks.py rewrites tracked files byte-identically
```

Why: the prompts already contain the issue texts, but building task environments stops if a task folder has no
`problem_statement.md` (`swebench_featbench/variants/run_variants.py`). Both scripts download public Hugging Face
data and stop if the dataset revision changed. Took about 1 minute.

## 2. Prepare a machine

Pick a free machine first: `nvidia-smi` must show no other GPU process. Then:

```sh
# open your ssh connection to <host> first (your own ssh setup or the lab ssh helper; see docs/REMOTE.md)
python3 run.py init-server --name NAME --ssh <ssh-alias> [--ssh-option=...] --code-dir <code-dir> --data-dir <data-dir>
python3 swebench_featbench/pipeline/run.py doctor --server NAME --model qwen3-coder-30b-a3b-awq
python3 swebench_featbench/pipeline/run.py setup-server --server NAME --model qwen3-coder-30b-a3b-awq
```

- `init-server` writes the private profile (`local/servers/NAME.json`) and creates `<scratch>/maintainability-models`.
- `setup-server` must go through the wrapper: the model file `qwen3-coder-30b-a3b-awq.json` is in
  `swebench_featbench/pipeline/models/`. It downloads 16.7 GB at the pinned revision and checks every file's sha256
  (expect `18/18 files verified` and `SETUP-OK`). Took about 1 minute.
- Start `setup-server` only when no other wrapper command will copy code during it: the code copy (`rsync --delete`)
  deletes its `setup.log`, and `setup-server` then reports failure even if the download worked.

## 3. Task environments (needed only for `swebench-*` and `repo-*` pairs)

```sh
# the 84 SWE-bench tasks behind the two one-shot cohorts
IDS=$(python3 -c "import re;print(','.join(sorted({re.match(r'swebench-(.+?-\d+)-',l).group(1) for f in ('swebench-oneshot.txt','swebench-haiku-oneshot.txt') for l in open('swebench_featbench/swe_bench/cohorts/'+f) if l.startswith('swebench-')})))")
python3 swebench_featbench/pipeline/run.py repo-variants --server NAME --run-id envs-swe --envs-only \
    --tasks-root swebench_featbench/swe_bench/tasks --only "$IDS" --detach
# the 20 tasks behind repo-generated.txt (12 are among the 84; the 8 FeatBench ones are not)
IDS=$(python3 -c "import json,glob;print(','.join(sorted({json.load(open(p))['record']['instance_id'] for p in glob.glob('swebench_featbench/pipeline/pairs/repo-*/pair.json')})))")
python3 swebench_featbench/pipeline/run.py repo-variants --server NAME --run-id envs-repo --envs-only --only "$IDS" --detach
python3 swebench_featbench/pipeline/run.py repo-variants --server NAME --run-id envs-swe --status   # expect ready 84, left_out 0
```

Each task gets its repository and Python environment in `<scratch>/maint-repo-work/tasks/<instance_id>/` and must
reproduce (FAIL_TO_PASS tests fail before the fix, pass after). Took 3.5 minutes for 84 tasks, 1.3 minutes for 8; about
20 GB in total. The first code copy to a new machine takes 5-10 minutes; later copies only send changes.

## 4. Pre-check: grader self-test (CPU only)

```sh
python3 tools/remote_selftest.py --server NAME --run-id <id>          # one pair per task (92 pairs), about 10 minutes
python3 tools/remote_selftest.py --server NAME --run-id <id> --all    # every repo-tests pair of the cohorts
```

For each pair and variant it grades known answers: the benchmark's fix must pass; the unedited file, a file with a
syntax error and an empty answer must fail. Expect `TOTAL n/n as expected` (2026-11-29: 736/736 for 92 pairs, 9 minutes including the copies). The
report lands in `swebench_featbench/runs/selftest-<id>/`. The script exists because `graders/selftest.py` needs
`pairs/` inside the folder it runs from, and run.py never copies `pairs/` to the machine.

## 5. Smoke and demo runs (GPU)

```sh
python3 swebench_featbench/pipeline/run.py run --config configs/smoke-reasoning.json --model qwen3-coder-30b-a3b-awq --server NAME --run-id smoke-<x> --detach
python3 swebench_featbench/pipeline/run.py run --config configs/repo-oneshot-demo.json --model qwen3-coder-30b-a3b-awq --server NAME --run-id repo-demo-<x> --detach
python3 swebench_featbench/pipeline/run.py status --run-id <id>      # then: fetch --run-id <id>
```

| Run | Requests | 2026-11-29 | Expect |
|---|---|---|---|
| smoke (old pairs) | 8 | vLLM start 146 s, generation 17 s | 8/8 answers, 0 errors; the score says nothing (1/8, like every earlier smoke run) |
| demo (new pairs) | 86 | vLLM start 74 s, generation 668 s, grading 30 s | 86/86 answers and grades, 0 errors, no truncation |

## 6. Main runs (GPU, one after another)

```sh
python3 swebench_featbench/pipeline/run.py run --config <config> --model qwen3-coder-30b-a3b-awq --server NAME --run-id <id> --detach
```

| Config | Pairs | Requests | Time (from the demo's 7.7 requests/min) |
|---|---|---|---|
| `configs/swebench-oneshot.json` (LibCST variants) | 152 | 1,520 | about 3.5 h |
| `configs/swebench-haiku-oneshot.json` (Claude Haiku variants) | 195 | 1,950 | about 4.5 h |
| `configs/repo-oneshot.json` | 43 | 430 | about 1 h |
| `configs/main-tier-a-reasoning.json` (old pairs) | 37 | 390 | shorter prompts |
| `configs/main-usable-reasoning.json` (old pairs) | 113 | 1,170 | shorter prompts |

Decoding differs between the two families of configs: the SWE-bench/FeatBench configs use temperature 0.2 and
top_p 0.95; the `*-reasoning` configs use the model's recommended sampling (temperature 0.7, top_p 0.8, top_k 20,
repetition penalty 1.05). Each run is internally consistent (v0 and v1 identical); do not compare the two families
as if they were decoded the same way.

## 7. Cleanup

```sh
python3 swebench_featbench/pipeline/run.py remove-model --server NAME --model qwen3-coder-30b-a3b-awq --yes
```

Delete the task environments (`<scratch>/maint-repo-work`) when no further `repo-tests` runs are planned; they are
rebuilt in minutes. Run `python3 tools/check_private.py` before committing anything.

## Known issues (2026-11-29)

- **4 `repo-*` pairs can never pass with a fenced answer**: `repo-{naming,control-flow}-huggingface__smolagents-1003`
  and `repo-{naming,control-flow}-openai__openai-agents-python-1080`. Their source files contain triple backticks,
  so the single-fence rule (`stages/grade.py`, `single_fence`) does not strip the answer's fence and the module does
  not import. It affects v0 and v1 alike (no bias), costs 40 of the 430 `repo-oneshot` requests, and the self-test
  cannot see it (it grades unfenced files). Kept as is (decision of 2026-11-29). No other cohort has such a pair.
- `swebench_featbench/swe_bench/task_files.py` writes the note "over the limit: run in agent mode" into every
  `task.json`, also when `one_shot.fits` is true; the cohorts use `fits`, so runs are unaffected.
- 9 `gen-*` pairs have a malformed `change.patch` (their `v0.py` lacks a final newline); nothing in the pipeline reads it.
- `swebench-sympy__sympy-12481-naming-haiku` also changes an error message (not only names); it is only in the agent cohort.
- **Fetched `repo-tests` results need one redaction before committing**: `grades/*.json` keep test-output tails that
  contain the machine's task-environment path (`<scratch>/maint-repo-work/...`), which `tools/check_private.py` rightly
  refuses. The committed runs write it as `/scratch/USER/maint-repo-work` (answers untouched; see the run READMEs).
  Decorator code in answers (`@register.filter`) is no longer flagged: the e-mail pattern skips `responses/` and `pairs/`.
  All recorded runs and their analysis tables: `docs/RUNS.md`.
- `graders/selftest.py` records task paths relative to its own folder, so `--pairs` must point inside that folder
  (handled by `tools/remote_selftest.py`).
