# Stage10: tier-A candidate generation (MBPP+ and SWE-Refactor Q&A)

**13 new candidate pairs** (9 MBPP+, 4 SWE-Refactor), each with one Q&A task on both arms. All 13 pass every automated gate below. Proposed tiers: **A = 7, A− = 5, B = 1** (13 in total).

These are candidates only. Nothing is registered in `stage9-expansion/manifests/`. No study source, prompt, reference, grader, manifest or review was modified. There were no model or API calls, no installs and no downloads.

## Why the yield is below the planned 15–20 per dataset

The local data pools are close to exhausted under the current policy.

### MBPP+

- **Pool:** 378 problems; 16 are already in the registry.
- **No usable dose:** of the clean problems, 283 have no if/elif chain or guard clause, and 220 have no descriptive local variable. Canonical solutions are mostly one- or two-liners.
- **Answer leaked by the name:** `find_lucas`, `shell_sort`, `last_Digit_Factorial` and similar would have the function name give the answer away.
- **Name contradicts behaviour:** `max_run_uppercase` returns the last run, not the longest.
- **Too trivial:** `test_three_equal` traces in 3–4 steps.
- **Contract incompatible with JSON calls:** `max_aggregate` requires tuples, which JSON calls cannot supply.

### SWE-Refactor

- **Starting pool:** 512 Extract/Inline Method records.
- **Basic gates:** removing test sources (242), duplicate commit/file records (184), records already screened by earlier stages (168), diffs over 400 lines and files over 80 KB leaves **63**.
- **Mechanical purity gate:** `tools/swe_screen.py` re-derives the member-level change: added, removed and changed members, modifier and field changes, how much of the caller's change the moved body explains, and leftover tokens. **23** pass.
- **Manual diff review** left 4. The rest failed on these grounds:

| Group | Why rejected |
|---|---|
| 1055, 130, 164, 1082 | New public features (`@since` APIs, a new namespace sync, an encoder signature change) |
| 1045 | New `package-info` behaviour |
| 78 (stage2-screened, unused) | New `continue` conditions |
| 254, 259, 260, 316, 320, 346, 502, 685, 369, 60, 315 | One- to three-line getters or wrappers; trivial dose |
| 682, 683, 1039 | Extractions of 2–3 lines |

The mechanical check alone is not sufficient. It passed records with added logic (78) and added features (1055, 130), so manual diff review stays mandatory.

## Candidates

### MBPP+

- **v0:** the upstream canonical solution, byte for byte.
- **v1:** produced by a deterministic, text-preserving script (`tools/pytransform.py`). Only rewritten `if` headers and the indentation of moved statements change. Comments, quotes, parentheses and tabs are preserved.
- **Calls:** six per task, chosen by coverage.

| Pair | Factor and dose | Calls | Proposed tier and caveat |
|---|---|---|---|
| tierA-mbpp-plus-103-nesting | 2 guards become nested inverted dispatch (recursive) | 6 distinct; 1 call off-spec (`eulerian_num(0,0)` = 0) | **A** |
| tierA-mbpp-plus-61-naming | `count`, `sum`, `mp` renamed to t1–t3 (prefix-sum algorithm) | 6 distinct | **A** |
| tierA-mbpp-plus-771-nesting | 2 guards; whole body nested | Boolean, balanced 3/3; 1 off-spec (`"ws"` → True) | **A** (boolean output) |
| tierA-mbpp-plus-74-naming | 3 renames | Boolean 3/3; 2 off-spec (non-injective pattern accepted) | **A** (boolean output) |
| tierA-mbpp-plus-733-nesting | 3-arm chain becomes 2 nested inversions | 6 distinct | **A−**: contract forces sorted input, so the answer follows from the name |
| tierA-mbpp-plus-733-naming | 4 renames | 6 distinct | **A−**: same base as above; same caveat |
| tierA-mbpp-plus-286-naming | 3 renames | 6 distinct, including an IndexError; 2 mutated inputs | **A−**: other answers derivable from the problem statement |
| tierA-mbpp-plus-603-naming | 4 renames | 6 distinct | **A−**: derivable if the model knows ludic numbers |
| tierA-mbpp-plus-463-naming | 3 renames | 6 distinct; short traces (9–24 steps) | **A−**: derivable from the problem statement |

