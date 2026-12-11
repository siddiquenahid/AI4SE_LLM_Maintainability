# Rewrite effects per dataset, kind and direction (task-level record)

Built by `analyze_task_level.py` (this folder) from the task-level record (see README.md). All differences are rewrite (v1) - original (v0). Each value is a mean over originals: tasks of a cell that share an original are averaged first. 95% intervals: percentile bootstrap over originals (10,000). p: paired sign-flip over originals. p_holm: Holm within the model's family = cells with >= 12 originals x {pass, output, reasoning} (Qwen3-Coder, Devstral: pass, output). Cells with fewer originals: plain p only (descriptive). `**` = p_holm < 0.05. x-ratio = geometric mean of v1/v0 per original.

Headline measure: **reasoning tokens** for the reasoning models (output tokens also count code copied from the prompt), **pass rate** for Qwen3-Coder and Devstral (no thinking).

Direction: every new-pair kind and `study-degradation` make the code harder to maintain; `study-restructuring` (1 task) makes it easier; `upstream-refactoring` (SWE-Refactor) is the developers' own refactoring, direction not established.

## 1. Effect per cell

### Qwen3-Coder (Holm family: 22 tests)

| cell | orig. | pass % v0 -> v1 | diff pp [95% CI] | up/down | p | p_holm | output diff [CI] | p_holm | x-ratio output |
|---|---|---|---|---|---|---|---|---|---|
| swe-bench-verified / swe-libcst / repo-control-flow-extended | 75 | 35.2 -> 33.3 | -1.9 [-8.8, +5.1] | 9/9 | 0.656 | 1.000 | +79 [+52, +115] ** | 0.002 | x1.03 [1.01, 1.04] |
| swe-bench-verified / swe-libcst / repo-decomposition | 7 | 71.4 -> 71.4 | +0.0 [+0.0, +0.0] | 0/0 | 1.000 | - | +12 [+5, +20] | - | x1.00 [1.00, 1.01] |
| swe-bench-verified / swe-libcst / repo-duplication | 4 | 0.0 -> 5.0 | +5.0 [+0.0, +15.0] | 1/0 | 1.000 | - | -20 [-62, +6] | - | x0.99 [0.96, 1.00] |
| swe-bench-verified / swe-libcst / repo-naming | 66 | 31.5 -> 34.2 | +2.7 [-3.6, +9.4] | 8/7 | 0.481 | 1.000 | +123 [+84, +169] ** | 0.002 | x1.04 [1.03, 1.06] |
| swe-bench-verified / swe-llm-haiku / llm-control-flow | 72 | 31.7 -> 33.6 | +1.9 [-2.8, +6.9] | 8/6 | 0.526 | 1.000 | +27 [-10, +54] | 1.000 | x1.00 [0.98, 1.02] |
| swe-bench-verified / swe-llm-haiku / llm-decomposition | 19 | 26.3 -> 31.6 | +5.3 [-1.1, +11.6] | 4/1 | 0.250 | 1.000 | -62 [-307, +106] | 1.000 | x0.91 [0.71, 1.05] |
| swe-bench-verified / swe-llm-haiku / llm-duplication | 28 | 27.1 -> 28.6 | +1.4 [-5.7, +10.0] | 4/4 | 0.875 | 1.000 | +288 [-38, +635] | 1.000 | x1.09 [1.00, 1.18] |
| swe-bench-verified / swe-llm-haiku / llm-naming | 76 | 35.5 -> 34.5 | -1.1 [-4.5, +2.1] | 4/6 | 0.670 | 1.000 | -38 [-104, +45] | 1.000 | x0.98 [0.95, 1.00] |
| swe-bench-verified / repo-libcst / repo-control-flow | 12 | 38.3 -> 40.0 | +1.7 [-6.7, +10.0] | 2/2 | 1.000 | 1.000 | +26 [+4, +52] | 0.891 | x1.01 [1.00, 1.03] |
| swe-bench-verified / repo-libcst / repo-decomposition | 2 | 50.0 -> 50.0 | +0.0 [+0.0, +0.0] | 0/0 | 1.000 | - | -2 [-16, +13] | - | x1.00 [0.99, 1.00] |
| swe-bench-verified / repo-libcst / repo-duplication | 3 | 0.0 -> 6.7 | +6.7 [+0.0, +20.0] | 1/0 | 1.000 | - | +1 [-7, +8] | - | x1.00 [1.00, 1.00] |
| swe-bench-verified / repo-libcst / repo-naming | 10 | 38.0 -> 36.0 | -2.0 [-8.0, +4.0] | 1/2 | 1.000 | - | +78 [+24, +134] | - | x1.03 [1.00, 1.05] |
| featbench-verified / repo-libcst / repo-control-flow | 8 | 42.5 -> 37.5 | -5.0 [-15.0, +0.0] | 0/1 | 1.000 | - | +367 [-52, +1,139] | - | x1.18 [0.99, 1.64] |
| featbench-verified / repo-libcst / repo-naming | 8 | 42.5 -> 37.5 | -5.0 [-15.0, +0.0] | 0/1 | 1.000 | - | +414 [+16, +1,171] | - | x1.20 [1.01, 1.66] |
| canitedit / old / study-degradation | 32 | 33.1 -> 32.8 | -0.3 [-6.9, +6.2] | 2/2 | 1.000 | 1.000 | +6 [-12, +23] | 1.000 | x0.98 [0.90, 1.05] |
| canitedit / old / study-restructuring | 1 | 0.0 -> 0.0 | +0.0 - | 0/0 | 1.000 | - | -31 - | - | x0.86 |
| humanevalfix-python / old / study-degradation | 28 | 72.9 -> 58.6 | -14.3 [-27.9, -2.9] | 2/7 | 0.047 | 0.891 | +35 [+7, +70] | 0.498 | x1.18 [1.04, 1.37] |
| mbpp-plus / old / study-degradation | 16 | 12.5 -> 11.9 | -0.6 [-1.9, +0.0] | 0/1 | 1.000 | 1.000 | -19 [-52, -0] | 1.000 | x0.95 [0.87, 1.00] |
| swe-refactor / old / upstream-refactoring | 32 | 0.6 -> 1.9 | +1.2 [+0.0, +3.8] | 1/0 | 1.000 | 1.000 | -46 [-160, +23] | 1.000 | x0.94 [0.81, 1.05] |

### Qwen3.6 (Holm family: 33 tests)

| cell | orig. | reasoning v0 -> v1 | diff [95% CI] | x-ratio [CI] | up/down | p | p_holm | pass diff pp [CI] | p_holm | output diff | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| swe-bench-verified / swe-libcst / repo-control-flow-extended | 75 | 5,255 -> 5,398 | +143 [-767, +1,005] | x1.04 [0.95, 1.15] | 43/32 | 0.769 | 1.000 | -4.0 [-9.3, +1.1] | 1.000 | +240 | 1.000 |
| swe-bench-verified / swe-libcst / repo-decomposition | 7 | 3,922 -> 4,152 | +230 [-97, +571] | x1.04 [0.93, 1.15] | 4/3 | 0.281 | - | -5.7 [-11.4, +0.0] | - | +253 | - |
| swe-bench-verified / swe-libcst / repo-duplication | 4 | 4,954 -> 4,437 | -516 [-1,540, +507] | x0.95 [0.79, 1.15] | 2/2 | 0.625 | - | +0.0 [-15.0, +15.0] | - | -514 | - |
| swe-bench-verified / swe-libcst / repo-naming | 66 | 4,632 -> 5,407 | +775 [+261, +1,393] ** | x1.11 [1.04, 1.18] | 40/26 | 0.001 | 0.045 | +0.9 [-3.3, +5.2] | 1.000 | +865 ** | 0.003 |
| swe-bench-verified / swe-llm-haiku / llm-control-flow | 72 | 5,272 -> 4,980 | -292 [-1,050, +339] | x1.00 [0.90, 1.09] | 40/32 | 0.422 | 1.000 | +3.1 [-2.2, +8.6] | 1.000 | -215 | 1.000 |
| swe-bench-verified / swe-llm-haiku / llm-decomposition | 19 | 4,460 -> 5,604 | +1,144 [+113, +2,722] | x1.18 [1.01, 1.41] | 15/4 | 0.047 | 1.000 | -1.1 [-7.4, +6.3] | 1.000 | +1,106 | 1.000 |
| swe-bench-verified / swe-llm-haiku / llm-duplication | 28 | 4,751 -> 4,861 | +109 [-621, +1,159] | x0.97 [0.86, 1.10] | 14/14 | 0.911 | 1.000 | -2.9 [-8.6, +2.9] | 1.000 | +448 | 1.000 |
| swe-bench-verified / swe-llm-haiku / llm-naming | 76 | 5,032 -> 5,048 | +16 [-590, +649] | x1.01 [0.94, 1.09] | 46/30 | 0.962 | 1.000 | +2.6 [-1.6, +7.4] | 1.000 | -24 | 1.000 |
| swe-bench-verified / repo-libcst / repo-control-flow | 12 | 7,759 -> 7,133 | -626 [-3,013, +964] | x1.04 [0.87, 1.27] | 5/7 | 0.842 | 1.000 | +1.7 [-13.3, +15.0] | 1.000 | -467 | 1.000 |
| swe-bench-verified / repo-libcst / repo-decomposition | 2 | 7,390 -> 7,746 | +357 [-1,307, +2,021] | x1.05 [0.84, 1.31] | 1/1 | 1.000 | - | +10.0 [+0.0, +20.0] | - | +340 | - |
| swe-bench-verified / repo-libcst / repo-duplication | 3 | 4,592 -> 4,682 | +90 [-942, +1,355] | x0.96 [0.80, 1.20] | 1/2 | 1.000 | - | +0.0 [-20.0, +20.0] | - | +100 | - |
| swe-bench-verified / repo-libcst / repo-naming | 10 | 10,384 -> 7,243 | -3,142 [-10,171, +763] | x0.95 [0.74, 1.16] | 6/4 | 0.729 | - | +12.0 [-2.0, +30.0] | - | -2,636 | - |
| featbench-verified / repo-libcst / repo-control-flow | 8 | 5,460 -> 5,794 | +333 [-126, +834] | x1.07 [0.98, 1.20] | 5/3 | 0.258 | - | +0.0 [-12.5, +15.0] | - | +363 | - |
| featbench-verified / repo-libcst / repo-naming | 8 | 5,465 -> 5,382 | -83 [-555, +367] | x0.98 [0.89, 1.07] | 4/4 | 0.750 | - | +15.0 [+2.5, +25.0] | - | -57 | - |
| canitedit / old / study-degradation | 32 | 6,644 -> 7,834 | +1,190 [-309, +3,120] | x1.14 [1.02, 1.29] | 21/11 | 0.220 | 1.000 | +2.2 [-4.4, +9.4] | 1.000 | +1,200 | 1.000 |
| canitedit / old / study-restructuring | 1 | 18,128 -> 29,735 | +11,607 - | x1.64 | 1/0 | 1.000 | - | +0.0 - | - | +11,580 | - |
| humanevalfix-python / old / study-degradation | 28 | 2,856 -> 3,131 | +275 [+75, +470] | x1.17 [1.07, 1.30] | 21/7 | 0.011 | 0.321 | +0.0 [-2.1, +2.1] | 1.000 | +285 | 0.270 |
| mbpp-plus / old / study-degradation | 16 | 8,180 -> 7,546 | -635 [-2,713, +601] | x0.99 [0.87, 1.08] | 8/8 | 0.931 | 1.000 | -3.8 [-16.2, +7.5] | 1.000 | -637 | 1.000 |
| swe-refactor / old / upstream-refactoring | 32 | 8,289 -> 8,386 | +97 [-1,336, +1,900] | x1.00 [0.91, 1.12] | 16/16 | 0.849 | 1.000 | -1.9 [-13.1, +9.1] | 1.000 | +105 | 1.000 |

