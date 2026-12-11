# SWE-bench pairs: real bug fixes, original vs. rule-based and model-made variants

This folder holds pairs made from SWE-bench Verified tasks. Each pair is the original file (v0) and an
automatically rewritten copy (v1) that changes one property of how the code is written. They do exactly the same
thing. Two ways of making v1:
- **LibCST rules** (sections 3-5): 508 pairs, 300 passed every behavior check, **231 ready for a model run**;
- **Claude Haiku 5.5** (section 6): 609 pairs, 410 passed every behavior check, **315 ready for a model run**.

They use the same layout, fields and run pipeline as the pairs in the main `pairs/` folder. You don't need to rebuild
anything: the data is here. Section 1 says how to run it, sections 2-4 how it was made.

The step-by-step build log, with every number and bug found along the way, is in `HISTORY.md`.

## What is in this folder

| Path | What it is | Do you need it to run? |
|---|---|---|
| `pairs/swebench-*/` | the pairs (layout below) | **yes** |
| `cohorts/swebench-oneshot.txt` | 152 pairs whose file + issue fit a one-shot prompt | **yes** (the config uses it) |
| `cohorts/swebench-agent.txt` | all 231 pairs with prompt + grading (for agent mode) | later |
| `tasks/` | the 299 SWE-bench tasks: task.json, gold.patch, test.patch, environment.yml | **yes** (to build the test environments) |
| `pairs/accepted.txt`, `rejected.txt` | pair IDs by check result | no |
| `pairs/summary.json` | per task and rule: which pairs, or why there is none | no |
| `rules.py` | the four LibCST rules | no (to learn / rebuild) |
| `make_tasks.py`, `check_variants.py`, `make_pairs.py`, `task_files.py` | the scripts that built everything | no (to learn / rebuild) |
| `drafts/` | early whole-file previews of the rules (not used) | no |

The run configs are `../pipeline/configs/swebench-oneshot.json` (LibCST pairs) and
`../pipeline/configs/swebench-haiku-oneshot.json` (Haiku pairs, section 6).

## In numbers

| | |
|---|---|
| SWE-bench Verified tasks | 500 |
| Eligible (pure-Python repositories, Django ≥ 4.0) | 299 |
| Tasks whose tests reproduce on our lab machine (without Docker) | 214 |
| Pairs made (one per task × rule × changed file) | 508 |
| **Accepted** (passed all 5 behavior checks) | **300** |
| Accepted and ready to run (fix touches one file → prompt + grading) | 231 |
| ...of those, short enough for one-shot | 152 (from 79 tasks) |

| Rule | Accepted | Rejected | In the one-shot cohort |
|---|---|---|---|
| naming | 131 | 83 | 66 |
| control_flow_extended | 138 | 72 | 75 |
| decomposition | 17 | 31 | 7 |
| duplication | 14 | 22 | 4 |

decomposition and duplication only apply where a file has small helper functions, so they have far fewer pairs.

Claude Haiku 5.5 variants (section 6), the same tasks and checks:

| Property | Accepted | Rejected | In the one-shot cohort |
|---|---|---|---|
| naming | 152 | 51 | 76 |
| control flow | 146 | 48 | 72 |
| decomposition | 44 | 50 | 19 |
| duplication | 68 | 50 | 28 |
| **total** | **410** | **199** | **195** (from 80 tasks); 315 in the agent cohort |

## 1. How to run them

Always use `swebench_featbench/pipeline/run.py`, not the plain `run.py`. It is the same `run.py`, with this
folder's additions laid over it (the `repo-tests` grader, these pairs and cohorts, the config). Your own files are not
changed. The plain `run.py` stops with `unknown grader repo-tests`.

### Step 1: restore the issue texts (once per clone, on your laptop)

The issue texts are not in git: they quote other people's paths and e-mail addresses. These two commands download
them (public benchmark data) and rebuild `tasks/` exactly as it is here (checked: byte-identical):

```sh
python3 swebench_featbench/selection/fetch_texts.py
python3 swebench_featbench/swe_bench/make_tasks.py
```

The prompts in `pairs/` already contain the issue texts. This step is only needed because building the test
environments (step 2) checks that every task folder is complete.