### SWE-Refactor

- **v0/v1:** supplied upstream before/after files, byte-identical to the archive.
- **Harness:** exact method slices compiled with study-written collaborators (`tools/swe_harness.py`).

| Pair | Source | Scenarios / distinct | Proposed tier and note |
|---|---|---|---|
| tierA-swe-unreachable-blocks | jadx `BlockProcessor` (record 1041); 2 helpers extracted | 8 / 8 | **A**. v1 also adds a public `removeUnreachableBlock` that reuses the helpers (not exercised) |
| tierA-swe-jp-wildcard | javaparser `JavaParserFacade` (684); wildcard overload | 9 / 9 | **A**. Adds a protected override point |
| tierA-swe-jp-class-type | javaparser `JavaParserFacade` (672); ClassOrInterfaceType overload | 9 / 9 | **A**. Cosmetic import reorder. **Same file lineage as 684: count as one base group** |
| tierA-swe-generic-master | mockito `GenericMaster` (643); type helper extracted | 10 / 7 | **B**. v1 also adds a public `getGenericType(Parameter)` feature in a 35-line file (confound) |

## Gates (`mbpp/verification.json`, `swe/verification.json`; all pass)

**Both datasets:**
- answer keys from execution only, identical on both arms;
- prompt parity: SWE prompts differ only in the source and the selector line, MBPP+ only in the source;
- leak scan of study-written prompt text finds no release, refactor, version or arm wording, and no stage9 "upstream reference … oracle" sentence;
- grader controls: exact and reordered/fenced answers accepted; one wrong case, a missing case and duplicate keys rejected.

**MBPP+ only:**
- v0 is byte-exact upstream; patch hash matches;
- static equivalence through two independent routes:
  - naming: inverse renaming gives the identical AST, and the earlier review's `astcheck.Alpha` agrees;
  - nesting: AST-rule re-derivation inside the transformer, plus a separately written un-nesting normalizer (`tools/nestnorm.py`);
- differential execution of v0 and v1 on every bounded MBPP+ input plus mutations;
- keys re-derived with the unmodified stage9 worker under CPython 3.11 and 3.12;
- every `if` in v1 taken both ways by the selected calls; every line and loop item reachable from the candidate inputs is covered;
- at least 1–2 "off-spec" calls where reachable within the contract. These are calls whose result differs from a hand-written naive reading of the problem statement. The naive readings in `mbpp_build.py:NAIVE` are used only to choose calls, never to produce keys.

**SWE only:**
- supplied bytes re-checked against a fresh stream of the archive;
- selected declarations verbatim at the recorded spans;
- fresh javac/java re-run (JDK 17) reproduces the keys;
- at least 6 scenarios and at least 4 distinct outcomes;
- every scenario passes through the moved code, except generic-master's null case, which throws before reaching the helper.

## Remaining caveats

- **Spec-derivable answers.** These MBPP+ Q&A tasks share the stage9 MBPP limitation: when the canonical solution is correct, a model can often answer from the function name. Only some calls are off-spec.
- **Boolean outputs.** 771 and 74 return booleans, so guessing is easier, although all six must be right.
- **Collaborator semantics are study-authored.** In the SWE pairs, collaborators such as `BlockSplitter.collectSuccessors`, the javaparser type stubs and `Context.solveType` are declared in the prompt driver, not taken from the projects.
- **Base groups.** 733-nesting and 733-naming share a base, as do jp-class-type and jp-wildcard.
- **Further growth needs a different route.** Writing new, stronger Q&A tasks for existing Tier B/C SWE pairs is possible, as new artifacts. Admitting test-source records or cross-file Move Method records would be a policy decision.

## Re-running (from `stage10-tier-a/tools/`, with `PYTHONDONTWRITEBYTECODE=1`)

```sh
../../.venv/bin/python mbpp_screen.py && ../../.venv/bin/python mbpp_build.py emit && ../../.venv/bin/python verify_mbpp.py
../../.venv/bin/python swe_screen.py && ../../.venv/bin/python swe_build.py && ../../.venv/bin/python verify_swe.py
```

Writers refuse to overwrite changed files unless `S10_REBUILD=1` is set. `grade.py SPEC.json v0|v1 ANSWER` grades a trusted answer. As before, route real model output through isolation.
