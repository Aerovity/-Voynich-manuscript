# W2-s power curve — homophonic solver on planted real-language ciphers

git 6577b25b4d, seed 408, solver order 3, 2 restarts x 500 SA moves per unit (control: 1 restart), held-out cipher 10000 symbols. Wall clock 283.6 s on 4 processes; solver CPU 753 s.

Design: model on train half A, plants from train half B, held-out cipher from the 10% held-out split. Corpora: latin (sha256 95494d284779, alphabet 23), italian (sha256 ab913991492b, alphabet 21).

**Cells with text accuracy >= 0.9: 53/56 (Wilson 95% CI 0.85-0.98).** In those cells held-out bits/symbol of the recovered key minus the true key: max 0.004; shuffled-control minus recovered: mean 3.01, min 1.39 bits/symbol.

Columns: unit acc = share of unit types mapped to their true symbol (space/NULL included); text acc = share of cipher tokens decoded correctly; bits = held-out cross-entropy per decoded symbol (incl. one end-of-line per line) under the half-A model for the recovered key, the true key, and a key fitted to a within-line-shuffled copy of the fit ciphertext; ctrl acc = unit accuracy of that control key; restarts = run (how many reached the best score within 1 bit).

| lang | set | spaces | M | length | unit acc | text acc | bits rec | bits true | bits shuf | ctrl acc | s | restarts | moves/s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| italian | plain | lm | 30 | 10k | 1.000 | 1.000 | 2.622 | 2.622 | 6.578 | 0.167 | 0.6 | 2 (2 at best) | 58k |
| italian | plain | lm | 30 | 30k | 1.000 | 1.000 | 2.593 | 2.593 | 6.202 | 0.133 | 1.1 | 2 (1 at best) | 31k |
| italian | plain | lm | 30 | 100k | 1.000 | 1.000 | 2.590 | 2.590 | 6.451 | 0.200 | 1.6 | 2 (2 at best) | 25k |
| italian | plain | lm | 60 | 10k | 1.000 | 1.000 | 2.640 | 2.640 | 7.072 | 0.133 | 1.6 | 2 (2 at best) | 40k |
| italian | plain | lm | 60 | 30k | 1.000 | 1.000 | 2.626 | 2.626 | 6.985 | 0.067 | 3.9 | 2 (2 at best) | 17k |
| italian | plain | lm | 60 | 100k | 1.000 | 1.000 | 2.594 | 2.594 | 6.877 | 0.033 | 7.8 | 2 (2 at best) | 8k |
| italian | plain | lm | 120 | 10k | 1.000 | 1.000 | 2.655 | 2.655 | 7.088 | 0.050 | 2.0 | 2 (2 at best) | 62k |
| italian | plain | lm | 120 | 30k | 1.000 | 1.000 | 2.623 | 2.623 | 7.025 | 0.067 | 5.2 | 2 (1 at best) | 25k |
| italian | plain | lm | 120 | 100k | 1.000 | 1.000 | 2.650 | 2.650 | 6.985 | 0.067 | 15.5 | 2 (1 at best) | 9k |
| italian | plain | lm | 240 | 10k | 1.000 | 1.000 | 2.634 | 2.634 | 7.130 | 0.075 | 3.0 | 2 (2 at best) | 84k |
| italian | plain | lm | 240 | 30k | 1.000 | 1.000 | 2.635 | 2.635 | 7.046 | 0.083 | 6.6 | 2 (2 at best) | 39k |
| italian | plain | lm | 240 | 100k | 1.000 | 1.000 | 2.592 | 2.592 | 7.066 | 0.067 | 20.0 | 2 (2 at best) | 13k |
| italian | plain | none | 30 | 10k | 1.000 | 1.000 | 2.972 | 2.972 | 5.177 | 0.133 | 0.9 | 2 (2 at best) | 36k |
| italian | plain | none | 30 | 30k | 1.000 | 1.000 | 2.947 | 2.947 | 5.342 | 0.067 | 1.4 | 2 (2 at best) | 25k |
| italian | plain | none | 30 | 100k | 1.000 | 1.000 | 2.942 | 2.942 | 5.295 | 0.133 | 2.5 | 2 (2 at best) | 15k |
| italian | plain | none | 60 | 10k | 1.000 | 1.000 | 3.000 | 3.000 | 5.400 | 0.167 | 1.7 | 2 (2 at best) | 37k |
| italian | plain | none | 60 | 30k | 1.000 | 1.000 | 2.941 | 2.941 | 5.447 | 0.117 | 3.4 | 2 (2 at best) | 20k |
| italian | plain | none | 60 | 100k | 1.000 | 1.000 | 3.029 | 3.029 | 5.354 | 0.167 | 9.2 | 2 (2 at best) | 7k |
| italian | plain | none | 120 | 10k | 1.000 | 1.000 | 2.971 | 2.971 | 5.438 | 0.117 | 2.0 | 2 (2 at best) | 61k |
| italian | plain | none | 120 | 30k | 1.000 | 1.000 | 2.974 | 2.974 | 5.454 | 0.075 | 4.6 | 2 (2 at best) | 28k |
| italian | plain | none | 120 | 100k | 0.025 | 0.018 | 4.233 | 2.931 | 5.364 | 0.092 | 16.7 | 2 (1 at best) | 8k |
| italian | plain | none | 240 | 10k | 1.000 | 1.000 | 2.984 | 2.984 | 5.601 | 0.096 | 2.4 | 2 (2 at best) | 103k |
| italian | plain | none | 240 | 30k | 1.000 | 1.000 | 2.960 | 2.960 | 5.465 | 0.092 | 6.3 | 2 (2 at best) | 40k |
| italian | plain | none | 240 | 100k | 1.000 | 1.000 | 2.983 | 2.983 | 5.352 | 0.079 | 18.6 | 2 (2 at best) | 14k |
| italian | 2 keys | lm | 60 | 30k | 1.000 | 1.000 | 2.598 | 2.598 | 7.070 | 0.067 | 3.7 | 2 (2 at best) | 35k |
| italian | 2 keys | lm | 120 | 30k | 1.000 | 1.000 | 2.611 | 2.611 | 7.059 | 0.079 | 4.6 | 2 (1 at best) | 56k |
| italian | nulls10% | lm | 60 | 30k | 1.000 | 1.000 | 2.591 | 2.591 | 6.941 | 0.106 | 23.5 | 2 (2 at best) | 5k |
| italian | nulls10% | lm | 120 | 30k | 1.000 | 1.000 | 2.652 | 2.652 | 6.965 | 0.121 | 24.6 | 2 (2 at best) | 9k |
| latin | plain | lm | 30 | 10k | 0.185 | 0.224 | 4.203 | 2.862 | 5.988 | 0.000 | 0.5 | 2 (1 at best) | 59k |
| latin | plain | lm | 30 | 30k | 0.966 | 1.000 | 3.002 | 2.998 | 5.735 | 0.034 | 0.9 | 2 (1 at best) | 38k |
| latin | plain | lm | 30 | 100k | 1.000 | 1.000 | 2.867 | 2.867 | 5.989 | 0.034 | 16.9 | 2 (2 at best) | 2k |
| latin | plain | lm | 60 | 10k | 1.000 | 1.000 | 2.941 | 2.942 | 6.189 | 0.069 | 1.6 | 2 (2 at best) | 38k |
| latin | plain | lm | 60 | 30k | 0.983 | 1.000 | 3.028 | 3.028 | 6.086 | 0.034 | 3.2 | 2 (1 at best) | 20k |
| latin | plain | lm | 60 | 100k | 1.000 | 1.000 | 2.877 | 2.877 | 6.038 | 0.051 | 22.9 | 2 (2 at best) | 3k |
| latin | plain | lm | 120 | 10k | 1.000 | 1.000 | 2.929 | 2.936 | 6.181 | 0.119 | 2.2 | 2 (1 at best) | 57k |
| latin | plain | lm | 120 | 30k | 1.000 | 1.000 | 2.965 | 2.965 | 6.130 | 0.102 | 5.0 | 2 (1 at best) | 25k |
| latin | plain | lm | 120 | 100k | 0.992 | 1.000 | 3.015 | 3.015 | 6.121 | 0.100 | 34.0 | 2 (1 at best) | 4k |
| latin | plain | lm | 240 | 10k | 1.000 | 1.000 | 2.876 | 2.874 | 6.282 | 0.059 | 2.8 | 2 (2 at best) | 89k |
| latin | plain | lm | 240 | 30k | 0.996 | 1.000 | 2.952 | 2.948 | 6.178 | 0.080 | 6.9 | 2 (1 at best) | 36k |
| latin | plain | lm | 240 | 100k | 1.000 | 1.000 | 2.962 | 2.962 | 6.228 | 0.067 | 39.1 | 2 (1 at best) | 7k |
| latin | plain | none | 30 | 10k | 1.000 | 1.000 | 3.211 | 3.211 | 4.675 | 0.034 | 0.7 | 2 (2 at best) | 45k |
| latin | plain | none | 30 | 30k | 1.000 | 1.000 | 3.249 | 3.251 | 4.764 | 0.000 | 1.5 | 2 (2 at best) | 21k |
| latin | plain | none | 30 | 100k | 1.000 | 1.000 | 3.177 | 3.177 | 4.692 | 0.036 | 2.2 | 2 (2 at best) | 16k |
| latin | plain | none | 60 | 10k | 1.000 | 1.000 | 3.163 | 3.163 | 4.852 | 0.069 | 1.3 | 2 (2 at best) | 47k |
| latin | plain | none | 60 | 30k | 0.983 | 1.000 | 3.172 | 3.172 | 4.818 | 0.017 | 4.2 | 2 (2 at best) | 15k |
| latin | plain | none | 60 | 100k | 1.000 | 1.000 | 3.197 | 3.197 | 4.587 | 0.119 | 8.7 | 2 (2 at best) | 8k |
| latin | plain | none | 120 | 10k | 1.000 | 1.000 | 3.228 | 3.229 | 4.960 | 0.093 | 1.8 | 2 (2 at best) | 67k |
| latin | plain | none | 120 | 30k | 1.000 | 1.000 | 3.294 | 3.294 | 4.789 | 0.134 | 5.3 | 2 (1 at best) | 24k |
| latin | plain | none | 120 | 100k | 0.992 | 1.000 | 3.216 | 3.216 | 4.838 | 0.109 | 16.2 | 2 (2 at best) | 8k |
| latin | plain | none | 240 | 10k | 0.996 | 1.000 | 3.217 | 3.223 | 5.161 | 0.080 | 3.1 | 2 (1 at best) | 78k |
| latin | plain | none | 240 | 30k | 1.000 | 1.000 | 3.305 | 3.305 | 5.037 | 0.076 | 7.0 | 2 (2 at best) | 36k |
| latin | plain | none | 240 | 100k | 1.000 | 1.000 | 3.201 | 3.201 | 4.968 | 0.113 | 20.3 | 2 (1 at best) | 13k |
| latin | 2 keys | lm | 60 | 30k | 0.586 | 0.618 | 3.629 | 2.942 | 6.147 | 0.137 | 4.1 | 2 (1 at best) | 31k |
| latin | 2 keys | lm | 120 | 30k | 0.996 | 1.000 | 2.861 | 2.861 | 6.221 | 0.076 | 5.7 | 2 (1 at best) | 44k |
| latin | nulls10% | lm | 60 | 30k | 1.000 | 1.000 | 2.854 | 2.854 | 6.184 | 0.092 | 25.8 | 2 (2 at best) | 4k |
| latin | nulls10% | lm | 120 | 30k | 1.000 | 1.000 | 3.017 | 3.016 | 6.154 | 0.138 | 27.2 | 2 (2 at best) | 8k |

