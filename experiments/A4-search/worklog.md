# A4-search worklog

Task: robust key search for the two-part pipeline. PLANTS AND NULLS ONLY; load_pages never called.
Scope sizes taken from experiments/A4 run ids: A = 56 pages (`__first56`), B = 41 (`__first41`), paragraph loci.
Seeds: inner_split 408; solver rng default_rng([408, r]) per start in local tests.
Data: data/processed/plants/*.pages.json + key.json (plants), data/processed/nulls (nulls); train-unit SHA in each run JSON.

## Code
- `experiments/A4-search/common.py`: builds a problem exactly like a4_twopart.pipeline (paragraph_only from
  experiments/A4/run_modal.py, inner_split 408, fit_split2 defaults, page join, pool_rare, encode); truth map =
  majority truth letter per unit (as A4-dev diag_truekey); `evaluate` gives held-out letter acc, train unit
  agreement, relabelled agreement (best many-to-one relabelling of found letters), pure-group share.
  seg option: train (pipeline), wide (split2 fitted on all paragraph pages of the uncut plant minus this
  problem's dev pages, ciphertext only; DIAGNOSTIC), oracle (true segmentation; DIAGNOSTIC).
- `src/voynich/solvers/robust.py`: drop-in `solve(unit_lines, lm, config, rng) -> Key`, same objective.
  init "em" (Baum-Welch HMM, bigram then order-3, LM power) or "classes" (voynich.solvers.classes
  induce_classes, A5-dev, imported unchanged; then class -> letter homophonic solve; then unit-level polish
  with homophonic._anneal at low T). Selection by training objective only.

## Log
- diagnose.py (existing annealer, 8 x 1-restart):
  - plant_naibbe_latin para fold 0 (V 322, 20,737 train units): objectives 762-1751, true-key objective 9,478;
    acc_dev 0.07-0.20; relabelled agreement 0.31-0.34; pure-group share <= 0.015 -> wrong everywhere (not a
    letter permutation of right groups). Search failure. ~4 s/restart.
  - plant_naibbe_latin__first56 fold 0 (V 212, 6,941 units): found 1,594-1,805, TRUE KEY -3,850 (lower!);
    truth map held-out acc ceiling 0.79; split2 role accuracy 0.73 (0.97 at full size). Identifiability
    failure caused by segmentation fitted on too little text.
- method em_default (lm_power 2, 40 bigram + 6 order-3 EM iters): 0/3, 10 s/start. em_probe: EM from truth
  stays at truth (kernel sane, acc 0.943); random-start EM hardened keys acc 0.02-0.09, lm_power 1 or 3 same.
  EM abandoned.
- classes.py (A5-dev) exists, its 3 tests pass (30 s) -> idea 4 allowed.
- method cls30 (30 classes, 2 class restarts, 30 ILS, class solve 8 restarts, polish 600 ipu):
  full latin fold 0: 3/3 starts, acc 0.962, objective 10,526 (> true-key 9,478), 27.6 s/start.
  latin first56 (train seg): 0/3 (acc 0.08-0.33); italian first56 (train seg): 0/3 (acc 0.12-0.49).
  latin first56 wide seg: 3/3, acc 0.914, 30 s/start; oracle seg: 3/3, acc 0.930.
- robust.py: added `pipeline` (a4_twopart.pipeline steps, solve swapped for robust.solve only during cell_job,
  scoring unchanged; optional seg_pages) and `run_one` (Modal entry). The class->letter solve uses the
  original homophonic.solve captured at import (no recursion under the patch).
- local acceptance-style run plant_naibbe_latin fold 1 (failed in A4): acc 0.933, D -0.418 [-0.472, -0.373],
  nativeness 1.103, 3/3 starts at 7,918, 124 s wall (run file runs/accept/...__LOCAL.json).
- tests/test_robust.py: round trip + key recovery (classes init) on a programmatic Markov plant, objective
  equals homophonic.full_score; EM init fails even there (acc 0.08) -> xfail. 2 passed, 1 xfailed, 20 s.
- Modal smoke A4-search-smoke (2 probes, 30 pages, 1 start): ok, 12-13 s wall.
- Modal batch A4-search-b01 launched: 60 specs (8 full, 8 A, 8 B incl. train+wide seg, 4+4 half-A, 8 wrong
  language, 20 nulls), starts 3, 30 classes, max 30 containers.
- first14 latin fold 0 wide seg: 0/2 (acc 0.06-0.08; relabelled agreement 0.67: groups half right, letters
  wrong). Lower size limit lies between 14 and 28/41 pages.
- Modal A4-search-b01 done: 60/60 inputs, 207 s wall, 30 containers, actual 0.055 USD (smoke ~0.001).
  Driver's own ingest wrote runs/accept/*.json (60 + 1 LOCAL). collect -> accept_table.json, results.md.
  full 8/8; A train-seg 0/4, A wide-seg 4/4; B train 0/4, B wide 1/4; half-A 0/8; negatives 0/28 pass.
- first20 latin fold 0 wide seg (local): 0/2 (acc 0.03-0.05).
- Not done: ideas 2 and 5; EM not debugged beyond the truth-start sanity check; B-size wide runs not retried
  with more starts (all 3 starts agreed in objective? see restart_scores in run files).
- Task Modal total ~0.056 USD. No git operations. load_pages never called.
