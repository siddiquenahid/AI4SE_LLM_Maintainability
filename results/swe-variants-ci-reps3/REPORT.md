# SWE-bench pairs: 95% intervals for v1 - v0 (hierarchical bootstrap)

Made by `analysis/confidence.py`. Estimate = the mean over base tasks of the per-task mean v1 - v0 difference over matched rounds (the same number as in `swe-variants/REPORT.md`). Interval = 95% percentile interval of a seeded hierarchical bootstrap (10,000 draws, seed 20261116): repositories are resampled, then base tasks within them. LibCST and Haiku are never pooled.

Repetitions: 0-2.

## Pass rate, percentage points: estimate [95% interval]

| Model | Kind | naming | control flow | decomposition | duplication |
|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | +2.5 [-7.3, +9.9] | -1.8 [-17.7, +16.7] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | -0.9 [-4.3, +15.4] | +1.4 [-4.0, +26.7] | +1.8 [-9.1, +11.1] | +1.2 [-12.1, +10.2] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | +5.1 [-0.7, +15.6] | -4.0 [-9.8, +1.3] | -9.5 [-33.3, +0.0] | +0.0 [-33.3, +22.2] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | +3.5 [-1.9, +11.5] | +2.3 [-6.7, +15.7] | +0.0 [-4.6, +4.8] | +3.6 [-5.0, +15.9] |
| Qwen3.8-27B (reasoning medium) | LibCST rules | -2.5 [-13.3, +3.4] | +1.8 [-2.3, +5.6] | +0.0 [+0.0, +0.0] | -8.3 [-22.2, +0.0] |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | +0.9 [-4.2, +15.6] | -0.9 [-5.7, +3.3] | +0.0 [-9.3, +11.1] | -1.2 [-11.1, +10.0] |
| gpt-oss-120b (reasoning medium) | LibCST rules | +6.1 [-3.5, +26.3] | -4.0 [-12.5, +12.1] | -4.8 [-14.3, +0.0] | +8.3 [-66.7, +50.0] |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | +3.1 [-2.9, +13.6] | -3.7 [-10.9, +9.5] | +8.8 [-3.7, +40.0] | -4.8 [-19.3, +13.0] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | -3.5 [-20.8, +5.8] | +0.0 [-10.4, +8.2] | -4.8 [-25.0, +0.0] | +8.3 [-22.2, +66.7] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | +1.3 [-6.1, +7.7] | -2.8 [-11.4, +14.1] | -3.5 [-27.3, +11.1] | -9.5 [-21.2, +1.0] |

## Output tokens per answer: estimate [95% interval]

| Model | Kind | naming | control flow | decomposition | duplication |
|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | +132 [+86, +182] | +77 [-19, +125] | +17 [+3, +29] | -18 [-97, +19] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | -41 [-164, +232] | +25 [-31, +71] | -41 [-242, +155] | +364 [+172, +602] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | +602 [-16, +1769] | +122 [-1066, +4912] | +334 [-183, +862] | -441 [-1803, +878] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | -296 [-2046, +1005] | +635 [-728, +2216] | +454 [-228, +1286] | +667 [-502, +5676] |
| Qwen3.8-27B (reasoning medium) | LibCST rules | +165 [-360, +548] | -19 [-889, +447] | -585 [-1268, -7] | +1094 [+448, +1694] |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | -373 [-1365, +136] | -195 [-515, +66] | -268 [-992, +463] | -9 [-919, +1860] |
| gpt-oss-120b (reasoning medium) | LibCST rules | +50 [-207, +697] | -27 [-316, +535] | +80 [-258, +478] | +905 [-534, +1782] |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | +29 [-207, +514] | +52 [-497, +454] | +317 [-148, +1810] | +284 [-392, +982] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | +81 [+58, +132] | +67 [+46, +97] | +16 [+1, +44] | -21 [-74, +3] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | -62 [-80, -38] | +48 [+37, +71] | -18 [-66, +130] | +532 [+215, +967] |

## Reading

- Pass-rate intervals that exclude 0: 0 of 40 (hierarchical), 2 of 40 (base tasks only).
- Naming and control flow (66 to 76 base tasks each): every 95% interval lies within ±14.6 percentage points with the base-task bootstrap (median width 12.0 points), and within ±26.7 with the hierarchical one (median width 19.1). Effects larger than that are unlikely for these properties.
- The hierarchical intervals are wider and uneven because the tasks come from only six repositories, most from django and sympy, and some repositories have a single task: a draw that repeats such a repository swings the mean. The proposal expected this ("with only eight repositories, precision remains limited").
- Decomposition and duplication have few base tasks (LibCST 7 and 4, Haiku 19 and 28): their intervals are wide and rule out little.

## Every interval

