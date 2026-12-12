# Robustness analyses of the SWE-bench one-shot runs

Made by `analysis/robustness.py`. Repetitions 0-2; bootstrap over base tasks (10,000 draws, seed 20261116). Differences are v1 - v0 in percentage points.

## 1. Equivalence (TOST, margin ±10 pp): 90% interval inside the margin?

| Model | Kind | Property | Base tasks | Estimate | 90% interval | Equivalent |
|---|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | naming | 66 | +2.5 | [-3.5, +8.6] | yes |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | control flow | 75 | -1.8 | [-8.0, +4.0] | yes |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | decomposition | 7 | +0.0 | [+0.0, +0.0] | yes |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | duplication | 4 | +0.0 | [+0.0, +0.0] | yes |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | all properties | 79 | +0.2 | [-4.0, +4.4] | yes |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | naming | 76 | -0.9 | [-3.5, +2.2] | yes |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | control flow | 72 | +1.4 | [-2.8, +5.6] | yes |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | decomposition | 19 | +1.8 | [-3.5, +7.0] | yes |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | duplication | 28 | +1.2 | [-4.8, +7.1] | yes |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | all properties | 80 | +0.7 | [-2.0, +3.3] | yes |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | naming | 66 | +5.1 | [+1.5, +8.6] | yes |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | control flow | 75 | -4.0 | [-8.9, +0.4] | yes |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | decomposition | 7 | -9.5 | [-19.0, +0.0] | no |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | duplication | 4 | +0.0 | [-16.7, +16.7] | no |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | all properties | 79 | -0.4 | [-3.6, +2.6] | yes |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | naming | 76 | +3.5 | [-0.9, +7.9] | yes |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | control flow | 72 | +2.3 | [-2.8, +7.9] | yes |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | decomposition | 19 | +0.0 | [-3.5, +3.5] | yes |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | duplication | 28 | +3.6 | [-2.4, +10.7] | no |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | all properties | 80 | +3.3 | [-0.5, +7.3] | yes |
| Qwen3.8-27B (reasoning medium) | LibCST rules | naming | 66 | -2.5 | [-7.6, +2.5] | yes |
| Qwen3.8-27B (reasoning medium) | LibCST rules | control flow | 75 | +1.8 | [-1.8, +5.3] | yes |
| Qwen3.8-27B (reasoning medium) | LibCST rules | decomposition | 7 | +0.0 | [+0.0, +0.0] | yes |
| Qwen3.8-27B (reasoning medium) | LibCST rules | duplication | 4 | -8.3 | [-25.0, +0.0] | no |
| Qwen3.8-27B (reasoning medium) | LibCST rules | all properties | 79 | -0.3 | [-3.5, +3.0] | yes |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | naming | 76 | +0.9 | [-3.5, +5.3] | yes |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | control flow | 72 | -0.9 | [-4.2, +2.3] | yes |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | decomposition | 19 | +0.0 | [-7.0, +7.0] | yes |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | duplication | 28 | -1.2 | [-7.1, +3.6] | yes |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | all properties | 80 | -0.5 | [-3.6, +2.5] | yes |
| gpt-oss-120b (reasoning medium) | LibCST rules | naming | 66 | +6.1 | [-1.0, +13.1] | no |
| gpt-oss-120b (reasoning medium) | LibCST rules | control flow | 75 | -4.0 | [-10.7, +2.7] | no |
| gpt-oss-120b (reasoning medium) | LibCST rules | decomposition | 7 | -4.8 | [-14.3, +0.0] | no |
| gpt-oss-120b (reasoning medium) | LibCST rules | duplication | 4 | +8.3 | [-41.7, +66.7] | no |
| gpt-oss-120b (reasoning medium) | LibCST rules | all properties | 79 | +0.3 | [-5.2, +5.6] | yes |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | naming | 76 | +3.1 | [-1.8, +7.9] | yes |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | control flow | 72 | -3.7 | [-9.7, +2.3] | yes |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | decomposition | 19 | +8.8 | [-1.8, +19.3] | no |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | duplication | 28 | -4.8 | [-14.3, +3.6] | no |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | all properties | 80 | +0.8 | [-3.4, +4.9] | yes |
| Devstral-Small-2-24B (no thinking) | LibCST rules | naming | 66 | -3.5 | [-9.6, +2.0] | yes |
| Devstral-Small-2-24B (no thinking) | LibCST rules | control flow | 75 | +0.0 | [-5.3, +5.3] | yes |
| Devstral-Small-2-24B (no thinking) | LibCST rules | decomposition | 7 | -4.8 | [-14.3, +0.0] | no |
| Devstral-Small-2-24B (no thinking) | LibCST rules | duplication | 4 | +8.3 | [-16.7, +41.7] | no |
| Devstral-Small-2-24B (no thinking) | LibCST rules | all properties | 79 | -1.5 | [-6.0, +2.9] | yes |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | naming | 76 | +1.3 | [-2.2, +4.8] | yes |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | control flow | 72 | -2.8 | [-7.9, +2.3] | yes |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | decomposition | 19 | -3.5 | [-10.5, +3.5] | no |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | duplication | 28 | -9.5 | [-17.9, -1.2] | no |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | all properties | 80 | -1.6 | [-5.3, +1.9] | yes |

## 2. Fix site

Pairs whose variant changes a function the reference fix edits: 200 of 347 (LibCST 89 of 152, Haiku 111 of 195); median changed lines per pair 108.

