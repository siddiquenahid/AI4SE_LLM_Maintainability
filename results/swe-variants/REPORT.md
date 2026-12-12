# SWE-bench pairs: v1 vs v0, LibCST and Claude Haiku variants, five models

Made by `analysis/swe_variants.py` from `data/answers/answers-*.csv`, with the study's own test code (`stages/analyze.py`). All differences are **v1 - v0** (v1 = the variant, v0 = the original). One report per model and kind: Holm covers `correct` and `output_tokens` of its four direction groups (8 tests); `reasoning_tokens` and `output_tokens_untruncated` are secondary (uncorrected p). Groups = base tasks (one SWE-bench task). LibCST and Haiku are never pooled. Request times are not compared (throughput mode).

Repetitions: all of each model (5 for the two Qwen3 MoE models and Devstral, 3 for Qwen3.8 and gpt-oss).

## Overview: pass rate v0 → v1

| Model | LibCST v0 → v1 | Haiku v0 → v1 |
|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | 0.343 → 0.347 | 0.320 → 0.330 |
| Qwen3.6-35B-A3B (thinking) | 0.584 → 0.566 | 0.575 → 0.592 |
| Qwen3.8-27B (reasoning medium) | 0.662 → 0.658 | 0.658 → 0.656 |
| gpt-oss-120b (reasoning medium) | 0.498 → 0.504 | 0.504 → 0.504 |
| Devstral-Small-2-24B (no thinking) | 0.434 → 0.430 | 0.403 → 0.394 |

## Correctness (primary): mean group difference in pass rate, p (Holm)

| Model | Kind | naming | control flow | decomposition | duplication |
|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | 0.027 (n=66, p=1.000) | -0.019 (n=75, p=1.000) | 0 (n=7, p=1.000) | 0.050 (n=4, p=1.000) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | -0.011 (n=76, p=1.000) | 0.019 (n=72, p=1.000) | 0.053 (n=19, p=1.000) | 0.014 (n=28, p=1.000) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | 0.009 (n=66, p=1.000) | -0.040 (n=75, p=1.000) | -0.057 (n=7, p=1.000) | 0.000 (n=4, p=1.000) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | 0.026 (n=76, p=1.000) | 0.031 (n=72, p=1.000) | -0.011 (n=19, p=1.000) | -0.029 (n=28, p=1.000) |
| Qwen3.8-27B (reasoning medium) | LibCST rules | -0.025 (n=66, p=1.000) | 0.018 (n=75, p=1.000) | 0 (n=7, p=1.000) | -0.083 (n=4, p=1.000) |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | 0.009 (n=76, p=1.000) | -0.009 (n=72, p=1.000) | 0.000 (n=19, p=1.000) | -0.012 (n=28, p=1.000) |
| gpt-oss-120b (reasoning medium) | LibCST rules | 0.061 (n=66, p=1.000) | -0.040 (n=75, p=1.000) | -0.048 (n=7, p=1.000) | 0.083 (n=4, p=1.000) |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | 0.031 (n=76, p=1.000) | -0.037 (n=72, p=1.000) | 0.088 (n=19, p=1.000) | -0.048 (n=28, p=1.000) |
| Devstral-Small-2-24B (no thinking) | LibCST rules | -0.027 (n=66, p=1.000) | 0.005 (n=75, p=1.000) | -0.029 (n=7, p=1.000) | 0.250 (n=4, p=1.000) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | 0.018 (n=76, p=1.000) | -0.008 (n=72, p=1.000) | -0.021 (n=19, p=1.000) | -0.079 (n=28, p=0.625) |

## Output tokens (primary): mean group difference, p (Holm)

