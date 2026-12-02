# W2-u scheme table (FIT split, 111 pages)

Seed 408; git 434438b143a999f5848ccf4884d5561d988a62fb; data {"ZL3b-n.txt": "bf5b6d4ac1e3a51b1847a9c388318d609020441ccd56984c901c32b09beccafc", "split_manifest.assignment": "474d5a353bbdae26ace0af4d00da86029e010f98b1c5d3b8e78d03fa6b9a2423"}.

Plug-in estimates in bits, within lines. MIk x = MI at distance k minus its within-line-shuffle null mean (20 shuffles; null p95 for every distance is in scheme_table.json). u/tok = non-space units per token (language rows: letters per word). `near`/`dist`: nearest language row with the same spacing (spaced vs not), z-scored Euclidean distance on log2 M, h1, h2 and excess MI at 1, 2, 5. **Nearness is descriptive only, not evidence.**

## Language rows (first 100,000 letters)

| row | M | N | u/tok | h1 | h2 | top30 | hapax | MI1 (null mean / p95) | MI2 x | MI5 x | MI10 x | near | dist |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| lang:latin:spaces | 23 | 113829 | 5.88 | 4.02 | 3.38 | 1.00 | 0.00 | 0.623 (0.005 / 0.005) | 0.223 | 0.016 | -0.001 | - | - |
| lang:latin:nospaces | 22 | 100000 | 5.88 | 3.97 | 3.47 | 1.00 | 0.00 | 0.489 (0.005 / 0.005) | 0.151 | 0.006 | -0.001 | - | - |
| lang:italian:spaces | 22 | 119978 | 4.80 | 3.91 | 3.09 | 1.00 | 0.00 | 0.819 (0.006 / 0.006) | 0.322 | 0.043 | 0.003 | - | - |
| lang:italian:nospaces | 21 | 100000 | 4.80 | 3.91 | 3.33 | 1.00 | 0.00 | 0.582 (0.006 / 0.007) | 0.169 | 0.021 | 0.001 | - | - |
| lang:german:spaces | 25 | 123282 | 4.20 | 4.04 | 3.20 | 1.00 | 0.00 | 0.836 (0.004 / 0.005) | 0.376 | 0.043 | 0.004 | - | - |
| lang:german:nospaces | 24 | 100000 | 4.20 | 4.12 | 3.48 | 1.00 | 0.00 | 0.639 (0.005 / 0.006) | 0.212 | 0.020 | 0.002 | - | - |

## Schemes, nearest to the language rows first

