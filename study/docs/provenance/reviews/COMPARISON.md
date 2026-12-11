# Comparison: second-opinion review vs. independent-review-2026-11-15

**Reviews compared**
- **A (mine):** `second-opinion-2026-11-15/`, saved before B was read. It is unchanged; see `INDEPENDENT_LOCK.json`, which still verifies.
- **B (prior):** `independent-review-2026-11-15/`. It is unchanged; its file hashes were recorded before reading and re-verified afterwards.

**New artifacts (this folder)**
- `pair-comparison.csv`: for every pair and dimension, A, B, A-revised, the kind of disagreement, and how it was resolved.
- `revised-pair-review.jsonl`: A with the revisions below applied. The locked `pair-review.jsonl` is not edited.
- `revision-log.jsonl`: one entry per change, with its cause and evidence.
- `comparison-summary.json`: counts before and after.
- `../tools/compare.py`, `../tools/revise_after_comparison.py`.

**Method.** I matched the reviews by pair ID. Every disputed point and every finding made by only one reviewer was checked against the owning source, prompt, reference or grader. The checks were limited to bounded runs:
- the existing stage9 grader through my temp-directory probe;
- JDK 17 compiles in the scratchpad;
- static diffs and greps.

There were no model calls and no environment reconstruction, and the dataset was not modified.

## 1. Overall agreement

| Dimension | Agree (before) | Agree (after my revisions) | A original | B | A revised |
|---|---|---|---|---|---|
| Behavioral preservation | 151 / 154 | 154 / 154 | 149 supported / 3 violated / 2 insufficient | 150 / 4 / 0 | 150 / 4 / 0 |
| Intervention quality | 111 | 114 | 64 meaningful / 53 weak / 37 confounded | 86 / 55 / 13 | 61 / 56 / 37 |
| Task suitability | 110 | 133 | 112 suitable / 37 needs revision / 5 unsuitable | 108 / 44 / 2 | 92 / 55 / 7 |
| Disposition | 110 | 129 | 17 keep / 100 KWR / 26 revise / 11 exclude | 0 / 103 / 45 / 6 | 16 / 84 / 42 / 12 |

(KWR = keep with restrictions.)

64 pairs agreed on all four dimensions before any revision.

**Disagreements that are not substantive (no change made):**
- **Terminology:** 16 disposition rows are keep (A) versus KWR (B). B never issues an unrestricted keep; A uses "keep" when no restriction beyond the cohort-wide ones applies.
- **Terminology:** 19 intervention rows are "confounded" (A) versus "meaningful" (B). Both reviews record the same co-changes (comment loss, API additions, mixed release changes). A labels such joint treatments confounded; B calls them meaningful joint interventions.
- **Severity:** 6 disposition rows are exclude (A) versus revise (B): `expand1-c14`, `expand2-c35`, `expand2-c102`, `expand2-h39`, `swe8-session-visitor`, `swe8-string-pool`. Both reviews agree none is usable as-is. A excludes because the fix would amount to a new pair, or the supplied code can't be edited. B frames the same need as revision.
- **Threshold:** 17 intervention rows are weak versus meaningful. These are judgments about how strong one or two inverted guards are. I accepted B in 3 cases where the artifacts favored B (section 4).

## 2. Findings made by only one reviewer

### Found only by B: each one independently re-verified

