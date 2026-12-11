# Grader verification record (2026-11-16)

The repo's graders (`graders/`) were checked in three ways. No model was involved: only trusted, study-written answers were executed.

## 1. Same verdicts as the original study graders

`construction/compare_with_original_graders.py` graded every self-test candidate twice: once with the original grader, run in a scratch copy of the study workspace, and once with `graders/grade.py`. For each task and variant, the candidates were:
- the reference answer;
- the stored wrong, malformed and alternate controls;
- the starting program, for edit tasks;
- an empty answer.

| Family | Identical verdicts |
|---|---|
| qa-json-typed | 460/460 |
| qa-json-numeric | 96/96 |
| python-probe-stage9 | 170/170 |
| python-edit-stage4 | 48/48 |
| python-edit-review1113 | 32/32 |
| python-edit-stage6a | 60/60 |
| python-edit-stage6b | 180/180 |
| java-slice-stage3 | 24/24 |
| java-slice-stage7 | 70/70 |
| java-slice-stage8 | 40/40 |
| **Total** | **1180/1180** |

Environment: macOS, Python 3.12.2, Temurin JDK 17.

## 2. Self-test (`graders/selftest.py`): every known verdict as expected

| Machine | Python | JDK | Result |
|---|---|---|---|
| macOS (development) | 3.12.2 | Temurin 17 | 1180/1180 |
| macOS (development) | 3.12.2 | Temurin 25.0.2 | 134/134 (Java families) |
| lab-blackwell-2 (Ubuntu 26.04), unmodified system | 3.12.13 (vLLM env) | OpenJDK 25.0.5 (`/usr/bin/javac`) | 1180/1180 |
| lab-blackwell-2, unmodified system | 3.14.4 (`/usr/bin/python3`) | OpenJDK 25.0.5 | 1180/1180 |

A crash inside grader code counts as a failure of the self-test, never as a correctly rejected answer. This rule was added after a vendoring mistake made the "wrong" controls fail for the wrong reason; that mistake has been fixed.

## 3. Answer keys reproduce on newer runtimes

| Check | Machine / runtime | Result |
|---|---|---|
| `check_java_keys.py`: stage7/8 SWE observations behind the Q&A keys and completion expectations | macOS JDK 17; macOS JDK 25; lab-blackwell-2 OpenJDK 25 | 60/60 variants, every field identical, on all three |
| `check_python_keys.py`: stage9 Q&A keys | Python 3.12.2, 3.13.7, 3.14.4 | 50/50 on all three |

**Conclusion:** the server's Java 25 works as-is, so no JDK 17 install is needed there. Python 3.12 or newer is required, and 3.12 to 3.14 behave identically on these checks.

**Not covered.** The stage3 and stage10 Python Q&A keys, and the stage3 and stage10 Java keys, were made with derivation code that is not re-run here. Their graders are pure JSON comparisons, so the runtime cannot affect grading. The runtime would matter only if someone re-derived those keys.

## Patch: safe serialization in the stage6a/6b workers (2026-11-18)

**Found in the first main runs.** In `expand1-c104/bug_repair`, 3 model answers per run (v0, rounds 0–2) made the `python-edit-stage6a` worker crash. The answers implement `map_files` to return the `Directory` object instead of `None`. The study profile's case 116 had already marked that **failed**. The worker then crashed while writing its JSON result, because a `Directory` object is not JSON-serializable. The grade stage correctly recorded these as grading errors, not as wrong answers. The original study grader has the same code and would have crashed the same way.

**Patch** (in `construction/vendor_graders.py`, applied to `python-edit-stage6a/vendor/worker.py` and `python-edit-stage6b/vendor/worker.py`): `json.dumps(..., default=lambda o: {'unserializable': type(o).__name__})`. Verdicts (`passed` per case, `all_passed`, dataset tests) are computed before serialization, and `accepted` is derived only from them. The patch therefore changes no verdict for any answer that could be graded before; it only lets crashing answers be graded.

| Check | Result |
|---|---|
| re-vendoring | only the two `worker.py` files and their `VENDORED.json` changed |
| `graders/selftest.py` | 1180/1180 as expected |
| `construction/compare_with_original_graders.py` | 1180/1180 identical verdicts to the original study graders |
| the 3 crashing answers, re-graded | graded normally: **not accepted** (the profile fails, and the dataset's own tests fail too) |

## Addition: per-case details in `qa-json-numeric`, and Q&A re-grade (2026-11-20)

**Why.** Partial credit for Q&A (`qa_score` in `stages/analyze.py`) needs to know which cases an answer got right. `qa-json-typed` already recorded `case_count`, `wrong_cases` and `extra_cases`; `qa-json-numeric` only recorded the overall verdict.

**Change.** `graders/qa-json-numeric/adapter.py` now also records `case_count`, `wrong_cases` and `extra_cases`, with a case = a top-level key of the answer key, compared with the grader's own `equal`. `passed` is computed exactly as before.

| Check | Result |
|---|---|
| `graders/selftest.py` | 1180/1180 as expected |
| `construction/compare_with_original_graders.py --grader qa-json-numeric` | 96/96 identical verdicts to the original stage3 grader |
| Re-grade of every saved Q&A answer in smoke-001/003/004, tierA-001, timing-tierA-001, usable-001 (`stages/grade.py --regrade qa --unsandboxed-qa`, on the controller laptop, Python 3.12; Q&A answers are only parsed as JSON, never executed) | 1,102 answers: 0 verdict changes in either view; `qa-json-typed` details byte-identical (1,372 view records); `qa-json-numeric` old fields identical, case fields added (832 view records); all non-Q&A grades untouched |