| row | M | N | u/tok | h1 | h2 | top30 | hapax | MI1 (null mean / p95) | MI2 x | MI5 x | MI10 x | near | dist |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| composite__bpe32__unit__none__as_written__currier-A+kinds-paragraph | 132 | 17713 | 2.26 | 4.93 | 3.45 | 0.83 | 0.34 | 1.422 (0.235 / 0.241) | 0.430 | 0.013 | -0.009 | german:spaces | 2.62 |
| composite__bpe32__unit__none__as_written__currier-B+kinds-paragraph | 120 | 36346 | 2.29 | 4.81 | 3.38 | 0.85 | 0.38 | 1.388 (0.110 / 0.114) | 0.578 | 0.025 | -0.003 | german:spaces | 2.66 |
| composite__none__unit__none__as_written__currier-A+kinds-paragraph | 100 | 26590 | 3.82 | 3.93 | 2.47 | 1.00 | 0.45 | 1.433 (0.056 / 0.058) | 0.606 | 0.071 | -0.001 | german:spaces | 2.67 |
| composite__bpe32__unit__line_initial__as_written__kinds-paragraph | 159 | 54830 | 2.26 | 4.81 | 3.44 | 0.85 | 0.40 | 1.331 (0.098 / 0.100) | 0.520 | 0.022 | -0.004 | german:spaces | 2.82 |
| composite__bpe32__unit__none__reverse_tokens__kinds-paragraph | 167 | 56348 | 2.34 | 4.84 | 3.47 | 0.85 | 0.42 | 1.328 (0.096 / 0.097) | 0.443 | 0.029 | -0.006 | german:spaces | 2.83 |
| composite__bpe16__unit__none__as_written__kinds-paragraph | 151 | 62903 | 2.71 | 4.60 | 3.17 | 0.94 | 0.46 | 1.404 (0.062 / 0.064) | 0.563 | 0.028 | -0.003 | german:spaces | 2.85 |
| composite__bpe32__unit__none__reverse_lines__kinds-paragraph | 167 | 56348 | 2.34 | 4.84 | 3.46 | 0.85 | 0.42 | 1.320 (0.096 / 0.100) | 0.514 | 0.022 | -0.005 | german:spaces | 2.87 |
| composite__bpe32__unit__none__as_written__kinds-paragraph | 167 | 56348 | 2.34 | 4.84 | 3.48 | 0.85 | 0.42 | 1.320 (0.096 / 0.098) | 0.514 | 0.021 | -0.005 | german:spaces | 2.87 |
| composite__bpe32__drop_uncertain__none__as_written__kinds-paragraph | 167 | 54948 | 2.33 | 4.91 | 3.54 | 0.85 | 0.42 | 1.326 (0.099 / 0.102) | 0.499 | 0.024 | -0.005 | german:spaces | 2.90 |
| atomic__bpe32__unit__none__as_written__kinds-paragraph | 157 | 59492 | 2.52 | 4.77 | 3.33 | 0.87 | 0.44 | 1.410 (0.080 / 0.081) | 0.554 | 0.026 | -0.004 | german:spaces | 2.93 |
| composite__bpe16__drop__none__as_written__kinds-paragraph | 150 | 47399 | 2.70 | 5.09 | 3.87 | 0.91 | 0.47 | 1.209 (0.092 / 0.095) | 0.255 | 0.002 | -0.008 | german:nospaces | 2.98 |
| composite__mdl60__unit__none__as_written__kinds-paragraph | 195 | 52927 | 2.14 | 4.99 | 3.70 | 0.81 | 0.36 | 1.251 (0.154 / 0.157) | 0.445 | 0.010 | -0.007 | german:spaces | 3.01 |
| atomic__bpe16__drop__none__as_written__kinds-paragraph | 141 | 52062 | 2.97 | 4.87 | 3.61 | 0.97 | 0.49 | 1.259 (0.073 / 0.076) | 0.439 | 0.008 | -0.009 | german:nospaces | 3.01 |
| atomic__mdl60__unit__none__as_written__kinds-paragraph | 186 | 54034 | 2.20 | 5.01 | 3.65 | 0.81 | 0.37 | 1.318 (0.143 / 0.147) | 0.506 | 0.018 | -0.004 | german:spaces | 3.04 |
| atomic__bpe16__unit__none__as_written__kinds-paragraph | 142 | 67715 | 2.98 | 4.54 | 3.01 | 0.97 | 0.49 | 1.503 (0.051 / 0.053) | 0.687 | 0.050 | -0.004 | german:spaces | 3.12 |
| atomic__bpe32__drop__none__as_written__kinds-paragraph | 156 | 43783 | 2.50 | 5.35 | 4.18 | 0.83 | 0.44 | 1.177 (0.121 / 0.123) | 0.273 | -0.001 | -0.010 | german:nospaces | 3.19 |
| atomic__bpe64__unit__none__as_written__kinds-paragraph | 189 | 52575 | 2.12 | 5.11 | 3.67 | 0.77 | 0.37 | 1.387 (0.161 / 0.164) | 0.543 | 0.021 | -0.008 | german:spaces | 3.19 |
| composite__none__drop__none__as_written__kinds-paragraph | 134 | 71213 | 4.06 | 4.00 | 2.68 | 1.00 | 0.52 | 1.302 (0.032 / 0.033) | 0.501 | 0.051 | 0.001 | german:nospaces | 3.20 |
| composite__bpe64__unit__none__as_written__kinds-paragraph | 199 | 51316 | 2.05 | 5.15 | 3.74 | 0.75 | 0.35 | 1.353 (0.182 / 0.185) | 0.500 | 0.011 | -0.008 | german:spaces | 3.22 |
| composite__none__unit__none__reverse_tokens__kinds-paragraph | 135 | 86609 | 4.06 | 3.96 | 2.41 | 1.00 | 0.52 | 1.542 (0.025 / 0.026) | 0.691 | 0.102 | 0.012 | german:spaces | 3.38 |
| atomic__mdl120__unit__none__as_written__kinds-paragraph | 246 | 48914 | 1.91 | 5.28 | 3.94 | 0.74 | 0.28 | 1.284 (0.300 / 0.303) | 0.440 | 0.006 | -0.005 | german:spaces | 3.42 |
| composite__bpe32__drop__none__as_written__kinds-paragraph | 166 | 40794 | 2.33 | 5.58 | 4.42 | 0.77 | 0.42 | 1.156 (0.152 / 0.155) | 0.197 | -0.002 | -0.013 | german:nospaces | 3.43 |
| composite__mdl120__unit__none__as_written__kinds-paragraph | 255 | 48351 | 1.88 | 5.27 | 3.97 | 0.74 | 0.27 | 1.248 (0.315 / 0.318) | 0.411 | 0.001 | -0.008 | german:spaces | 3.45 |
| composite__none__unit__none__as_written__kinds-paragraph | 135 | 86609 | 4.06 | 3.96 | 2.41 | 1.00 | 0.52 | 1.536 (0.026 / 0.027) | 0.715 | 0.132 | 0.011 | german:spaces | 3.54 |
| composite__none__unit__none__reverse_lines__kinds-paragraph | 135 | 86609 | 4.06 | 3.96 | 2.40 | 1.00 | 0.52 | 1.536 (0.026 / 0.026) | 0.715 | 0.132 | 0.011 | german:spaces | 3.54 |
| composite__none__drop_uncertain__none__as_written__kinds-paragraph | 135 | 85346 | 4.06 | 3.98 | 2.43 | 1.00 | 0.52 | 1.537 (0.026 / 0.027) | 0.718 | 0.136 | 0.012 | german:spaces | 3.56 |
| atomic__bpe128__unit__none__as_written__kinds-paragraph | 252 | 47533 | 1.83 | 5.41 | 3.98 | 0.69 | 0.27 | 1.359 (0.347 / 0.349) | 0.475 | 0.005 | -0.002 | german:spaces | 3.57 |
| composite__none__unit__line_initial__as_written__kinds-paragraph | 127 | 84426 | 3.95 | 3.94 | 2.38 | 1.00 | 0.50 | 1.558 (0.025 / 0.026) | 0.723 | 0.136 | 0.012 | german:spaces | 3.57 |
| composite__bpe128__unit__none__as_written__kinds-paragraph | 263 | 46931 | 1.80 | 5.45 | 4.01 | 0.68 | 0.27 | 1.363 (0.380 / 0.383) | 0.471 | 0.000 | -0.005 | german:spaces | 3.64 |
| atomic__mdl60__drop__none__as_written__kinds-paragraph | 185 | 38774 | 2.21 | 5.75 | 4.64 | 0.74 | 0.37 | 1.120 (0.220 / 0.227) | 0.182 | -0.003 | -0.014 | german:nospaces | 3.66 |
| composite__mdl60__drop__none__as_written__kinds-paragraph | 194 | 38520 | 2.20 | 5.76 | 4.66 | 0.73 | 0.36 | 1.112 (0.240 / 0.243) | 0.163 | 0.002 | -0.022 | german:nospaces | 3.70 |
| atomic__bpe64__drop__none__as_written__kinds-paragraph | 188 | 36790 | 2.10 | 6.00 | 4.82 | 0.68 | 0.37 | 1.178 (0.253 / 0.257) | 0.179 | -0.004 | -0.020 | german:nospaces | 3.98 |
| composite__slots__unit__none__as_written__currier-A+kinds-paragraph | 304 | 21857 | 2.98 | 4.62 | 2.80 | 0.93 | 0.44 | 1.779 (0.268 / 0.272) | 0.698 | 0.107 | -0.004 | german:spaces | 4.05 |
| composite__bpe64__drop__none__as_written__kinds-paragraph | 198 | 35619 | 2.03 | 6.12 | 4.93 | 0.66 | 0.35 | 1.193 (0.296 / 0.299) | 0.144 | -0.004 | -0.023 | german:nospaces | 4.17 |
| composite__none__unit__none__as_written__currier-B+kinds-paragraph | 88 | 57998 | 4.18 | 3.95 | 2.25 | 1.00 | 0.51 | 1.683 (0.025 / 0.026) | 0.864 | 0.184 | 0.018 | german:spaces | 4.17 |
| atomic__none__drop__none__as_written__kinds-paragraph | 125 | 87298 | 4.98 | 3.90 | 2.31 | 1.00 | 0.55 | 1.581 (0.025 / 0.025) | 0.698 | 0.085 | 0.004 | german:nospaces | 4.23 |
| atomic__none__unit__none__as_written__kinds-paragraph | 126 | 102694 | 4.98 | 3.93 | 2.13 | 1.00 | 0.55 | 1.778 (0.021 / 0.021) | 0.880 | 0.145 | 0.020 | german:spaces | 4.36 |
| atomic__mdl120__drop__none__as_written__kinds-paragraph | 245 | 33398 | 1.90 | 6.40 | 5.16 | 0.61 | 0.28 | 1.258 (0.520 / 0.525) | 0.106 | -0.003 | -0.034 | german:nospaces | 4.63 |
| composite__mdl120__drop__none__as_written__kinds-paragraph | 254 | 33134 | 1.89 | 6.44 | 5.17 | 0.60 | 0.28 | 1.292 (0.557 / 0.560) | 0.104 | 0.002 | -0.025 | german:nospaces | 4.69 |
| composite__slots__drop__none__as_written__kinds-paragraph | 520 | 55569 | 3.17 | 4.96 | 3.28 | 0.91 | 0.50 | 1.666 (0.217 / 0.220) | 0.588 | 0.041 | -0.009 | german:nospaces | 4.81 |
| atomic__slots__drop__none__as_written__kinds-paragraph | 520 | 55569 | 3.17 | 4.96 | 3.28 | 0.91 | 0.50 | 1.666 (0.217 / 0.220) | 0.588 | 0.041 | -0.009 | german:nospaces | 4.81 |
| atomic__bpe128__drop__none__as_written__kinds-paragraph | 251 | 31636 | 1.80 | 6.71 | 5.32 | 0.54 | 0.27 | 1.398 (0.611 / 0.616) | 0.092 | -0.014 | -0.051 | german:nospaces | 5.03 |
| composite__bpe128__drop__none__as_written__kinds-paragraph | 262 | 31003 | 1.77 | 6.82 | 5.37 | 0.50 | 0.27 | 1.464 (0.687 / 0.691) | 0.084 | -0.018 | -0.065 | german:nospaces | 5.20 |
| atomic__slots__unit__none__as_written__kinds-paragraph | 521 | 70965 | 3.17 | 4.64 | 2.76 | 0.93 | 0.50 | 1.844 (0.157 / 0.160) | 0.871 | 0.186 | 0.014 | german:spaces | 5.37 |
| composite__slots__unit__none__as_written__kinds-paragraph | 521 | 70965 | 3.17 | 4.64 | 2.76 | 0.93 | 0.50 | 1.844 (0.157 / 0.160) | 0.871 | 0.186 | 0.014 | german:spaces | 5.37 |
| composite__slots__unit__none__reverse_lines__kinds-paragraph | 521 | 70965 | 3.17 | 4.64 | 2.76 | 0.93 | 0.50 | 1.844 (0.158 / 0.160) | 0.871 | 0.187 | 0.014 | german:spaces | 5.38 |
| composite__slots__drop_uncertain__none__as_written__kinds-paragraph | 521 | 69702 | 3.17 | 4.68 | 2.81 | 0.93 | 0.50 | 1.842 (0.162 / 0.164) | 0.863 | 0.191 | 0.017 | german:spaces | 5.39 |
| composite__slots__unit__line_initial__as_written__kinds-paragraph | 497 | 69570 | 3.10 | 4.60 | 2.73 | 0.93 | 0.49 | 1.857 (0.154 / 0.157) | 0.884 | 0.194 | 0.017 | german:spaces | 5.42 |
| composite__slots__unit__none__reverse_tokens__kinds-paragraph | 534 | 73481 | 3.31 | 4.60 | 2.72 | 0.93 | 0.50 | 1.880 (0.151 / 0.153) | 0.924 | 0.181 | 0.014 | german:spaces | 5.50 |
| composite__slots__unit__none__as_written__currier-B+kinds-paragraph | 397 | 46881 | 3.21 | 4.59 | 2.59 | 0.93 | 0.49 | 1.963 (0.173 / 0.176) | 0.981 | 0.233 | 0.021 | german:spaces | 5.79 |

