# A6c-dev worklog

Plants and nulls only; `voynich.data.load_pages` never called. Seed 408 (split), solver seeds 408/409.

## Code
- `src/voynich/ciphers/wordint2.py` (new): position-class cipher, classes first/other/last; variants d (1 glyph per
  letter, spare glyphs as 2nd homophones) and e (shared prefix-free 1-or-2-glyph code shapes, per-class letter
  assignment by class frequency). `tests/test_wordint2.py`: 4 passed (round trip d, e on synthetic words).
- `experiments/A6c-dev/make_plants.py`: 8 plants on the plant_naibbe_latin skeleton + 2 glyph-Markov nulls
  (`voynich.harness.nulls.glyph_markov`, rng 408) from pc_d_latin_s1 and pc_e_latin_s1. Round trip 1.000 for all 8.
  Ran in 47 s locally.
- `src/voynich/modal_jobs/a6c.py` (new): run_one = inner_split(seed 408, k=5) -> units (glyph / BPE N merges on
  training tokens) tagged F/O/L -> wordint.pool_and_encode (min 5) -> wordint.solve method anneal (spaces fixed).
  Accuracy = sum LCS / sum max(len) over held-out tokens; oracle = majority-vote key over training tokens whose
  unit count equals word length.
- `experiments/A6c-dev/run.py`: 528 specs (96 true, 192 wrong, 240 null); restarts 6, iters_per_unit 3000.

## Notes / decisions
- Latin alphabet 23 = glyph inventory 23, so variant d Latin has NO homophones (1 per letter); Italian (21) has 2
  spare glyphs per class -> 2 letters with 2 homophones. Inventory limit, not a choice.
- Variant e: n_singles chosen to match len_mean 4.06: latin 6/5, italian 4/4 one-glyph codes per class.
- The harness cell_job controls (shuffle, token-bag) are NOT run: the task defines its own controls (wrong language,
  glyph-Markov nulls) and the token shuffle is not a null for this family. Decoding uses the same annealer.
- Local timing (2 restarts x 1000 ipu): d latin glyph f0 acc 0.999, 11 s; e latin glyph acc 0.35 (oracle 0.58),
  e latin bpe32 acc 0.37 (oracle 0.77). Local test runs not saved as run JSONs.

## Commands
- `uv run pytest -q tests/test_wordint2.py`
- `uv run python experiments/A6c-dev/make_plants.py`
- `uv run python experiments/A6c-dev/run.py local <run_id> 2 1000`