### Qwen3.8-med (Holm family: 33 tests)

| cell | orig. | reasoning v0 -> v1 | diff [95% CI] | x-ratio [CI] | up/down | p | p_holm | pass diff pp [CI] | p_holm | output diff | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| swe-bench-verified / swe-libcst / repo-control-flow-extended | 75 | 2,253 -> 2,135 | -118 [-473, +214] | x1.01 [0.91, 1.12] | 36/39 | 0.518 | 1.000 | +1.8 [-2.7, +5.8] | 1.000 | -19 | 1.000 |
| swe-bench-verified / swe-libcst / repo-decomposition | 7 | 2,302 -> 1,719 | -583 [-1,292, -37] | x0.87 [0.74, 1.05] | 2/5 | 0.172 | - | +0.0 [+0.0, +0.0] | - | -585 | - |
| swe-bench-verified / swe-libcst / repo-duplication | 4 | 3,677 -> 4,748 | +1,071 [+239, +1,903] | x1.28 [1.10, 1.59] | 4/0 | 0.125 | - | -8.3 [-25.0, +0.0] | - | +1,094 | - |
| swe-bench-verified / swe-libcst / repo-naming | 66 | 2,446 -> 2,516 | +70 [-279, +380] | x1.09 [0.99, 1.19] | 38/28 | 0.686 | 1.000 | -2.5 [-8.6, +3.5] | 1.000 | +165 | 1.000 |
| swe-bench-verified / swe-llm-haiku / llm-control-flow | 72 | 2,343 -> 2,073 | -270 [-535, -39] | x0.96 [0.87, 1.06] | 34/38 | 0.034 | 0.977 | -0.9 [-5.1, +3.2] | 1.000 | -195 | 1.000 |
| swe-bench-verified / swe-llm-haiku / llm-decomposition | 19 | 2,720 -> 2,472 | -248 [-1,052, +537] | x1.04 [0.82, 1.34] | 9/10 | 0.575 | 1.000 | +0.0 [-8.8, +7.0] | 1.000 | -268 | 1.000 |
| swe-bench-verified / swe-llm-haiku / llm-duplication | 28 | 2,408 -> 2,032 | -377 [-1,313, +422] | x1.03 [0.85, 1.25] | 15/13 | 0.422 | 1.000 | -1.2 [-8.3, +4.8] | 1.000 | -9 | 1.000 |
| swe-bench-verified / swe-llm-haiku / llm-naming | 76 | 2,591 -> 2,242 | -349 [-855, +123] | x1.01 [0.92, 1.12] | 37/39 | 0.177 | 1.000 | +0.9 [-3.9, +5.7] | 1.000 | -373 | 1.000 |
| swe-bench-verified / repo-libcst / repo-control-flow | 12 | 2,475 -> 2,113 | -362 [-1,288, +281] | x1.08 [0.86, 1.38] | 6/6 | 0.579 | 1.000 | -2.8 [-8.3, +0.0] | 1.000 | -264 | 1.000 |
| swe-bench-verified / repo-libcst / repo-decomposition | 2 | 9,997 -> 7,774 | -2,223 [-4,765, +320] | x0.67 [0.43, 1.03] | 1/1 | 1.000 | - | -33.3 [-33.3, -33.3] | - | -2,156 | - |
| swe-bench-verified / repo-libcst / repo-duplication | 3 | 4,919 -> 2,775 | -2,144 [-6,542, +64] | x0.83 [0.46, 1.21] | 2/1 | 1.000 | - | -22.2 [-66.7, +0.0] | - | -2,177 | - |
| swe-bench-verified / repo-libcst / repo-naming | 10 | 2,833 -> 2,454 | -379 [-1,435, +359] | x0.94 [0.73, 1.19] | 5/5 | 0.613 | - | +0.0 [-20.0, +16.7] | - | -288 | - |
| featbench-verified / repo-libcst / repo-control-flow | 8 | 1,635 -> 2,107 | +472 [-239, +1,491] | x1.16 [0.84, 1.76] | 4/4 | 0.461 | - | -12.5 [-29.2, +0.0] | - | +494 | - |
| featbench-verified / repo-libcst / repo-naming | 8 | 1,618 -> 1,475 | -143 [-665, +207] | x0.96 [0.75, 1.19] | 5/3 | 0.844 | - | +4.2 [+0.0, +12.5] | - | -97 | - |
| canitedit / old / study-degradation | 32 | 3,254 -> 3,106 | -148 [-934, +393] | x1.12 [1.00, 1.25] | 21/11 | 0.862 | 1.000 | +0.0 [-7.3, +7.3] | 1.000 | -123 | 1.000 |
| canitedit / old / study-restructuring | 1 | 16,479 -> 16,586 | +107 - | x1.01 | 1/0 | 1.000 | - | +0.0 - | - | +107 | - |
| humanevalfix-python / old / study-degradation | 28 | 737 -> 1,054 | +317 [+126, +531] | x1.44 [1.22, 1.72] | 22/6 | 0.003 | 0.086 | +1.2 [+0.0, +3.6] | 1.000 | +327 | 0.079 |
| mbpp-plus / old / study-degradation | 16 | 6,355 -> 7,336 | +981 [+194, +2,038] | x1.12 [1.07, 1.18] | 14/2 | 0.009 | 0.266 | -4.2 [-12.5, +4.2] | 1.000 | +979 | 0.248 |
| swe-refactor / old / upstream-refactoring | 32 | 4,022 -> 4,194 | +172 [-12, +357] | x1.05 [1.00, 1.11] | 20/12 | 0.081 | 1.000 | +5.2 [-2.6, +13.0] | 1.000 | +173 | 1.000 |

### gpt-oss-med (Holm family: 33 tests)

