# Tasks: what the model is asked to do

## The basic idea

A **pair** is two versions of the same program, `v0.*` and `v1.*`, in `pairs/<pair_id>/`.
- Both versions have the same behavior, within the inputs the study checked.
- They differ in one maintainability factor, for example: opaque variable names, nested inverted conditions, extra indirection, extracted or inlined methods, or removed duplication.

A **task** is one job given to the model on a pair. Every task has a prompt for each version:
- `tasks/<type>/prompt.v0.txt`
- `tasks/<type>/prompt.v1.txt`

The two prompts differ **only in the code they show**. Instructions, inputs and answer format are identical.

There is one necessary exception, checked by script across all 189 tasks. In 44 SWE prompts, the sentence that names the source methods to trace lists different method names. The extracted or inlined helpers exist in only one of the two versions, e.g. `closeAll, closeAndAccumulate` versus `closeAll`. The experiment sends both prompts to the same model and compares:
- correctness, judged by the task's grader;
- output tokens;
- request time.

Any difference between v0 and v1 is attributed to the code change.

There are four task types:

| Type | Model returns | Total tasks | In recommended tiers | Datasets |
|---|---|---|---|---|
| `qa` | a JSON object of traced results | 92 | 63 | CanItEdit, HumanEval+, MBPP+, SWE-Refactor (Java) |
| `bug_repair` | the complete fixed source file | 53 | 39 | HumanEvalFix, CanItEdit |
| `feature_edit` | the complete edited source file | 22 | 11 | CanItEdit |
| `masked_completion` | only the code for one marked gap | 22 | 4 | SWE-Refactor (Java), HumanEval+, MBPP+ |

"In recommended tiers" means the task belongs to a Tier A, B or C pair and is listed in that pair's `usable_tasks`. For Tier C pairs, that is the Q&A task only. See `docs/TIERS.md`. Every task's `task.json` has `"recommended": true/false`.

## Q&A (`qa`): code comprehension by tracing

**What the model is asked.** It gets the program and a list of concrete scenarios: function calls with given arguments, or small object-building recipes. For each scenario it must report what the code actually does:
- return values;
- which exception is raised, if any;
- how arguments or objects look afterwards;
- for the SWE tasks, the sequence of recorded calls or events.

The answer is one JSON object keyed by scenario ID, following a schema stated in the prompt. The model must not run the code. It has to read it.

**Why Q&A exists in this study.** A single transformation, such as renaming 6 variables, may be too small to change whether a model can *edit* code correctly. A code-comprehension question measures something more direct: can the model still follow what the code does after the change? Q&A answers are also checked exactly. There's no partial credit and no room for "close enough" code.

**Why SWE-Refactor Q&A in particular.** It is the main backup measurement if the Python transformations turn out to be too weak to show any difference.
- The changes are **real refactorings made by developers** (Extract Method / Inline Method) in real Java projects such as checkstyle, javaparser, hibernate, jadx and mockito. They are not changes written by the study.
- The code is longer and less familiar than benchmark functions, so the model can't answer from memory of a well-known problem.
- The study does not modify supplied code; it writes only the scenarios and the test drivers.

**The three Q&A styles.**

| Style | Pairs | What a scenario looks like |
|---|---|---|
| **Python object scenarios** (stage3) | CanItEdit `degrade-*`, `manual-connect` | A recipe in prose, e.g. "Build `ALet("x", ...)`; with live={"r"} report `free_vars`, `interference` …". The prompt gives the JSON shape to return. |
| **Python call tracing** (stage9, stage10) | HumanEval+, MBPP+ | An entry point plus a list of calls (`{"id":"c0","args":[10,4]}`). Return `value`, `exception` and `arguments_after` per call. Tuples, sets and dicts use a stated JSON encoding. |
| **Java scenario tracing** (stage3, stage7, stage8, stage10) | SWE-Refactor | The real source file plus a small study-written driver and stub classes. The driver lists the scenarios (e.g. `C={{"default"},{"fallback"},...}`) and how each one is run. The model traces the source methods for each scenario and reports the declared result object. |

**How answer keys are made.** Every key comes from **executing** v0 and v1 on the scenarios. Python runs directly; Java runs on JDK 17 with the study-written driver and stubs. No key is written by hand. Keys are in `grading/reference.v0.json` and `grading/reference.v1.json`. Because both versions behave the same on these scenarios, the two keys are equal. The question is whether the model can work them out from each version of the code.