| Model | Kind | Variant touches fix site | Pairs | Base tasks | Estimate | 95% interval | p (sign-flip) |
|---|---|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | yes | 89 | 57 | +0.6 | [-7.9, +9.1] | 0.945 |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | no | 63 | 41 | +1.6 | [-3.7, +8.5] | 0.717 |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | yes | 111 | 63 | -0.7 | [-4.8, +3.4] | 0.813 |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | no | 84 | 49 | +3.5 | [-0.7, +8.3] | 0.168 |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | yes | 89 | 57 | -5.1 | [-10.8, +0.2] | 0.082 |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | no | 63 | 41 | +3.7 | [-1.6, +9.3] | 0.251 |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | yes | 111 | 63 | +2.1 | [-3.8, +8.7] | 0.531 |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | no | 84 | 49 | +7.8 | [+2.2, +14.3] | 0.010 |
| Qwen3.8-27B (reasoning medium) | LibCST rules | yes | 89 | 57 | -0.2 | [-6.0, +5.2] | 1.000 |
| Qwen3.8-27B (reasoning medium) | LibCST rules | no | 63 | 41 | -2.4 | [-6.9, +1.6] | 0.372 |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | yes | 111 | 63 | -0.3 | [-4.5, +3.7] | 1.000 |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | no | 84 | 49 | -0.2 | [-5.1, +4.4] | 1.000 |
| gpt-oss-120b (reasoning medium) | LibCST rules | yes | 89 | 57 | +0.2 | [-8.3, +8.6] | 1.000 |
| gpt-oss-120b (reasoning medium) | LibCST rules | no | 63 | 41 | -0.9 | [-10.2, +8.5] | 0.866 |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | yes | 111 | 63 | +0.9 | [-4.4, +6.4] | 0.782 |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | no | 84 | 49 | -2.4 | [-10.8, +5.3] | 0.578 |
| Devstral-Small-2-24B (no thinking) | LibCST rules | yes | 89 | 57 | -1.5 | [-9.0, +6.1] | 0.743 |
| Devstral-Small-2-24B (no thinking) | LibCST rules | no | 63 | 41 | -3.3 | [-8.9, +2.4] | 0.345 |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | yes | 111 | 63 | -1.3 | [-7.1, +4.0] | 0.728 |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | no | 84 | 49 | -4.4 | [-9.9, +0.3] | 0.151 |

## 3. Flips (rounds that pass on only one variant)

| Model | Kind | only v0 | only v1 | rounds |
|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | 29 | 30 | 456 |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | 20 | 23 | 585 |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | 33 | 32 | 456 |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | 45 | 61 | 585 |
| Qwen3.8-27B (reasoning medium) | LibCST rules | 37 | 35 | 456 |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | 36 | 35 | 585 |
| gpt-oss-120b (reasoning medium) | LibCST rules | 63 | 66 | 456 |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | 64 | 64 | 585 |
| Devstral-Small-2-24B (no thinking) | LibCST rules | 32 | 25 | 456 |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | 32 | 19 | 585 |

## 4. Agreement between models (Spearman, per-task v0 pass rate)

| Model A | Model B | Tasks | rho |
|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | Qwen3.6-35B-A3B (thinking) | 347 | 0.45 |
| Qwen3-Coder-30B-A3B (no thinking) | Qwen3.8-27B (reasoning medium) | 347 | 0.40 |
| Qwen3-Coder-30B-A3B (no thinking) | gpt-oss-120b (reasoning medium) | 347 | 0.49 |
| Qwen3-Coder-30B-A3B (no thinking) | Devstral-Small-2-24B (no thinking) | 347 | 0.68 |
| Qwen3.6-35B-A3B (thinking) | Qwen3.8-27B (reasoning medium) | 347 | 0.68 |
| Qwen3.6-35B-A3B (thinking) | gpt-oss-120b (reasoning medium) | 347 | 0.53 |
| Qwen3.6-35B-A3B (thinking) | Devstral-Small-2-24B (no thinking) | 347 | 0.55 |
| Qwen3.8-27B (reasoning medium) | gpt-oss-120b (reasoning medium) | 347 | 0.61 |
| Qwen3.8-27B (reasoning medium) | Devstral-Small-2-24B (no thinking) | 347 | 0.52 |
| gpt-oss-120b (reasoning medium) | Devstral-Small-2-24B (no thinking) | 347 | 0.52 |

## 5. Haiku effect - LibCST effect on the same base tasks

| Model | Property | Base tasks | Estimate | 95% interval | p | p (Holm, 10 tests) |
|---|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | naming | 61 | -4.4 | [-13.1, +3.8] | 0.382 | 1.000 |
| Qwen3-Coder-30B-A3B (no thinking) | control flow | 69 | +2.4 | [-3.4, +9.2] | 0.575 | 1.000 |
| Qwen3.6-35B-A3B (thinking) | naming | 61 | -3.3 | [-10.4, +3.8] | 0.468 | 1.000 |
| Qwen3.6-35B-A3B (thinking) | control flow | 69 | +7.2 | [-1.0, +15.9] | 0.121 | 1.000 |
| Qwen3.8-27B (reasoning medium) | naming | 61 | +2.2 | [-5.5, +9.3] | 0.661 | 1.000 |
| Qwen3.8-27B (reasoning medium) | control flow | 69 | -2.4 | [-7.2, +2.4] | 0.459 | 1.000 |
| gpt-oss-120b (reasoning medium) | naming | 61 | -0.5 | [-9.8, +8.2] | 1.000 | 1.000 |
| gpt-oss-120b (reasoning medium) | control flow | 69 | +2.4 | [-8.2, +14.0] | 0.741 | 1.000 |
| Devstral-Small-2-24B (no thinking) | naming | 61 | +1.1 | [-4.9, +6.6] | 0.854 | 1.000 |
| Devstral-Small-2-24B (no thinking) | control flow | 69 | -4.8 | [-12.6, +2.9] | 0.274 | 1.000 |