| Model | Kind | naming | control flow | decomposition | duplication |
|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | 122.6 (n=66, p=0.001) **\*** | 79.2 (n=75, p=0.001) **\*** | 12.3 (n=7, p=0.188) | -19.6 (n=4, p=1.000) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | -37.6 (n=76, p=1.000) | 26.7 (n=72, p=0.783) | -61.9 (n=19, p=1.000) | 288.1 (n=28, p=0.926) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | 864.8 (n=66, p=0.001) **\*** | 240.4 (n=75, p=1.000) | 253.2 (n=7, p=1.000) | -514.0 (n=4, p=1.000) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | -24.1 (n=76, p=1.000) | -214.7 (n=72, p=1.000) | 1106.0 (n=19, p=0.430) | 447.6 (n=28, p=1.000) |
| Qwen3.8-27B (reasoning medium) | LibCST rules | 164.6 (n=66, p=1.000) | -18.9 (n=75, p=1.000) | -585.1 (n=7, p=1.000) | 1094.1 (n=4, p=1.000) |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | -372.7 (n=76, p=1.000) | -195.0 (n=72, p=1.000) | -267.6 (n=19, p=1.000) | -9.1 (n=28, p=1.000) |
| gpt-oss-120b (reasoning medium) | LibCST rules | 49.6 (n=66, p=1.000) | -27.5 (n=75, p=1.000) | 80.0 (n=7, p=1.000) | 904.8 (n=4, p=1.000) |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | 28.9 (n=76, p=1.000) | 52.4 (n=72, p=1.000) | 316.7 (n=19, p=1.000) | 283.6 (n=28, p=1.000) |
| Devstral-Small-2-24B (no thinking) | LibCST rules | 83.0 (n=66, p=0.001) **\*** | 65.5 (n=75, p=0.001) **\*** | 7.6 (n=7, p=1.000) | -2.8 (n=4, p=1.000) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | -64.5 (n=76, p=0.001) **\*** | 48.3 (n=72, p=0.001) **\*** | -15.9 (n=19, p=1.000) | 470.1 (n=28, p=0.001) **\*** |

\* p (Holm) < 0.05.

## Input tokens vs output tokens (descriptive)

Mean tokens per answer, v1 - v0, per direction group. Input = the prompt (instructions + the file), so the input difference is how much the variant changes the file length. The answer repeats the whole file, so the output difference is expected to follow it. Not a test (all answers averaged, not matched).

| Model | Kind | naming | control flow | decomposition | duplication |
|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | input +103, output +123 | input +63, output +79 | input +10, output +12 | input +5, output -20 |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | input -50, output -38 | input +45, output +27 | input -8, output -62 | input +343, output +288 |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | input +103, output +865 | input +77, output +240 | input +11, output +253 | input +3, output -514 |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | input -50, output -24 | input +59, output -215 | input -9, output +1106 | input +374, output +448 |
| Qwen3.8-27B (reasoning medium) | LibCST rules | input +103, output +165 | input +77, output -19 | input +11, output -585 | input +3, output +1094 |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | input -50, output -373 | input +59, output -195 | input -9, output -268 | input +374, output -9 |
| gpt-oss-120b (reasoning medium) | LibCST rules | input +40, output +50 | input +63, output -27 | input +10, output +80 | input +4, output +905 |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | input -50, output +29 | input +45, output +52 | input -8, output +317 | input +343, output +284 |
| Devstral-Small-2-24B (no thinking) | LibCST rules | input +92, output +83 | input +63, output +66 | input +11, output +8 | input +8, output -3 |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | input -57, output -65 | input +46, output +48 | input -9, output -16 | input +373, output +470 |

## Every test

