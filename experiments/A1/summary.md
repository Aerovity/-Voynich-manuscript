# A1 summary (composite glyph view, prereg/A1.yaml)

| condition | H_id | H_perm | H_self | closure [95% CI] | glyphs moved / share |
|---|---|---|---|---|---|
| B onto A (main), B_val | 2.829 | 2.830 | 2.093 | -0.001 [-0.005, -0.000] | 11 / 0.17% |
| A onto B (reverse), A_val | 2.871 | 2.875 | 2.512 | -0.011 [-0.021, 0.001] | 11 / 0.39% |
| main, B_fit (in-sample H_self) | 2.800 | 2.799 | 1.948 | 0.001 |  |
| shuffled B_fit keys (10), B_val |  |  |  | mean -4.018, max -3.170 |  |
| unrelated_source (Latin relabelled -> A) | 8.229 | 5.603 | 2.766 | 0.481 |  |
| related_not_substituted (Italian -> Latin) | 4.992 | 4.968 | 2.338 | 0.009 |  |
| plants (10), relabelled A_val |  |  |  | min 0.993; recovery min 0.997; pass 10/10 |  |

Flexibility log2(q!) = 153.8 bits (q = 39); total gain on B_val = -13.0 bits. Validation calls used: 2.

**Verdict: killed** - pre-registered rule applied to closure -0.001 (lower CI -0.005) and the key's moved share; plant passed 10/10.