### Step 2: build the test environments on the GPU machine (once, CPU only)

Grading runs each project's real test suite, so the GPU machine needs every task's repository and Python
environment. This builds them (no GPU, no model), about 0.3 GB per task, and checks that each task still reproduces:

```sh
IDS=$(python3 -c "import re;print(','.join(sorted({re.match(r'swebench-(.+?-\d+)-',l).group(1) for l in open('swebench_featbench/swe_bench/cohorts/swebench-oneshot.txt') if l.startswith('swebench-')})))")
python3 swebench_featbench/pipeline/run.py repo-variants --server NAME --run-id swe-envs-001 --envs-only \
    --tasks-root swebench_featbench/swe_bench/tasks --only "$IDS" --detach
python3 swebench_featbench/pipeline/run.py repo-variants --server NAME --run-id swe-envs-001 --status
```

`IDS` = the 79 tasks behind the one-shot cohort (about 24 GB; on our machine 214 tasks took 17 minutes). The
environments go into the profile's `repo_work` folder (default: next to the model folder). Use `swebench-agent.txt`
instead for all 120 tasks.

### Step 3: check before spending GPU time

```sh
python3 swebench_featbench/pipeline/run.py pairs validate     # expect 0 problems
```

On the GPU machine, with `MAINT_REPO_WORK` set to the environment folder, `graders selftest` also checks every pair's
answer key: the reference must pass, the starting file and the broken file must fail. (It has not been run for these
pairs yet; it was 344/344 for the earlier `repo-*` pairs.)

### Step 4: run the model

```sh
python3 swebench_featbench/pipeline/run.py run --config configs/swebench-oneshot.json --model qwen3-coder-30b-a3b-awq \
    --server NAME --run-id swe-oneshot-001 --detach
python3 swebench_featbench/pipeline/run.py status --run-id swe-oneshot-001
python3 swebench_featbench/pipeline/run.py fetch  --run-id swe-oneshot-001      # -> swebench_featbench/runs/swe-oneshot-001/
```

`configs/swebench-oneshot.json` is a copy of `repo-oneshot.json` (the earlier repository pairs): the same decoding,
5 repetitions, seeds and `max_output_tokens` 16384. Only the cohort and the safety limits differ. That is **1,520
model requests** (152 pairs × v0/v1 × 5). Packaging was tested locally: 760 v0 + 760 v1 requests.

### Step 5: read the results

Each rule is its own direction group (`repo-naming`, `repo-control-flow-extended`, `repo-decomposition`,
`repo-duplication`), and the analysis compares v1 with v0 only within a group. Never pool the groups.

## 2. What one pair looks like

```
pairs/swebench-django__django-14373-decomposition/
  v0.py                    the file the bug fix changes, as it is at the task's base commit
  v1.py                    the same file after one rule (here: decomposition)
  change.patch             v0 -> v1, to see the rule's change at a glance
  pair.json                dataset, rule, file, base commit, the rewrites made, and the 5 check results (record.checks)
  tasks/bug_repair/
    prompt.v0.txt          what the model sees: the GitHub issue + the whole v0 file
    prompt.v1.txt          the same, with v1 (the two prompts differ only in the code)
    context.v0.py / .v1.py the starting file
    task.json              grader repo-tests, answer format, where everything came from
    grading/spec.json      which tests to run
    grading/tests/test.patch       the benchmark's test patch, byte-identical
    grading/reference.v0.py        the benchmark's own fix applied to v0
    grading/reference.v1.py        the same fix carried over to v1
    grading/controls/malformed.v*.py   the starting file with a syntax error (must fail)
```

**The model's job:** read the issue, return the complete fixed file.

**Grading (`repo-tests`):** the answer replaces the file in the task's real repository, the benchmark's test patch is
applied, and the task's own tests run. It passes when every `FAIL_TO_PASS` test and every checked `PASS_TO_PASS` test
passes (the SWE-bench rule). Grading runs in the bwrap sandbox, with no network, and never changes the shared
environment. No test was written by us, and no answer key was written by hand.

## 3. How the pairs were made

