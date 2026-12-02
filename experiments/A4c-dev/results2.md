# A4c-dev round 2 results (plants and nulls only)

Job A4c-dev-r2-094213: 848/848 ok, 2.26 USD measured (upper bound 2.45); the failed first attempt
A4c-dev-r2-093425 (runner smoke > 120 s) cost 0.18 USD (upper bound). Total about 2.44 USD.
Tables per text, model and fold (kappa with a 95% CI from a unit bootstrap, chance level, units compared, accuracy): analysis2.md / analysis2.json.

## Chosen config and threshold (rule fixed in the task; nothing else tuned)
Config **o4**: H = highest null-or-wrong kappa = 0.484 (null ntm_italian_m2 at latin_nv, f1; CI [0.37, 0.58]);
highest wrong = 0.437 (german plant at latin model). L = lowest separating plant kappa = 0.738.
**Threshold kappa > 0.611**, margin 0.127 on each side. 196 null rows and 76 wrong rows are all below it.
Config A: H 0.561 (wrong), L 0.659, threshold 0.610, margin 0.049. Both configs separate the same 7 texts, and o4
has the larger margin.

## Power (passes on both folds, o4)
YES: italian 105 pages (4/4 plants), german, occitan, greek (1/1 each).
NO: latin 105 pages (0/4; kappa -0.04..0.75), old_french (f0 0.07, f1 0.85), hebrew (0.05/-0.02),
latin_nv (0.03/-0.08), italian_nv (0.31/0.05), every size cut: latin and italian at 56 and 40 pages (kappa <= 0.29;
accuracy 0.05-0.14, so the solver itself fails at these sizes).
Caveat: kappa measures whether the two half-keys agree, not whether the main key is right. Latin plants (main-key accuracy
0.77-0.79), old_french f0 (0.79) and italian_nv (0.85) are read well but fail on kappa. occitan f0 has kappa 0.80
but accuracy only 0.08. So passing the rule is not the same as getting the key right, and a pass does not certify the key.

## Settings for a prereg
As in results.md (round-1 settings dict), with: config "o4" = robust.solve under <lang>.nospace.o3 (or
nospace-novowel.o3), then robust._polish (final_iters_per_unit 2000) under the .o4 model; the split-half keys
use the same config (half_time_s 240); seed choice by max solver_objective_fit over seeds 408/409; decision rule
"pass iff split-half kappa > 0.611 on BOTH folds 0 and 1"; power is claimed only for italian, german, occitan and greek at about 105 pages.
New models: latin/italian/german.nospace-novowel.o4.npz (make_texts2.py).

## Deviations
arabic plant skipped (30 case-distinct letters vs the builder's 23). For the new plants the plaintext is relabelled
bijectively into the builder alphabet; dropped letters: greek y 0.20%, old_french w 0.02%, german q 0%.
Size cuts are slices of the paragraph pages (no new files). Config A reruns of round-1 plants were included.

SHA-256: hard2.py 48a411fd7e96a1a9d2fbec396bd1e9d895343f7968757045d2a64ddc026789dc; run2.py
bc567661d048369da1333a6320840cc01d9b5167a19f98bfa0fb4352d79d4e3e; analyze2.py
442eaa2417c3e229dec193fcafccbe40a503661d878a00337a3f524b5c717481; make_texts2.py
0edbd8d3c0eca644fa30148e7f982569bdee466acfbcc062b16e5e11f5bfb77a; tests/test_hard2.py
67ba523b1d930567b3a1aa657455e4d2889cc3ad94a4ea2c460dc0f3d707de42.
