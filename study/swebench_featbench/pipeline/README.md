# Additions to the main pipeline (kept here so they never collide with it)

Everything this part of the study adds to the main pipeline lives in this folder. The main repository's files stay
exactly as committed. The additions are:

| Addition | Files here (same paths as in the main repository) |
|---|---|
| Generated single-file variants (LibCST, one property each) | `construction/variants/`, `pairs/gen-*` (68), `cohorts/generated.txt`, `docs/VARIANTS.md` |
| Agent mode (the model runs commands, then submits the file) | `stages/agent.py`, `configs/agent-*.json`, `cohorts/agent-*.txt`, `docs/AGENT.md`, `tests/test_agent.py` |
| Repository tasks from SWE-bench / FeatBench (one-shot) | `pairs/repo-*` (43), `cohorts/repo-generated.txt`, `configs/repo-oneshot*.json`, `construction/repo_pairs/`, `graders/repo-tests/`, `tests/test_repo_pairs.py` |
| `repo-variants` command (repository variants on a lab machine) | in `shared-code.patch` (`run.py`), driver `../variants/run_variants.py`, `tests/test_repo_variants_cmd.py` |
| The study model file | `models/qwen3-coder-30b-a3b-awq.json` |
| Changes to existing main files these need | `shared-code.patch`: `run.py`, `stages/{analyze,grade,package,stagelib}.py`, `graders/selftest.py` |
| Matching text for the main docs | `shared-docs.patch` (not applied; for when the two parts are merged) |

## How to run

`run.py` in this folder takes the same arguments as the main `run.py`:

```sh
python3 swebench_featbench/pipeline/run.py run --config configs/agent-demo-10.json --model qwen3-coder-30b-a3b-awq --server NAME --run-id ID --detach
python3 swebench_featbench/pipeline/run.py status --run-id ID          # also fetch, stop, doctor, models, ...
python3 swebench_featbench/pipeline/run.py pairs validate
python3 swebench_featbench/pipeline/run.py graders selftest
python3 swebench_featbench/pipeline/run.py repo-variants --server NAME --run-id rv-001 --detach
python3 swebench_featbench/pipeline/run.py test                       # all unit tests: main + these additions
```

Each call first rebuilds a combined tree in `.build/` (git-ignored, about 2 seconds) and runs there:
1. the main repository's files as they are on disk;
2. plus this folder's files at the same paths. If the main repository ever gets a file with the same path, this stops
   with an error instead of overwriting it;
3. plus `shared-code.patch`. If the main code changes at the same lines, the patch no longer applies and nothing
   runs until it is updated. Your files never silently replace newer main code;
4. plus `swebench_featbench/` itself;
5. with `runs/` linked to `swebench_featbench/runs/` and `local/` linked to the main `local/` (private profiles).

So runs and fetched results land in `swebench_featbench/runs/`, and the same remote folder (`remote_root`) and
GPU rules apply as for the main pipeline (`CLAUDE.md`). Never edit `.build/`: it is overwritten on every call.

The patch also adds three rsync excludes (`/runs`, `/local`, `/swebench_featbench/variants_runs`). In the combined tree
these are links, and the main rule `runs/` only matches folders. Without them, `rsync --delete` could replace the
server's `runs/` folder with a link (tested on 2026-11-24 against a fake server folder).

## Building pairs

The builders read the main repository's pairs, tiers and graders and write into this folder:

```sh
cd swebench_featbench/pipeline
construction/variants/.venv/bin/python construction/variants/build.py [--write]            # pairs/gen-*, cohorts/generated.txt
python3 construction/repo_pairs/build.py --inputs ../variants_llm/work/inputs [--write]      # pairs/repo-*, cohorts/repo-generated.txt
```

Run them from this folder, not from `.build/` (they refuse to run from a copy). Then `run.py pairs validate` and
`run.py graders selftest` as above. To pin a new model, write its file into `models/` here: `add-model` in the
combined tree would write into `.build/` and be lost.

## Repository tasks (`pairs/repo-*`)

**What they are.** Real bug repairs (SWE-bench Verified) and feature additions (FeatBench-Verified). Each one comes
as the original file (v0) and one rule-based variant of it (v1).
- **v0** is the file that the task's fix changes, as it is in the repository at the task's base commit.
- **v1** is the same file after one LibCST rule: naming, control flow, decomposition or duplication. The variant passed
  the five checks of `swebench_featbench/variants/repo_variants.py`.

There are 43 of them, from 20 tasks. They are the accepted variants whose task touches a single file, where the file
plus the issue text is at most 30,000 characters (small enough for the one-shot format). The other 31 accepted
variants need agent mode. `configs/repo-oneshot.json` runs them, with `max_output_tokens` 16384 so the whole file fits.

**What the model is asked.** It gets the GitHub issue text and the file. It returns the **complete edited file**. The
prompt says that the rest of the repository stays as it is. The v0 and v1 prompts differ only in the code shown.

**How it is graded** (`graders/repo-tests/`).
- **What passes.** The answer replaces the file in the task's real repository, the benchmark's test patch is applied,
  and the task's own tests run. It passes when every `FAIL_TO_PASS` test and every checked `PASS_TO_PASS` test passes
  (the SWE-bench rule). No study-written checks are involved. `grading/tests/test.patch` is byte-identical to the
  benchmark's.
- **What it needs.** The task environments in `$MAINT_REPO_WORK/tasks/<instance_id>/`, built by
  `repo-variants --envs-only` on a lab machine. The profile key `repo_work` says where they are.
- **What can't break.** In the grading stage, the sandbox mounts that folder read-only and puts a temporary overlay on
  the task's repository, so the shared environment never changes. The sandbox has no network.
- **Self-test.** `graders/selftest.py` checks these tasks only when `MAINT_REPO_WORK` is set, and reports them as
  skipped otherwise. On a lab machine it gave 344/344 as expected (2026-11-24).

**Known weaknesses.**
- **The models may have seen the fixes.** The issue texts are public. Report SWE-bench and FeatBench separately
  (proposal section 6).
- **Output tokens mostly measure file length.** The answer repeats the whole file.
- **The prompts contain the issue texts.** `../.gitignore` keeps `problem_statement.md` out of git because the texts
  quote other people's paths and addresses. Decide before committing `pairs/repo-*`.