```
SWE-bench Verified (500 tasks)
  │ 1. make_tasks.py           task list: every pure-Python task; left out: astropy, matplotlib, scikit-learn (88,
  │                            compiled extensions) and Django < 4.0 (113, need Python 3.6)  → 299 tasks
  ▼
  │ 2. lab machine, step 2     build each task's repository + environment; keep it only if FAIL_TO_PASS tests fail
  │                            before the benchmark's fix and pass after it           → 214 tasks (85 left out)
  ▼
  │ 3. lab machine, step 3     for each task × rule: apply the rule (rules.py, LibCST) to each file the fix touches,
  │                            only inside functions the task's tests call; then run the 5 checks
  ▼
  │ 4. make_pairs.py           write v0/v1/pair.json for every variant; for accepted one-file pairs also the prompt
  │                            and grading (task_files.py); write the cohorts
  ▼
pairs/  cohorts/
```

Steps 2-3 are one command on a lab machine (CPU only, about 10 hours for 214 tasks with 6 at a time):

```sh
python3 swebench_featbench/pipeline/run.py repo-variants --server NAME --run-id swe-full-001 --rules swe_bench \
    --tasks-root swebench_featbench/swe_bench/tasks --jobs 6 --detach
python3 swebench_featbench/pipeline/run.py repo-variants --server NAME --run-id swe-full-001 --fetch
swebench_featbench/pipeline/construction/variants/.venv/bin/python -I swebench_featbench/swe_bench/make_pairs.py \
    --inputs swebench_featbench/variants_runs/swe-full-001/inputs --tasks-root swebench_featbench/variants_runs/swe-full-001/tasks
```

The fetched `inputs/` and `tasks/` stay local (git-ignored), so rebuilding needs your own lab run.

### Why SWE-bench Verified, not the full SWE-bench

SWE-bench has three official sets: the full benchmark (2,294 tasks), Lite (300) and Verified (500). We use
**Verified**, as the proposal does:
- **Every Verified task was checked by people:** the issue says clearly what to fix, and the tests check only that.
  In the full set, many tasks have a vague issue or tests that need details the issue never mentions. A model fails
  those whatever the code looks like, which would only add noise to the v0 vs v1 comparison.
- **It is the set most papers report,** so our results can be compared with theirs.
- **The full set would not get around our limits.** It uses the same 12 repositories, so the same exclusions apply
  (no Docker on the lab machines: no compiled extensions, no Python 3.6).

### Why LibCST

LibCST parses Python into a tree that keeps **every** detail of the source: comments, blank lines, spacing, brackets.
A rule changes only the nodes it means to change and writes the file back; everything else stays byte-for-byte the
same. So `change.patch` shows only the rule's change, and the same rule does the same thing in every file: no human
choices, no model writing the variant.

### Why only functions the tests call

The 5th check (the differential test) can only confirm a change when the tests actually run that code. So each rule
is first applied to the whole file, the task's tests are traced to see which functions they call, and only changes
inside called functions are kept (`confirmed_scope` in `../variants/repo_variants.py`). A change the tests never
reach is dropped, not trusted.

## 4. The four rules, with examples

The examples below are real output of `rules.py` on small inputs.

### naming: descriptive local names → `v1`, `v2`, ...

```python
# v0                                     # v1
def total_price(items, tax):             def total_price(items, tax):
    subtotal = 0                             v1 = 0
    for item in items:                       for v2 in items:
        subtotal += item.price                   v1 += v2.price
    return subtotal * (1 + tax)              return v1 * (1 + tax)
```

Only local variables change. Parameters, function and class names, attributes, imports and module names stay, so
nothing outside the function can notice.

### decomposition: a one-line helper used once is inlined

```python
# v0                                     # v1
def _is_valid(name):                     def check(names):
    return name.isidentifier()               return [n for n in names if n.isidentifier()]

def check(names):
    return [n for n in names if _is_valid(n)]
```

In real files the helper is often still defined afterwards (for example a method other code may call); only the
call is replaced.

### duplication: a one-line helper used in several places is copied into each

