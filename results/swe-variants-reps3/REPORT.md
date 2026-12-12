# SWE-bench pairs: v1 vs v0, LibCST and Claude Haiku variants, five models

Made by `analysis/swe_variants.py` from `data/answers/answers-*.csv`, with the study's own test code (`stages/analyze.py`). All differences are **v1 - v0** (v1 = the variant, v0 = the original). One report per model and kind: Holm covers `correct` and `output_tokens` of its four direction groups (8 tests); `reasoning_tokens` and `output_tokens_untruncated` are secondary (uncorrected p). Groups = base tasks (one SWE-bench task). LibCST and Haiku are never pooled. Request times are not compared (throughput mode).

Repetitions: 0-2 for every model.

## Overview: pass rate v0 → v1

| Model | LibCST v0 → v1 | Haiku v0 → v1 |
|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | 0.340 → 0.342 | 0.325 → 0.330 |
| Qwen3.6-35B-A3B (thinking) | 0.583 → 0.581 | 0.559 → 0.586 |
| Qwen3.8-27B (reasoning medium) | 0.662 → 0.658 | 0.658 → 0.656 |
| gpt-oss-120b (reasoning medium) | 0.498 → 0.504 | 0.504 → 0.504 |
| Devstral-Small-2-24B (no thinking) | 0.445 → 0.430 | 0.412 → 0.390 |

## Correctness (primary): mean group difference in pass rate, p (Holm)

| Model | Kind | naming | control flow | decomposition | duplication |
|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | 0.025 (n=66, p=1.000) | -0.018 (n=75, p=1.000) | 0 (n=7, p=1.000) | 0 (n=4, p=1.000) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | -0.009 (n=76, p=1.000) | 0.014 (n=72, p=1.000) | 0.018 (n=19, p=1.000) | 0.012 (n=28, p=1.000) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | 0.051 (n=66, p=0.311) | -0.040 (n=75, p=1.000) | -0.095 (n=7, p=1.000) | 0.000 (n=4, p=1.000) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | 0.035 (n=76, p=1.000) | 0.023 (n=72, p=1.000) | 0.000 (n=19, p=1.000) | 0.036 (n=28, p=1.000) |
| Qwen3.8-27B (reasoning medium) | LibCST rules | -0.025 (n=66, p=1.000) | 0.018 (n=75, p=1.000) | 0 (n=7, p=1.000) | -0.083 (n=4, p=1.000) |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | 0.009 (n=76, p=1.000) | -0.009 (n=72, p=1.000) | 0.000 (n=19, p=1.000) | -0.012 (n=28, p=1.000) |
| gpt-oss-120b (reasoning medium) | LibCST rules | 0.061 (n=66, p=1.000) | -0.040 (n=75, p=1.000) | -0.048 (n=7, p=1.000) | 0.083 (n=4, p=1.000) |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | 0.031 (n=76, p=1.000) | -0.037 (n=72, p=1.000) | 0.088 (n=19, p=1.000) | -0.048 (n=28, p=1.000) |
| Devstral-Small-2-24B (no thinking) | LibCST rules | -0.035 (n=66, p=1.000) | 0.000 (n=75, p=1.000) | -0.048 (n=7, p=1.000) | 0.083 (n=4, p=1.000) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | 0.013 (n=76, p=1.000) | -0.028 (n=72, p=1.000) | -0.035 (n=19, p=1.000) | -0.095 (n=28, p=0.625) |

## Output tokens (primary): mean group difference, p (Holm)

