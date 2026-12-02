# A4-dev worklog (two-part verbose homophonic solver; plants and nulls only)

No manuscript pages loaded at any point (no `load_pages` call). Seed 408 everywhere. Local only, <=4 processes.

## Code
- `src/voynich/units/split2.py`: MDL hard-EM segmenter (W / P+S) over token types, EVA-char split points
  (composite glyphs would hide split points inside e.g. `aiin`), 6 starts (random x4 seeds 408-411, middle, whole),
  best by total DL. lam=1 (lexicon spelling weight), not tuned.
- `src/voynich/solvers/twopart.py`: glue: inner_split(seed 408, fold 0, k=5) -> fit split2 on train tokens ->
  role-tagged units -> pool units with <5 train occurrences per role (`W:*`, `P:*`, `S:*`) -> `cell_job`
  (spaces=none, 8 restarts, iters_per_unit 3000, channel_weight 1) -> J, gain, gap, nativeness; text accuracy
  vs Naibbe truth; oracle diagnostics.
- `experiments/A4-dev/run_seg.py`, `run_solve.py`; outputs in `experiments/A4-dev/runs/*.json`.

## Log
1. `uv run python experiments/A4-dev/run_seg.py eva 1.0` -> runs/seg_eva_lam1.0.json (~7 s/plant).
   role+split accuracy on dev tokens 0.948-0.966; inventories W 89-97, P 134-145, S 120-128 (true on train 119-124 each).
2. Smoke: run_solve plant_naibbe_latin latin --restarts 2 --iters 500 --no-controls: 20 s, text acc 0.156,
   oracle-map acc 0.961 (segmentation ceiling). Full runs launched (8 restarts, 3000 iters, no controls to fit in 5 min).
3. Full solves, line-level units (one harness line per locus, ~6 tokens): runs/solve_plant_naibbe_*__{latin,italian}3.json.
   text acc dev 0.12-0.16 on all four plants (FAIL), gains negative (-0.24 to -0.45 bits/unit). ~90 s each.
4. diag_truekey.py (objective of the TRUE unit->letter map vs the solver's key): with line-level units the true
   key's objective is far better than the found key (-12839 vs -25881, latin o4; oracle seg o3: -6788 vs -13952)
   -> search failure, not objective failure. True-key held-out gain with line units only 0.28 (oracle seg) / -0.01 (split2, o4):
   loci of ~9 letters give the LM almost no context and an EOL at a random point of the text each line.
5. Decision: `join="page"` option (all loci of a page concatenated into one harness line; plaintext runs on
   across line ends in the plants). Diagnostics with join=page, 4 restarts x 3000 iters, latin o3:
   split2 seg: 1/4 restarts converge, unit-letter agreement 0.985 on train tokens, gain 0.53 (true key 0.49);
   oracle seg: 2/4 restarts converge, agreement 0.998, gain 0.74 (true key 0.74).
   This choice was made on plants only; it must be pre-registered for any manuscript run.
6. Launched full pipeline join=page, 8 restarts, 3000 iters, with shuffle control, four Naibbe plants.
7. join=page Naibbe results (8 restarts, 3000 iters/unit, ~155 s incl. shuffle control): text acc dev 0.949-0.972
   (segmentation ceiling 0.960-0.975), gain 0.53-0.68, gap_to_ngram -0.45..-0.56, nativeness 1.04-1.08. Step 3
   (joint refinement) not needed (>0.9). Oracle-seg diag (diag_truekey, 4 restarts): agreement 0.998, so the
   residual ~1-3 % error is segmentation (dev role+split acc 0.95-0.97) plus the missing 'v' in the LM alphabet.
8. Wrong-language controls (join=page): gain -0.11..+0.03, gap +0.09..+0.25, nativeness 1.19-1.28, text acc 0.06-0.13.
   Shuffle-control gain is very negative (-1.5..-1.9) for every run, so gain_minus_shuffle does not separate
   true from wrong language (1.2-1.8 vs 2.1-2.5); not recommended as decision statistic.
9. Launched nulls: null_glyph_markov/null_line_shuffle/null_token_bag vs latin3, null_glyph_markov vs italian3.
10. Nulls (join=page, latin3 unless noted): gain -0.10..-0.23, gap +0.29..+0.48, nativeness 1.25-1.29. Segmenter
    inventories on nulls W 137-191 / P 585-807 / S 524-767 (plants: ~90 / ~140 / ~125).
11. Out-of-family plants (own language): verbose gain +0.03/+0.05, gap +0.21/+0.33; homophonic gain -0.25/-0.31,
    gap +1.35/+1.63; nativeness 1.22-1.34. Not read by this pipeline (expected), no false positive.
12. Restart convergence (restarts within 2% of best objective) on correct-language Naibbe runs: 1-3 of 8.
13. Fold-1 replicate (inner_split fold 1): italian, italian_s409, latin_s409 OK (acc 0.967-0.976, gain 0.69-0.72);
    plant_naibbe_latin fold 1 FAILED (0/8 restarts reached the reading: acc 0.126, gain -0.04, gap +0.09).
    => 8 restarts are not enough. Testing 16 restarts, 9000 iters/unit, order-4 LM on that case.
14. Rescue of latin fold 1: 16 restarts -> acc 0.954, gain 0.51, gap -0.46 (success). 9000 iters x 8 restarts: still
    failed. o4 LM x 8 restarts: failed (worse). => more restarts, not longer annealing. Per-restart success 15/88.
15. results.md written (tables via make_tables.py). tests/test_twopart.py: 3 tests (synthetic two-part cipher
    encoder, decoder round trip, segmentation recovery > 0.95, unit-line structure), 4.4 s, pass.
Not done: joint re-segmentation (step 3, not needed); per-plant inner k-fold beyond folds 0-1; lam not tuned.
Compute: local only, every run < 4 min, <= 4 processes; Modal $0.
