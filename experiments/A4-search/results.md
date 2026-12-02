# A4-search results (plants and nulls only; no manuscript page touched)

Scope sizes: A = 56, B = 41 paragraph pages (from the A4 run ids `__first56` / `__first41`). Half A = 28.
Success of a start/run = held-out letter accuracy >= 0.90 (truth used only for this report, never for selection).
Selection among starts is by training objective only (Key.score). Scoring unchanged (cell_job, D = J - J_ngram).

## 1. Diagnosis (idea 1; existing annealer, 8 single-restart runs each, `runs/diag_*.json`)

| case | V | train units | found objectives | true-key objective | acc dev | relabelled agreement | pure-group share |
|---|---|---|---|---|---|---|---|
| plant_naibbe_latin, para, fold 0 | 322 | 20,737 | 762 - 1,751 | 9,478 | 0.07 - 0.20 | 0.31 - 0.34 | <= 0.015 |
| plant_naibbe_latin first56, fold 0 | 212 | 6,941 | 1,594 - 1,805 | **-3,850** | 0.04 - 0.10 | 0.35 - 0.42 | <= 0.05 |

- Full size: failed keys are wrong everywhere (only a third of tokens would be right even under the best
  many-to-one relabelling of the found letters), so a letter-swap move would not help. Pure search failure.
- A size: the TRUE map scores far BELOW the found keys. Cause: split2 fitted on 56*0.8 pages segments badly
  (role accuracy 0.73 at A size vs 0.97 at full size); the truth map's held-out accuracy ceiling is 0.79.
  This is an identifiability failure of the segmentation step; no search over the solve step can fix it.
  With the segmentation fitted on more ciphertext ("wide", below) or with the true segmentation the same
  search recovers the key.

## 2. Methods on the two failing cases (per-start success, CPU s per start, 1 core local)