| cell | orig. | reasoning v0 -> v1 | diff [95% CI] | x-ratio [CI] | up/down | p | p_holm | pass diff pp [CI] | p_holm | output diff | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| swe-bench-verified / swe-libcst / repo-control-flow-extended | 75 | 728 -> 700 | -29 [-97, +32] | x1.02 [0.94, 1.11] | 39/36 | 0.404 | 1.000 | -4.0 [-12.0, +4.0] | 1.000 | -27 | 1.000 |
| swe-bench-verified / swe-libcst / repo-decomposition | 7 | 451 -> 562 | +111 [-7, +263] | x1.21 [1.00, 1.48] | 5/2 | 0.156 | - | -4.8 [-14.3, +0.0] | - | +80 | - |
| swe-bench-verified / swe-libcst / repo-duplication | 4 | 742 -> 800 | +58 [-88, +205] | x1.06 [0.88, 1.27] | 2/2 | 0.500 | - | +8.3 [-50.0, +66.7] | - | +905 | - |
| swe-bench-verified / swe-libcst / repo-naming | 66 | 754 -> 778 | +24 [-37, +89] | x0.99 [0.93, 1.06] | 30/36 | 0.467 | 1.000 | +6.1 [-2.5, +14.6] | 1.000 | +50 | 1.000 |
| swe-bench-verified / swe-llm-haiku / llm-control-flow | 72 | 711 -> 748 | +37 [-43, +118] | x1.05 [0.97, 1.13] | 43/29 | 0.394 | 1.000 | -3.7 [-10.6, +3.2] | 1.000 | +52 | 1.000 |
| swe-bench-verified / swe-llm-haiku / llm-decomposition | 19 | 810 -> 764 | -46 [-148, +35] | x0.91 [0.80, 1.02] | 8/11 | 0.395 | 1.000 | +8.8 [-3.5, +21.1] | 1.000 | +317 | 1.000 |
| swe-bench-verified / swe-llm-haiku / llm-duplication | 28 | 596 -> 619 | +23 [-35, +82] | x1.07 [0.95, 1.19] | 15/13 | 0.449 | 1.000 | -4.8 [-16.7, +4.8] | 1.000 | +284 | 1.000 |
| swe-bench-verified / swe-llm-haiku / llm-naming | 76 | 670 -> 782 | +112 [+46, +181] ** | x1.11 [1.03, 1.20] | 47/29 | 0.001 | 0.049 | +3.1 [-2.6, +8.8] | 1.000 | +29 | 1.000 |
| swe-bench-verified / repo-libcst / repo-control-flow | 12 | 889 -> 955 | +66 [-3, +141] | x1.07 [0.97, 1.16] | 8/4 | 0.120 | 1.000 | -2.8 [-13.9, +8.3] | 1.000 | +459 | 1.000 |
| swe-bench-verified / repo-libcst / repo-decomposition | 2 | 851 -> 1,028 | +177 [+100, +253] | x1.29 [1.08, 1.53] | 2/0 | 0.500 | - | +33.3 [+0.0, +66.7] | - | +762 | - |
| swe-bench-verified / repo-libcst / repo-duplication | 3 | 954 -> 712 | -242 [-544, -3] | x0.78 [0.60, 0.99] | 0/3 | 0.250 | - | -11.1 [-33.3, +0.0] | - | -553 | - |
| swe-bench-verified / repo-libcst / repo-naming | 10 | 1,036 -> 1,189 | +153 [-59, +397] | x1.15 [0.98, 1.36] | 6/4 | 0.260 | - | -10.0 [-33.3, +10.0] | - | -170 | - |
| featbench-verified / repo-libcst / repo-control-flow | 8 | 557 -> 531 | -26 [-174, +79] | x0.96 [0.76, 1.15] | 5/3 | 0.891 | - | +16.7 [+4.2, +33.3] | - | -4 | - |
| featbench-verified / repo-libcst / repo-naming | 8 | 655 -> 527 | -128 [-254, -7] | x0.83 [0.70, 0.99] | 3/5 | 0.117 | - | +8.3 [+0.0, +20.8] | - | -124 | - |
| canitedit / old / study-degradation | 32 | 1,835 -> 1,851 | +16 [-219, +173] | x1.09 [1.01, 1.17] | 19/13 | 0.964 | 1.000 | +0.5 [-4.7, +5.7] | 1.000 | +39 | 1.000 |
| canitedit / old / study-restructuring | 1 | 19,753 -> 18,440 | -1,313 - | x0.93 | 0/1 | 1.000 | - | +0.0 - | - | -1,313 | - |
| humanevalfix-python / old / study-degradation | 28 | 320 -> 344 | +25 [-11, +65] | x1.04 [0.94, 1.16] | 16/12 | 0.242 | 1.000 | -1.2 [-4.8, +2.4] | 1.000 | +37 | 1.000 |
| mbpp-plus / old / study-degradation | 16 | 3,223 -> 3,494 | +270 [+1, +554] | x1.12 [1.05, 1.20] | 13/3 | 0.068 | 1.000 | -2.1 [-8.3, +4.2] | 1.000 | +268 | 1.000 |
| swe-refactor / old / upstream-refactoring | 32 | 3,139 -> 3,213 | +74 [-67, +190] | x1.04 [1.01, 1.08] | 23/9 | 0.288 | 1.000 | -2.6 [-9.4, +5.2] | 1.000 | +73 | 1.000 |

### Devstral (Holm family: 22 tests)

| cell | orig. | pass % v0 -> v1 | diff pp [95% CI] | up/down | p | p_holm | output diff [CI] | p_holm | x-ratio output |
|---|---|---|---|---|---|---|---|---|---|
| swe-bench-verified / swe-libcst / repo-control-flow-extended | 75 | 42.1 -> 42.7 | +0.5 [-5.1, +6.4] | 6/8 | 0.932 | 1.000 | +66 [+54, +78] ** | 0.002 | x1.02 [1.02, 1.03] |
| swe-bench-verified / swe-libcst / repo-decomposition | 7 | 80.0 -> 77.1 | -2.9 [-8.6, +0.0] | 0/1 | 1.000 | - | +8 [-12, +24] | - | x1.00 [0.99, 1.01] |
| swe-bench-verified / swe-libcst / repo-duplication | 4 | 35.0 -> 60.0 | +25.0 [+0.0, +60.0] | 2/0 | 0.500 | - | -3 [-15, +12] | - | x1.00 [0.99, 1.00] |
| swe-bench-verified / swe-libcst / repo-naming | 66 | 41.5 -> 38.8 | -2.7 [-8.8, +3.3] | 4/8 | 0.441 | 1.000 | +83 [+61, +106] ** | 0.002 | x1.02 [1.02, 1.03] |
| swe-bench-verified / swe-llm-haiku / llm-control-flow | 72 | 40.0 -> 39.2 | -0.8 [-5.8, +4.4] | 4/7 | 0.845 | 1.000 | +48 [+41, +56] ** | 0.002 | x1.02 [1.01, 1.02] |
| swe-bench-verified / swe-llm-haiku / llm-decomposition | 19 | 36.8 -> 34.7 | -2.1 [-9.5, +4.2] | 2/2 | 0.875 | 1.000 | -16 [-65, +50] | 1.000 | x1.00 [0.98, 1.03] |
| swe-bench-verified / swe-llm-haiku / llm-duplication | 28 | 38.6 -> 30.7 | -7.9 [-16.4, -0.7] | 1/5 | 0.125 | 1.000 | +470 [+206, +826] ** | 0.002 | x1.14 [1.06, 1.24] |
| swe-bench-verified / swe-llm-haiku / llm-naming | 76 | 42.1 -> 43.9 | +1.8 [-2.1, +6.3] | 5/3 | 0.477 | 1.000 | -65 [-86, -48] ** | 0.002 | x0.98 [0.97, 0.98] |
| swe-bench-verified / repo-libcst / repo-control-flow | 12 | 30.0 -> 38.3 | +8.3 [-10.0, +28.3] | 3/1 | 0.625 | 1.000 | +54 [+23, +97] ** | 0.050 | x1.01 [1.01, 1.02] |
| swe-bench-verified / repo-libcst / repo-decomposition | 2 | 30.0 -> 20.0 | -10.0 [-20.0, +0.0] | 0/1 | 1.000 | - | -7 [-42, +28] | - | x0.99 [0.98, 1.01] |
| swe-bench-verified / repo-libcst / repo-duplication | 3 | 6.7 -> 26.7 | +20.0 [-20.0, +80.0] | 1/1 | 1.000 | - | -7 [-13, +3] | - | x1.00 [0.99, 1.00] |
| swe-bench-verified / repo-libcst / repo-naming | 10 | 22.0 -> 20.0 | -2.0 [-18.0, +12.0] | 1/1 | 1.000 | - | +68 [+36, +102] | - | x1.02 [1.01, 1.04] |
| featbench-verified / repo-libcst / repo-control-flow | 8 | 57.5 -> 55.0 | -2.5 [-15.0, +7.5] | 1/1 | 1.000 | - | +16 [+1, +36] | - | x1.01 [1.00, 1.03] |
| featbench-verified / repo-libcst / repo-naming | 8 | 60.0 -> 57.5 | -2.5 [-7.5, +0.0] | 0/1 | 1.000 | - | +36 [+11, +64] | - | x1.02 [1.00, 1.03] |
| canitedit / old / study-degradation | 32 | 36.2 -> 35.6 | -0.6 [-1.9, +0.0] | 0/1 | 1.000 | 1.000 | +116 [+6, +322] | 0.219 | x1.11 [1.02, 1.30] |
| canitedit / old / study-restructuring | 1 | 0.0 -> 0.0 | +0.0 - | 0/0 | 1.000 | - | +0 - | - | x1.00 |
| humanevalfix-python / old / study-degradation | 28 | 88.6 -> 85.0 | -3.6 [-10.0, +0.0] | 0/2 | 0.500 | 1.000 | +10 [-2, +26] | 1.000 | x1.04 [0.97, 1.11] |
| mbpp-plus / old / study-degradation | 16 | 1.2 -> 0.0 | -1.2 [-3.8, +0.0] | 0/1 | 1.000 | 1.000 | +47 [+1, +101] | 1.000 | x1.10 [1.00, 1.23] |
| swe-refactor / old / upstream-refactoring | 32 | 5.9 -> 4.1 | -1.9 [-7.2, +2.2] | 2/2 | 0.625 | 1.000 | +6 [-12, +26] | 1.000 | x1.00 [0.95, 1.05] |

### Token differences, descriptive (mean over originals; intervals in summary.json / cells.csv)