| Model | Kind | Direction group | Outcome | Groups | Mean group diff | v1 higher / lower | p | p (Holm) | Method |
|---|---|---|---|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-naming | correct | 66 | 0.027 | 8 / 7 | 0.4812 | 1.0000 | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-naming | output_tokens | 66 | 122.630 | 59 / 6 | 0.0001 | 0.0008 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-naming | reasoning_tokens | 66 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-naming | output_tokens_untruncated | 66 | 122.630 | 59 / 6 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-control-flow-extended | correct | 75 | -0.019 | 9 / 9 | 0.6560 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-control-flow-extended | output_tokens | 75 | 79.184 | 68 / 6 | 0.0001 | 0.0008 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-control-flow-extended | reasoning_tokens | 75 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-control-flow-extended | output_tokens_untruncated | 75 | 79.184 | 68 / 6 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-decomposition | correct | 7 | 0 | 0 / 0 | 1.0000 | 1.0000 | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-decomposition | output_tokens | 7 | 12.343 | 6 / 0 | 0.0312 | 0.1875 | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-decomposition | reasoning_tokens | 7 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-decomposition | output_tokens_untruncated | 7 | 12.343 | 6 / 0 | 0.0312 | - | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-duplication | correct | 4 | 0.050 | 1 / 0 | 1.0000 | 1.0000 | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-duplication | output_tokens | 4 | -19.650 | 1 / 2 | 0.7500 | 1.0000 | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-duplication | reasoning_tokens | 4 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-duplication | output_tokens_untruncated | 4 | -19.650 | 1 / 2 | 0.7500 | - | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-naming | correct | 76 | -0.011 | 4 / 6 | 0.6699 | 1.0000 | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-naming | output_tokens | 76 | -37.592 | 11 / 64 | 0.4040 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-naming | reasoning_tokens | 76 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-naming | output_tokens_untruncated | 76 | -66.845 | 11 / 64 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-control-flow | correct | 72 | 0.019 | 8 / 6 | 0.5264 | 1.0000 | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens | 72 | 26.728 | 60 / 11 | 0.0979 | 0.7831 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-control-flow | reasoning_tokens | 72 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens_untruncated | 72 | 26.728 | 60 / 11 | 0.0979 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-decomposition | correct | 19 | 0.053 | 4 / 1 | 0.2500 | 1.0000 | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens | 19 | -61.884 | 8 / 11 | 0.7679 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-decomposition | reasoning_tokens | 19 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens_untruncated | 19 | -61.884 | 8 / 11 | 0.7679 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-duplication | correct | 28 | 0.014 | 4 / 4 | 0.8750 | 1.0000 | exact paired sign-flip |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens | 28 | 288.136 | 25 / 3 | 0.1323 | 0.9260 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-duplication | reasoning_tokens | 28 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens_untruncated | 28 | 386.784 | 25 / 3 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-naming | correct | 66 | 0.009 | 15 / 12 | 0.7883 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-naming | output_tokens | 66 | 864.788 | 43 / 23 | 0.0001 | 0.0008 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-naming | reasoning_tokens | 66 | 775.294 | 40 / 26 | 0.0014 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-naming | output_tokens_untruncated | 66 | 376.837 | 41 / 25 | 0.0005 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-control-flow-extended | correct | 75 | -0.040 | 13 / 17 | 0.1612 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-control-flow-extended | output_tokens | 75 | 240.443 | 43 / 32 | 0.5800 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-control-flow-extended | reasoning_tokens | 75 | 143.187 | 43 / 32 | 0.7689 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-control-flow-extended | output_tokens_untruncated | 75 | 208.009 | 44 / 31 | 0.1640 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-decomposition | correct | 7 | -0.057 | 0 / 2 | 0.5000 | 1.0000 | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-decomposition | output_tokens | 7 | 253.229 | 4 / 3 | 0.2656 | 1.0000 | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-decomposition | reasoning_tokens | 7 | 229.829 | 4 / 3 | 0.2812 | - | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-decomposition | output_tokens_untruncated | 7 | 253.229 | 4 / 3 | 0.2656 | - | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-duplication | correct | 4 | 0.000 | 1 / 1 | 1.0000 | 1.0000 | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-duplication | output_tokens | 4 | -514.000 | 2 / 2 | 0.6250 | 1.0000 | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-duplication | reasoning_tokens | 4 | -516.400 | 2 / 2 | 0.6250 | - | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-duplication | output_tokens_untruncated | 4 | -514.000 | 2 / 2 | 0.6250 | - | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-naming | correct | 76 | 0.026 | 15 / 11 | 0.3196 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-naming | output_tokens | 76 | -24.111 | 42 / 34 | 0.9418 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-naming | reasoning_tokens | 76 | 16.250 | 46 / 30 | 0.9623 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-naming | output_tokens_untruncated | 76 | 93.381 | 44 / 32 | 0.4800 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-control-flow | correct | 72 | 0.031 | 13 / 13 | 0.3173 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens | 72 | -214.697 | 41 / 30 | 0.5382 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-control-flow | reasoning_tokens | 72 | -292.192 | 40 / 32 | 0.4224 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens_untruncated | 72 | 110.905 | 42 / 29 | 0.4836 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-decomposition | correct | 19 | -0.011 | 3 / 5 | 1.0000 | 1.0000 | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens | 19 | 1105.968 | 15 / 4 | 0.0537 | 0.4296 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-decomposition | reasoning_tokens | 19 | 1143.811 | 15 / 4 | 0.0469 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens_untruncated | 19 | 519.645 | 15 / 4 | 0.0590 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-duplication | correct | 28 | -0.029 | 2 / 5 | 0.4688 | 1.0000 | exact paired sign-flip |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens | 28 | 447.571 | 15 / 13 | 0.4202 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-duplication | reasoning_tokens | 28 | 109.221 | 14 / 14 | 0.9110 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens_untruncated | 28 | 30.666 | 14 / 14 | 0.9086 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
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
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-naming | correct | 66 | -0.027 | 4 / 8 | 0.4414 | 1.0000 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-naming | output_tokens | 66 | 83.042 | 60 / 6 | 0.0001 | 0.0008 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-naming | reasoning_tokens | 66 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-naming | output_tokens_untruncated | 66 | 83.042 | 60 / 6 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-control-flow-extended | correct | 75 | 0.005 | 6 / 8 | 0.9315 | 1.0000 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-control-flow-extended | output_tokens | 75 | 65.547 | 74 / 1 | 0.0001 | 0.0008 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-control-flow-extended | reasoning_tokens | 75 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-control-flow-extended | output_tokens_untruncated | 75 | 65.547 | 74 / 1 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-decomposition | correct | 7 | -0.029 | 0 / 1 | 1.0000 | 1.0000 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-decomposition | output_tokens | 7 | 7.571 | 6 / 1 | 0.4531 | 1.0000 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-decomposition | reasoning_tokens | 7 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-decomposition | output_tokens_untruncated | 7 | 7.571 | 6 / 1 | 0.4531 | - | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-duplication | correct | 4 | 0.250 | 2 / 0 | 0.5000 | 1.0000 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-duplication | output_tokens | 4 | -2.800 | 1 / 3 | 0.8750 | 1.0000 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-duplication | reasoning_tokens | 4 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-duplication | output_tokens_untruncated | 4 | -2.800 | 1 / 3 | 0.8750 | - | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-naming | correct | 76 | 0.018 | 5 / 3 | 0.4766 | 1.0000 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-naming | output_tokens | 76 | -64.526 | 5 / 69 | 0.0001 | 0.0008 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-naming | reasoning_tokens | 76 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-naming | output_tokens_untruncated | 76 | -64.526 | 5 / 69 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-control-flow | correct | 72 | -0.008 | 4 / 7 | 0.8447 | 1.0000 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens | 72 | 48.264 | 71 / 1 | 0.0001 | 0.0008 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-control-flow | reasoning_tokens | 72 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens_untruncated | 72 | 48.264 | 71 / 1 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-decomposition | correct | 19 | -0.021 | 2 / 2 | 0.8750 | 1.0000 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens | 19 | -15.937 | 4 / 15 | 0.6831 | 1.0000 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-decomposition | reasoning_tokens | 19 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens_untruncated | 19 | -15.937 | 4 / 15 | 0.6831 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-duplication | correct | 28 | -0.079 | 1 / 5 | 0.1250 | 0.6250 | exact paired sign-flip |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens | 28 | 470.143 | 26 / 2 | 0.0001 | 0.0008 | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-duplication | reasoning_tokens | 28 | 0.000 | 0 / 0 | 1.0000 | - | no nonzero differences |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens_untruncated | 28 | 373.289 | 26 / 2 | 0.0001 | - | Monte Carlo paired sign-flip (10,000, seed 20261116, plus-one) |

## Answers per report

| Model | Kind | Answers | Tasks | Repetitions | Length-capped | Grading errors |
|---|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | 1520 | 152 | 5 | 0 | 0 |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | 1950 | 195 | 5 | 2 | 0 |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | 1520 | 152 | 5 | 13 | 0 |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | 1950 | 195 | 5 | 17 | 0 |
| Qwen3.8-27B (reasoning medium) | LibCST rules | 912 | 152 | 3 | 0 | 0 |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | 1170 | 195 | 3 | 0 | 0 |
| gpt-oss-120b (reasoning medium) | LibCST rules | 912 | 152 | 3 | 0 | 0 |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | 1170 | 195 | 3 | 0 | 0 |
| Devstral-Small-2-24B (no thinking) | LibCST rules | 1520 | 152 | 5 | 0 | 0 |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | 1950 | 195 | 5 | 1 | 0 |
