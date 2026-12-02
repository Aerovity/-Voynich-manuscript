# A5 step 1 summary (prereg/A5.yaml)

Verdict: **killed** (power holds and no cell passes step 1; limited to homophonic ciphers of the Naibbe type,
i.e. many strings per letter with one or two letters per token; says nothing about plain homophonic or
nomenclator ciphers, which score above zero on this statistic). Step 2 not run.

Preprocessing for every text: paragraph loci only (A4 `paragraph_only`), page join, drop = first/last token of
each locus removed. Manuscript pages from load_pages("fit") only. classes.py sha256 unchanged (44447f55...).

## Controls (D_cls = min_K class-o2 bits - min(unit bigram, trigram), threshold -0.70)
| group | runs | passing | D_cls range |
|---|---|---|---|
| must-pass Naibbe (latin, italian x2 seeds, german, english; folds 0,1; untied_keep) | 12 | 12 | -1.117 .. -0.917 |
| two-dialect plant, tied_keep, folds 0,1 | 2 | 2 | -1.203, -1.182 |
| must-not-pass (8 library plants + Naibbe latin unit-shuffled), fold 0 | 9 | 0 | -0.575 (verbose_italian) .. +0.193 |
| reported: Naibbe tokens shuffled within lines (latin, italian) | 2 | - | -0.579, -0.561 |
| nulls, 10 texts x 4 cells x 2 folds | 80 | - | -0.398 .. -0.083 |
Power: 12/12 and 0/9 -> holds. Restarts at best likelihood: 4/4 in 464 of 525 control runs (3/4: 48, 2/4: 12, 1/4: 1).

## Manuscript
| cell | fold | D_cls | best K | K curve o2 bits (15,20,23,26,30) | nulls min / median / max | pass | D - D(tokshuf) |
|---|---|---|---|---|---|---|---|
| untied_keep | 0 | -0.230 | 15 | 6.18 6.28 6.25 6.32 6.35 | -0.398 / -0.298 / -0.140 | no | +0.080 |
| untied_keep | 1 | -0.203 | 15 | 6.06 6.14 6.15 6.18 6.22 | -0.384 / -0.297 / -0.147 | no | +0.067 |
| untied_drop | 0 | -0.164 | 15 | 5.66 5.70 5.71 5.77 5.83 | -0.298 / -0.274 / -0.124 | no | +0.077 |
| untied_drop | 1 | -0.111 | 15 | 5.51 5.58 5.61 5.64 5.64 | -0.347 / -0.221 / -0.102 | no | +0.075 |
| tied_keep | 0 | -0.290 | 15 | 6.12 6.17 6.21 6.27 6.30 | -0.374 / -0.337 / -0.103 | no | +0.060 |
| tied_keep | 1 | -0.232 | 15 | 6.03 6.07 6.11 6.10 6.17 | -0.374 / -0.338 / -0.131 | no | +0.093 |
| tied_drop | 0 | -0.226 | 15 | 5.60 5.66 5.74 5.75 5.75 | -0.398 / -0.261 / -0.093 | no | +0.058 |
| tied_drop | 1 | -0.176 | 15 | 5.44 5.51 5.50 5.56 5.60 | -0.304 / -0.276 / -0.083 | no | +0.060 |

Token-shuffle decomposition (fold 0, untied_keep): Naibbe latin D -0.938, tokshuf -0.579, difference -0.359;
Naibbe italian -1.045 / -0.561 / -0.484. Manuscript: the within-line token shuffle LOWERS D_cls by 0.06-0.09 in
every cell (difference +0.06..+0.09), i.e. the class structure found carries no cross-token sequential
information beyond what a shuffle gives; in the Naibbe plants token order is worth 0.36-0.48 bits/unit.
The manuscript K curve has its minimum at the smallest K (15) everywhere, with no knee near 20-30.
Manuscript D_cls sits inside the null range (between null min and max) in all 8 cell-folds.

Cost: Modal $0.44 (controls) + $0.07 (manuscript) + $0.001 (smoke) = $0.51.
