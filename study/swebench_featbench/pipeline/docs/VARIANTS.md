# Generated variants: one maintainability property at a time

> In this repository this file lives in `swebench_featbench/pipeline/docs/`, and the paths below are those of the
> combined tree. Run the commands through `python3 swebench_featbench/pipeline/run.py` instead of `python3 run.py`
> (see `swebench_featbench/pipeline/README.md`).

This is the variant-creation step of the proposal (section 4). Each original program gets up to four variants. Each variant changes **one** property and keeps the program's behavior. The variants are made with LibCST, which edits Python code and keeps its formatting and comments. Every variant then has to pass behavior checks, and any variant that fails a check is skipped.

| Property | `transformation` | What changes in v1 |
|---|---|---|
| Naming | `naming` | Descriptive local variable names become neutral names `v1, v2, ...` (e.g. `removed_item` → `v1`). Parameters, attributes, globals, class members and nested function names stay. Functions that may look names up at run time (`locals`, `vars`, `eval`, `exec`, `getattr`, ...) or use `global`/`nonlocal` are left alone, and so are names printed by f-string `{x=}` |
| Control flow | `control_flow` | Conditions are nested more deeply: `if a and b:` becomes nested `if`s, `elif` becomes `else: if`, and an early-exit guard (`if c: return/raise/continue/break` followed by more code) becomes `if c: ... else: <rest>` |
| Decomposition | `decomposition` | A helper called from **exactly one** place is inlined into its caller |
| Duplication | `duplication` | A helper called from **two or more** places is copied into every caller |

Decomposition and duplication only inline helpers whose body is a single `return <expression>`. A call site is inlined only when:
- its arguments are names, constants or attribute chains;
- every parameter is used;
- the call site does not shadow the helper's other names.

Under those rules, substituting the arguments cannot change evaluation order or side effects. Public helpers stay defined, because public interfaces are unchanged (proposal section 4). Only their uses inside the program are inlined. A private `_helper` is removed once it has been inlined everywhere.

The transformations never see tasks, tests or reference solutions.

## Checks (a variant is kept only if all pass)

For each original (the `v0` of a usable Python bug-repair or feature-edit pair) and each property, `construction/variants/build.py` runs these checks:

1. **Compiles.**
2. **Grader equivalence.** The variant is graded as an answer to the original task, using the task's real grader, dataset tests and study checks. It must get exactly the same verdict and per-case details as the original program. This means:
   - a repair variant still shows the target bug and adds no new failure;
   - a feature variant keeps the existing behavior and still fails the new acceptance checks.
3. **The task stays solvable.** The task's reference solution, transformed the same way, passes the task. It becomes the variant's reference, and its answer key comes from execution.
4. **Differential test** (`construction/variants/diff_test.py`). Run original vs variant, and reference vs transformed reference, on the same inputs. The results must be identical on every input. The inputs are:
   - every call the dataset tests make into the program (functions, methods with the object state before the call, constructors);
   - mutated versions of those calls (numbers ±1/0/−1/×2, empty or reversed strings and lists, ...).

   For each input, the test compares the return value, the exception class, the printed output, and the arguments and object state after the call. Object addresses are normalized. Inputs that time out are left out of the comparison and counted.
5. **The request still makes sense.** The variant must not rename or inline an identifier that the task's request names as code. That means a name with `_`, a digit or an inner capital, or a name in quotes or backticks; plain words such as "key" or "day" don't count. The request is only checked after the variant is made and never steers it.

Matching test results are strong evidence of identical behavior, not a proof (proposal section 4).

## Result (2026-11-23)

50 originals × 4 properties = 200 attempts. Every attempt and its outcome is in `construction/variants/report.json`.

| Property | Accepted | Rejected | Not applicable |
|---|---|---|---|
| naming | 40 | 3 (request names the variable: `is_alpha`, `vowel_count`, `word_con_count`) | 7 |
| control_flow | 25 | 0 | 25 |
| decomposition | 2 | 2 (request names the inlined helper: `get_tag_name`, `is_palindrome`) | 46 |
| duplication | 1 | 0 | 49 |

The **68 accepted variants** are pairs `pairs/gen-<property>-<base>/`:
- `v0` is the original, byte-identical to the source pair's `v0`;
- `v1` is the variant.

They are listed in `cohorts/generated.txt` and have tier `G` (generated and machine-checked, not hand-reviewed). The grading material is the source task's v0 material. The v1 reference is the transformed reference. `grading/controls/wrong.v*.py` hold the unchanged original or variant, which must fail. The grader self-test covers all of them.

Decomposition and duplication rarely apply because these programs are small: most have no helper that the rules allow inlining. Report them as descriptive only.

Each property gets its own direction group (`generated-naming`, `generated-control-flow`, `generated-decomposition`, `generated-duplication`), so the analysis tests each property separately and never pools them.

## Rebuild

```sh
python3 -m venv construction/variants/.venv
construction/variants/.venv/bin/pip install --require-hashes -r construction/variants/requirements.lock   # LibCST 1.8.6
construction/variants/.venv/bin/python construction/variants/build.py            # checks only -> report.json
construction/variants/.venv/bin/python construction/variants/build.py --write    # also rewrite pairs/gen-* and the cohort
python3 run.py pairs validate && python3 run.py graders selftest
```

LibCST is needed only here, in its own git-ignored environment. The run pipeline stays standard-library only. The build runs trusted benchmark code without a sandbox. Rebuilding changes the pairs, so runs packaged earlier keep their own frozen copies. Use new run IDs after a rebuild.
