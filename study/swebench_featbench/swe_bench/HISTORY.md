# How the SWE-bench pairs were built: status log and details

The step-by-step record of building this folder (2026-11-24 to 2026-11-25). For how to use the pairs, read
`README.md`.

Goal: for every SWE-bench task that runs on the lab machines, turn each file the task's fix touches (v0) into four
variants (v1), one per rule, and keep a variant only when the task's tests show it behaves exactly like v0.

| Rule | What it changes |
|---|---|
| `naming` | local variables -> `v1`, `v2`, ... (parameters, function/class names, attributes, imports, module names stay) |
| `control_flow_extended` | the 3 old control-flow rewrites + 5 new ones (A-E), all in one variant; see `rules.py` |
| `decomposition` | a one-line helper called from one place is inlined there |
| `duplication` | a one-line helper called from several places is copied into each caller |

`rules.py` holds the rules. `naming`, `decomposition` and `duplication` are the existing ones unchanged
(`../pipeline/construction/variants/transforms.py`, `../variants_function_level/scoped_transforms.py`). The old
`control_flow` rule also stays unchanged, so earlier results stay reproducible. This run uses `control_flow_extended`.

The checks are the same 5 as in `../variants_results/` (compiles, test equivalence, transformed reference, issue
names kept, differential test), run in each task's own environment on a lab machine.

## Status

| Step | Status |
|---|---|
| Rules written; behavior self-test (2,176 calls on 7 test functions, 0 differences) | done (2026-11-24) |
| Drafts on the 25 SWE-bench files of the earlier 50-task set (`drafts/`, whole-file rules, no tests run) | done: 0 syntax errors |
| Pairs for the same 25 tasks in the main repository's layout (`pairs/`, `make_pairs.py`) | done: 60 pairs; see below |
| Task list: all 299 eligible SWE-bench Verified tasks (`make_tasks.py` -> `tasks/`) | done (2026-11-25) |
| The 5 checks for the 23 new control-flow pairs (lab run `swe-cfx-check-001`, results in `../variants_runs/swe-cfx-check-001/`) | done (2026-11-25): 20 accepted, 3 rejected |
| The full run: environments, 4 rules, 5 checks, inputs (lab run `swe-full-001`, results in `../variants_runs/swe-full-001/`) | done (2026-11-25, 04:32-14:17 UTC); see "Results of the full run" |
| Pairs of the full run (`make_pairs.py --inputs ../variants_runs/swe-full-001/inputs ...`) | done: 508 pairs, `pairs validate` 0 problems |
| The 5 checks for the 5 control-flow pairs fixed after the run (django-15561, django-15629; lab run `swe-cfx-fix-001`, results in `../variants_runs/swe-cfx-fix-001/`) | done (2026-11-25): all 5 rejected by the differential test (9 and 15 functions differ, no test result differs) |

## Results of the full run (`swe-full-001`)

299 eligible tasks. 214 reproduce on the lab machine without Docker; 85 are left out
(`../variants_runs/swe-full-001/environments.json` -> `left_out`): 54 FAIL_TO_PASS tests do not go from failing to
passing, 16 PASS_TO_PASS tests do not pass, 14 no test results could be read, 1 install failed. By repository:
sphinx 32, pytest 19 (all of them), xarray 19, pylint 6, requests 5, django 4, sympy 0.

Pairs (one per task, rule and changed file; `pairs/accepted.txt`, `rejected.txt`; every pair is checked):

| Rule | Accepted (tier G) | Rejected |
|---|---|---|
| naming | 131 | 83 |
| control_flow_extended | 138 | 72 |
| decomposition | 17 | 31 |
| duplication | 14 | 22 |
| **Total** | **300** | **208** |

140 of the 214 tasks have at least one accepted pair. Of the 300 accepted pairs, 235 have `tasks/` (prompt and
grading), 155 of them fit the one-shot prompt; 65 belong to tasks whose fix touches several files (no `tasks/`,
see below). 13 prompts had a value redacted.

Not in git (`../.gitignore`, `pairs/not-in-git.txt`): the 6 pairs of pylint-4970, sphinx-10466 and django-16454
(4 of them accepted) and the task folder of requests-6028. Their files hold public benchmark text that
`tools/check_private.py` refuses (contributors' e-mails in copyright comments, an example home path in a Django
docstring, example credentials in test names). They stay on disk and are rebuilt by `make_pairs.py` /
`make_tasks.py`, but are left out of the cohorts, so a clone without them validates: `cohorts/swebench-agent.txt`
has 231 pairs, `cohorts/swebench-oneshot.txt` 152. Privacy check after this: 0 problems (2026-11-25).

Why variants were rejected (lab run, per variant): the differential test found a difference in 127; the issue text
names an identifier the rule renamed in 31 (naming); the task's test results differed in 15; the transformed
reference failed in 12. Rejected pairs are not used. Some differential-test rejections look like run-to-run noise
(e.g. django-13933 naming: only a `deepcopy` memo dictionary keyed by object ids differs), but they are not overruled.

