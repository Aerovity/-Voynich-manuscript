# A6c-dev results: position-class word cipher, variants d and e (plants and nulls only)

No manuscript page loaded. Split inner_split(seed 408, k=5), folds 0 and 1; solver seeds 408/409; main key per fold
= better training objective. Word space = fixed unit; lines joined per page; rare units (< 5) pooled per tag.

## 1. Plants (make_plants.py, plants/fingerprints.json); round trip 1.000 for all 8

| plant | codes/class | len_mean | distance (RMS z) | worst three (z) |
|---|---|---|---|---|
| d latin s1 / s2 | 23 glyphs (no homophones: alphabet 23 = inventory 23) | 5.86 / 5.62 | 17.9 / 17.5 | len_sd +35, len_mean +32/+28, h2 +18 / hapax -21 |
| d italian s1 / s2 | 23 glyphs (21 letters, 2 with 2 homophones) | 4.80 / 4.78 | 16.7 / 16.7 | len_sd +41/+42, h1 +20, h2 +20/+19 |
| e latin s1 / s2 | 17 (6 / 5 one-glyph codes) | 4.00 / 3.97 | 10.0 / 14.0 | hapax -21/-36, len_sd +18/+20, edge_coupling -12 / types_15k -13 |
| e italian s1 / s2 | 16 (4 one-glyph codes) | 3.88 / 3.92 | 17.3 / 17.1 | hapax -43/-41, len_sd +25/+27, types_15k -19 |
| null glyph-Markov from d latin s1 | - | 5.86 | 30.5 | len_sd +66, types_15k +44, hapax +36 |
| null glyph-Markov from e latin s1 | - | 4.01 | 12.5 | len_sd +32, hapax +17, edge_coupling -12 |

Manuscript reference len_mean 4.06. Variant e hits the token length; every plant is still 10-18 RMS z away,
dominated by token-length spread (too wide) and too few hapaxes / types (one fixed code per letter and class
makes the token inventory as small as the word inventory).

## 2. Runs
Status: Modal batch launched (528 runs). See sections below once analysed.