| cell | model | input | output | output w/o cut | total | answer | reasoning | reasoning w/o cut |
|---|---|---|---|---|---|---|---|---|
| swe-bench-verified / swe-libcst / repo-control-flow-extended | Qwen3-Coder | +63 | +79 | +79 | +142 | +79 | - | - |
|  | Qwen3.6 | +77 | +240 | +213 | +317 | +97 | +143 | +135 |
|  | Qwen3.8-med | +77 | -19 | -19 | +58 | +99 | -118 | -118 |
|  | gpt-oss-med | +63 | -27 | -27 | +35 | +1 | -29 | -29 |
|  | Devstral | +63 | +66 | +66 | +128 | +66 | - | - |
| swe-bench-verified / swe-libcst / repo-decomposition | Qwen3-Coder | +10 | +12 | +12 | +22 | +12 | - | - |
|  | Qwen3.6 | +11 | +253 | +253 | +265 | +23 | +230 | +230 |
|  | Qwen3.8-med | +11 | -585 | -585 | -574 | -2 | -583 | -583 |
|  | gpt-oss-med | +10 | +80 | +80 | +90 | -31 | +111 | +111 |
|  | Devstral | +11 | +8 | +8 | +18 | +8 | - | - |
| swe-bench-verified / swe-libcst / repo-duplication | Qwen3-Coder | +5 | -20 | -20 | -15 | -20 | - | - |
|  | Qwen3.6 | +3 | -514 | -514 | -511 | +2 | -516 | -516 |
|  | Qwen3.8-med | +3 | +1,094 | +1,094 | +1,097 | +23 | +1,071 | +1,071 |
|  | gpt-oss-med | +4 | +905 | +905 | +909 | +846 | +58 | +58 |
|  | Devstral | +8 | -3 | -3 | +5 | -3 | - | - |
| swe-bench-verified / swe-libcst / repo-naming | Qwen3-Coder | +103 | +123 | +123 | +225 | +123 | - | - |
|  | Qwen3.6 | +103 | +865 | +376 | +967 | +89 | +775 | +253 |
|  | Qwen3.8-med | +103 | +165 | +165 | +267 | +94 | +70 | +70 |
|  | gpt-oss-med | +40 | +50 | +50 | +89 | +26 | +24 | +24 |
|  | Devstral | +92 | +83 | +83 | +175 | +83 | - | - |
| swe-bench-verified / swe-llm-haiku / llm-control-flow | Qwen3-Coder | +45 | +27 | +27 | +72 | +27 | - | - |
|  | Qwen3.6 | +59 | -215 | +101 | -156 | +77 | -292 | +32 |
|  | Qwen3.8-med | +59 | -195 | -195 | -136 | +75 | -270 | -270 |
|  | gpt-oss-med | +45 | +52 | +52 | +98 | +16 | +37 | +37 |
|  | Devstral | +46 | +48 | +48 | +94 | +48 | - | - |
| swe-bench-verified / swe-llm-haiku / llm-decomposition | Qwen3-Coder | -8 | -62 | -62 | -70 | -62 | - | - |
|  | Qwen3.6 | -9 | +1,106 | +516 | +1,097 | -38 | +1,144 | +524 |
|  | Qwen3.8-med | -9 | -268 | -268 | -276 | -20 | -248 | -248 |
|  | gpt-oss-med | -8 | +317 | +317 | +309 | +363 | -46 | -46 |
|  | Devstral | -9 | -16 | -16 | -25 | -16 | - | - |
| swe-bench-verified / swe-llm-haiku / llm-duplication | Qwen3-Coder | +343 | +288 | +386 | +631 | +288 | - | - |
|  | Qwen3.6 | +374 | +448 | +42 | +821 | +338 | +109 | -329 |
|  | Qwen3.8-med | +374 | -9 | -9 | +364 | +368 | -377 | -377 |
|  | gpt-oss-med | +343 | +284 | +284 | +627 | +260 | +23 | +23 |
|  | Devstral | +373 | +470 | +373 | +844 | +470 | - | - |
| swe-bench-verified / swe-llm-haiku / llm-naming | Qwen3-Coder | -50 | -38 | -67 | -87 | -38 | - | - |
|  | Qwen3.6 | -50 | -24 | +121 | -74 | -40 | +16 | +180 |
|  | Qwen3.8-med | -50 | -373 | -373 | -423 | -23 | -349 | -349 |
|  | gpt-oss-med | -50 | +29 | +29 | -21 | -83 | +112 | +112 |
|  | Devstral | -57 | -65 | -65 | -122 | -65 | - | - |
| swe-bench-verified / repo-libcst / repo-control-flow | Qwen3-Coder | +30 | +26 | +26 | +56 | +26 | - | - |
|  | Qwen3.6 | +41 | -467 | +269 | -426 | +160 | -626 | +230 |
|  | Qwen3.8-med | +41 | -264 | -264 | -223 | +98 | -362 | -362 |
|  | gpt-oss-med | +30 | +459 | +459 | +489 | +394 | +66 | +66 |
|  | Devstral | +30 | +54 | +54 | +84 | +54 | - | - |
| swe-bench-verified / repo-libcst / repo-decomposition | Qwen3-Coder | +5 | -2 | -2 | +3 | -2 | - | - |
|  | Qwen3.6 | +5 | +340 | +340 | +345 | -16 | +357 | +357 |
|  | Qwen3.8-med | +5 | -2,156 | -2,156 | -2,151 | +67 | -2,223 | -2,223 |
|  | gpt-oss-med | +5 | +762 | +761 | +766 | +585 | +177 | +177 |
|  | Devstral | +6 | -7 | -7 | -0 | -7 | - | - |
| swe-bench-verified / repo-libcst / repo-duplication | Qwen3-Coder | +0 | +1 | +1 | +1 | +1 | - | - |
|  | Qwen3.6 | -2 | +100 | +100 | +98 | +11 | +90 | +90 |
|  | Qwen3.8-med | -2 | -2,177 | -2,177 | -2,179 | -33 | -2,144 | -2,144 |
|  | gpt-oss-med | +0 | -553 | -553 | -553 | -311 | -242 | -242 |
|  | Devstral | +3 | -7 | -7 | -4 | -7 | - | - |
| swe-bench-verified / repo-libcst / repo-naming | Qwen3-Coder | +76 | +78 | +78 | +154 | +78 | - | - |
|  | Qwen3.6 | +76 | -2,636 | +462 | -2,560 | +505 | -3,142 | +391 |
|  | Qwen3.8-med | +76 | -288 | -288 | -211 | +91 | -379 | -379 |
|  | gpt-oss-med | +32 | -170 | -170 | -137 | -323 | +153 | +153 |
|  | Devstral | +72 | +68 | +68 | +140 | +68 | - | - |
| featbench-verified / repo-libcst / repo-control-flow | Qwen3-Coder | +17 | +367 | -16 | +384 | +367 | - | - |
|  | Qwen3.6 | +23 | +363 | +363 | +386 | +30 | +333 | +333 |
|  | Qwen3.8-med | +23 | +494 | +494 | +516 | +21 | +472 | +472 |
|  | gpt-oss-med | +17 | -4 | -4 | +13 | +22 | -26 | -26 |
|  | Devstral | +20 | +16 | +16 | +36 | +16 | - | - |
| featbench-verified / repo-libcst / repo-naming | Qwen3-Coder | +38 | +414 | +31 | +451 | +414 | - | - |
|  | Qwen3.6 | +38 | -57 | -57 | -19 | +26 | -83 | -83 |
|  | Qwen3.8-med | +38 | -97 | -97 | -60 | +46 | -143 | -143 |
|  | gpt-oss-med | +15 | -124 | -124 | -109 | +3 | -128 | -128 |
|  | Devstral | +33 | +36 | +36 | +69 | +36 | - | - |
| canitedit / old / study-degradation | Qwen3-Coder | +47 | +6 | +6 | +53 | +6 | - | - |
|  | Qwen3.6 | +49 | +1,200 | +371 | +1,249 | +10 | +1,190 | +357 |
|  | Qwen3.8-med | +49 | -123 | -123 | -74 | +25 | -148 | -148 |
|  | gpt-oss-med | +29 | +39 | +39 | +68 | +24 | +16 | +16 |
|  | Devstral | +48 | +116 | +16 | +164 | +116 | - | - |
| canitedit / old / study-restructuring | Qwen3-Coder | -30 | -31 | -31 | -61 | -31 | - | - |
|  | Qwen3.6 | -38 | +11,580 | +2,682 | +11,542 | -27 | +11,607 | +2,656 |
|  | Qwen3.8-med | -38 | +107 | +107 | +69 | -0 | +107 | +107 |
|  | gpt-oss-med | -30 | -1,313 | -1,313 | -1,343 | +0 | -1,313 | -1,313 |
|  | Devstral | -32 | +0 | +0 | -32 | +0 | - | - |
| humanevalfix-python / old / study-degradation | Qwen3-Coder | +25 | +35 | +35 | +60 | +35 | - | - |
|  | Qwen3.6 | +27 | +285 | +285 | +313 | +10 | +275 | +275 |
|  | Qwen3.8-med | +27 | +327 | +327 | +355 | +10 | +317 | +317 |
|  | gpt-oss-med | +23 | +37 | +37 | +60 | +12 | +25 | +25 |
|  | Devstral | +25 | +10 | +10 | +35 | +10 | - | - |
| mbpp-plus / old / study-degradation | Qwen3-Coder | +4 | -19 | -19 | -15 | -19 | - | - |
|  | Qwen3.6 | +7 | -637 | -30 | -630 | -2 | -635 | -27 |
|  | Qwen3.8-med | +7 | +979 | +603 | +986 | -2 | +981 | +583 |
|  | gpt-oss-med | +4 | +268 | +268 | +272 | -2 | +270 | +270 |
|  | Devstral | +0 | +47 | +47 | +47 | +47 | - | - |
| swe-refactor / old / upstream-refactoring | Qwen3-Coder | +60 | -46 | +5 | +14 | -46 | - | - |
|  | Qwen3.6 | +66 | +105 | +70 | +170 | +8 | +97 | +61 |
|  | Qwen3.8-med | +66 | +173 | +173 | +239 | +1 | +172 | +172 |
|  | gpt-oss-med | +60 | +73 | +73 | +133 | -1 | +74 | +74 |
|  | Devstral | +64 | +6 | +6 | +69 | +6 | - | - |

## 2. Pooled views (harder-to-maintain rewrites only; descriptive)

