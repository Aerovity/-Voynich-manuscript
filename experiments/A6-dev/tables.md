## Runs

| run | lm | acc | true-key acc | obj found - true (train) | restarts within 0.1% | gain | gap_to_ngram [95% CI] | nativeness | gain-shuffle | gain-token_bag | ctl shuffle gap/nat | ctl bag gap/nat |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main__wordint_a_italian_s1__f0 | italian o4 | 0.999 | 1.000 | 82 | 10/10 | 1.787 | 1.114 [1.07, 1.16] | 1.003 | 5.173 | 0.156 | 3.02/- | 1.20/- |
| main__wordint_a_italian_s2__f0 | italian o4 | 1.000 | 1.000 | 96 | 10/10 | 1.800 | 1.103 [1.06, 1.15] | 1.004 | 5.204 | 0.156 | 3.03/- | 1.18/- |
| main__wordint_a_latin_s1__f0 | latin o4 | 1.000 | 1.000 | 0 | 2/10 | 1.361 | 1.404 [1.38, 1.43] | 1.158 | 4.597 | 0.031 | 2.84/- | 1.38/- |
| main__wordint_a_latin_s2__f0 | latin o4 | 1.000 | 1.000 | 0 | 8/10 | 1.560 | 1.404 [1.38, 1.43] | 1.064 | 4.802 | 0.027 | 2.85/- | 1.39/- |
| main__wordint_b_italian_s1__f0 | italian o4 | 0.999 | 1.000 | 102 | 10/10 | 1.782 | 0.705 [0.67, 0.75] | 1.006 | 5.167 | 0.156 | 2.65/- | 0.62/- |
| main__wordint_b_italian_s2__f0 | italian o4 | 0.999 | 1.000 | 149 | 10/10 | 1.797 | 0.737 [0.68, 0.79] | 1.005 | 5.197 | 0.156 | 2.67/- | 0.63/- |
| main__wordint_b_latin_s1__f0 | latin o4 | 0.937 | 1.000 | -22960 | 3/10 | 1.110 | 1.189 [1.15, 1.22] | 1.273 | 4.393 | 0.012 | 2.53/- | 0.96/- |
| main__wordint_b_latin_s2__f0 | latin o4 | 1.000 | 1.000 | 0 | 1/10 | 1.558 | 0.966 [0.93, 1.01] | 1.065 | 4.817 | 0.026 | 2.50/- | 0.76/- |
| main__wordint_c_italian_s1__f0 | italian o4 | 0.999 | 1.000 | 176 | 7/10 | 1.026 | 0.828 [0.79, 0.87] | 0.990 | 3.467 | 0.119 | 1.81/- | 0.74/- |
| main__wordint_c_italian_s2__f0 | italian o4 | 0.999 | 1.000 | 249 | 5/10 | 1.048 | 0.814 [0.78, 0.85] | 0.983 | 3.525 | 0.120 | 1.83/- | 0.71/- |
| main__wordint_c_latin_s1__f0 | latin o4 | 0.360 | 1.000 | -12163 | 1/10 | 0.367 | 1.367 [1.33, 1.41] | 1.115 | 2.630 | 0.014 | 1.61/- | 1.19/- |
| main__wordint_c_latin_s2__f0 | latin o4 | 0.345 | 1.000 | -18797 | 9/10 | 0.385 | 1.443 [1.40, 1.49] | 1.115 | 2.635 | 0.025 | 1.58/- | 1.26/- |
| null__null_glyph_markov__latin | latin o4 | - | - | - | 1/10 | 0.027 | 2.093 [2.05, 2.14] | 1.481 | - | - | -/- | -/- |
| null__null_glyph_markov_r1__latin | latin o4 | - | - | - | 1/10 | -0.005 | 2.110 [2.08, 2.14] | 1.454 | - | - | -/- | -/- |
| null__null_line_shuffle__italian | italian o4 | - | - | - | 1/10 | 0.249 | 1.940 [1.86, 2.00] | 1.432 | - | - | -/- | -/- |
| null__null_line_shuffle__latin | latin o4 | - | - | - | 1/10 | 0.123 | 2.067 [2.03, 2.11] | 1.447 | - | - | -/- | -/- |
| null__null_line_shuffle_r1__latin | latin o4 | - | - | - | 1/10 | 0.103 | 2.076 [2.03, 2.15] | 1.443 | - | - | -/- | -/- |
| null__null_token_bag__latin | latin o4 | - | - | - | 1/10 | 0.117 | 2.241 [2.20, 2.28] | 1.413 | - | - | -/- | -/- |
| null__null_tokmarkov__italian | italian o4 | - | - | - | 1/10 | 0.234 | 2.237 [2.19, 2.27] | 1.427 | - | - | -/- | -/- |
| null__null_tokmarkov__latin | latin o4 | - | - | - | 1/10 | 0.085 | 2.386 [2.35, 2.42] | 1.404 | 3.810 | -0.008 | 3.06/- | 2.10/- |
| null__null_tokmarkov_r1__latin | latin o4 | - | - | - | 1/10 | -0.006 | 2.452 [2.41, 2.49] | 1.478 | - | - | -/- | -/- |
| wrong__wordint_a_italian_s1__german | german o4 | 0.086 | 1.000 | 103461 | 1/10 | 0.425 | 2.477 [2.43, 2.51] | 1.331 | - | - | -/- | -/- |
| wrong__wordint_a_italian_s1__latin | latin o4 | 0.209 | 1.000 | 38956 | 1/10 | 0.074 | 2.828 [2.78, 2.87] | 1.528 | - | - | -/- | -/- |
| wrong__wordint_a_latin_s1__german | german o4 | 0.153 | 1.000 | 82376 | 1/10 | 0.327 | 2.438 [2.38, 2.49] | 1.412 | - | - | -/- | -/- |
| wrong__wordint_a_latin_s1__italian | italian o4 | 0.224 | 1.000 | 76488 | 1/10 | -0.407 | 3.171 [3.12, 3.23] | 1.974 | - | - | -/- | -/- |
| wrong__wordint_b_latin_s1__german | german o4 | 0.150 | 1.000 | 83923 | 1/10 | 0.319 | 1.980 [1.94, 2.02] | 1.420 | - | - | -/- | -/- |
| wrong__wordint_b_latin_s1__italian | italian o4 | 0.211 | 1.000 | 77052 | 1/10 | -0.446 | 2.745 [2.70, 2.79] | 1.979 | - | - | -/- | -/- |
| wrong__wordint_c_italian_s1__german | german o4 | 0.129 | 1.000 | 47677 | 1/10 | 0.441 | 1.412 [1.39, 1.43] | 1.093 | - | - | -/- | -/- |
| wrong__wordint_c_latin_s1__german | german o4 | 0.079 | 1.000 | 65591 | 1/10 | 0.384 | 1.350 [1.31, 1.39] | 1.110 | - | - | -/- | -/- |
| wrong__wordint_c_latin_s1__italian | italian o4 | 0.098 | 1.000 | 83943 | 3/10 | 0.444 | 1.290 [1.24, 1.33] | 1.112 | - | - | -/- | -/- |

## Split-half key agreement

| run | lm | agree | chance | kappa | units | weight share |
|---|---|---|---|---|---|---|
