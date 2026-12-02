# A4c-dev results (in progress)

Plants and nulls only. Status: batch A4c-dev-var-main-tm-083827 complete (1,052/1,052 ok, 2.19 USD actual). analyze.py output: analysis.md
(every unit row: D [95% CI], nativeness, accuracy, split-half kappa, specificity, excess), analysis.json.

## Result: NO rule found (config A)
No rule on one or two of {D, D_hi, nativeness, kappa, specificity, excess} passes >= 7 of 8 matched plants on
both folds with zero null (at any of 7 models) and zero wrong-language passes. Best separation: kappa > 0.60
passes 4/8 (the 4 Italian plants, both folds); margin: lowest passing Italian kappa 0.75 vs best null/wrong 0.56;
Latin plants have kappa 0.06-0.64 and fail.
- Plants at true model: D +0.34..+0.62, nativeness 1.26-1.36, acc 0.37-0.81, kappa 0.06-0.87.
- Wrong language (german / other Romance): D +0.23..+0.94, nativeness 1.19-1.47, acc 0.06-0.31, kappa -0.10..+0.56.
- Nulls (all models): D -0.11..+2.31, nativeness 1.00-1.33, kappa -0.11..+0.50, spec -0.30..+0.35, excess -1.79..-0.45.
- Specificity fails: on the plants the true model's D is NOT below other groups' median (spec -0.20..+0.20).
- Excess over own token-Markov null fails: plants -1.15..-1.97, wrong language -0.98..-2.32, nulls down to -1.79.
- Accuracy separates true from wrong language cleanly (min true 0.37 vs max wrong 0.31) but needs the truth.

## Solver variants (8 matched plants, true model, both folds; mean / min held-out letter accuracy)
A (A4b) 0.725 / 0.373; o4 0.788 / 0.766; mc3 0.704 / 0.125; long 0.618 / 0.051; all 0.764 / 0.140.
o4 (order-3 solve + order-4 polish) is the only improvement (it removes the low-accuracy failures) but its D
(+0.72 mean) and nativeness (1.64) are worse; o4 was NOT run on nulls/wrong language, so no o4 rule was tested.

Control set: 8 matched plants (P-hard m1/m2 Latin/Italian + 4 new with cipher seed 409 and a mid-corpus
plaintext); nulls: 5 A4b nulls, 3 A3 token-Markov nulls, 6 constructed nulls (token-Markov, within-line shuffle,
glyph Markov of latin_m1 and italian_m2); wrong language: each matched plant with german and with the other Romance model.

## Pipeline settings (config A = A4b unchanged; pin in a prereg)
```
{"remote_fn": "voynich.solvers.hard2:run_one", "preprocessing": "A4 paragraph_only(edges=keep)",
 "split": {"inner_split": "k=5, seed 408", "folds": [0, 1]}, "segmentation": "fit_split2(train tokens, mode=eva, lam=1.0)",
 "min_count": 5, "lm": "<lang>.nospace.o3.npz (novowel: <lang>.nospace-novowel.o3.npz)",
 "robust": {"init": "classes", "n_classes": 30, "starts": 3, "final_top": 1, "class_restarts": 2, "class_ils_iters": 30,
            "class_time_s": 40, "class_solve_restarts": 8, "class_solve_ipu": 3000, "polish_t0": 0.3,
            "polish_iters_per_unit": 600, "time_limit_s": 780},
 "solver_seeds": [408, 409], "seed_choice": "max solver_objective_fit (training)",
 "split_half": {"halves": "random permutation of training pages, rng [408, fold, 7]", "half_time_s": 240},
 "models": ["latin", "italian", "german", "old_french", "hebrew", "latin_nv", "italian_nv"],
 "token_markov_null": "order-1 whole-token chain within lines, rng [408, 301], same skeleton"}
```
Variants (plants only): o4 = o3 robust solve then polish (final_iters_per_unit 2000) under <lang>.nospace.o4;
mc3 = min_count 3; long = starts 6, class_solve_restarts 16, polish_iters_per_unit 1500; all = o4 + mc3 + long.

SHA-256: hard2.py acce1cb7a819afcc62a40a37af3b6a1b6823002dd7b123a965c47301480c136f; run.py 00278328083635313c12de9a8eed0e0ab3f556bed54a80574ac4134317b2a154;
make_texts.py e807e5e42df87810ead1204e8ad6273e0c17121ca568ef2811d954b99e2dff07; analyze.py 3173d554373ee8fef3d4d8048e4ea940b38f05b4c2ab0fb4337049467a16aabd;
tests/test_hard2.py 9701c195289c13ced5e088b18b042c0ed5f7ad7a75a7187954968cfea81eb406. robust/classes/twopart/split2 hashes recorded in every run JSON.
