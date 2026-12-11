# Main-run analysis (2026-12-04)

Four models, 1,014 tasks each (390 new pairs + 113 old usable pairs, both variants), 16,224 graded answers.
All numbers below come from `analysis/TABLES.md` (all tables) and `analysis/analysis.json`, produced by
`analyze_main.py` from the `answers-<model>.csv` tables. Run details: `docs/RUNS.md`.

**Method** (the study's own, `stages/analyze.py`): v1 - v0 per round (same seed), averaged per task, tasks sharing an
original (`base_id`) averaged into one group; paired sign-flip test over groups; Holm correction per model over every
(kind, direction group) x {pass, output tokens} (30 tests). Effects are in percentage points (pp) of pass rate;
95% intervals are bootstrap over groups. Negative = the rewrite (v1) does worse than the original (v0).

## Summary

1. **Original vs rewrite: no detectable effect on correctness, in any model or kind.** After Holm correction no
   (kind, direction group) has a pass-rate effect in any model (all p_holm = 1.000). Pooled per kind, every effect
   is within a few points of zero, and the intervals exclude effects larger than about 5-7 pp for the SWE-bench kinds
   (e.g. Qwen3.8 LibCST -0.3 pp [-4.3, +3.7], Haiku -0.5 [-4.1, +3.0]). Flips per round are nearly symmetric (e.g.
   gpt-oss LibCST: 63 rounds pass only on v0, 66 only on v1): the rewrites move individual verdicts, but in both
   directions about equally.
2. **LibCST vs LLM rewrites: no reliable difference.** On base tasks that have both kinds (same original prompt),
   the difference LLM effect - LibCST effect is small for naming (-4.3 to +2.2 pp) and control flow (-2.4 to +7.5 pp)
   and never survives Holm. The largest is Qwen3.6 control flow, +7.5 pp [+0.9, +14.5], p 0.037, p_holm 0.150.
   Decomposition (3 matched bases) and duplication (1) cannot be compared on matched tasks. The two kinds differ in
   what they do to the code: LibCST naming lengthens the prompt (+103 input tokens), Haiku naming shortens it (-50);
   Haiku duplication adds about +350 tokens, LibCST duplication almost nothing (+3 to +5).
3. **Across models: very different accuracy, same (null) sensitivity to rewrites.** v0 pass rates on SWE-bench
   pairs (repetitions 0-2): Qwen3.8-med about 66%, Qwen3.6 56-58%, gpt-oss-med about 50%, Qwen3-Coder 32-34%. None of
   the 18 pairwise model differences in the rewrite effect survives Holm (largest: Qwen3.6 vs Qwen3.8 on repo-libcst,
   +8.8 pp, p 0.246). Models agree only moderately on which tasks are hard (Spearman 0.37-0.63 for v0 pass rates per task).
4. **Effort (output tokens).** The one robust token effect is Qwen3-Coder, the model without thinking, which returns
   the whole file: on LibCST control-flow and naming rewrites it writes +79 and +123 tokens more (p_holm 0.003 both),
   in line with the longer input (+63 / +103 tokens), i.e. it copies the longer code. Among the reasoning models only
   Qwen3.6 on LibCST naming is significant: +865 output tokens (p_holm 0.006), almost all of it thinking (+775).
   Everything else is noise: reasoning-token differences of hundreds of tokens with wide intervals.

## 1. Original vs rewrite (v0 vs v1)

Pooled per kind, all repetitions (descriptive; per direction group with Holm in TABLES.md section A):

| kind | Qwen3-Coder | Qwen3.6 | Qwen3.8-med | gpt-oss-med |
|---|---|---|---|---|
| swe-libcst (152 pairs) | +0.2 [-4.8, +4.8] | -1.9 [-5.2, +1.3] | -0.3 [-4.3, +3.7] | +0.3 [-6.5, +6.5] |
| swe-llm-haiku (195) | +0.8 [-2.5, +4.1] | +2.2 [-1.3, +6.1] | -0.5 [-4.1, +3.0] | +0.8 [-4.1, +6.1] |
| repo-libcst (43) | -1.7 [-7.2, +2.8] | +6.9 [+0.9, +13.2] | -4.6 [-12.5, +2.1] | +2.9 [-4.4, +10.3] |

- The only nominal effects (uncorrected p < 0.05) are in small groups and point in different directions: Qwen3.6
  repo-libcst naming +13.3 pp (18 pairs, p 0.037) and Qwen3.6 repo-libcst pooled +6.9 pp (p 0.046, i.e. the rewrite
  helped). Qwen3-Coder on old study-degradation pairs: -5.5 pp [-11.1, -0.4], p 0.058. None survives Holm.
- Old pairs (study-degradation 80 pairs, upstream-refactoring 32): effects between -5.5 and +5.2 pp, none significant.
- Robustness: Qwen3.6 with only rounds whose v0 and v1 came from the same serving setup (2,502 of 2,535): same
  picture (LibCST -1.2, Haiku +2.2, repo +6.6 pp). Qwen3-Coder and Qwen3.6 on repetitions 0-2 only: same picture.
- Length-capped answers are rare and balanced between variants (e.g. Qwen3.6 21 v0 / 19 v1 on new pairs).

## 2. LibCST vs LLM (Claude Haiku)

Both kinds rewrite the same SWE-bench tasks: in all 86 cases where several pairs share a base task, the v0 prompts
are byte-identical, so a matched comparison compares two rewrites of the same original.

| property (matched bases) | Qwen3-Coder | Qwen3.6 | Qwen3.8-med | gpt-oss-med |
|---|---|---|---|---|
| naming (61) | -4.3 [-11.8, +3.3] | -0.7 [-6.2, +4.9] | +2.2 [-4.9, +9.3] | -0.5 [-9.8, +8.2] |
| control flow (69) | +3.5 [-2.3, +9.9] | +7.5 [+0.9, +14.5] | -2.4 [-7.2, +2.9] | +2.4 [-7.7, +13.5] |
| all properties (75) | -0.3 [-4.4, +3.8] | +4.1 [-0.7, +9.4] | -0.1 [-4.9, +4.3] | +2.1 [-5.3, +9.2] |

Cells: LLM effect - LibCST effect in pp (positive = the LLM rewrite hurts less / helps more). p_holm >= 0.150 for
all. The signs disagree between models, so there is no consistent "LLM rewrites are harder/easier" pattern.
Caveat: the kinds differ in coverage (Haiku has 19 decomposition and 28 duplication pairs, LibCST 7 and 4) and in
how much they change (input-token change above), so unmatched per-kind effects are not directly comparable.

## 3. Across models

| (repetitions 0-2) | Qwen3-Coder | Qwen3.6 | Qwen3.8-med | gpt-oss-med |
|---|---|---|---|---|
| pass v0, SWE-bench LibCST / Haiku | 34.0 / 32.5 | 58.3 / 55.9 | 66.2 / 65.8 | 49.8 / 50.4 |
| pass v0, repo-libcst | 35.7 | 50.4 | 67.4 | 56.6 |
| pass v0, old pairs | 30.2 | 68.4 | 78.3 | 76.6 |
| mean output tokens per answer, SWE-bench | about 3,400 (no thinking) | about 8,400-8,800 | about 6,000-6,200 | about 3,600-3,700 |
| thinking share of output, SWE-bench | 0% | about 57% | about 38-40% | about 20% |

- The rewrite effect does not depend on the model (Holm over 18 model pairs x kinds: all p_holm = 1.000).
- Old pairs: Qwen3-Coder's old-pair runs were decoded differently (T 0.7) from its new-pair runs (T 0.2); its
  old-vs-new levels are not comparable. v0 vs v1 within each run is unaffected.
- repo-libcst levels depend partly on output format: 4 of its 43 pairs are "fence traps" (their source contains
  triple backticks, so a fenced answer cannot be unfenced by the grader). Qwen3-Coder fences every answer (0 of 40
  pass), Qwen3.8 mostly (2 of 24), Qwen3.6 and gpt-oss mostly do not (36 of 40 and 22 of 24 pass). This favours
  Qwen3.6 and gpt-oss in repo-libcst levels but affects v0 and v1 equally; TABLES.md also reports repo-libcst without them.

## Limits

- Power: with 75-80 base groups per SWE-bench kind, effects of about 5 pp or less cannot be excluded; small groups
  (decomposition, duplication, repo-libcst per property, study-restructuring with 1 pair) say almost nothing.
- Each model used its own recommended decoding and output limit, and Qwen3-Coder/Qwen3.6 have 5 repetitions vs 3 for
  Qwen3.8/gpt-oss; section 3 uses repetitions 0-2 so that all models answer the same prompts with the same seeds.
- Qwen3.6 changed serving setup during its run (8 vs 2 machines); the same-setup sensitivity check gives the same result.
- Single-file, one-shot answers graded by the benchmark tests only; maintainability effects on multi-file or agentic
  work are not covered.

## Addendum 2026-12-11: Devstral, the fifth model

Devstral-Small-2-24B-Instruct-2512 (FP8, no thinking mode; run `devstral-main-001`, the same 1,014 tasks, prompts,
seeds and 5 repetitions as Qwen3-Coder, model-recommended decoding T 0.15). `analysis/TABLES.md` and
`analysis/analysis.json` now include it; the numbers of the four models above are unchanged (checked: sections A and B
identical to the 2026-12-04 output). Section C now has 30 model-pair tests per family instead of 18.

- **Original vs rewrite: no effect on correctness.** No (kind, direction group) survives Holm (30 tests, all
  p_holm = 1.000; smallest plain p 0.125, old study-degradation -1.8 pp). Pooled: SWE-bench LibCST -0.7 pp
  [-5.3, +3.9], Haiku -0.5 [-4.2, +3.0], repo-libcst +2.5 [-6.2, +11.2]. Flips per round are balanced (LibCST 32 v0
  only / 25 v1 only, Haiku 32 / 19, repetitions 0-2).
- **LibCST vs Haiku:** matched on base task (75 bases) Haiku - LibCST -1.0 pp [-4.8, +2.9], p 0.656; no property
  survives Holm.
- **Across models:** v0 pass on SWE-bench LibCST / Haiku 44.5 / 41.2%, repo-libcst 38.0%, old pairs 35.3%
  (repetitions 0-2): between gpt-oss and Qwen3-Coder. Its rewrite effect does not differ from any other model's
  (smallest p_holm 1.000). Task difficulty agrees most with Qwen3-Coder (Spearman 0.72 new pairs, 0.74 old).
- **Tokens:** like Qwen3-Coder it returns the file and copies the longer code: output +66 / +83 tokens on LibCST
  control flow / naming (input +63 / +92), +470 on Haiku duplication (input +373), -65 on Haiku naming (input -57);
  these output effects survive Holm (p_holm 0.003). Mean output about 3,600 tokens per answer on SWE-bench.

Reproduce: `python3 swebench_featbench/results/build_tables.py --replace` (tables from the run folders), then
`python3 swebench_featbench/results/analyze_main.py --replace` (about 1 minute, standard library only). The committed
`analysis/` output was made with Python 3.11; Python 3.12 adds floats in `sum()` with compensated summation, which
changes some values in the last digits (around 1e-14).
