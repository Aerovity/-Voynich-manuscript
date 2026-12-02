# A4c-dev worklog

Task: make the two-part solver + a decision rule work on manuscript-matched Naibbe plants. PLANTS AND NULLS ONLY:
load_pages never called; no manuscript rows of A4b/A5 tables read. Seeds: split 408, solver 408/409.

## Texts (make_texts.py; log in console, manifest runs/texts_manifest.json)
- 4 P-hard matched plants + 4 new (m1/m2 x latin/italian, glyph seed 409, encryption rng 409, plaintext from the
  middle of the corpus, miscopy rng 409 for m2): round trip 1.0, re-parse identical, 0 fallbacks;
  hapax/types at 15k: latin_m1_s409 0.697/4549, latin_m2_s409 0.704/4403, italian_m1_s409 0.690/4476,
  italian_m2_s409 0.694/4191.
- Constructed nulls of latin_m1 and italian_m2: ntm_ (token-Markov order 1, rng [408,300]), nshuf_ (within-line
  shuffle, [408,302]), ngm_ (glyph Markov, harness.nulls.glyph_markov, [408,303]) -> experiments/A4c-dev/nulls/.
- Existing nulls: 5 A4b nulls (data/processed/nulls) + reviews/A3/nulls/null_tokmarkov{,_r1,_r2} (manuscript
  token-Markov nulls; pages read as null pages only).
- One token-Markov null tm_<text> (rng [408,301]) of each of the 22 texts (excess-over-nulls statistic).

## Code
- src/voynich/solvers/hard2.py: robust.pipeline copy with knobs (min_count, LM, robust cfg), split-half key
  agreement (two keys on disjoint random halves of TRAINING pages, half-time cap 240 s), and an order-4 path:
  robust.solve refuses order != 3 (first smoke failed: "robust.solve needs an unspaced order-3 model"), so o4 =
  robust.solve with o3, then robust._polish (final_iters_per_unit) under the o4 model; score = o4 objective.
- tests/test_hard2.py (2 passed). Remote fn voynich.solvers.hard2:run_one (no a4c.py needed).
- run.py: batches main (22 texts x 7 models x 2 folds x 2 seeds, split-half on), tm (22 tm nulls x 7 x 2 x seed 408),
  var (8 matched x true model x 2 x 2 x {o4, mc3, long, all}). Config A == A4b settings.
  Models: latin, italian, german, old_french, hebrew (nospace o3), latin_nv, italian_nv (nospace-novowel o3).

## Runs
- smoke A4c-dev-smoke-082903 (1 ok, 1 fail o4), A4c-dev-smoke-083025 (2 ok).
- run var main tm launched (1,052 inputs, max 60 containers), log run_all.log.
- Input building for 1,052 inputs took ~8 min locally (truth_dict recomputed per plant input); job
  A4c-dev-var-main-tm-083827 registered 08:38Z; still running at 08:57Z when this worker hit its turn limit.
- UNFINISHED: no results ingested yet. When run_all.log shows "{'ok': N}", run
  `uv run python experiments/A4c-dev/analyze.py` (seed choice by training objective, stats, rule search, variant
  accuracy). If the driver process died, re-run `uv run python experiments/A4c-dev/run.py run var main tm`: it skips
  runs already in runs/ (but nothing is written to runs/ until the whole batch returns).
- Batch finished: {'ok': 1052}, actual 2.19 USD (est 1.70). analyze.py -> analysis.md, analysis.json. results.md updated.
  No rule reaches 7/8; best kappa>0.60 4/8. o4 variant best accuracy; not run on nulls (next step).
