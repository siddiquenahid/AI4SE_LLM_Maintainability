# SWE-bench pairs: 95% intervals for v1 - v0 (hierarchical bootstrap)

Made by `analysis/confidence.py`. Estimate = the mean over base tasks of the per-task mean v1 - v0 difference over matched rounds (the same number as in `swe-variants/REPORT.md`). Interval = 95% percentile interval of a seeded hierarchical bootstrap (10,000 draws, seed 20261116): repositories are resampled, then base tasks within them. LibCST and Haiku are never pooled.

Repetitions: all of each model.

## Pass rate, percentage points: estimate [95% interval]

| Model | Kind | naming | control flow | decomposition | duplication |
|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | +2.7 [-8.0, +9.6] | -1.9 [-15.5, +13.3] | +0.0 [+0.0, +0.0] | +5.0 [+0.0, +20.0] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | -1.1 [-4.4, +15.3] | +1.9 [-3.7, +24.9] | +5.3 [-2.0, +16.0] | +1.4 [-11.2, +11.8] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | +0.9 [-3.8, +8.9] | -4.0 [-9.6, +4.7] | -5.7 [-20.0, +0.0] | +0.0 [-20.0, +13.3] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | +2.6 [-1.5, +8.4] | +3.1 [-2.0, +12.4] | -1.1 [-14.0, +6.4] | -2.9 [-16.0, +4.0] |
| Qwen3.8-27B (reasoning medium) | LibCST rules | -2.5 [-13.3, +3.4] | +1.8 [-2.3, +5.6] | +0.0 [+0.0, +0.0] | -8.3 [-22.2, +0.0] |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | +0.9 [-4.2, +15.6] | -0.9 [-5.7, +3.3] | +0.0 [-9.3, +11.1] | -1.2 [-11.1, +10.0] |
| gpt-oss-120b (reasoning medium) | LibCST rules | +6.1 [-3.5, +26.3] | -4.0 [-12.5, +12.1] | -4.8 [-14.3, +0.0] | +8.3 [-66.7, +50.0] |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | +3.1 [-2.9, +13.6] | -3.7 [-10.9, +9.5] | +8.8 [-3.7, +40.0] | -4.8 [-19.3, +13.0] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | -2.7 [-20.0, +5.1] | +0.5 [-10.0, +7.9] | -2.9 [-15.0, +0.0] | +25.0 [+3.3, +80.0] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | +1.8 [-4.0, +8.7] | -0.8 [-7.5, +14.7] | -2.1 [-21.7, +6.7] | -7.9 [-17.0, +0.0] |

## Output tokens per answer: estimate [95% interval]

| Model | Kind | naming | control flow | decomposition | duplication |
|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | +123 [+80, +169] | +79 [+45, +137] | +12 [+2, +20] | -20 [-83, +5] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | -38 [-113, +128] | +27 [-40, +75] | -62 [-297, +151] | +288 [-58, +661] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | +865 [+43, +1421] | +240 [-683, +2784] | +253 [-89, +805] | -514 [-1362, +889] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | -24 [-999, +602] | -215 [-2592, +560] | +1106 [+99, +2566] | +448 [-679, +3696] |
| Qwen3.8-27B (reasoning medium) | LibCST rules | +165 [-360, +548] | -19 [-889, +447] | -585 [-1268, -7] | +1094 [+448, +1694] |
| Qwen3.8-27B (reasoning medium) | Claude Haiku 5.5 | -373 [-1365, +136] | -195 [-515, +66] | -268 [-992, +463] | -9 [-919, +1860] |
| gpt-oss-120b (reasoning medium) | LibCST rules | +50 [-207, +697] | -27 [-316, +535] | +80 [-258, +478] | +905 [-534, +1782] |
| gpt-oss-120b (reasoning medium) | Claude Haiku 5.5 | +29 [-207, +514] | +52 [-497, +454] | +317 [-148, +1810] | +284 [-392, +982] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | +83 [+58, +134] | +66 [+47, +94] | +8 [-11, +28] | -3 [-14, +12] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | -65 [-98, -40] | +48 [+38, +69] | -16 [-64, +137] | +470 [+213, +803] |

## Reading

- Pass-rate intervals that exclude 0: 1 of 40 (hierarchical), 1 of 40 (base tasks only).
- Naming and control flow (66 to 76 base tasks each): every 95% interval lies within ±14.6 percentage points with the base-task bootstrap (median width 10.6 points), and within ±26.3 with the hierarchical one (median width 17.8). Effects larger than that are unlikely for these properties.
- The hierarchical intervals are wider and uneven because the tasks come from only six repositories, most from django and sympy, and some repositories have a single task: a draw that repeats such a repository swings the mean. The proposal expected this ("with only eight repositories, precision remains limited").
- Decomposition and duplication have few base tasks (LibCST 7 and 4, Haiku 19 and 28): their intervals are wide and rule out little.

## Every interval