| scope | model | orig. | pass diff pp [CI] | reasoning diff [CI] | reasoning x-ratio | output diff [CI] | total diff |
|---|---|---|---|---|---|---|---|
| LibCST, all datasets | Qwen3-Coder | 88 | -0.4 [-4.9, +3.9] | - | - | +116 [+63, +199] | +185 |
|  | Qwen3.6 | 88 | -0.5 [-3.6, +2.4] | +362 [-289, +999] | x1.07 [1.01, 1.15] | +449 [-156, +1,064] | +525 |
|  | Qwen3.8-med | 88 | -0.9 [-4.6, +2.7] | -14 [-283, +249] | x1.05 [0.98, 1.14] | +71 [-191, +326] | +147 |
|  | gpt-oss-med | 88 | +1.2 [-4.3, +7.0] | -17 [-69, +29] | x1.00 [0.94, 1.07] | +2 [-175, +169] | +47 |
|  | Devstral | 88 | -1.2 [-5.4, +2.7] | - | - | +64 [+53, +76] | +129 |
| LibCST, swe-bench-verified | Qwen3-Coder | 80 | +0.0 [-5.0, +4.8] | - | - | +88 [+63, +118] | +161 |
|  | Qwen3.6 | 80 | -1.3 [-4.7, +1.8] | +386 [-319, +1,098] | x1.08 [1.00, 1.16] | +478 [-188, +1,156] | +559 |
|  | Qwen3.8-med | 80 | -0.6 [-4.6, +3.3] | -32 [-319, +250] | x1.05 [0.97, 1.14] | +58 [-225, +338] | +138 |
|  | gpt-oss-med | 80 | +0.1 [-6.2, +6.2] | -11 [-66, +38] | x1.01 [0.95, 1.08] | +9 [-183, +193] | +57 |
|  | Devstral | 80 | -1.1 [-5.7, +3.2] | - | - | +68 [+55, +81] | +137 |
| LibCST, featbench-verified | Qwen3-Coder | 8 | -5.0 [-15.0, +0.0] | - | - | +390 [-11, +1,151] | +418 |
|  | Qwen3.6 | 8 | +7.5 [+2.5, +12.5] | +125 [-184, +507] | x1.02 [0.96, 1.12] | +153 [-158, +526] | +183 |
|  | Qwen3.8-med | 8 | -4.2 [-12.5, +0.0] | +165 [-358, +779] | x1.06 [0.85, 1.35] | +198 [-339, +848] | +228 |
|  | gpt-oss-med | 8 | +12.5 [+4.2, +22.9] | -77 [-199, +29] | x0.90 [0.75, 1.05] | -64 [-185, +41] | -48 |
|  | Devstral | 8 | -2.5 [-11.2, +3.8] | - | - | +26 [+12, +41] | +53 |
| LLM (Haiku), all datasets | Qwen3-Coder | 80 | +0.8 [-2.6, +4.2] | - | - | +24 [-29, +80] | +56 |
|  | Qwen3.6 | 80 | +2.2 [-1.3, +6.0] | +63 [-300, +447] | x1.02 [0.96, 1.07] | +103 [-255, +472] | +144 |
|  | Qwen3.8-med | 80 | -0.5 [-4.3, +3.1] | -349 [-688, -51] | x0.99 [0.92, 1.07] | -291 [-620, +0] | -250 |
|  | gpt-oss-med | 80 | +0.8 [-4.2, +5.7] | +68 [+23, +116] | x1.08 [1.03, 1.13] | +88 [-46, +237] | +120 |
|  | Devstral | 80 | -0.5 [-4.3, +3.1] | - | - | +41 [+5, +87] | +73 |
| study pairs, all datasets | Qwen3-Coder | 76 | -5.5 [-11.3, -0.4] | - | - | +11 [-4, +27] | +41 |
|  | Qwen3.6 | 76 | +0.1 [-3.7, +3.9] | +469 [-346, +1,361] | x1.12 [1.05, 1.19] | +476 [-303, +1,377] | +508 |
|  | Qwen3.8-med | 76 | -0.4 [-3.9, +3.5] | +261 [-146, +612] | x1.23 [1.13, 1.34] | +275 [-108, +618] | +307 |
|  | gpt-oss-med | 76 | -0.7 [-3.7, +2.4] | +73 [-42, +171] | x1.08 [1.02, 1.14] | +87 [-31, +185] | +108 |
|  | Devstral | 76 | -1.8 [-4.5, -0.3] | - | - | +63 [+11, +156] | +92 |
| study pairs, canitedit | Qwen3-Coder | 32 | -0.3 [-6.9, +6.2] | - | - | +6 [-11, +23] | +53 |
|  | Qwen3.6 | 32 | +2.2 [-4.4, +9.1] | +1,190 [-324, +3,073] | x1.14 [1.02, 1.29] | +1,200 [-291, +3,094] | +1,249 |
|  | Qwen3.8-med | 32 | +0.0 [-7.3, +7.3] | -148 [-929, +389] | x1.12 [1.00, 1.25] | -123 [-915, +419] | -74 |
|  | gpt-oss-med | 32 | +0.5 [-4.7, +5.7] | +16 [-217, +171] | x1.09 [1.00, 1.17] | +39 [-185, +195] | +68 |
|  | Devstral | 32 | -0.6 [-1.9, +0.0] | - | - | +116 [+6, +322] | +164 |
| study pairs, humanevalfix-python | Qwen3-Coder | 28 | -14.3 [-27.1, -2.9] | - | - | +35 [+7, +70] | +60 |
|  | Qwen3.6 | 28 | +0.0 [-2.1, +2.1] | +275 [+77, +473] | x1.17 [1.07, 1.30] | +285 [+82, +478] | +313 |
|  | Qwen3.8-med | 28 | +1.2 [+0.0, +3.6] | +317 [+127, +527] | x1.44 [1.22, 1.71] | +327 [+134, +548] | +355 |
|  | gpt-oss-med | 28 | -1.2 [-4.8, +2.4] | +25 [-10, +66] | x1.04 [0.94, 1.16] | +37 [-6, +88] | +60 |
|  | Devstral | 28 | -3.6 [-10.0, +0.0] | - | - | +10 [-2, +26] | +35 |
| study pairs, mbpp-plus | Qwen3-Coder | 16 | -0.6 [-1.9, +0.0] | - | - | -19 [-52, -0] | -15 |
|  | Qwen3.6 | 16 | -3.8 [-16.2, +7.5] | -635 [-2,713, +614] | x0.99 [0.87, 1.08] | -637 [-2,723, +588] | -630 |
|  | Qwen3.8-med | 16 | -4.2 [-12.5, +4.2] | +981 [+197, +2,053] | x1.12 [1.07, 1.18] | +979 [+222, +1,985] | +986 |
|  | gpt-oss-med | 16 | -2.1 [-8.3, +4.2] | +270 [+2, +559] | x1.12 [1.05, 1.20] | +268 [+1, +552] | +272 |
|  | Devstral | 16 | -1.2 [-3.8, +0.0] | - | - | +47 [+2, +102] | +47 |
| LibCST, naming (all datasets) | Qwen3-Coder | 74 | +1.6 [-3.8, +7.4] | - | - | +153 [+86, +251] | +248 |
|  | Qwen3.6 | 74 | +3.2 [-0.9, +7.3] | +374 [-169, +932] | x1.08 [1.02, 1.15] | +495 [+1, +1,053] | +591 |
|  | Qwen3.8-med | 74 | -0.9 [-6.3, +4.5] | +31 [-284, +314] | x1.07 [0.98, 1.16] | +122 [-190, +418] | +217 |
|  | gpt-oss-med | 74 | +4.5 [-2.5, +11.7] | +13 [-42, +71] | x0.98 [0.92, 1.04] | +21 [-198, +234] | +58 |
|  | Devstral | 74 | -2.6 [-7.8, +2.8] | - | - | +78 [+59, +99] | +164 |
| LibCST, control-flow (all datasets) | Qwen3-Coder | 84 | -2.0 [-7.9, +3.5] | - | - | +100 [+45, +188] | +156 |
|  | Qwen3.6 | 84 | -3.6 [-8.3, +1.0] | +235 [-495, +940] | x1.05 [0.97, 1.14] | +314 [-364, +1,000] | +383 |
|  | Qwen3.8-med | 84 | -0.4 [-4.6, +3.4] | -64 [-382, +242] | x1.03 [0.94, 1.14] | +29 [-280, +328] | +98 |
|  | gpt-oss-med | 84 | -1.4 [-8.1, +5.6] | -27 [-89, +28] | x1.01 [0.94, 1.09] | +9 [-245, +284] | +65 |
|  | Devstral | 84 | -0.6 [-5.5, +4.3] | - | - | +59 [+48, +71] | +115 |
| LibCST, decomposition (all datasets) | Qwen3-Coder | 7 | +0.0 [+0.0, +0.0] | - | - | +11 [+3, +19] | +21 |
|  | Qwen3.6 | 7 | -2.9 [-10.0, +2.9] | +224 [-123, +622] | x1.04 [0.93, 1.15] | +239 [-114, +619] | +250 |
|  | Qwen3.8-med | 7 | -4.8 [-9.5, +0.0] | -637 [-1,481, -37] | x0.87 [0.72, 1.06] | -623 [-1,484, -22] | -612 |
|  | gpt-oss-med | 7 | +0.0 [-14.3, +14.3] | +90 [-8, +207] | x1.19 [1.00, 1.42] | +101 [-288, +477] | +111 |
|  | Devstral | 7 | -2.9 [-8.6, +0.0] | - | - | +7 [-12, +21] | +18 |
| LibCST, duplication (all datasets) | Qwen3-Coder | 5 | +4.0 [+0.0, +12.0] | - | - | -9 [-26, +3] | -7 |
|  | Qwen3.6 | 5 | +4.0 [-8.0, +16.0] | -281 [-643, +11] | x0.95 [0.87, 1.02] | -276 [-639, +17] | -276 |
|  | Qwen3.8-med | 5 | -13.3 [-26.7, +0.0] | -161 [-1,235, +549] | x1.09 [0.90, 1.25] | -161 [-1,228, +614] | -161 |
|  | gpt-oss-med | 5 | +13.3 [-26.7, +53.3] | -32 [-211, +112] | x0.95 [0.81, 1.09] | +585 [-388, +1,607] | +587 |
|  | Devstral | 5 | +16.0 [-8.0, +48.0] | - | - | -4 [-14, +10] | +2 |
| LLM (Haiku), naming (all datasets) | Qwen3-Coder | 76 | -1.1 [-4.5, +2.4] | - | - | -38 [-104, +43] | -87 |
|  | Qwen3.6 | 76 | +2.6 [-1.6, +7.4] | +16 [-598, +647] | x1.01 [0.94, 1.09] | -24 [-618, +592] | -74 |
|  | Qwen3.8-med | 76 | +0.9 [-4.4, +6.1] | -349 [-869, +122] | x1.01 [0.92, 1.13] | -373 [-864, +81] | -423 |
|  | gpt-oss-med | 76 | +3.1 [-3.1, +9.2] | +112 [+47, +180] | x1.11 [1.04, 1.20] | +29 [-196, +248] | -21 |
|  | Devstral | 76 | +1.8 [-2.1, +6.1] | - | - | -65 [-85, -48] | -122 |
| LLM (Haiku), control-flow (all datasets) | Qwen3-Coder | 72 | +1.9 [-2.8, +6.9] | - | - | +27 [-10, +54] | +72 |
|  | Qwen3.6 | 72 | +3.1 [-1.9, +8.6] | -292 [-1,019, +350] | x1.00 [0.90, 1.09] | -215 [-916, +386] | -156 |
|  | Qwen3.8-med | 72 | -0.9 [-5.1, +3.2] | -270 [-537, -33] | x0.96 [0.87, 1.06] | -195 [-468, +35] | -136 |
|  | gpt-oss-med | 72 | -3.7 [-10.2, +3.2] | +37 [-43, +117] | x1.05 [0.97, 1.13] | +52 [-194, +336] | +98 |
|  | Devstral | 72 | -0.8 [-5.8, +4.4] | - | - | +48 [+41, +56] | +94 |
| LLM (Haiku), decomposition (all datasets) | Qwen3-Coder | 19 | +5.3 [-1.1, +11.6] | - | - | -62 [-305, +109] | -70 |
|  | Qwen3.6 | 19 | -1.1 [-7.4, +6.3] | +1,144 [+94, +2,787] | x1.18 [1.02, 1.42] | +1,106 [+76, +2,652] | +1,097 |
|  | Qwen3.8-med | 19 | +0.0 [-8.8, +7.0] | -248 [-1,050, +546] | x1.04 [0.82, 1.33] | -268 [-1,082, +512] | -276 |
|  | gpt-oss-med | 19 | +8.8 [-3.5, +21.1] | -46 [-145, +35] | x0.91 [0.80, 1.02] | +317 [-103, +911] | +309 |
|  | Devstral | 19 | -2.1 [-10.5, +4.2] | - | - | -16 [-65, +51] | -25 |
| LLM (Haiku), duplication (all datasets) | Qwen3-Coder | 28 | +1.4 [-5.7, +10.0] | - | - | +288 [-39, +624] | +631 |
|  | Qwen3.6 | 28 | -2.9 [-8.6, +2.9] | +109 [-621, +1,150] | x0.97 [0.85, 1.11] | +448 [-309, +1,461] | +821 |
|  | Qwen3.8-med | 28 | -1.2 [-8.3, +4.8] | -377 [-1,273, +403] | x1.03 [0.85, 1.25] | -9 [-965, +839] | +364 |
|  | gpt-oss-med | 28 | -4.8 [-16.7, +4.8] | +23 [-36, +81] | x1.07 [0.95, 1.20] | +284 [-137, +735] | +627 |
|  | Devstral | 28 | -7.9 [-16.4, -0.7] | - | - | +470 [+208, +818] | +844 |