**How Q&A is graded.** The answer is parsed as JSON and compared with the key: same keys, same values, same types. Duplicate keys are rejected, and key order is ignored. The stage3 Q&A grader (`qa-json-numeric`) treats integers and floats as interchangeable and allows a 1e-9 tolerance. The others (`qa-json-typed`) require exact types. See `docs/GRADERS.md`.

**What makes a Q&A task good (and the known weaknesses).** The reviews checked the following:
- Every changed branch is driven both ways by some scenario.
- Answers take at least four distinct values, so guessing is hard.
- The answer can't be read off a docstring or the function name.

Pairs that fail these checks are marked *revise* in `docs/TIERS.md`. Examples:
- All 10 HumanEval+ Q&As: every answer follows from the correct docstring shown in the prompt.
- Several MBPP+ Q&As: the calls never reach the changed branch.

## Bug repair (`bug_repair`)

**What the model is asked.** It gets a program with one bug and a specification ("Fix the existing implementation to satisfy this specification …"), plus a "Scope and compatibility" note. It must return the **complete fixed source file**, without Markdown fences or explanation.

**Where the bugs come from.**
- **HumanEvalFix (38 tasks):** the dataset's own seeded bugs.
- **CanItEdit (15 tasks):** repair-style requests from the dataset.

The study then applied the maintainability change to the buggy program, so v0 and v1 contain the same bug in differently written code.

**How it is graded.** Two kinds of checks run:
1. The **dataset's own tests**, unmodified.
2. **Study-written behavior checks** that also confirm the rest of the program still works.

The details are in `docs/GRADERS.md`.

**Known weakness.** HumanEvalFix problems are well known, so a model may fix them from memory without reading the changed code. All HumanEvalFix pairs are therefore Tier B at best. In 11 pairs the bug sits outside the changed code, so they are marked *revise*.

## Feature edit (`feature_edit`)

**What the model is asked.** It gets a working program and a change request from CanItEdit, for example "Add a new intersection type 'Roundabout' … reduce traffic by 30%". It must return the **complete edited source file**.

**How it is graded.** The same way as bug repair: the dataset's tests for the requested feature, plus study-written checks that existing behavior is preserved.

**Known weakness.** Some requests can be implemented without touching the changed code. For example, one request adds a guard before the transformed logic, and another replaces the whole algorithm. The reviews flag these as "task does not exercise the transformed code".

## Masked completion (`masked_completion`)

**What the model is asked.** It sees the source with one region replaced by a `/* <FILL> */` marker (Java) or a gap marker (Python), plus a description of what the region must do. It returns **only the code for the gap**.

**How it is graded.** The answer is inserted into the gap, then:
- **Java:** the file is compiled with study-written stubs and run with a study-written driver. Its outputs must equal those of the original version.
- **Python:** the dataset's assertion script and probe calls are run, and their results must match the reference run.

**Known weakness.** Few of these are recommended (4 of 22).
- The hidden region often contains code that is identical in both versions, so masking removes the very change being studied.
- Some instructions dictate the code to write.

For the 10 Tier C SWE pairs, only the Q&A task is recommended.

## What the model must return: format rules

| Type | Required response | Notes |
|---|---|---|
| `qa` | one JSON object, nothing else | The prompt says "Return only the requested JSON object" / "No Markdown or explanation". |
| `bug_repair`, `feature_edit` | complete source file, no fences | |
| `masked_completion` | the gap text only, no fences | |

The grading stage records two views for every answer:
- **strict:** the raw response must already be in the required form.
- **single_fence:** one surrounding Markdown code fence, with no other prose, is removed first.

The primary view is declared in the run configuration before generation; the shipped configs use `single_fence`. Graders never repair answers on their own, so every grader treats fences the same way.

## Where to find things in a task folder

```
pairs/<pair_id>/tasks/<task_type>/
  task.json            metadata: grader family, answer format, test origins, whether it is recommended,
                       prompt edits, and the original task record ("record")
  prompt.v0.txt        exactly what the model sees for v0 (likewise v1)
  context.v0.*         the code embedded in the prompt (for masked tasks: with the gap)
  contract.v0.txt      (SWE) the scenario/driver contract shown in the prompt
  grading/             PRIVATE: answer keys, references, tests. Never send these to a model.
```

`docs/GRADERS.md` explains each file under `grading/`.