## Slot grammar

Classes (fit, atomic__slots__unit__none__as_written__kinds-paragraph): {"core": ["cfh", "ch", "ckh", "cph", "cth", "f", "k", "p", "sh", "t"], "final": ["?", "g", "iin", "in", "l", "m", "n", "r", "s", "y"], "prefix": ["?", "d", "o", "q", "s"], "vowel": ["?", "a", "d", "e", "ee", "i", "l", "o"]}

| scheme | clean-parse share | cycles |
|---|---|---|
| atomic__slots__unit__none__as_written__kinds-paragraph | 0.781 | {"1": 13695, "2": 3507, "3": 302, "4": 27, "5": 1} |
| atomic__slots__drop__none__as_written__kinds-paragraph | 0.781 | {"1": 13695, "2": 3507, "3": 302, "4": 27, "5": 1} |
| composite__slots__unit__none__as_written__kinds-paragraph | 0.781 | {"1": 13695, "2": 3507, "3": 302, "4": 27, "5": 1} |
| composite__slots__drop__none__as_written__kinds-paragraph | 0.781 | {"1": 13695, "2": 3507, "3": 302, "4": 27, "5": 1} |
| composite__slots__unit__none__as_written__currier-A+kinds-paragraph | 0.799 | {"1": 4551, "2": 1022, "3": 107, "4": 12, "5": 1} |
| composite__slots__unit__none__as_written__currier-B+kinds-paragraph | 0.763 | {"1": 8720, "2": 2480, "3": 209, "4": 17} |
| composite__slots__drop_uncertain__none__as_written__kinds-paragraph | 0.781 | {"1": 13695, "2": 3507, "3": 302, "4": 27, "5": 1} |
| composite__slots__unit__none__reverse_tokens__kinds-paragraph | 0.305 | {"1": 5349, "2": 10322, "3": 1686, "4": 161, "5": 14} |
| composite__slots__unit__none__reverse_lines__kinds-paragraph | 0.781 | {"1": 13695, "2": 3507, "3": 302, "4": 27, "5": 1} |
| composite__slots__unit__line_initial__as_written__kinds-paragraph | 0.800 | {"1": 13994, "2": 3213, "3": 253, "4": 24, "5": 1} |