```python
# v0                                     # v1
def _clean(text):                        def same(a, b):
    return text.strip().lower()              return a.strip().lower() == b.strip().lower()

def same(a, b):                          def key(word):
    return _clean(a) == _clean(b)            return word.strip().lower()

def key(word):
    return _clean(word)
```

### control_flow_extended: the same logic, harder to follow (8 rewrites in one rule)

| Rewrite | v0 | v1 |
|---|---|---|
| split_and | `if user.active and page.public:` | `if user.active:` + nested `if page.public:` |
| elif_to_else_if | `elif x < 0:` | `else:` + nested `if x < 0:` |
| guard_to_else | `if path is None: return None` + rest | `if path is None: ... else: rest` |
| A invert_and_swap | `if key in cache: X else: Y` | `if not (key in cache): Y else: X` |
| B bool_return_to_if | `return isinstance(job, Job)` | `if isinstance(job, Job): result = True else: result = False` |
| C single_exit | two `return`s in an if/else | `result = ...` in each branch, one `return result` at the end |
| D ternary_to_if | `word = "one" if n == 1 else "many"` | `if n == 1: word = "one" else: word = "many"` |
| E de_morgan | `if not (a.ok or b.ok):` | `if not a.ok and not b.ok:` (then split_and nests it) |

Several rewrites usually combine. For example, this function gets guard_to_else and single_exit:

```python
# v0                                     # v1
def f(path):                             def f(path):
    if path is None:                         if path is None:
        return None                              result = None
    text = read(path)                        else:
    return parse(text)                           text = read(path)
                                                 result = parse(text)
                                             return result
```

Each rewrite keeps the order in which expressions are evaluated, and how often. The new name (`result`) is one the
file does not use yet. The rules skip generators and functions that look at their own local variables (`locals()`,
`eval`, ...). The older 3-rewrite `control_flow` rule is kept unchanged in `../pipeline/construction/variants/`, so
earlier results stay reproducible. naming, decomposition and duplication here are exactly those older rules.

Try a rule on any file (LibCST environment:
`python3 -m venv swebench_featbench/pipeline/construction/variants/.venv && swebench_featbench/pipeline/construction/variants/.venv/bin/pip install --require-hashes -r swebench_featbench/pipeline/construction/variants/requirements.lock`):

```sh
swebench_featbench/pipeline/construction/variants/.venv/bin/python -c "
import sys; sys.path.insert(0, 'swebench_featbench/swe_bench'); import rules
out, info = rules.control_flow_extended(open('some_file.py').read()); print(out); print(info)"
```

## 5. The five behavior checks

A pair is accepted only if v1 passes all five. They run on the lab machine, in each task's own environment.

| # | Check | What it proves |
|---|---|---|
| 1 | **compiles** | v1 is valid Python |
| 2 | **test equivalence** | the task's tests give the same result on v1 as on v0 |
| 3 | **transformed reference** | the benchmark's fix, carried over to v1, still passes the task: the bug can still be fixed in v1 |
| 4 | **issue names kept** | the rule did not rename or inline a name the issue text mentions (the issue must still make sense) |
| 5 | **differential test** | the tests run again with a call recorder: every call to a changed function gets the same arguments and gives the same return value and object state in v0 and v1 |

Why 208 pairs were rejected: the differential test in 127 cases, an issue name in 31 (naming), different test results
in 15, the carried-over fix failing in 12 (counted per variant in the lab run). The differential test is deliberately
strict, and some of its rejections look like run-to-run noise (for example values keyed by object ids), but no
rejection was overruled.

## 6. Model-made variants (Claude Haiku 5.5)

The same four properties, made by a model instead of LibCST, so that the study can compare the two. Each Haiku pair
is checked by the same 5 behavior checks and has the same layout, prompts and grading as the LibCST pairs.