| Finding | My verification | Verdict |
|---|---|---|
| **`expand9-canitedit-48`: a valid answer is rejected.** The prompt gives no tie rule; the private assertion requires the earliest tie. | I ran B's later-tie candidate on v0 and my own equivalent on v1 through the active grader: both fail on c0. A brute-force check over 3000 random arrays shows the candidate always returns an optimal in-range subarray. | **Confirmed.** My equal-sum alternative checks missed tie cases. |
| **`expand9-humaneval-plus-46` completion: forbidden recursion is accepted.** | B's fill passes on v0. Their fill starts with `else:`, which is invalid in v1's gap, so I wrote a v1-shaped recursive fill; it also passes. Both prompts contain "Do not use recursion". | **Confirmed on both arms.** |
| **`swe8-context-resolution`: dispatch change.** In v1, a legacy one-argument `solveType` override is bypassed. | B's two Java files match the supplied v0/v1 defaults line by line. Compiled and run with the existing temurin-17 in my scratchpad: v0 prints `legacy-resolution`, v1 prints `unsolved`. The interface Javadoc says contexts "will override this method". The fixture overrides both arities. | **Confirmed.** A genuine change to the extension contract; I had listed only a hypothetical accidental override. |
| **Release-history wording in model-visible prompts:** `swe8-attribute-rendering`, `swe8-plugin-loading`, `swe8-session-visitor`, `swe8-string-pool`, `swe8-context-resolution`. | A grep of prompt prose outside code fences found "Newly added ... API", "The release changes null-auth fallback behavior", "The after release relaxes ...", and "old one-argument ... added type arguments". `swe7-sequences` matched only on "release a connection", a false positive. | **Confirmed (5 prompts).** My leak scan's term list didn't include release vocabulary. |
| **Scored calls copied from visible doctests:** HumanEval+ 40 (3), 43 (5), 46 (1), 47 (1), 49 (2), 55 (3), 56 (2), 57 (3). | My own overlap script reproduces exactly these 20 calls. | **Confirmed.** A sharper version of my broader "spec shortcut" finding. |
| **`humaneval-plus-47`: the docstring example is wrong** (says 15.0; the true median is 8.0). | Read the v1 source. The code and key give 8.0. | **Confirmed.** Misleading shared context, not a key error. |
| **`mbpp-plus-576`:** the function named subarray actually tests subsequence, and no call distinguishes the two. | Checked all five calls. | **Confirmed.** |
| **`mbpp-plus-20`:** the Woodall reduction loop is never reached. | The calls are 3 floats and 2 booleans, so the function returns before the loop. | **Confirmed.** |
| **`mbpp-plus-71`:** all QA inputs are already sorted. | Checked. | **Confirmed.** Stronger than my "answer is the sorted input". |
| **`mbpp-plus-311`:** 3 of 5 inputs are all-ones. | Inputs are 10, 12, 15, 1, 3; the last three return n immediately. | **Confirmed.** |
| **`mbpp-plus-448`:** the treatment only touches base cases. | Diff: all three inverted ifs are `n == 0/1/2` returns. | **Confirmed.** I had wrongly rated it meaningful. |
| **`humanevalfix-14` and `-26`:** the original names were already generic. | v0 uses `result`/`i` and `c`/`n`. | **Confirmed.** |
| **`canitedit-45`:** the feature can be added as a guard before the transformed logic. | The reference diff adds an early-return guard after `prepare_string`. | **Confirmed.** |
| **`swe8-regexp-lines`:** a zero-width suppressed match makes v0 overflow its stack while v1 loops forever. | The source logic is consistent (`startPosition = endCol` never advances). | **Accepted** as a sharper version of my conditional counterexample; outside the task scope. |

### Found only by A, re-checked against the artifacts; B does not mention them

| Finding | Evidence |
|---|---|
| A superseded defective `degrade-c58-conditions/v1.py` (`__le__`/`__ge__` recurse forever) sits beside the active `v1-r2.py`; `edit-c114-indirection` has the same superseded-file layout. | Direct execution produced `RecursionError` (independent phase). |
| The stage3 SWE completion grader's `behavior` metric ignores exception messages, even where the instruction specifies them. | A swapped-message candidate passes `behavior` (`s3_completion_probe.py`). |
| The `swe8-regexp-lines` completion instruction reveals the other version's structure ("recursion or a loop"). | Prompt text. |
| `degrade-c85` case D depends on hash order (first split literal is `b` in 53 of 100 seeds). | Seed sweep. |
| Several stage3 Q&As require exact CPython exception-message text. | Keys contain VM messages, and the stage3 grader compares them. |
| `ast.unparse` normalizes v0's messy formatting in 7 HumanEvalFix pairs, a style change in the improving direction against the intended degradation. | Diffs (h75, h94, h109, h111, h124, h156, hf-19). B notes layout changes in some pairs but not this directional problem. |
| Rewritten or reindented docstrings in `manual-connect`, `degrade-c53-nesting` and `expand1-c101`. | Diffs. |
| All 60 stage9 prompts include "The upstream reference/tests are evidence ... not an independent universal oracle." | Prompt scan. B's "universal oracle" phrase appears only in its own recommendations, not as a prompt finding. |
| The broad HumanEval+ spec shortcut: every HE+ answer, including calls not copied from doctests, follows from the correct docstring. | Source plus correct canonical code. B covers exact copies and several "easy from legend" notes. |
| `degrade-c116-indirection`: a concrete recursion-depth counterexample (400 nested ifs). B describes added frames in general. | Execution. |
| Stage7/8 graders write cache files into the study tree when run. | Code reading; my probe redirected them. Process hazard, not a pair verdict. |
| `expand1-c87` only parses on Python 3.12+. | Both found it. B treats it as a pinning restriction; A originally marked it insufficient evidence (reconciled in section 4). |

