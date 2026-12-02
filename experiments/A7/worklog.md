# A7 worklog (token-order test, prereg/A7.yaml)

Seed 408. Worker: A7 statistician.

## Setup notes
- Read CLAUDE.md, prereg/A7.yaml, src/voynich/modal_jobs/a5_classes.py, experiments/A5/a5.py,
  harness/cell.py (inner_split, ngram_line_bits), experiments/A4/run_modal.py (paragraph_only).
- Plants present: plant_nomenclator_latin, plant_nomenclator_italian, plant_naibbe_latin, plant_naibbe_italian.
- Nulls: 10 files in data/processed/nulls (glyph_markov x4, line_shuffle x4, token_bag x2).
- Corpora: norm.txt present for arabic, english, german, greek, hebrew, italian, latin, occitan, old_french.
  **catalan has no norm.txt** in data/corpora/catalan (only .gitkeep?) -> catalan not computed (reported, not a candidate).

## Implementation decisions (closest reading of the prereg)
- Lines = paragraph loci (A4 paragraph_only). Cell drop = A4 paragraph_only(edges="drop") (loci < 3 tokens dropped).
- References poured into the KEEP skeleton (paragraph loci of fit pages, same token count per locus); the drop
  cell is then derived from the poured pages by the same paragraph_only(edges="drop") as for every other text.
- Corpus words read in file order, line breaks ignored (running text). Offsets floor(i*W/5).
- Homophone variant: in the offset-0 sample, every type with >= 10 occurrences in the sample; each occurrence
  assigned independently with p=1/2 to one of two token types (rng seed 408).
- Class model scored with heldout_bits_per_unit at the model's own order (1, = order of induction). The
  order-2 class score is recorded but NOT part of B (prereg names four numbers: bigram + K=10,20,40).
- Pooling: types with < pool_min training occurrences -> RARE (a normal symbol); unseen held-out -> RARE.
- restarts 4, seed 408, induce_classes defaults otherwise (as A5); time_limit 600 s per induction.

## Log
- make_inputs.py: N = 17532 tokens in keep skeleton (paragraph loci, fit). Occitan corpus 78826 words < 5N:
  4 non-overlapping samples at offsets k*N (deviation from offsets i/5). Catalan: no norm.txt, not computed.
  Translit SHA (ZL3b-n.txt) bf5b6d4ac1e3a51b1847a9c388318d609020441ccd56984c901c32b09beccafc; git 02f43d5b.
- tests/test_a7_order.py: 2 passed, 17 s.
- Local timing probe (ref_latin_s0 drop f0, 3 K, 4 restarts) ran > 5 min without finishing; stopped by own PID
  (35868/4676/29580). => Modal.
- Modal smoke A7-smoke-080709 failed locally (cp1252 console, UnicodeEncodeError in runner print); rerun with
  PYTHONIOENCODING=utf-8 PYTHONUTF8=1: OK, K10 1 restart = 7.5 s per induction remote.
- Granularity: one Modal input = (text, cell, fold, pool, version, K). Estimate ~70 s/input avg.
- Controls batch A7-controls-p5-081441: 2412 inputs (refs+hom 53, nulls 10, plants 4; cells drop/keep; folds 0/1; 3 versions; 3 K), runner est 5.21 USD (tier pi, approved_by=PI per brief). Run in background.
- Controls batch done: 2412/2412 ok, actual 2.36 USD (upper 2.66). collect -> 268 rows complete.
- power.json written (analyze.py power, ms rows excluded) BEFORE any manuscript run. drop_p5: null max |T| 0.0295
  (null_token_bag); Latin min T 0.1002 < 5 x 0.0295 -> Latin NOT testable; all other candidates testable;
  nomenclator plants pass (Latin 0.170 >= 0.050, Italian 0.546 >= 0.231) -> has_power.
- Next: manuscript p5 (36 inputs), then pool-2 drop cell for controls and manuscript.
- Manuscript p5 batch: 36/36 ok. verdict (first pass): T_ms drop 0.1258, keep 0.1835.
- Interpretation issue found on first pass: analyze.py counted Latin (r=1.26) as "compatible" although Latin is NOT
  testable (power condition failed). The prereg defines testability as a precondition of a verdict for L; changed
  analyze.py so only testable languages can be compatible; the literal any-r>=1 list is kept in verdict.json as
  r_ge_1_including_untestable. This is the only change after seeing ms numbers; it does not touch any number.
- Pool-2 secondary (drop cell only, to save budget; keep cell not run at pool 2) running.
- Pool-2 batches: controls 1206/1206 ok (3.04 USD), ms 18/18 ok (0.04 USD). collect -> 408 rows complete.
- power.json regenerated to add drop_p2 (analyze.py power excludes ms rows; drop_p5/keep_p5 entries unchanged).
- Final decisive (drop, pool 5): T_ms 0.126 (folds 0.134/0.118); killed for italian, occitan, german, hebrew;
  indeterminate old_french (r 0.51), arabic (0.57), greek (0.52); latin not testable (min ref T 0.100 < 5 x null max 0.0295),
  latin r 1.26 (literal r>=1, not a verdict). english (reported) excluded r 0.23. catalan: no corpus.
- Modal total A7: 5.48 USD (smokes 0.001, controls p5 2.36, ms p5 0.045, controls p2 3.04, ms p2 0.043).
- No bootstrap CI: prereg statistic averages folds 0/1 only; fold spread reported instead.