## 3. SWE-Refactor (upstream refactoring; developers' own before/after code)

| model | task type | orig. | pass % v0 -> v1 | pass diff pp [CI] | p | reasoning v0 -> v1 | reasoning diff [CI] | p | x-ratio | input diff | output diff |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Qwen3-Coder | masked_completion | 4 | 10.0 -> 30.0 | +20.0 [+0.0, +60.0] | 1.000 | - | - | - | - | +130 | +53 |
| Qwen3-Coder | qa | 32 | 0.0 -> 0.0 | +0.0 [+0.0, +0.0] | 1.000 | - | - | - | - | +59 | -101 |
| Qwen3.6 | masked_completion | 4 | 90.0 -> 95.0 | +5.0 [-10.0, +20.0] | 1.000 | 4,393 -> 4,663 | +270 [-314, +1,150] | 0.875 | x1.06 [0.94, 1.27] | +143 | +266 |
| Qwen3.6 | qa | 32 | 50.0 -> 48.1 | -1.9 [-13.1, +9.4] | 0.837 | 8,453 -> 8,547 | +95 [-1,340, +1,890] | 0.855 | x1.00 [0.91, 1.12] | +65 | +100 |
| Qwen3.8-med | masked_completion | 4 | 100.0 -> 66.7 | -33.3 [-75.0, +0.0] | 0.500 | 1,467 -> 2,012 | +545 [+149, +942] | 0.125 | x1.31 [1.14, 1.50] | +143 | +559 |
| Qwen3.8-med | qa | 32 | 67.7 -> 75.0 | +7.3 [+1.0, +14.6] | 0.092 | 4,112 -> 4,257 | +144 [-41, +335] | 0.147 | x1.04 [0.99, 1.09] | +65 | +145 |
| gpt-oss-med | masked_completion | 4 | 58.3 -> 41.7 | -16.7 [-50.0, +0.0] | 1.000 | 1,108 -> 1,295 | +187 [-107, +438] | 0.375 | x1.15 [0.90, 1.32] | +130 | +194 |
| gpt-oss-med | qa | 32 | 65.6 -> 64.6 | -1.0 [-8.3, +6.2] | 1.000 | 3,251 -> 3,323 | +72 [-66, +192] | 0.309 | x1.04 [1.00, 1.07] | +59 | +70 |
| Devstral | masked_completion | 4 | 35.0 -> 35.0 | +0.0 [-55.0, +45.0] | 1.000 | - | - | - | - | +140 | -23 |
| Devstral | qa | 32 | 3.8 -> 1.9 | -1.9 [-5.6, +0.0] | 1.000 | - | - | - | - | +63 | +6 |

Largest per-task changes on the headline measure (reasoning tokens; Qwen3-Coder, Devstral: pass rate):

| model | task | type | factor | pass v0 -> v1 | reasoning v0 -> v1 | input diff |
|---|---|---|---|---|---|---|
| Qwen3-Coder | swe7-final-class-supplied/completion | masked_completion | supplied decomposition/inlining and recorded additional changes | 0.00 -> 0.80 | 0 -> 0 | +111 |
| Qwen3-Coder | expand10-swe-generic-master/qa | qa | supplied extract method (unchanged upstream code) | 0.00 -> 0.00 | 0 -> 0 | +98 |
| Qwen3-Coder | expand10-swe-jp-class-type/qa | qa | supplied extract method (unchanged upstream code) | 0.00 -> 0.00 | 0 -> 0 | +78 |
| Qwen3-Coder | expand10-swe-jp-wildcard/qa | qa | supplied extract method (unchanged upstream code) | 0.00 -> 0.00 | 0 -> 0 | +29 |
| Qwen3-Coder | expand10-swe-unreachable-blocks/qa | qa | supplied extract method (unchanged upstream code) | 0.00 -> 0.00 | 0 -> 0 | +142 |
| Qwen3-Coder | swe-analysis/qa | qa | decomposition + identified control-flow/naming changes | 0.00 -> 0.00 | 0 -> 0 | +84 |
| Qwen3.6 | swe8-aes-decoding/qa | qa | Supplied extraction/inlining and separately recorded additional release changes | 0.00 -> 0.00 | 8,945 -> 30,935 | -40 |
| Qwen3.6 | swe8-directory-copy/qa | qa | Supplied extraction/inlining and separately recorded additional release changes | 0.60 -> 0.20 | 18,692 -> 7,250 | +100 |
| Qwen3.6 | swe-tree-indent/qa | qa | decomposition + identified control-flow/naming changes | 0.00 -> 0.00 | 24,686 -> 16,106 | +59 |
| Qwen3.6 | swe7-callbacks-supplied/completion | masked_completion | supplied decomposition/inlining and recorded additional changes | 1.00 -> 0.80 | 4,145 -> 5,731 | +48 |
| Qwen3.6 | swe7-close-all-supplied/qa | qa | supplied decomposition/inlining and recorded additional changes | 0.00 -> 0.00 | 9,953 -> 8,553 | -97 |
| Qwen3.6 | swe7-transaction-supplied/qa | qa | supplied decomposition/inlining and recorded additional changes | 0.60 -> 1.00 | 7,964 -> 9,182 | +85 |
| Qwen3.8-med | swe8-aes-decoding/qa | qa | Supplied extraction/inlining and separately recorded additional release changes | 0.00 -> 0.00 | 17,727 -> 18,951 | -40 |
| Qwen3.8-med | swe-violations/qa | qa | decomposition | 1.00 -> 1.00 | 5,569 -> 6,773 | +137 |
| Qwen3.8-med | swe7-callbacks-supplied/completion | masked_completion | supplied decomposition/inlining and recorded additional changes | 1.00 -> 0.67 | 1,945 -> 3,112 | +48 |
| Qwen3.8-med | swe7-close-all-supplied/qa | qa | supplied decomposition/inlining and recorded additional changes | 0.00 -> 0.00 | 4,667 -> 3,504 | -97 |
| Qwen3.8-med | swe8-threshold-stream/qa | qa | Supplied extraction/inlining and separately recorded additional release changes | 0.33 -> 0.67 | 2,696 -> 3,718 | +182 |
| Qwen3.8-med | expand10-swe-jp-class-type/qa | qa | supplied extract method (unchanged upstream code) | 0.67 -> 1.00 | 3,957 -> 4,872 | +83 |
| gpt-oss-med | swe-tree-indent/qa | qa | decomposition + identified control-flow/naming changes | 0.00 -> 0.00 | 12,262 -> 10,821 | +50 |
| gpt-oss-med | swe8-after-methods/qa | qa | Supplied extraction/inlining and separately recorded additional release changes | 1.00 -> 1.00 | 2,174 -> 2,909 | +37 |
| gpt-oss-med | swe7-line-ending-supplied/qa | qa | supplied decomposition/inlining and recorded additional changes | 0.33 -> 0.67 | 5,676 -> 6,343 | -82 |
| gpt-oss-med | swe8-regexp-lines/qa | qa | Supplied extraction/inlining and separately recorded additional release changes | 0.33 -> 0.33 | 4,020 -> 3,459 | -82 |
| gpt-oss-med | swe7-callbacks-supplied/completion | masked_completion | supplied decomposition/inlining and recorded additional changes | 0.33 -> 0.33 | 1,785 -> 2,305 | +38 |
| gpt-oss-med | swe7-property-member-supplied/qa | qa | supplied decomposition/inlining and recorded additional changes | 1.00 -> 1.00 | 2,655 -> 3,103 | +195 |
| Devstral | swe7-property-member-supplied/completion | masked_completion | supplied decomposition/inlining and recorded additional changes | 0.80 -> 0.00 | 0 -> 0 | +260 |
| Devstral | swe-type-pattern/masked_completion | masked_completion | decomposition | 0.40 -> 1.00 | 0 -> 0 | +144 |
| Devstral | swe8-empty-values/qa | qa | Supplied extraction/inlining and separately recorded additional release changes | 0.60 -> 0.00 | 0 -> 0 | +86 |
| Devstral | swe7-final-class-supplied/completion | masked_completion | supplied decomposition/inlining and recorded additional changes | 0.00 -> 0.20 | 0 -> 0 | +114 |
| Devstral | expand10-swe-generic-master/qa | qa | supplied extract method (unchanged upstream code) | 0.00 -> 0.00 | 0 -> 0 | +104 |
| Devstral | expand10-swe-jp-class-type/qa | qa | supplied extract method (unchanged upstream code) | 0.00 -> 0.00 | 0 -> 0 | +88 |

