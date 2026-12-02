# P-hard worklog

Task: do A5 (class test) and A4b (robust two-part solver) keep power on Naibbe-type plants as hard as the
manuscript in hapax share / types at 15k tokens? PLANTS ONLY: voynich.data.load_pages is never called; the
skeleton is the existing plant file data/processed/plants/plant_naibbe_latin.pages.json (as A5-dev).
Seed 408 everywhere (plaintext start line 0 of data/corpora/<lang>/norm.txt, encryption rng, miscopy rng, glyph generation).

## Read
naibbe_notes.md, harness/naibbe.py, A5-dev/make_plants.py, A5/a5.py, modal_jobs/a5_classes.py, A4b/run_modal.py,
solvers/robust.py (pipeline/run_one), twopart.naibbe_truth/text_accuracy, stats/fingerprint.py.
Base Naibbe Latin plant (W2-h3/run_latin_408.json, all loci): hapax_15k 0.527, types_15k 3716, distance 12.84.
Manuscript FIT: hapax_15k 0.716, types_15k 4293.

## Design decisions
- build.py: HardNaibbe subclasses NaibbeCipher (naibbe.py untouched); same v2 rules (respacing 17/36, unigram
  and cross-bigram rejection, 10,000-retry fuse). New glyph strings: composite-glyph bigram Markov chain fitted on
  the vendored strings of the same state, unique within state, composite re-parse stable.
- Skewed deck for 12/24 tables: weight_i = round(56/(2+i)) (6 tables: the vendored 78-card deck).
- Tail: with prob `tail` a unigram uses one of `tail_pool` rare tables (uniform) -> mostly hapax whole-word strings.
- Noise: voynich.ciphers.base.miscopy on the cipher lines (rng default_rng(408)); truth keeps intended plaintext.
- Truth for noisy plants: naibbe_truth() asserts prefix+suffix==token, which noisy tokens break, so the drivers
  substitute build.truth_dict (type -> majority (intended letters, split)); the A5/A4b pipeline code itself is
  imported unchanged. A noisy token that collides with a clean type is scored against the majority reading.

## Commands
- `uv run python experiments/P-hard/build.py grid latin` (hapax/types only) -> runs/grid_latin.json
- grid (hapax_15k, types_15k on all loci, 15k tokens; Latin): grid_latin.log, runs/grid_latin.json (2nd grid only;
  1st grid run died at the outer timeout with buffered output, rerun). Findings: more tables raise BOTH hapax and
  types (t12 0.731/5869, t24 0.832/7144); noise 5% 0.587/4297; tail with a 200-300 string pool LOWERS hapax at
  high tail rates (pool reused); flat deck lowers hapax (0.495). Manuscript-like point needs a long-tailed table
  usage: 48 tables with Zipf deck w_i = round(1000/(i+1)^s): s=1.8 -> 0.704/4521; s=2.0 + 5% noise -> 0.706/4422.
  Plant list frozen in plantlist.py BEFORE any A5/A4b run (m1, m2 = matched settings).
- `build.py build ...` (3 chunks, logs build_1..3.log): 13 plants, round trip before noise 1.0 for all, EVA
  re-parse identical for all, 0 fallbacks. One JSON per plant in runs/build/.
- `run.py prep` (prep_1/2.log): 26 A5 caches in cache/ (a5.build unchanged, truth patched).
- Modal: PYTHONIOENCODING must be set in the shell (first A4b smoke failed: UnicodeEncodeError in Modal's
  console output). A4b smoke OK (1 input, 8.7 s); A5 smoke OK (1 input, 21 s).
- `run.py run a4b` (52 inputs) and `run.py run a5` (130 inputs) launched in background; logs run_a4b.log, run_a5.log.
- References (same pipelines, existing files): A5 base Naibbe Latin D_cls -0.94/-0.92 (purity 0.96/0.94), Italian
  -1.05/-1.02; A4b base Latin D -0.48 [-0.55,-0.39] nat 1.09 acc 0.96 (f0), Italian -0.59 [-0.68,-0.50] acc 0.97.
- Modal jobs: P-hard-a4b-081105 (52 ok, 0.067 USD), P-hard-a5-081426 (130 ok, 0.138 USD), smokes 0.001 USD; total 0.21 USD.
- `run.py collect` -> collected.json; `table.py` -> table.md; results.md written.
- No new prereg for P-hard (calibration on plants only, no manuscript evaluation); plant list frozen before runs.
- Not done: no null / wrong-language runs here (task asked for plants only; nulls cited from A5/A4b); no seed spread.