| Model | Kind | naming | control flow | decomposition | duplication |
|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | 132.3 (n=66, p=0.001) **\*** | 77.2 (n=75, p=0.001) **\*** | 16.8 (n=7, p=0.188) | -18.0 (n=4, p=1.000) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | -41.4 (n=76, p=1.000) | 25.4 (n=72, p=0.496) | -41.3 (n=19, p=1.000) | 364.2 (n=28, p=0.001) **\*** |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | 602.0 (n=66, p=0.126) | 122.2 (n=75, p=1.000) | 334.4 (n=7, p=1.000) | -440.7 (n=4, p=1.000) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | -295.7 (n=76, p=1.000) | 635.0 (n=72, p=0.842) | 454.1 (n=19, p=1.000) | 666.8 (n=28, p=1.000) |
| Qwen3.8-27B (reasoning medium) | LibCST rules | 164.6 (n=66, p=1.000) | -18.9 (n=75, p=1.000) | -585.1 (n=7, p=1.000) | 1094.1 (n=4, p=1.000) |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | -372.7 (n=76, p=1.000) | -195.0 (n=72, p=1.000) | -267.6 (n=19, p=1.000) | -9.1 (n=28, p=1.000) |
| gpt-oss-120b (reasoning medium) | LibCST rules | 49.6 (n=66, p=1.000) | -27.5 (n=75, p=1.000) | 80.0 (n=7, p=1.000) | 904.8 (n=4, p=1.000) |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | 28.9 (n=76, p=1.000) | 52.4 (n=72, p=1.000) | 316.7 (n=19, p=1.000) | 283.6 (n=28, p=1.000) |
| Devstral-Small-2-24B (no thinking) | LibCST rules | 81.4 (n=66, p=0.001) **\*** | 66.9 (n=75, p=0.001) **\*** | 15.6 (n=7, p=0.562) | -20.7 (n=4, p=1.000) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | -61.6 (n=76, p=0.001) **\*** | 48.3 (n=72, p=0.001) **\*** | -17.6 (n=19, p=1.000) | 532.1 (n=28, p=0.001) **\*** |

\* p (Holm) < 0.05.

## Input tokens vs output tokens (descriptive)

Mean tokens per answer, v1 - v0, per direction group. Input = the prompt (instructions + the file), so the input difference is how much the variant changes the file length. The answer repeats the whole file, so the output difference is expected to follow it. Not a test (all answers averaged, not matched).

| Model | Kind | naming | control flow | decomposition | duplication |
|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | input +103, output +132 | input +63, output +77 | input +10, output +17 | input +5, output -18 |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | input -50, output -41 | input +45, output +25 | input -8, output -41 | input +343, output +364 |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | input +103, output +602 | input +77, output +122 | input +11, output +334 | input +3, output -441 |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | input -50, output -296 | input +59, output +635 | input -9, output +454 | input +374, output +667 |
| Qwen3.8-27B (reasoning medium) | LibCST rules | input +103, output +165 | input +77, output -19 | input +11, output -585 | input +3, output +1094 |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | input -50, output -373 | input +59, output -195 | input -9, output -268 | input +374, output -9 |
| gpt-oss-120b (reasoning medium) | LibCST rules | input +40, output +50 | input +63, output -27 | input +10, output +80 | input +4, output +905 |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | input -50, output +29 | input +45, output +52 | input -8, output +317 | input +343, output +284 |
| Devstral-Small-2-24B (no thinking) | LibCST rules | input +92, output +81 | input +63, output +67 | input +11, output +16 | input +8, output -21 |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | input -57, output -62 | input +46, output +48 | input -9, output -18 | input +373, output +532 |

## Every test