## 4. Task-level views

Tasks where **every** model passes less often on the rewrite: 0; where every model passes more often: 0 (of 507).


Agreement between models on per-task differences (Spearman, repetitions 0-2):

| scope | measure | model pair | n | rho |
|---|---|---|---|---|
| all tasks | pass | Qwen3-Coder vs Qwen3.6 | 507 | -0.01 |
| all tasks | pass | Qwen3-Coder vs Qwen3.8-med | 507 | -0.07 |
| all tasks | pass | Qwen3-Coder vs gpt-oss-med | 507 | -0.04 |
| all tasks | pass | Qwen3-Coder vs Devstral | 507 | 0.13 |
| all tasks | pass | Qwen3.6 vs Qwen3.8-med | 507 | 0.03 |
| all tasks | pass | Qwen3.6 vs gpt-oss-med | 507 | -0.01 |
| all tasks | pass | Qwen3.6 vs Devstral | 507 | 0.01 |
| all tasks | pass | Qwen3.8-med vs gpt-oss-med | 507 | 0.05 |
| all tasks | pass | Qwen3.8-med vs Devstral | 507 | -0.01 |
| all tasks | pass | gpt-oss-med vs Devstral | 507 | -0.06 |
| all tasks | output | Qwen3-Coder vs Qwen3.6 | 507 | 0.07 |
| all tasks | output | Qwen3-Coder vs Qwen3.8-med | 507 | 0.18 |
| all tasks | output | Qwen3-Coder vs gpt-oss-med | 507 | 0.02 |
| all tasks | output | Qwen3-Coder vs Devstral | 507 | 0.72 |
| all tasks | output | Qwen3.6 vs Qwen3.8-med | 507 | 0.04 |
| all tasks | output | Qwen3.6 vs gpt-oss-med | 507 | 0.07 |
| all tasks | output | Qwen3.6 vs Devstral | 507 | 0.10 |
| all tasks | output | Qwen3.8-med vs gpt-oss-med | 507 | -0.01 |
| all tasks | output | Qwen3.8-med vs Devstral | 507 | 0.14 |
| all tasks | output | gpt-oss-med vs Devstral | 507 | 0.07 |
| all tasks | reasoning | Qwen3.6 vs Qwen3.8-med | 507 | 0.03 |
| all tasks | reasoning | Qwen3.6 vs gpt-oss-med | 507 | -0.01 |
| all tasks | reasoning | Qwen3.8-med vs gpt-oss-med | 507 | 0.03 |
| swe-bench-verified | pass | Qwen3-Coder vs Qwen3.6 | 374 | -0.04 |
| swe-bench-verified | pass | Qwen3-Coder vs Qwen3.8-med | 374 | -0.11 |
| swe-bench-verified | pass | Qwen3-Coder vs gpt-oss-med | 374 | -0.03 |
| swe-bench-verified | pass | Qwen3-Coder vs Devstral | 374 | 0.14 |
| swe-bench-verified | pass | Qwen3.6 vs Qwen3.8-med | 374 | 0.01 |
| swe-bench-verified | pass | Qwen3.6 vs gpt-oss-med | 374 | 0.01 |
| swe-bench-verified | pass | Qwen3.6 vs Devstral | 374 | -0.02 |
| swe-bench-verified | pass | Qwen3.8-med vs gpt-oss-med | 374 | 0.06 |
| swe-bench-verified | pass | Qwen3.8-med vs Devstral | 374 | -0.01 |
| swe-bench-verified | pass | gpt-oss-med vs Devstral | 374 | -0.07 |
| swe-bench-verified | output | Qwen3-Coder vs Qwen3.6 | 374 | 0.07 |
| swe-bench-verified | output | Qwen3-Coder vs Qwen3.8-med | 374 | 0.29 |
| swe-bench-verified | output | Qwen3-Coder vs gpt-oss-med | 374 | 0.07 |
| swe-bench-verified | output | Qwen3-Coder vs Devstral | 374 | 0.79 |
| swe-bench-verified | output | Qwen3.6 vs Qwen3.8-med | 374 | 0.01 |
| swe-bench-verified | output | Qwen3.6 vs gpt-oss-med | 374 | 0.07 |
| swe-bench-verified | output | Qwen3.6 vs Devstral | 374 | 0.12 |
| swe-bench-verified | output | Qwen3.8-med vs gpt-oss-med | 374 | -0.04 |
| swe-bench-verified | output | Qwen3.8-med vs Devstral | 374 | 0.21 |
| swe-bench-verified | output | gpt-oss-med vs Devstral | 374 | 0.07 |
| swe-bench-verified | reasoning | Qwen3.6 vs Qwen3.8-med | 374 | -0.01 |
| swe-bench-verified | reasoning | Qwen3.6 vs gpt-oss-med | 374 | -0.04 |
| swe-bench-verified | reasoning | Qwen3.8-med vs gpt-oss-med | 374 | -0.03 |