| method | latin full para f0 | latin first56 f0 (train seg) | notes |
|---|---|---|---|
| existing annealer (1 restart) | 0/8 (A4: 0/64), ~4 s | 0/8, ~2 s | |
| EM, Baum-Welch HMM (bigram 40 it + order-3 6 it, LM power 2), harden, polish | 0/3, 10 s | not run | random-start EM keys acc 0.02 - 0.09 for LM power 1, 2, 3; EM from the true key stays there (kernel correct); fails even on the 8-letter synthetic test plant. Abandoned. |
| classes init: 30 classes (classes.py, A5-dev) -> class->letter homophonic solve -> unit-level low-T polish | **3/3**, 27.6 s (objective 10,526 > true key 9,478) | 0/3, 24 s (acc 0.08 - 0.33); italian first56 0/3 | |
| same, segmentation fitted "wide" (all plant pages except this run's dev pages; ciphertext only) | - | **3/3**, 30 s, acc 0.914 | oracle segmentation 3/3, acc 0.930 |

Ideas 2 (staged frequent-first) and 5 (parallel tempering) were not implemented: idea 4 already reached
3/3 on the full-size failing case, and the A-size failure is not a search problem.

## 3. Acceptance batch (Modal job A4-search-b01, 60 runs, robust settings below, 1 solver seed 408, 3 starts)

Rule: upper end of D 95% interval < -0.15 AND nativeness <= 1.15. Success = rule passes AND held-out acc >= 0.90.
seg train = A4 pipeline exactly (split2 fitted on the run's train pages); seg wide = split2 fitted on all
paragraph pages of the uncut plant except this run's dev pages (ciphertext only; NOT the A4 pipeline).

| group | run | seg | units | train units | starts | success | acc dev | D | D 95% | nativeness | wall s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| full | plant_naibbe_latin / latin / f0 | train | 322 | 20737 | 3 | 1 | 0.962 | -0.476 | [-0.551, -0.393] | 1.085 | 52 |
| full | plant_naibbe_latin / latin / f1 | train | 319 | 20158 | 3 | 1 | 0.933 | -0.418 | [-0.472, -0.373] | 1.103 | 41 |
| full | plant_naibbe_latin_s409 / latin / f0 | train | 320 | 20677 | 3 | 1 | 0.965 | -0.600 | [-0.660, -0.531] | 1.032 | 51 |
| full | plant_naibbe_latin_s409 / latin / f1 | train | 310 | 20068 | 3 | 1 | 0.952 | -0.498 | [-0.558, -0.433] | 1.055 | 59 |
| full | plant_naibbe_italian / italian / f0 | train | 311 | 20786 | 3 | 1 | 0.969 | -0.586 | [-0.675, -0.502] | 1.081 | 56 |
| full | plant_naibbe_italian / italian / f1 | train | 315 | 20077 | 3 | 1 | 0.968 | -0.520 | [-0.602, -0.428] | 1.102 | 46 |
| full | plant_naibbe_italian_s409 / italian / f0 | train | 317 | 20772 | 3 | 1 | 0.971 | -0.545 | [-0.614, -0.466] | 1.072 | 49 |
| full | plant_naibbe_italian_s409 / italian / f1 | train | 316 | 20108 | 3 | 1 | 0.976 | -0.588 | [-0.635, -0.503] | 1.070 | 50 |
| size_A | plant_naibbe_latin__first56 / latin / f0 | train | 212 | 6941 | 3 | 0 | 0.076 | -0.023 | [-0.129, +0.067] | 1.222 | 37 |
| size_A | plant_naibbe_latin__first56 / latin / f0 | wide | 261 | 5963 | 3 | 1 | 0.913 | -0.623 | [-0.718, -0.516] | 1.139 | 42 |
| size_A | plant_naibbe_latin__first56 / latin / f1 | train | 206 | 7206 | 3 | 0 | 0.098 | +0.131 | [+0.004, +0.289] | 1.230 | 42 |
| size_A | plant_naibbe_latin__first56 / latin / f1 | wide | 267 | 6126 | 3 | 1 | 0.904 | -0.528 | [-0.634, -0.414] | 1.139 | 42 |
| size_A | plant_naibbe_italian__first56 / italian / f0 | train | 203 | 6807 | 3 | 0 | 0.117 | -0.003 | [-0.110, +0.097] | 1.226 | 38 |
| size_A | plant_naibbe_italian__first56 / italian / f0 | wide | 259 | 5936 | 3 | 1 | 0.928 | -0.711 | [-0.820, -0.601] | 1.141 | 44 |
| size_A | plant_naibbe_italian__first56 / italian / f1 | train | 214 | 6699 | 3 | 0 | 0.748 | +0.127 | [-0.047, +0.337] | 1.290 | 43 |
| size_A | plant_naibbe_italian__first56 / italian / f1 | wide | 262 | 6065 | 3 | 1 | 0.950 | -0.746 | [-0.884, -0.598] | 1.121 | 47 |
| size_B | plant_naibbe_latin__first41 / latin / f0 | train | 189 | 5498 | 3 | 0 | 0.076 | +0.057 | [-0.108, +0.198] | 1.207 | 37 |
| size_B | plant_naibbe_latin__first41 / latin / f0 | wide | 239 | 4497 | 3 | 0 | 0.884 | -0.347 | [-0.566, -0.034] | 1.189 | 39 |
| size_B | plant_naibbe_latin__first41 / latin / f1 | train | 173 | 4532 | 3 | 0 | 0.066 | +0.037 | [-0.031, +0.101] | 1.207 | 37 |
| size_B | plant_naibbe_latin__first41 / latin / f1 | wide | 221 | 3719 | 3 | 0 | 0.763 | -0.214 | [-0.312, -0.104] | 1.245 | 41 |
| size_B | plant_naibbe_italian__first41 / italian / f0 | train | 197 | 5103 | 3 | 0 | 0.642 | +0.528 | [+0.379, +0.704] | 1.386 | 31 |
| size_B | plant_naibbe_italian__first41 / italian / f0 | wide | 249 | 4512 | 3 | 1 | 0.927 | -0.658 | [-0.841, -0.436] | 1.132 | 42 |
| size_B | plant_naibbe_italian__first41 / italian / f1 | train | 179 | 4465 | 3 | 0 | 0.075 | +0.076 | [-0.015, +0.165] | 1.280 | 35 |
| size_B | plant_naibbe_italian__first41 / italian / f1 | wide | 227 | 3772 | 3 | 0 | 0.893 | -0.572 | [-0.703, -0.464] | 1.224 | 42 |
| size_halfA | plant_naibbe_latin__first28 / latin / f0 | wide | 193 | 2855 | 3 | 0 | 0.502 | +0.532 | [+0.303, +0.767] | 1.512 | 38 |
| size_halfA | plant_naibbe_latin__first28 / latin / f0 | train | 148 | 3501 | 3 | 0 | 0.089 | +0.185 | [+0.066, +0.337] | 1.230 | 32 |
| size_halfA | plant_naibbe_latin__first28 / latin / f1 | wide | 178 | 2439 | 3 | 0 | 0.321 | +0.365 | [+0.239, +0.499] | 1.435 | 41 |
| size_halfA | plant_naibbe_latin__first28 / latin / f1 | train | 140 | 2988 | 3 | 0 | 0.096 | +0.096 | [+0.010, +0.181] | 1.245 | 34 |
| size_halfA | plant_naibbe_italian__first28 / italian / f0 | wide | 207 | 2875 | 3 | 0 | 0.800 | -0.078 | [-0.306, +0.135] | 1.351 | 40 |
| size_halfA | plant_naibbe_italian__first28 / italian / f0 | train | 163 | 3394 | 3 | 0 | 0.058 | +0.003 | [-0.083, +0.103] | 1.275 | 37 |
| size_halfA | plant_naibbe_italian__first28 / italian / f1 | wide | 192 | 2482 | 3 | 0 | 0.015 | +0.467 | [+0.301, +0.653] | 1.556 | 31 |
| size_halfA | plant_naibbe_italian__first28 / italian / f1 | train | 149 | 2990 | 3 | 0 | 0.076 | +0.100 | [+0.028, +0.189] | 1.275 | 18 |
| wrong_language | plant_naibbe_latin / german / f0 | train | 322 | 20737 | 3 | 0 | 0.339 | +0.232 | [+0.171, +0.286] | 1.266 | 42 |
| wrong_language | plant_naibbe_latin / italian / f0 | train | 322 | 20737 | 3 | 0 | 0.307 | +0.548 | [+0.458, +0.653] | 1.417 | 38 |
| wrong_language | plant_naibbe_latin_s409 / german / f0 | train | 320 | 20677 | 3 | 0 | 0.326 | +0.245 | [+0.198, +0.285] | 1.263 | 37 |
| wrong_language | plant_naibbe_latin_s409 / italian / f0 | train | 320 | 20677 | 3 | 0 | 0.267 | +0.533 | [+0.466, +0.614] | 1.401 | 40 |
| wrong_language | plant_naibbe_italian / german / f0 | train | 311 | 20786 | 3 | 0 | 0.168 | +0.212 | [+0.127, +0.292] | 1.255 | 42 |
| wrong_language | plant_naibbe_italian / latin / f0 | train | 311 | 20786 | 3 | 0 | 0.796 | +0.242 | [+0.132, +0.335] | 1.279 | 37 |
| wrong_language | plant_naibbe_italian_s409 / german / f0 | train | 317 | 20772 | 3 | 0 | 0.210 | +0.281 | [+0.241, +0.321] | 1.263 | 40 |
| wrong_language | plant_naibbe_italian_s409 / latin / f0 | train | 317 | 20772 | 3 | 0 | 0.422 | +0.207 | [+0.173, +0.242] | 1.242 | 41 |
| null | null_line_shuffle / latin / f0 | train | 446 | 23133 | 3 | 0 |  | +0.444 | [+0.361, +0.529] | 1.285 | 55 |
| null | null_line_shuffle / italian / f0 | train | 446 | 23133 | 3 | 0 |  | +0.296 | [+0.201, +0.399] | 1.269 | 57 |
| null | null_line_shuffle / german / f0 | train | 446 | 23133 | 3 | 0 |  | +0.334 | [+0.270, +0.405] | 1.229 | 55 |
| null | null_line_shuffle / hebrew / f0 | train | 446 | 23133 | 3 | 0 |  | +0.455 | [+0.373, +0.548] | 1.161 | 60 |
| null | null_line_shuffle_r1 / latin / f0 | train | 446 | 23133 | 3 | 0 |  | +0.449 | [+0.333, +0.556] | 1.280 | 60 |
| null | null_line_shuffle_r1 / italian / f0 | train | 446 | 23133 | 3 | 0 |  | +0.317 | [+0.194, +0.430] | 1.290 | 55 |
| null | null_line_shuffle_r1 / german / f0 | train | 446 | 23133 | 3 | 0 |  | +0.328 | [+0.226, +0.433] | 1.234 | 60 |
| null | null_line_shuffle_r1 / hebrew / f0 | train | 446 | 23133 | 3 | 0 |  | +0.385 | [+0.294, +0.485] | 1.157 | 61 |
| null | null_glyph_markov / latin / f0 | train | 505 | 21406 | 3 | 0 |  | +0.405 | [+0.363, +0.446] | 1.331 | 62 |
| null | null_glyph_markov / italian / f0 | train | 505 | 21406 | 3 | 0 |  | +0.296 | [+0.244, +0.345] | 1.334 | 61 |
| null | null_glyph_markov / german / f0 | train | 505 | 21406 | 3 | 0 |  | +0.171 | [+0.101, +0.239] | 1.234 | 69 |
| null | null_glyph_markov / hebrew / f0 | train | 505 | 21406 | 3 | 0 |  | +0.313 | [+0.260, +0.358] | 1.193 | 70 |
| null | null_glyph_markov_r1 / latin / f0 | train | 433 | 22768 | 3 | 0 |  | +0.377 | [+0.330, +0.428] | 1.270 | 60 |
| null | null_glyph_markov_r1 / italian / f0 | train | 433 | 22768 | 3 | 0 |  | +0.235 | [+0.185, +0.290] | 1.260 | 59 |
| null | null_glyph_markov_r1 / german / f0 | train | 433 | 22768 | 3 | 0 |  | +0.281 | [+0.233, +0.325] | 1.200 | 61 |
| null | null_glyph_markov_r1 / hebrew / f0 | train | 433 | 22768 | 3 | 0 |  | +0.390 | [+0.345, +0.430] | 1.173 | 60 |
| null | null_token_bag / latin / f0 | train | 447 | 23600 | 3 | 0 |  | +0.456 | [+0.414, +0.494] | 1.222 | 62 |
| null | null_token_bag / italian / f0 | train | 447 | 23600 | 3 | 0 |  | +0.393 | [+0.352, +0.434] | 1.243 | 59 |
| null | null_token_bag / german / f0 | train | 447 | 23600 | 3 | 0 |  | +0.452 | [+0.422, +0.491] | 1.202 | 58 |
| null | null_token_bag / hebrew / f0 | train | 447 | 23600 | 3 | 0 |  | +0.511 | [+0.473, +0.548] | 1.141 | 61 |

### Counts

- full size, paragraph only: 8/8 (A4 annealer: 6/8)
- A size (56 pages): seg train 0/4, seg wide 4/4
- B size (41 pages): seg train 0/4, seg wide 1/4
- half A (28 pages): seg train 0/4, seg wide 0/4
- negative controls passing the rule: 0/28 (wrong language D +0.207..+0.548, nat 1.242..1.417; nulls D +0.171..+0.511, nat 1.141..1.334; smallest null D upper end +0.239)
- Modal cost: 0.056 USD (batch 0.055 + smoke)

## 4. Recommended procedure

`voynich.solvers.robust.solve` (drop-in for homophonic.solve; wrapper `robust.pipeline` / `robust.run_one`) with
`robust = {init: classes, n_classes: 30, starts: 3, final_top: 1, class_restarts: 2, class_ils_iters: 30,
class_time_s: 40, class_solve_restarts: 8, class_solve_ipu: 3000, polish_t0: 0.3, polish_iters_per_unit: 600}`
and roles (W/P/S from the unit name). Starts selected by training objective. Cost: 35-70 s wall per run on one
Modal core (full size ~50 s, nulls ~60 s), ~0.001 USD per run. All 3 starts reached the same objective in
every full-size plant run, so 3 starts is ample.

For Currier-scope solves the segmentation must be fitted on more ciphertext than the scope's own train pages
(seg wide). This changes the pipeline's segmentation step (outside my lane; PI decision, needs a prereg change).

## 5. Size limit

- seg train: fails at A size and below (identifiability: truth key scores below found keys).
- seg wide: works at 56 pages (4/4); at 41 pages 1/4 success, the other three near (acc 0.76-0.89; one has
  D upper -0.46 but nativeness 1.22); fails at 28 (0/4, acc 0.02-0.80), 20 and 14 pages (local, 0/2 each).
- So the smallest working size is about 56 paragraph pages (~6,000 train units); 41 pages is marginal.