| Model | Kind | Direction group | Outcome | Groups | Mean group diff | v1 higher / lower | p | p (Holm) | Method |
|---|---|---|---|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-naming | correct | 66 | 0.025 | 7 / 7 | 0.5920 | 1.0000 | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-naming | output_tokens | 66 | 132.293 | 61 / 4 | 0.0001 | 0.0008 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-naming | reasoning_tokens | 66 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-naming | output_tokens_untruncated | 66 | 132.293 | 61 / 4 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-control-flow-extended | correct | 75 | -0.018 | 7 / 8 | 0.7216 | 1.0000 | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-control-flow-extended | output_tokens | 75 | 77.178 | 68 / 6 | 0.0001 | 0.0008 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-control-flow-extended | reasoning_tokens | 75 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-control-flow-extended | output_tokens_untruncated | 75 | 77.178 | 68 / 6 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-decomposition | correct | 7 | 0 | 0 / 0 | 1.0000 | 1.0000 | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-decomposition | output_tokens | 7 | 16.762 | 6 / 0 | 0.0312 | 0.1875 | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-decomposition | reasoning_tokens | 7 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-decomposition | output_tokens_untruncated | 7 | 16.762 | 6 / 0 | 0.0312 | - | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-duplication | correct | 4 | 0 | 0 / 0 | 1.0000 | 1.0000 | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-duplication | output_tokens | 4 | -18.000 | 1 / 2 | 0.7500 | 1.0000 | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-duplication | reasoning_tokens | 4 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-duplication | output_tokens_untruncated | 4 | -18.000 | 1 / 2 | 0.7500 | - | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-naming | correct | 76 | -0.009 | 4 / 6 | 0.8086 | 1.0000 | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-naming | output_tokens | 76 | -41.364 | 6 / 69 | 0.5257 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-naming | reasoning_tokens | 76 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-naming | output_tokens_untruncated | 76 | -89.956 | 6 / 69 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-control-flow | correct | 72 | 0.014 | 5 / 4 | 0.7305 | 1.0000 | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens | 72 | 25.407 | 59 / 12 | 0.0709 | 0.4963 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-control-flow | reasoning_tokens | 72 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens_untruncated | 72 | 25.407 | 59 / 12 | 0.0709 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-decomposition | correct | 19 | 0.018 | 2 / 1 | 1.0000 | 1.0000 | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens | 19 | -41.263 | 8 / 11 | 0.7797 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-decomposition | reasoning_tokens | 19 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens_untruncated | 19 | -41.263 | 8 / 11 | 0.7797 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-duplication | correct | 28 | 0.012 | 3 / 2 | 1.0000 | 1.0000 | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens | 28 | 364.250 | 24 / 4 | 0.0001 | 0.0008 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-duplication | reasoning_tokens | 28 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens_untruncated | 28 | 364.250 | 24 / 4 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-naming | correct | 66 | 0.051 | 15 / 5 | 0.0445 | 0.3115 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-naming | output_tokens | 66 | 602.040 | 41 / 25 | 0.0158 | 0.1264 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-naming | reasoning_tokens | 66 | 470.020 | 37 / 29 | 0.0991 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-naming | output_tokens_untruncated | 66 | 318.543 | 40 / 26 | 0.0392 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-control-flow-extended | correct | 75 | -0.040 | 7 / 13 | 0.2260 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-control-flow-extended | output_tokens | 75 | 122.231 | 41 / 34 | 0.7335 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-control-flow-extended | reasoning_tokens | 75 | 52.929 | 37 / 38 | 0.8787 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-control-flow-extended | output_tokens_untruncated | 75 | 163.916 | 42 / 33 | 0.3551 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-decomposition | correct | 7 | -0.095 | 0 / 2 | 0.5000 | 1.0000 | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-decomposition | output_tokens | 7 | 334.381 | 4 / 3 | 0.3125 | 1.0000 | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-decomposition | reasoning_tokens | 7 | 314.905 | 4 / 3 | 0.3281 | - | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-decomposition | output_tokens_untruncated | 7 | 334.381 | 4 / 3 | 0.3125 | - | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-duplication | correct | 4 | 0.000 | 1 / 1 | 1.0000 | 1.0000 | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-duplication | output_tokens | 4 | -440.667 | 2 / 2 | 0.8750 | 1.0000 | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-duplication | reasoning_tokens | 4 | -441.833 | 2 / 2 | 0.8750 | - | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-duplication | output_tokens_untruncated | 4 | -440.667 | 2 / 2 | 0.8750 | - | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-naming | correct | 76 | 0.035 | 15 / 10 | 0.2796 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-naming | output_tokens | 76 | -295.689 | 42 / 34 | 0.5256 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-naming | reasoning_tokens | 76 | -279.623 | 45 / 31 | 0.5757 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-naming | output_tokens_untruncated | 76 | 104.831 | 44 / 32 | 0.5692 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-control-flow | correct | 72 | 0.023 | 12 / 13 | 0.5918 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens | 72 | 635.023 | 47 / 25 | 0.1053 | 0.8423 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-control-flow | reasoning_tokens | 72 | 613.181 | 46 / 26 | 0.1570 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens_untruncated | 71 | 188.333 | 46 / 25 | 0.3454 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-decomposition | correct | 19 | 0.000 | 1 / 1 | 1.0000 | 1.0000 | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens | 19 | 454.053 | 11 / 8 | 0.1850 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-decomposition | reasoning_tokens | 19 | 466.246 | 11 / 8 | 0.1719 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens_untruncated | 19 | 454.053 | 11 / 8 | 0.1850 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-duplication | correct | 28 | 0.036 | 3 / 2 | 0.5625 | 1.0000 | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens | 28 | 666.762 | 16 / 12 | 0.4132 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-duplication | reasoning_tokens | 28 | 337.964 | 15 / 13 | 0.9053 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens_untruncated | 28 | -60.244 | 15 / 13 | 0.8378 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-naming | correct | 66 | -0.025 | 9 / 13 | 0.5223 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-naming | output_tokens | 66 | 164.646 | 48 / 18 | 0.3415 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-naming | reasoning_tokens | 66 | 70.394 | 38 / 28 | 0.6859 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-naming | output_tokens_untruncated | 66 | 164.646 | 48 / 18 | 0.3415 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-control-flow-extended | correct | 75 | 0.018 | 11 / 5 | 0.5592 | 1.0000 | exact paired sign-flip |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-control-flow-extended | output_tokens | 75 | -18.853 | 44 / 31 | 0.9171 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-control-flow-extended | reasoning_tokens | 75 | -117.867 | 36 / 39 | 0.5177 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-control-flow-extended | output_tokens_untruncated | 75 | -18.853 | 44 / 31 | 0.9171 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-decomposition | correct | 7 | 0 | 0 / 0 | 1.0000 | 1.0000 | no nonzero differences |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-decomposition | output_tokens | 7 | -585.143 | 3 / 4 | 0.2031 | 1.0000 | exact paired sign-flip |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-decomposition | reasoning_tokens | 7 | -582.762 | 2 / 5 | 0.1719 | - | exact paired sign-flip |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-decomposition | output_tokens_untruncated | 7 | -585.143 | 3 / 4 | 0.2031 | - | exact paired sign-flip |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-duplication | correct | 4 | -0.083 | 0 / 1 | 1.0000 | 1.0000 | exact paired sign-flip |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-duplication | output_tokens | 4 | 1094.083 | 4 / 0 | 0.1250 | 1.0000 | exact paired sign-flip |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-duplication | reasoning_tokens | 4 | 1071.000 | 4 / 0 | 0.1250 | - | exact paired sign-flip |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-duplication | output_tokens_untruncated | 4 | 1094.083 | 4 / 0 | 0.1250 | - | exact paired sign-flip |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-naming | correct | 76 | 0.009 | 12 / 10 | 0.8676 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-naming | output_tokens | 76 | -372.706 | 29 / 47 | 0.1368 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-naming | reasoning_tokens | 76 | -349.469 | 37 / 39 | 0.1770 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-naming | output_tokens_untruncated | 76 | -372.706 | 29 / 47 | 0.1368 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-control-flow | correct | 72 | -0.009 | 8 / 9 | 0.8279 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-control-flow | output_tokens | 72 | -194.981 | 41 / 31 | 0.1379 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-control-flow | reasoning_tokens | 72 | -270.426 | 34 / 38 | 0.0337 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-control-flow | output_tokens_untruncated | 72 | -194.981 | 41 / 31 | 0.1379 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-decomposition | correct | 19 | 0.000 | 2 / 1 | 1.0000 | 1.0000 | exact paired sign-flip |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-decomposition | output_tokens | 19 | -267.596 | 9 / 10 | 0.5453 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-decomposition | reasoning_tokens | 19 | -247.860 | 9 / 10 | 0.5747 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-decomposition | output_tokens_untruncated | 19 | -267.596 | 9 / 10 | 0.5453 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-duplication | correct | 28 | -0.012 | 2 / 2 | 1.0000 | 1.0000 | exact paired sign-flip |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-duplication | output_tokens | 28 | -9.071 | 17 / 11 | 0.9844 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-duplication | reasoning_tokens | 28 | -376.845 | 15 / 13 | 0.4218 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-duplication | output_tokens_untruncated | 28 | -9.071 | 17 / 11 | 0.9844 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-naming | correct | 66 | 0.061 | 21 / 15 | 0.2053 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-naming | output_tokens | 66 | 49.581 | 35 / 31 | 0.6928 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-naming | reasoning_tokens | 66 | 23.990 | 30 / 36 | 0.4667 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-naming | output_tokens_untruncated | 66 | 49.581 | 35 / 31 | 0.6928 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-control-flow-extended | correct | 75 | -0.040 | 15 / 19 | 0.3916 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-control-flow-extended | output_tokens | 75 | -27.480 | 41 / 34 | 0.8605 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-control-flow-extended | reasoning_tokens | 75 | -28.658 | 39 / 36 | 0.4038 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-control-flow-extended | output_tokens_untruncated | 75 | -27.480 | 41 / 34 | 0.8605 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-decomposition | correct | 7 | -0.048 | 0 / 1 | 1.0000 | 1.0000 | exact paired sign-flip |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-decomposition | output_tokens | 7 | 79.952 | 5 / 2 | 0.5938 | 1.0000 | exact paired sign-flip |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-decomposition | reasoning_tokens | 7 | 110.905 | 5 / 2 | 0.1562 | - | exact paired sign-flip |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-decomposition | output_tokens_untruncated | 7 | 79.952 | 5 / 2 | 0.5938 | - | exact paired sign-flip |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-duplication | correct | 4 | 0.083 | 2 / 2 | 1.0000 | 1.0000 | exact paired sign-flip |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-duplication | output_tokens | 4 | 904.750 | 3 / 1 | 0.3750 | 1.0000 | exact paired sign-flip |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-duplication | reasoning_tokens | 4 | 58.417 | 2 / 2 | 0.5000 | - | exact paired sign-flip |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-duplication | output_tokens_untruncated | 4 | 904.750 | 3 / 1 | 0.3750 | - | exact paired sign-flip |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-naming | correct | 76 | 0.031 | 19 / 13 | 0.3812 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-naming | output_tokens | 76 | 28.851 | 38 / 38 | 0.8002 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-naming | reasoning_tokens | 76 | 112.180 | 47 / 29 | 0.0015 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-naming | output_tokens_untruncated | 76 | 28.851 | 38 / 38 | 0.8002 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-control-flow | correct | 72 | -0.037 | 10 / 17 | 0.3672 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-control-flow | output_tokens | 72 | 52.370 | 39 / 33 | 0.7140 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-control-flow | reasoning_tokens | 72 | 36.708 | 43 / 29 | 0.3942 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-control-flow | output_tokens_untruncated | 72 | 52.370 | 39 / 33 | 0.7140 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-decomposition | correct | 19 | 0.088 | 6 / 3 | 0.3125 | 1.0000 | exact paired sign-flip |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-decomposition | output_tokens | 19 | 316.737 | 11 / 8 | 0.2910 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-decomposition | reasoning_tokens | 19 | -45.930 | 8 / 11 | 0.3952 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-decomposition | output_tokens_untruncated | 19 | 316.737 | 11 / 8 | 0.2910 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-duplication | correct | 28 | -0.048 | 5 / 6 | 0.5459 | 1.0000 | exact paired sign-flip |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-duplication | output_tokens | 28 | 283.571 | 16 / 12 | 0.2362 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-duplication | reasoning_tokens | 28 | 23.310 | 15 / 13 | 0.4492 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-duplication | output_tokens_untruncated | 28 | 283.571 | 16 / 12 | 0.2362 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-naming | correct | 66 | -0.035 | 4 / 8 | 0.4111 | 1.0000 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-naming | output_tokens | 66 | 81.419 | 60 / 6 | 0.0001 | 0.0008 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-naming | reasoning_tokens | 66 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-naming | output_tokens_untruncated | 66 | 81.419 | 60 / 6 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-control-flow-extended | correct | 75 | 0.000 | 5 / 8 | 1.0000 | 1.0000 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-control-flow-extended | output_tokens | 75 | 66.916 | 73 / 2 | 0.0001 | 0.0008 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-control-flow-extended | reasoning_tokens | 75 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-control-flow-extended | output_tokens_untruncated | 75 | 66.916 | 73 / 2 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-decomposition | correct | 7 | -0.048 | 0 / 1 | 1.0000 | 1.0000 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-decomposition | output_tokens | 7 | 15.619 | 5 / 2 | 0.0938 | 0.5625 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-decomposition | reasoning_tokens | 7 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-decomposition | output_tokens_untruncated | 7 | 15.619 | 5 / 2 | 0.0938 | - | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-duplication | correct | 4 | 0.083 | 1 / 1 | 1.0000 | 1.0000 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-duplication | output_tokens | 4 | -20.667 | 1 / 3 | 0.5000 | 1.0000 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-duplication | reasoning_tokens | 4 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-duplication | output_tokens_untruncated | 4 | -20.667 | 1 / 3 | 0.5000 | - | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-naming | correct | 76 | 0.013 | 5 / 3 | 0.6875 | 1.0000 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-naming | output_tokens | 76 | -61.592 | 5 / 68 | 0.0001 | 0.0008 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-naming | reasoning_tokens | 76 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-naming | output_tokens_untruncated | 76 | -61.592 | 5 / 68 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-control-flow | correct | 72 | -0.028 | 3 / 7 | 0.4863 | 1.0000 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens | 72 | 48.306 | 71 / 1 | 0.0001 | 0.0008 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-control-flow | reasoning_tokens | 72 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens_untruncated | 72 | 48.306 | 71 / 1 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-decomposition | correct | 19 | -0.035 | 1 / 2 | 0.7500 | 1.0000 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens | 19 | -17.596 | 6 / 13 | 0.6454 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-decomposition | reasoning_tokens | 19 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens_untruncated | 19 | -17.596 | 6 / 13 | 0.6454 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-duplication | correct | 28 | -0.095 | 1 / 5 | 0.1250 | 0.6250 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens | 28 | 532.071 | 25 / 3 | 0.0001 | 0.0008 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-duplication | reasoning_tokens | 28 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens_untruncated | 28 | 370.310 | 25 / 3 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |

## Answers per report

| Model | Kind | Answers | Tasks | Repetitions | Length-capped | Grading errors |
|---|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | 912 | 152 | 3 | 0 | 0 |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | 1170 | 195 | 3 | 1 | 0 |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | 912 | 152 | 3 | 5 | 0 |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | 1170 | 195 | 3 | 9 | 0 |
| Qwen3.8-27B (reasoning medium) | LibCST rules | 912 | 152 | 3 | 0 | 0 |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | 1170 | 195 | 3 | 0 | 0 |
| gpt-oss-120b (reasoning medium) | LibCST rules | 912 | 152 | 3 | 0 | 0 |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | 1170 | 195 | 3 | 0 | 0 |
| Devstral-Small-2-24B (no thinking) | LibCST rules | 912 | 152 | 3 | 0 | 0 |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | 1170 | 195 | 3 | 1 | 0 |