## 3. Substantive disagreements I kept after checking

| Pairs | A | B | Why I keep A |
|---|---|---|---|
| SWE masked completions: `swe-analysis`, `swe-path-filter`, the three `degrade-swe-*` completions, `swe7-line-ending`, `swe7-close-all`, `swe7-sequences`, `swe7-dialects`, `swe8-regexp-lines`, `swe8-resource-cache`, `swe8-version-detection`, `swe8-reed-solomon` | needs revision | suitable | `work/masks.json` shows the restoration text is identical in both arms (whitespace-normalized) for most of these, so only the call site differs. Instructions dictate the code for `swe-analysis`, `swe7-dialects` (B itself calls it "substantially instruction-..."), `swe8-resource-cache` and `swe8-reed-solomon`. `swe7-sequences` masks unchanged cleanup code. This is a methodological disagreement about how much visible treatment a completion needs; no artifact contradicts either reading, so I keep the conservative label. |
| `expand1-c101`, `expand2-c68` | revise | KWR | The new method or rewritten function only calls the treated code (`estimate_price`, `is_prime`) through its interface. B's argument, that profiles include more than five houses or that `is_prime` is reused, shows the grader is good, not that solving requires the treated internals. |
| `expand9-mbpp-plus-129` | revise | KWR | Two of four transformed ifs never take both directions on the asked calls (`s9_qa.py`), answers are two-valued booleans, and four comments are removed. B itself recommends adding cases; I classify that as a needed revision. |
| `expand2-h38`, `h99`, `h109`, `canitedit-77`, `humanevalfix-19`, `swe8-for-condition` | confounded | weak | The diffs show uncontrolled co-changes (comment deletion, formatting compaction, deprecation and Javadoc), so I keep "confounded". `swe8-filter-map` is the reverse case (A weak, B confounded); both reviews call it unusable as-is. |

## 4. Judgments I revised, with reasons (26 pairs; see `revision-log.jsonl`)

**Prior-only defects I verified (section 2)**
- **`expand9-canitedit-48`:** keep → **revise**. The task is now "needs revision" because of the hidden tie rule.
- **`swe8-context-resolution`:** supported / KWR → **violated / exclude**. The task is unsuitable.
- **`swe8-attribute-rendering`, `swe8-plugin-loading`:** KWR → **revise**, because of release-history prompts. `swe8-session-visitor` and `swe8-string-pool` stay exclude; their tasks are now "needs revision" for the same reason.
- **`expand9-canitedit-45`:** KWR → **revise**, because the feature is a pre-guard.
- **`expand9-humaneval-plus-43`:** task needs revision → **unsuitable**, since every answer is visible.
- **`expand9-mbpp-plus-311`, `expand9-mbpp-plus-576`, `swe8-for-condition`:** KWR → **revise**. For `swe8-for-condition` this also matches my own treatment of the collaborator-dominated `swe8-filter-map`.
- **`expand9-mbpp-plus-448`, `humanevalfix-14`, `humanevalfix-26`:** intervention meaningful → **weak**.
- **`expand9-humaneval-plus-46`:** completion note updated for the enforcement defect; the pair was already "revise".