Longer rewrite vs change in effort (Spearman of input-token difference with the measure's difference):

| model | measure | scope | n | rho |
|---|---|---|---|---|
| Qwen3-Coder | output | all tasks | 507 | 0.71 |
| Qwen3-Coder | output | swe-bench-verified | 374 | 0.84 |
| Qwen3-Coder | pass_rate | all tasks | 507 | 0.00 |
| Qwen3-Coder | pass_rate | swe-bench-verified | 374 | 0.01 |
| Qwen3.6 | reasoning | all tasks | 507 | 0.02 |
| Qwen3.6 | reasoning | swe-bench-verified | 374 | 0.01 |
| Qwen3.6 | output | all tasks | 507 | 0.11 |
| Qwen3.6 | output | swe-bench-verified | 374 | 0.12 |
| Qwen3.6 | pass_rate | all tasks | 507 | -0.04 |
| Qwen3.6 | pass_rate | swe-bench-verified | 374 | -0.07 |
| Qwen3.8-med | reasoning | all tasks | 507 | 0.05 |
| Qwen3.8-med | reasoning | swe-bench-verified | 374 | 0.06 |
| Qwen3.8-med | output | all tasks | 507 | 0.20 |
| Qwen3.8-med | output | swe-bench-verified | 374 | 0.23 |
| Qwen3.8-med | pass_rate | all tasks | 507 | 0.03 |
| Qwen3.8-med | pass_rate | swe-bench-verified | 374 | 0.02 |
| gpt-oss-med | reasoning | all tasks | 507 | -0.02 |
| gpt-oss-med | reasoning | swe-bench-verified | 374 | -0.04 |
| gpt-oss-med | output | all tasks | 507 | 0.08 |
| gpt-oss-med | output | swe-bench-verified | 374 | 0.08 |
| gpt-oss-med | pass_rate | all tasks | 507 | -0.07 |
| gpt-oss-med | pass_rate | swe-bench-verified | 374 | -0.06 |
| Devstral | output | all tasks | 507 | 0.77 |
| Devstral | output | swe-bench-verified | 374 | 0.93 |
| Devstral | pass_rate | all tasks | 507 | -0.09 |
| Devstral | pass_rate | swe-bench-verified | 374 | -0.11 |

Largest per-task changes on the headline measure:

| model | direction | task | cell | v0 | v1 | diff |
|---|---|---|---|---|---|---|
| Qwen3-Coder | highest | swebench-sphinx-doc__sphinx-7910-control-flow-haiku/bug_repair | swe-bench-verified / swe-llm-haiku / llm-control-flow | 0.00 | 1.00 | +1.00 |
| Qwen3-Coder | highest | swebench-django__django-16116-control-flow/bug_repair | swe-bench-verified / swe-libcst / repo-control-flow-extended | 0.00 | 1.00 | +1.00 |
| Qwen3-Coder | highest | swebench-django__django-14500-naming/bug_repair | swe-bench-verified / swe-libcst / repo-naming | 0.00 | 1.00 | +1.00 |
| Qwen3-Coder | highest | swebench-sphinx-doc__sphinx-7910-control-flow/bug_repair | swe-bench-verified / swe-libcst / repo-control-flow-extended | 0.20 | 1.00 | +0.80 |
| Qwen3-Coder | highest | swebench-psf__requests-1142-control-flow-haiku/bug_repair | swe-bench-verified / swe-llm-haiku / llm-control-flow | 0.00 | 0.80 | +0.80 |
| Qwen3-Coder | lowest | edit-c116-nesting/feature_edit | canitedit / old / study-degradation | 1.00 | 0.00 | -1.00 |
| Qwen3-Coder | lowest | expand9-humanevalfix-python-12/bug_repair | humanevalfix-python / old / study-degradation | 1.00 | 0.00 | -1.00 |
| Qwen3-Coder | lowest | expand9-humanevalfix-python-19/bug_repair | humanevalfix-python / old / study-degradation | 1.00 | 0.00 | -1.00 |
| Qwen3-Coder | lowest | swebench-sympy__sympy-14711-control-flow/bug_repair | swe-bench-verified / swe-libcst / repo-control-flow-extended | 1.00 | 0.00 | -1.00 |
| Qwen3-Coder | lowest | swebench-sympy__sympy-19637-control-flow/bug_repair | swe-bench-verified / swe-libcst / repo-control-flow-extended | 1.00 | 0.00 | -1.00 |
| Qwen3.6 | highest | degrade-c112-nesting/qa | canitedit / old / study-degradation | 11,756 | 34,354 | +22,598 |
| Qwen3.6 | highest | swe8-aes-decoding/qa | swe-refactor / old / upstream-refactoring | 8,945 | 30,935 | +21,990 |
| Qwen3.6 | highest | swebench-django__django-14017-decomposition-haiku/bug_repair | swe-bench-verified / swe-llm-haiku / llm-decomposition | 5,008 | 18,436 | +13,428 |
| Qwen3.6 | highest | degrade-c54-naming/qa | canitedit / old / study-degradation | 6,564 | 19,654 | +13,091 |
| Qwen3.6 | highest | swebench-sphinx-doc__sphinx-10323-control-flow/bug_repair | swe-bench-verified / swe-libcst / repo-control-flow-extended | 5,073 | 17,435 | +12,362 |
| Qwen3.6 | lowest | repo-naming-django__django-16485/bug_repair | swe-bench-verified / repo-libcst / repo-naming | 53,872 | 20,229 | -33,643 |
| Qwen3.6 | lowest | swebench-django__django-16485-control-flow/bug_repair | swe-bench-verified / swe-libcst / repo-control-flow-extended | 43,086 | 22,028 | -21,058 |
| Qwen3.6 | lowest | expand9-mbpp-plus-247/qa | mbpp-plus / old / study-degradation | 26,607 | 11,619 | -14,988 |
| Qwen3.6 | lowest | swebench-sphinx-doc__sphinx-10323-control-flow-haiku/bug_repair | swe-bench-verified / swe-llm-haiku / llm-control-flow | 19,538 | 5,080 | -14,458 |
| Qwen3.6 | lowest | repo-control-flow-django__django-16485/bug_repair | swe-bench-verified / repo-libcst / repo-control-flow | 43,436 | 31,227 | -12,209 |
| Qwen3.8-med | highest | expand9-mbpp-plus-247/qa | mbpp-plus / old / study-degradation | 25,805 | 32,768 | +6,963 |
| Qwen3.8-med | highest | swebench-django__django-14792-naming-haiku/bug_repair | swe-bench-verified / swe-llm-haiku / llm-naming | 5,119 | 11,091 | +5,972 |
| Qwen3.8-med | highest | swebench-django__django-15252-control-flow/bug_repair | swe-bench-verified / swe-libcst / repo-control-flow-extended | 2,986 | 8,713 | +5,727 |
| Qwen3.8-med | highest | swebench-django__django-14053-naming-haiku/bug_repair | swe-bench-verified / swe-llm-haiku / llm-naming | 1,774 | 6,748 | +4,974 |
| Qwen3.8-med | highest | expand9-mbpp-plus-245/qa | mbpp-plus / old / study-degradation | 13,793 | 18,411 | +4,618 |
| Qwen3.8-med | lowest | expand9-canitedit-39/feature_edit | canitedit / old / study-degradation | 19,091 | 8,930 | -10,162 |
| Qwen3.8-med | lowest | swebench-django__django-15375-naming-haiku/bug_repair | swe-bench-verified / swe-llm-haiku / llm-naming | 11,434 | 2,868 | -8,566 |
| Qwen3.8-med | lowest | swebench-django__django-14034-naming-haiku/bug_repair | swe-bench-verified / swe-llm-haiku / llm-naming | 19,472 | 11,378 | -8,094 |
| Qwen3.8-med | lowest | swebench-sympy__sympy-13974-naming-haiku/bug_repair | swe-bench-verified / swe-llm-haiku / llm-naming | 17,624 | 9,693 | -7,931 |
| Qwen3.8-med | lowest | swebench-django__django-14792-duplication-haiku/bug_repair | swe-bench-verified / swe-llm-haiku / llm-duplication | 11,626 | 4,087 | -7,540 |
| gpt-oss-med | highest | degrade-c53-nesting/qa | canitedit / old / study-degradation | 17,829 | 20,135 | +2,306 |
| gpt-oss-med | highest | expand9-mbpp-plus-247/qa | mbpp-plus / old / study-degradation | 5,482 | 7,332 | +1,851 |
| gpt-oss-med | highest | swebench-django__django-14500-control-flow-haiku/bug_repair | swe-bench-verified / swe-llm-haiku / llm-control-flow | 1,319 | 2,764 | +1,445 |
| gpt-oss-med | highest | swebench-django__django-14034-control-flow-haiku/bug_repair | swe-bench-verified / swe-llm-haiku / llm-control-flow | 2,043 | 3,048 | +1,005 |
| gpt-oss-med | highest | swebench-django__django-14500-naming-haiku/bug_repair | swe-bench-verified / swe-llm-haiku / llm-naming | 542 | 1,542 | +1,000 |
| gpt-oss-med | lowest | degrade-c53-naming/qa | canitedit / old / study-degradation | 23,549 | 15,318 | -8,231 |
| gpt-oss-med | lowest | swe-tree-indent/qa | swe-refactor / old / upstream-refactoring | 12,262 | 10,821 | -1,442 |
| gpt-oss-med | lowest | swebench-sympy__sympy-15599-control-flow/bug_repair | swe-bench-verified / swe-libcst / repo-control-flow-extended | 2,576 | 1,236 | -1,340 |
| gpt-oss-med | lowest | manual-connect/qa | canitedit / old / study-restructuring | 19,753 | 18,440 | -1,313 |
| gpt-oss-med | lowest | swebench-django__django-15375-control-flow-haiku/bug_repair | swe-bench-verified / swe-llm-haiku / llm-control-flow | 2,103 | 839 | -1,264 |
| Devstral | highest | swebench-sympy__sympy-24066-control-flow/bug_repair | swe-bench-verified / swe-libcst / repo-control-flow-extended | 0.00 | 1.00 | +1.00 |
| Devstral | highest | swebench-sympy__sympy-15349-naming/bug_repair | swe-bench-verified / swe-libcst / repo-naming | 0.00 | 1.00 | +1.00 |
| Devstral | highest | swebench-sympy__sympy-15017-control-flow-haiku/bug_repair | swe-bench-verified / swe-llm-haiku / llm-control-flow | 0.00 | 1.00 | +1.00 |
| Devstral | highest | swebench-sphinx-doc__sphinx-7910-control-flow-haiku/bug_repair | swe-bench-verified / swe-llm-haiku / llm-control-flow | 0.00 | 1.00 | +1.00 |
| Devstral | highest | swebench-django__django-16485-control-flow/bug_repair | swe-bench-verified / swe-libcst / repo-control-flow-extended | 0.00 | 1.00 | +1.00 |
| Devstral | lowest | swebench-django__django-15278-control-flow/bug_repair | swe-bench-verified / swe-libcst / repo-control-flow-extended | 1.00 | 0.00 | -1.00 |
| Devstral | lowest | swebench-django__django-16116-naming/bug_repair | swe-bench-verified / swe-libcst / repo-naming | 1.00 | 0.00 | -1.00 |
| Devstral | lowest | expand9-humanevalfix-python-11/bug_repair | humanevalfix-python / old / study-degradation | 1.00 | 0.20 | -0.80 |
| Devstral | lowest | swe7-property-member-supplied/completion | swe-refactor / old / upstream-refactoring | 0.80 | 0.00 | -0.80 |
| Devstral | lowest | swebench-django__django-15278-control-flow-haiku/bug_repair | swe-bench-verified / swe-llm-haiku / llm-control-flow | 0.80 | 0.00 | -0.80 |

## 5. Checks

Cells identical to analyze_main.py analysis A (swe-libcst, swe-llm-haiku; pass and output): 80/80 agree (means within 1e-9, same number of originals; exact sign-flip p identical (36 cases); Monte Carlo p within 0.03, largest gap 0.021).