<!-- notes -->
## Notes

- **Where recovery holds:** 53/56 cells reach text accuracy 1.000 (unit accuracy >= 0.966; the misses are
  rare units). This covers M = 30-240, 10k-100k symbols, with and without word spaces, 10% nulls and two
  keys, in Latin and Italian. Nothing in this grid is information-limited: even 10k symbols at M = 240
  (about 42 tokens per unit) is recovered.
- **Where it fails:** 3 cells (latin lm M=30 10k; italian none M=120 100k; latin 2-keys M=60 30k). All three are
  search failures, not identifiability limits: neighbouring harder cells succeed, and the failed key's
  held-out score is 0.7-1.3 bits/symbol worse than the true key's, so the held-out test flags them. Per
  restart, 91/112 restarts (81%, Wilson 95% CI 73-87%) reached the cell's best score in successful cells;
  with 2 restarts the expected cell failure rate is about 4% (observed 3/56). **Use >= 6 restarts on Modal**
  (expected failure < 0.01%) and treat disagreement between restarts as a warning.
- **Held-out separation:** recovered key minus true key <= 0.007 bits/symbol in every successful cell. A key
  fitted to the within-line-shuffled ciphertext scores 1.39-4.4 bits/symbol worse than the true key (mean 3.0);
  it is worse than a uniform code (log2 of 22-24 symbols = 4.5 bits), because a fitted wrong key makes
  confident wrong predictions. Control-key unit accuracy 0-20% (chance about 1/K to the largest letter share).
- **Not yet calibrated in the Voynich regime.** These plants are plain-text letter substitutions; their unit
  streams do NOT match the Voynich fingerprint (conditional entropy, slot structure, line effects). This
  curve shows power, not calibration in regime: matched plants come from the cipher generator once it
  can shape ciphertext to the fingerprint.
- Cut for budget: solver order 3 (not 4), 2 restarts (control 1 restart), one seed per cell, nulls and two-key
  sets only at 30k symbols with M in {60, 120} and spaces = lm. German/greek/occitan/old_french not run.
- Timing: CPU shared with other workers and 4 cells in parallel; moves/s and seconds are pessimistic and noisy.