| Model | Kind | Direction group | Outcome | Base tasks | Repositories | Estimate | 95% (hierarchical) | 95% (base tasks only) |
|---|---|---|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-naming | correct | 66 | 6 | +2.53 | [-7.34, +9.93] | [-4.55, +10.10] |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-naming | output_tokens | 66 | 6 | +132.3 | [+85.7, +181.7] | [+89.9, +183.4] |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-control-flow-extended | correct | 75 | 6 | -1.78 | [-17.73, +16.67] | [-8.89, +5.33] |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-control-flow-extended | output_tokens | 75 | 6 | +77.2 | [-18.6, +125.4] | [+38.8, +131.0] |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-decomposition | correct | 7 | 2 | +0.00 | [+0.00, +0.00] | [+0.00, +0.00] |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-decomposition | output_tokens | 7 | 2 | +16.8 | [+2.7, +29.3] | [+6.1, +29.3] |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-duplication | correct | 4 | 2 | +0.00 | [+0.00, +0.00] | [+0.00, +0.00] |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-duplication | output_tokens | 4 | 2 | -18.0 | [-97.0, +18.6] | [-72.8, +21.6] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-naming | correct | 76 | 6 | -0.88 | [-4.29, +15.38] | [-4.39, +2.63] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-naming | output_tokens | 76 | 6 | -41.4 | [-164.1, +232.1] | [-149.8, +94.6] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-control-flow | correct | 72 | 6 | +1.39 | [-4.00, +26.68] | [-3.24, +6.48] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens | 72 | 6 | +25.4 | [-30.5, +71.4] | [-6.6, +49.8] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-decomposition | correct | 19 | 3 | +1.75 | [-9.09, +11.11] | [-3.51, +7.02] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens | 19 | 3 | -41.3 | [-241.6, +154.6] | [-252.4, +113.9] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-duplication | correct | 28 | 4 | +1.19 | [-12.12, +10.20] | [-7.14, +8.33] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens | 28 | 4 | +364.2 | [+172.4, +601.9] | [+173.6, +632.6] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-naming | correct | 66 | 6 | +5.05 | [-0.69, +15.56] | [+1.01, +9.60] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-naming | output_tokens | 66 | 6 | +602.0 | [-15.7, +1768.8] | [+117.0, +1279.2] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-control-flow-extended | correct | 75 | 6 | -4.00 | [-9.82, +1.30] | [-9.78, +1.33] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-control-flow-extended | output_tokens | 75 | 6 | +122.2 | [-1066.1, +4912.2] | [-706.4, +931.0] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-decomposition | correct | 7 | 2 | -9.52 | [-33.33, +0.00] | [-19.05, +0.00] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-decomposition | output_tokens | 7 | 2 | +334.4 | [-183.1, +862.4] | [-229.7, +889.6] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-duplication | correct | 4 | 2 | +0.00 | [-33.33, +22.22] | [-25.00, +25.00] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-duplication | output_tokens | 4 | 2 | -440.7 | [-1803.2, +878.0] | [-1984.5, +634.3] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-naming | correct | 76 | 6 | +3.51 | [-1.90, +11.46] | [-1.75, +9.21] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-naming | output_tokens | 76 | 6 | -295.7 | [-2045.7, +1005.0] | [-1160.6, +561.8] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-control-flow | correct | 72 | 6 | +2.31 | [-6.67, +15.69] | [-4.17, +9.26] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens | 72 | 6 | +635.0 | [-728.4, +2216.1] | [-29.2, +1448.2] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-decomposition | correct | 19 | 3 | +0.00 | [-4.63, +4.76] | [-5.26, +5.26] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens | 19 | 3 | +454.1 | [-227.6, +1285.8] | [-159.4, +1083.2] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-duplication | correct | 28 | 4 | +3.57 | [-5.00, +15.94] | [-3.57, +11.90] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens | 28 | 4 | +666.8 | [-502.1, +5675.8] | [-328.2, +2167.2] |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-naming | correct | 66 | 6 | -2.53 | [-13.33, +3.40] | [-8.59, +3.54] |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-naming | output_tokens | 66 | 6 | +164.6 | [-360.4, +548.0] | [-172.7, +484.8] |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-control-flow-extended | correct | 75 | 6 | +1.78 | [-2.34, +5.63] | [-2.67, +5.78] |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-control-flow-extended | output_tokens | 75 | 6 | -18.9 | [-889.5, +446.6] | [-356.6, +301.7] |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-decomposition | correct | 7 | 2 | +0.00 | [+0.00, +0.00] | [+0.00, +0.00] |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-decomposition | output_tokens | 7 | 2 | -585.1 | [-1267.7, -7.4] | [-1332.6, -18.0] |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-duplication | correct | 4 | 2 | -8.33 | [-22.22, +0.00] | [-25.00, +0.00] |
| Qwen3.8-27B (reasoning medium) | LibCST rules | repo-duplication | output_tokens | 4 | 2 | +1094.1 | [+448.2, +1694.0] | [+244.2, +1944.0] |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-naming | correct | 76 | 6 | +0.88 | [-4.24, +15.56] | [-3.95, +5.70] |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-naming | output_tokens | 76 | 6 | -372.7 | [-1364.9, +136.3] | [-867.5, +79.4] |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-control-flow | correct | 72 | 6 | -0.93 | [-5.75, +3.33] | [-5.09, +2.78] |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-control-flow | output_tokens | 72 | 6 | -195.0 | [-515.4, +65.9] | [-461.8, +38.2] |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-decomposition | correct | 19 | 3 | +0.00 | [-9.26, +11.11] | [-8.77, +7.02] |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-decomposition | output_tokens | 19 | 3 | -267.6 | [-992.0, +462.6] | [-1078.3, +531.7] |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-duplication | correct | 28 | 4 | -1.19 | [-11.11, +10.00] | [-8.33, +4.76] |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | llm-duplication | output_tokens | 28 | 4 | -9.1 | [-919.1, +1860.5] | [-973.6, +838.9] |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-naming | correct | 66 | 6 | +6.06 | [-3.53, +26.32] | [-2.02, +14.65] |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-naming | output_tokens | 66 | 6 | +49.6 | [-207.4, +697.1] | [-197.3, +294.6] |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-control-flow-extended | correct | 75 | 6 | -4.00 | [-12.54, +12.12] | [-12.00, +4.00] |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-control-flow-extended | output_tokens | 75 | 6 | -27.5 | [-315.8, +534.7] | [-322.8, +273.3] |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-decomposition | correct | 7 | 2 | -4.76 | [-14.29, +0.00] | [-14.29, +0.00] |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-decomposition | output_tokens | 7 | 2 | +80.0 | [-257.7, +478.3] | [-318.0, +510.5] |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-duplication | correct | 4 | 2 | +8.33 | [-66.67, +50.00] | [-50.00, +66.67] |
| gpt-oss-120b (reasoning medium) | LibCST rules | repo-duplication | output_tokens | 4 | 2 | +904.8 | [-533.7, +1781.9] | [-139.5, +1949.0] |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-naming | correct | 76 | 6 | +3.07 | [-2.92, +13.58] | [-2.63, +9.21] |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-naming | output_tokens | 76 | 6 | +28.9 | [-207.1, +514.5] | [-195.7, +239.6] |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-control-flow | correct | 72 | 6 | -3.70 | [-10.92, +9.52] | [-10.65, +3.24] |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-control-flow | output_tokens | 72 | 6 | +52.4 | [-497.0, +453.6] | [-197.4, +328.9] |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-decomposition | correct | 19 | 3 | +8.77 | [-3.70, +40.00] | [-3.51, +21.05] |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-decomposition | output_tokens | 19 | 3 | +316.7 | [-148.3, +1810.4] | [-107.0, +907.8] |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-duplication | correct | 28 | 4 | -4.76 | [-19.30, +12.96] | [-16.67, +4.76] |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | llm-duplication | output_tokens | 28 | 4 | +283.6 | [-392.1, +981.8] | [-154.3, +732.6] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-naming | correct | 66 | 6 | -3.54 | [-20.83, +5.80] | [-10.61, +3.54] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-naming | output_tokens | 66 | 6 | +81.4 | [+58.3, +131.9] | [+60.6, +103.2] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-control-flow-extended | correct | 75 | 6 | +0.00 | [-10.42, +8.18] | [-6.22, +6.67] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-control-flow-extended | output_tokens | 75 | 6 | +66.9 | [+45.7, +97.3] | [+54.8, +80.0] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-decomposition | correct | 7 | 2 | -4.76 | [-25.00, +0.00] | [-14.29, +0.00] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-decomposition | output_tokens | 7 | 2 | +15.6 | [+1.0, +44.2] | [+1.9, +32.3] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-duplication | correct | 4 | 2 | +8.33 | [-22.22, +66.67] | [-25.00, +50.00] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-duplication | output_tokens | 4 | 2 | -20.7 | [-73.7, +3.0] | [-59.0, +12.0] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-naming | correct | 76 | 6 | +1.32 | [-6.06, +7.69] | [-3.07, +5.26] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-naming | output_tokens | 76 | 6 | -61.6 | [-80.1, -38.2] | [-75.9, -48.0] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-control-flow | correct | 72 | 6 | -2.78 | [-11.42, +14.14] | [-9.26, +3.24] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens | 72 | 6 | +48.3 | [+36.8, +71.0] | [+41.0, +56.3] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-decomposition | correct | 19 | 3 | -3.51 | [-27.27, +11.11] | [-12.28, +3.51] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens | 19 | 3 | -17.6 | [-65.8, +130.3] | [-66.2, +47.2] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-duplication | correct | 28 | 4 | -9.52 | [-21.21, +1.04] | [-20.24, -1.19] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens | 28 | 4 | +532.1 | [+215.3, +966.9] | [+206.2, +979.2] |

Pass-rate rows are in percentage points; token rows in tokens per answer.