**My own inconsistency, exposed by the comparison**
- In the independent phase I flagged `expand2-h25`, `h94`, `h109`, `h114`, `h140`, `expand9-canitedit-70` and `expand9-humanevalfix-python-5`, `-14`, `-18`, `-37` as "treatment off the repair site", yet rated their tasks suitable. Meanwhile I rated `canitedit-77`/`-90` "revise" for exactly that reason.
- All ten now have tasks marked "needs revision" and disposition **revise**.
- `expand2-h39`'s task is now "needs revision" too; its disposition stays exclude.

**Reconciled after an extra artifact check**
- **`swe7-transaction-supplied`:** insufficient evidence → **supported**. I finished a full static reading of every rewritten method (`pulse`, `joinJtaTransaction`, `explicitJoin`, the explicit `return null`, the preference helpers); all are equivalent under the collaborator contract. Executed evidence still covers only the qualified slice.
- **`expand1-c87`:** insufficient evidence / revise → **supported (CPython ≥ 3.12) / keep with restrictions**. The study runtime is the 3.12.2 venv. The PEP 701 issue is a portability restriction to disclose and pin, not a task defect. Both reviews now agree.

**Evidence added without changing verdicts:** the already-sorted inputs of `mbpp-plus-71`, the unreachable loop of `mbpp-plus-20`, the misleading doctest in `humaneval-plus-47`, and the zero-width-match refinement for `swe8-regexp-lines`.

## 5. Bottom line after comparison

- **Agreed by both reviews, and confirmed:**
  - The Python transformations preserve behavior. Both reviews recovered v0's syntax tree for all 50 stage9 pairs.
  - The keys are correct: both independently replayed the stage9 Q&A keys, and I also re-derived the stage3 keys.
  - Exclude the 5 study-written SWE renames on policy grounds.
  - Three supplied SWE pairs contain functional changes (`swe7-close-all` API removal, `swe8-session-visitor`, `swe8-string-pool`), and now `swe8-context-resolution` too.
  - Many tasks miss the intervention or have degenerate or disclosed answers.
  - Shared baselines (c53, the supplied/renamed SWE families) and benchmark families must be analyzed as groups.
- **Most valuable corrections to my review:** the c48 tie rejection, the context-resolution dispatch change, and the release-history prompt leaks. All three are real defects I missed, and all were verified against the artifacts.
- **Most valuable additions to the prior review:**
  - the superseded defective c58 file sitting beside the active one;
  - the stage3 completion grader's message-blind `behavior` metric;
  - the counterpart hint in the `swe8-regexp-lines` completion;
  - formatting normalization running opposite to the intended degradation;
  - the stage9 provenance sentence present in all 60 prompts;
  - the hash-order dependence in c85;
  - the broader spec shortcut across all HumanEval+ Q&A.
- **Revised totals for A:**

  | Dimension | Revised counts |
  |---|---|
  | Behavioral preservation | 150 supported, 4 violated |
  | Intervention quality | 61 meaningful, 56 weak, 37 confounded |
  | Task suitability | 92 suitable, 55 needs revision, 7 unsuitable |
  | Disposition | 16 keep, 84 keep with restrictions, 42 revise, 12 exclude |

  The remaining disposition differences from B are terminology (keep versus KWR), severity (exclude versus revise), or the methodological completion-mask and task-dependence points in section 3.

**Reproduction.**
```
python -B second-opinion-2026-11-15/tools/compare.py
python -B second-opinion-2026-11-15/tools/revise_after_comparison.py
python -B second-opinion-2026-11-15/tools/s9_probe.py expand9-canitedit-48/feature_edit <dir>/c48tie-{v}.py
```
The tie candidates are B's `c48-valid-last-tie.py` (v0) and the same `<` → `<=` change applied to the v1 reference. The Java check compiles `independent-review-2026-11-15/context-v{0,1}-counterexample.java.txt` copied into a temp directory with `/Library/Java/JavaVirtualMachines/temurin-17.jdk`.
