# A3-prep worklog (cryptanalyst)

Task: prepare code and inputs for the A3 grid (prereg/A3.yaml at 05aef27). No grid, no scoring beyond a
3x3 local sanity check. Seed 408 throughout. Transliteration ZL3b-n.txt sha256 bf5b6d4a... (recorded in
every input file via voynich.data.data_hashes()).

## 1. src/voynich/units/scheme.py
- nulls option `line_edges`: first and last token of each line removed before glyph conversion; lines
  with < 3 tokens yield no UnitLine. Separators between the inner tokens are kept.
- `min_count: int = 0` field (pooling step 8): fit() runs the unpooled apply on the training pages,
  stores `kept_units` (count >= min_count) and `n_pooled_types`; apply() maps everything else (incl.
  unseen units) to "<OTHER>" (exported as `OTHER`). scheme_id gets suffix `__min<k>` only when k > 0;
  to_dict omits min_count when 0, so scheme_id and JSON of all existing schemes are unchanged.
- Tests added (tests/test_units_scheme.py): unchanged ids/JSON of named_schemes, line_edges content
  and separators, pooling (3 groupings, train and unseen pages), min_count=0 identity.
  `uv run pytest -q tests/test_units_scheme.py` -> 61 passed.

## 2. Dense models (experiments/A3/build_models.py)
- `uv run python experiments/A3/build_models.py --only <lang>` for occitan, latin, italian,
  old_french, german, english: built 12 novowel models (order 3, S 17-20, <13 s each).
- old_french.nospace.o3 had been missing at the start of the task; it was present by the time
  build_all ran for old_french (built by the PI's build or by build_all here; corpus sha matches).
- models.json: 30/30 present with held-out bits/symbol.
- Greek has a norm_novowel.txt of 1 line: not used (prereg vowel-less list has no Greek).

## 3. Inputs (experiments/A3/make_inputs.py)
- All null and plant page sets copy the fit skeleton page by page (111 pages, 2761 loci, page i
  bifolio == fit page i bifolio; verified for all 22 sets). Split: inner_split on fit pages, synthetic
  pages assigned by position (checked in code, error if skeleton differs).
- Null replicates generated: null_<kind>_r<r>, rng seed [408+r, 100+i] (r=0 is the W2-h2 file with
  [408, 100+i]); i = index of kind in NULL_KINDS (token_bag 0, glyph_markov 1, line_shuffle 2).
- 72 A3 schemes -> 48 distinct UnitSchemes (the two `drop` spacing triples share one unit stream).
  Files: data/processed/a3_inputs/fold0/<text>/<scheme_id>.json.gz (gzip JSON; integer lines,
  n_units, space_unit id, dev page positions, provenance; vocab strings NOT stored).
- ms_fit: 48 files in 70 s (4 workers). Other 22 texts in batches of 3 (run_inputs_batches.sh, log
  inputs_build.log), each run under 5 min.
- Plants found on disk: 8 W2-h2 library plants + 4 Naibbe plants (plant_naibbe_{latin,italian}{,_s409}).

## 4. cells.py -> cells.json: 1080 cells, 30 LM files, none missing.
- Decision: cells carry `controls: false` by default in job_args (in-cell shuffle/token-bag controls of
  cell_job not run); the prereg's controls are the 10 null texts, and its ~25,000 solves estimate
  (1080 x 23 texts = 24,840) has no room for in-cell controls. Flagged for the PI.

## 5. Sanity check: see sanity.json (filled after inputs exist).

## 3b. Input build finished (inputs_build.log)
- 23 texts x 48 unit streams = 1104 files, 37.9 MB on disk (gzip), fold 0. 8 batches, 61-196 s each.
- Every dev unit is either in the training vocabulary or <OTHER> (n_dev_unk = 0 in the manuscript files).

## 5. Sanity check (experiments/A3/sanity.py -> sanity.json), 04:58
- 3 cells (bpe16, latin model, edges keep, as_written; spacing fixed / none / lm) x {ms_fit,
  plant_homophonic_latin, null_token_bag}, 2 restarts, no in-cell controls, 4 workers: 32 s wall.
  All 9 jobs ran. 2-restart solve times 3.9-10.1 s. Manuscript scores not recorded or interpreted.
- Extrapolation (solve time linear in restarts and in training units): 152.6 CPU-h for 24,840 solves
  (1080 cells x 23 texts, 8 restarts). Caveat: SA length is 3000 x unit types, so bpe64/slots
  schemes (~100-115 types vs 56 here) may run up to ~2x longer; a flat-per-solve estimate gives ~180
  CPU-h. Working range 150-300 CPU-h.