| | |
|---|---|
| Pairs | `pairs/swebench-<instance_id>-<property>-haiku/` (`construction_intent` `llm_generated_<property>`) |
| Analysis groups | `llm-naming`, `llm-control-flow`, `llm-decomposition`, `llm-duplication`: never pooled with the LibCST groups |
| Cohorts | `cohorts/swebench-haiku-oneshot.txt`, `cohorts/swebench-haiku-agent.txt` |
| Run config | `../pipeline/configs/swebench-haiku-oneshot.json`: 195 pairs → 1950 requests; the same settings as `swebench-oneshot.json`, only the cohort and limits differ. Run it like step 4 of section 1, with this config; for step 2, take the task IDs from `swebench-haiku-oneshot.txt` |
| Prompt | `../variants_llm/prompts.py`, version 2 (written with the authors to follow the proposal's wording) |
| Generation | `../variants_llm/generate.py --batch submit / collect` (Message Batches API, half price), effort `high` |
| Checks | `run.py repo-variants --llm-gen <generate.py folder>` on a lab machine (`../variants_llm/llm_checks.py`) |

How it differs from LibCST: Haiku sees v0 and the list of functions the tests call (not the issue text), and returns
only the functions it changes; our code puts them into v0 (`splice.py`). Naming uses short generic names (`tmp`,
`res`, `obj`) instead of `v1, v2`. Decomposition and duplication may inline multi-line helpers, where the LibCST
rules inline one-line helpers only.

Haiku was asked once per task and property, on every task where the tests call a function in a file the fix changes
(181 tasks, 724 requests). One task, sympy-13091, was left out because of its size and the budget. Cost: $3.58 in
total, with the Batches API. Checks: lab runs `swe-llm-check-001` (the 79 one-shot tasks) and `swe-llm-check-002`
(the other 102 tasks).

**Haiku vs LibCST on the same 181 tasks.** One cell is one task and one property. "Accepted" means at least one pair
passed the five checks; "no change" means nothing was changed in a function the tests call.

| Property | Haiku accepted / rejected / no change | LibCST accepted / rejected / no change | Both accepted | Only Haiku | Only LibCST |
|---|---|---|---|---|---|
| naming | 133 / 44 / 4 | 115 / 60 / 6 | 104 | 29 | 11 |
| control flow | 129 / 41 / 11 | 125 / 46 / 10 | 119 | 10 | 6 |
| decomposition | 43 / 48 / 90 | 17 / 28 / 136 | 8 | 35 | 9 |
| duplication | 65 / 46 / 70 | 13 / 20 / 148 | 7 | 58 | 6 |
| **total** | **370 / 179 / 175** | **270 / 154 / 300** | **238** | **132** | **32** |

- When something was changed, about two thirds pass the checks for both methods (Haiku 67%, LibCST 64%).
- Haiku makes many more decomposition and duplication variants (108 vs 30 cells), because it may inline multi-line
  helpers. Naming and control flow are close.
- Tasks with at least one accepted variant: Haiku 141, LibCST 140, both 134.
- Why Haiku answers were rejected (first failing check): 155 the differential test (a changed function behaves
  differently from the original), 23 the repository's test results differ, 1 the transformed reference fails.

## 7. Good to know

- **Multi-file fixes.** 65 accepted pairs belong to tasks whose fix touches several files. They have no prompt and
  grading, because `repo-tests` replaces exactly one file.
- **Agent mode.** `cohorts/swebench-agent.txt` (231 pairs) is ready, but there is no agent config for these pairs
  yet. The existing agent configs give the model one file in an empty folder, so the agent settings for repository
  tasks still need a decision.
- **Not in git.** 6 pairs (pylint-4970, sphinx-10466, django-16454; 4 of them accepted) and the task folder of
  requests-6028 are git-ignored: their files hold public text that the privacy check refuses (contributors' e-mails
  in copyright comments, an example home path in a docstring, example credentials in test names). They are not in
  the cohorts. `make_tasks.py` brings the task folder back.
- **Redacted prompts.** In 13 prompts, a home path or e-mail address in the issue text was replaced by `<user>` or
  `<email>`. The code is never changed. Each edit is listed in `task.json` → `prompt_edits`.
- **The models may have seen these fixes.** SWE-bench issues are public. Report SWE-bench separately from other
  data.
- **Output tokens mostly measure file length,** since the answer repeats the whole file.
- **85 tasks left out.** Their tests do not reproduce on our machine without Docker: sphinx 32, pytest 19 (all),
  xarray 19, pylint 6, requests 5, django 4. The reasons per task are in
  `../variants_runs/swe-full-001/environments.json`.
