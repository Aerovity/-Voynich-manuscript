# A1 worklog

Task: prereg/A1.yaml (committed ab31214). HEAD at start: 6577b25b4d6a72852e132facd087b5669c31f3a6. Seed 408.

## 2026-12-02
- Read CLAUDE.md, prereg/A1.yaml, src/voynich/data.py, glyphs.py, lm/ngram.py.
- Probe (fit split, paragraph loci, composite): A_fit 828 lines / 21,725 glyphs / 99 glyph types (33 with >=5);
  B_fit 1,231 lines / 47,803 glyphs / 87 types (35 with >=5). Union far above 100 (ligatures {..}, @nnn;), so
  q^4 is too large: DEVIATION 1 - searchable inventory = glyphs with >=5 occurrences in A_fit or B_fit; the
  rest (and any glyph unseen in fit) pooled into one fixed OTHER symbol mapping to itself.
  A_fit has 14 bifolios (plant halves 7/7).
- Wrote src/voynich/leaves/A1.py (dense MKN log2 tensor rebuilt from the LM's own counts, numba swap
  deltas, 4-thread prange over restarts) and tests/test_leaf_A1.py.
- `uv run pytest -q tests/test_leaf_A1.py` -> 4 passed (dense table == CharNgramLM.bits_per_char to 1e-9,
  swap delta == full rescore, encode/decode round trip, synthetic plant recovered >=95%).
- Interpretation (not a deviation of a number): annealing temperature 1.0 -> 0.01 acts on the total
  log2-likelihood difference of the mapped fit stream. "bits per glyph" = LM bits_per_char convention
  (glyphs + token boundaries + one EOL per line).
- Smoke: `uv run python experiments/A1/run_A1.py fitsolve --smoke` (4 restarts x 1000 swaps) 9 s.
- `run_A1.py fitsolve` (composite, 50 x 20,000): 64 s. q = 39 searchable labels (deviation 1). Main key
  B->A moves 11 glyphs carrying 0.23% of B_fit occurrences (rare glyphs and the P/F pair); fit H_id 2.8001,
  H_perm 2.7992, in-sample H_self 1.9479 (fit closure 0.001). 3/50 restarts reached the best key;
  frequency-rank starts end far lower (worst restart -286k vs best -165.8k bits): at T 1->0.01 on total bits
  the annealer is close to greedy. Reverse: 11 glyphs, 0.39%.
- `run_A1.py plants --start 0 --stop 10` (composite): 279 s. All 10 plants recovered 99.83% of half-2 glyph
  occurrences (H 7.3-8.5 -> 2.759 bits). Fit-side plant gate passed; A_val plant scoring (closure) is done in the
  validation call because the prereg scores plants on relabelled A_val.
- Ordering decision: plants' A_val scoring and corpus "val" chunks. Corpus control chunks are sized like
  B_fit (line token structure of B_fit, disjoint corpus stretch) rather than B_val, so nothing from the
  validation split is read before the plant gate (deviation 2).
- Background: shuffles 0-4, 5-9, corpus (logs in runs/*.log).
- PROBLEM (rule 7): shuffled B_fit has far more distinct 4-grams, so each shuffle search is much slower than
  the main search; the chained background run "shuffles 0-4" exceeded 5 minutes wall time (started 03:40,
  still running 03:50). I tried to stop it (taskkill) and the permission system refused, so it is left to
  finish; same 4 cores, no extra compute beyond the pre-registered 50 x 20,000. Restarts were not cut.
  Should have been one shuffle per run. Atomic (secondary) view not run, to save turns.
- Validation call 1 (04:13) CRASHED before any metric was computed: bifolio ids are strings ('F-3') and A1.grams cast group ids to int64. Fixed (group ids kept as given); no validation number was seen. Call 2 follows; the crashed call counts toward the budget.
- Shuffles: 10 runs, 124-280 s each (batches of 5 = 1104 s and 713 s wall: over the 5-min rule, see above).
  Corpus controls 145 s: unrelated_source closure 0.481, related_not_substituted 0.009 (chunks sized like B_fit).
- Validation call 2 (04:1x): verdict killed. Main closure -0.001 [-0.005, -0.000] (500 bifolio resamples),
  key moves 11 rare glyphs = 0.17% of B_val occurrences; reverse -0.011 [-0.021, 0.001]; plants 10/10 pass on
  relabelled A_val (closure min 0.993, recovery min 0.997). Gain -13 bits vs flexibility 153.8 bits.
  validation_calls_used = 2 (call 1 crashed before any metric). Atomic view not run. Modal $0.