| Model | Kind | Direction group | Outcome | Base tasks | Repositories | Estimate | 95% (hierarchical) | 95% (base tasks only) |
|---|---|---|---|---|---|---|---|---|
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-naming | correct | 66 | 6 | +2.73 | [-8.00, +9.62] | [-3.64, +9.39] |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-naming | output_tokens | 66 | 6 | +122.6 | [+79.6, +169.3] | [+84.0, +167.9] |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-control-flow-extended | correct | 75 | 6 | -1.87 | [-15.48, +13.33] | [-8.53, +4.80] |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-control-flow-extended | output_tokens | 75 | 6 | +79.2 | [+44.6, +137.0] | [+51.0, +114.8] |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-decomposition | correct | 7 | 2 | +0.00 | [+0.00, +0.00] | [+0.00, +0.00] |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-decomposition | output_tokens | 7 | 2 | +12.3 | [+2.5, +19.6] | [+5.1, +19.8] |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-duplication | correct | 4 | 2 | +5.00 | [+0.00, +20.00] | [+0.00, +15.00] |
| Qwen3-Coder-30B-A3B (no thinking) | LibCST rules | repo-duplication | output_tokens | 4 | 2 | -19.6 | [-83.0, +5.3] | [-62.2, +6.4] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-naming | correct | 76 | 6 | -1.05 | [-4.37, +15.29] | [-4.74, +2.11] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-naming | output_tokens | 76 | 6 | -37.6 | [-112.7, +128.0] | [-105.3, +44.5] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-control-flow | correct | 72 | 6 | +1.94 | [-3.67, +24.87] | [-2.78, +7.22] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens | 72 | 6 | +26.7 | [-40.1, +74.7] | [-10.1, +53.7] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-decomposition | correct | 19 | 3 | +5.26 | [-2.00, +16.00] | [-1.05, +11.58] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens | 19 | 3 | -61.9 | [-296.8, +151.4] | [-306.6, +108.2] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-duplication | correct | 28 | 4 | +1.43 | [-11.20, +11.76] | [-5.71, +10.00] |
| Qwen3-Coder-30B-A3B (no thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens | 28 | 4 | +288.1 | [-58.3, +660.7] | [-42.4, +627.8] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-naming | correct | 66 | 6 | +0.91 | [-3.80, +8.89] | [-3.33, +5.15] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-naming | output_tokens | 66 | 6 | +864.8 | [+42.9, +1420.8] | [+392.9, +1466.2] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-control-flow-extended | correct | 75 | 6 | -4.00 | [-9.57, +4.71] | [-9.34, +0.81] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-control-flow-extended | output_tokens | 75 | 6 | +240.4 | [-683.2, +2784.1] | [-610.6, +1024.3] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-decomposition | correct | 7 | 2 | -5.71 | [-20.00, +0.00] | [-11.43, +0.00] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-decomposition | output_tokens | 7 | 2 | +253.2 | [-88.7, +804.6] | [-79.7, +615.4] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-duplication | correct | 4 | 2 | +0.00 | [-20.00, +13.33] | [-15.00, +15.00] |
| Qwen3.6-35B-A3B (thinking) | LibCST rules | repo-duplication | output_tokens | 4 | 2 | -514.0 | [-1362.3, +889.2] | [-1545.1, +517.1] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-naming | correct | 76 | 6 | +2.63 | [-1.54, +8.40] | [-1.58, +7.37] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-naming | output_tokens | 76 | 6 | -24.1 | [-999.0, +602.2] | [-606.6, +578.3] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-control-flow | correct | 72 | 6 | +3.06 | [-1.96, +12.37] | [-2.22, +8.61] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens | 72 | 6 | -214.7 | [-2591.9, +560.4] | [-898.3, +371.6] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-decomposition | correct | 19 | 3 | -1.05 | [-14.00, +6.43] | [-7.37, +6.32] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens | 19 | 3 | +1106.0 | [+98.7, +2565.7] | [+84.6, +2660.8] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-duplication | correct | 28 | 4 | -2.86 | [-16.00, +4.00] | [-8.57, +2.86] |
| Qwen3.6-35B-A3B (thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens | 28 | 4 | +447.6 | [-679.3, +3696.1] | [-314.0, +1468.9] |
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
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-naming | correct | 66 | 6 | -2.73 | [-20.00, +5.08] | [-8.79, +3.03] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-naming | output_tokens | 66 | 6 | +83.0 | [+58.4, +134.2] | [+61.0, +106.3] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-control-flow-extended | correct | 75 | 6 | +0.53 | [-10.00, +7.88] | [-5.33, +6.67] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-control-flow-extended | output_tokens | 75 | 6 | +65.5 | [+46.7, +93.9] | [+54.1, +77.9] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-decomposition | correct | 7 | 2 | -2.86 | [-15.00, +0.00] | [-8.57, +0.00] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-decomposition | output_tokens | 7 | 2 | +7.6 | [-10.9, +28.5] | [-12.2, +23.6] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-duplication | correct | 4 | 2 | +25.00 | [+3.33, +80.00] | [+0.00, +60.00] |
| Devstral-Small-2-24B (no thinking) | LibCST rules | repo-duplication | output_tokens | 4 | 2 | -2.8 | [-14.2, +12.2] | [-15.2, +12.2] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-naming | correct | 76 | 6 | +1.84 | [-4.00, +8.68] | [-2.11, +6.05] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-naming | output_tokens | 76 | 6 | -64.5 | [-98.5, -39.9] | [-84.7, -47.8] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-control-flow | correct | 72 | 6 | -0.83 | [-7.45, +14.67] | [-5.83, +4.44] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-control-flow | output_tokens | 72 | 6 | +48.3 | [+37.7, +68.8] | [+41.2, +55.7] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-decomposition | correct | 19 | 3 | -2.11 | [-21.67, +6.67] | [-10.53, +4.21] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-decomposition | output_tokens | 19 | 3 | -15.9 | [-64.3, +137.4] | [-64.5, +48.7] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-duplication | correct | 28 | 4 | -7.86 | [-17.04, +0.00] | [-16.43, -0.71] |
| Devstral-Small-2-24B (no thinking) | Claude Haiku 5.5 | llm-duplication | output_tokens | 28 | 4 | +470.1 | [+213.4, +802.9] | [+207.9, +821.0] |

Pass-rate rows are in percentage points; token rows in tokens per answer.