Rule bugs found by the run (the "compiles" check caught all of them; none is in an accepted pair):
- `control_flow_extended`, 5 files (django-15561, django-15629, pylint-4604, sympy-13877, sympy-17139): a split or
  negated condition spanning several lines lost the brackets that held it together. Fixed in `rules.py`
  (`_Bracket`, applied only to output that does not compile, so every other variant is byte-identical to the checked
  one). Behavior self-test after the fix: 2,176 calls, 0 differences. The fixed files compile; in the 3 tasks
  other than django-15561 and django-15629 the tests call none of the changed functions (no variant), and the 5
  pairs of those two tasks were rejected by the differential test (`swe-cfx-fix-001`).
- `decomposition` (the old rule, unchanged on purpose), 1 file (django-15732): inlining a helper put an expression
  in a keyword argument's name (`old_index.name=...`). No variant for that task.

`drafts/<instance_id>/<rule>__<file>.diff` are whole-file previews only. The real run applies each rule only inside
functions that the task's tests call, so that the differential test can confirm every change.

Full run: `python3 swebench_featbench/pipeline/run.py repo-variants --server NAME --run-id swe-full-001 --rules swe_bench --tasks-root swebench_featbench/swe_bench/tasks --jobs 6 --detach` (then `--status`, `--fetch`);
afterwards `make_pairs.py --inputs ../variants_runs/swe-full-001/inputs --tasks-root ../variants_runs/swe-full-001/tasks`.

## Pairs (`pairs/`)

Same layout as the main repository's `pairs/` (docs/PAIRS.md), one folder per task, rule and changed file:

```
pairs/swebench-<instance_id>-<naming|control-flow|decomposition|duplication>[-<file stem>]/
  v0.py          the original file at the task's base commit
  v1.py          the variant (the rule applied inside the functions the task's tests call)
  change.patch   v0 -> v1
  pair.json      dataset, rule, file, base commit, rewrites made, scope, and record.checks
pairs/accepted.txt  rejected.txt  not-checked-yet.txt   pair IDs by check status (one per line, like cohorts/)
```

`pairs/` now holds the full run (above). The rest of this section describes the first try on the 25 tasks of the
earlier set (`make_pairs.py --inputs ../variants_llm/work/inputs`, with the LibCST environment of
`../pipeline/construction/variants/`); the full run replaced those pairs. Status of the first 60 (2026-11-24):
- naming, decomposition, duplication: these rules did not change, and every v1 is byte-identical to the variant the
  earlier lab run checked, so that run's result is copied into `record.checks`: 23 accepted, 14 rejected;
- control-flow (extended): 23 pairs, checked by the lab run `swe-cfx-check-001` (2026-11-25): 20 accepted,
  3 rejected by the differential test (django-15104, django-15277, xarray-7393; the old control_flow rule was
  rejected on the same three tasks). No test result differed in any of them.

Total: 43 accepted, 17 rejected (`pairs/accepted.txt`, `pairs/rejected.txt`).

### Prompts and grading (`tasks/bug_repair/`)

An accepted pair whose task's fix touches **one** file gets `tasks/bug_repair/`, with the same files, prompt text
and grader (`repo-tests`) as `../pipeline/pairs/repo-*` (`task_files.py`):
- `prompt.v0.txt` and `prompt.v1.txt`: the issue text and the whole file. They differ only in the code shown;
- `grading/`: the benchmark's test patch (byte-identical), the gold-patched file as `reference.v0.py`, and the
  transformed reference from the lab run as `reference.v1.py`. Nothing is written by hand.

| | Pairs | Cohort (`cohorts/`) |
|---|---|---|
| File + issue fit the one-shot prompt (30,000 characters, as for `repo-*`) | 27 | `swebench-oneshot.txt` |
| Too long for one-shot: agent mode only | 9 | (only in `swebench-agent.txt`) |
| All accepted single-file pairs | 36 | `swebench-agent.txt` |
| Accepted, but the fix touches 2 files (django-14631, django-16032): no `tasks/`, since `repo-tests` replaces one file | 7 | none |

`../pipeline/run.py` copies the 36 pair folders with `tasks/` into the combined tree's `pairs/` and the two cohorts
into its `cohorts/`, so `run.py pairs validate` checks them (0 problems, 2026-11-25) and a config can use
`"cohort": "cohorts/swebench-oneshot.txt"`. Where a rule did not change (naming, decomposition, duplication), the
task files are byte-identical to the matching `repo-*` pair's (135 files compared).

The issue text in the prompts is the benchmark's, except that private values are replaced by placeholders
(`task_files.redact`: home paths -> `/Users/<user>`, e-mail addresses -> `<email>`, tokens -> `<token>`; the same
patterns as `tools/check_private.py`). Each edit is listed in `task.json` -> `prompt_edits`; the code is never changed.
In the first 36 pairs, one was edited (xarray-7393-decomposition: one home path).

The `repo-tests` self-test needs the task environments (`MAINT_REPO_WORK`), so it only runs on a lab machine.
