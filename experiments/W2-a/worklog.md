# W2-a worklog — core statistics, reference check, fingerprint

Seed 408 everywhere unless a published seed is reproduced. Data: `voynich.data.load_pages("fit")` only
(111 pages, 19,432 tokens, 25 bifolios, 13 quires). Published-convention cleaners work on `Locus.raw` of FIT
pages (no access to data/raw). Definitions taken from `experiments/W1-b/reference_profile.md` and read
(not executed) from `vendor/voynich-units/analysis/{reproduce_headlines,reproduce_scale_transition,
reproduce_space_sensitivity,reproduce_edge_order}.py`.

## Decisions
- Edge-coupling "largest pair share": not computed in `reproduce_edge_order.py` (grep for contrib/top: none).
  Implemented as the largest pointwise term p(a,b) log2[p(a,b)/(pL(a) pR(b))] of the observed MI (pair-position
  marginals), reported in bits and as a share of observed MI. Paper says y->q contributes 0.097 bits.
- Paper bootstraps internality by quire (16 quires); we bootstrap by bifolio as the lab rule requires, and also
  report the quire bootstrap for comparability.
- Published-convention corpora rebuilt from `Locus.raw` of FIT pages in `src/voynich/stats/published.py`
  (corpus A boundary, B entropy, C strict; VU line refs in module docstring). Canonical variants: canonical tokens,
  composite view, (i) paragraph loci only, (ii) all loci.
- Shuffle nulls use numpy `default_rng(seed)` + lexsort (as VU edge code), seed 408, not VU's 20260810/20260816.
- Bootstrap: bifolio (25 groups in FIT) for every statistic; 1000 reps for h1/h2/hapax, 200 reps x 20 inner
  shuffles for order share / edge coupling / fingerprint (100 shuffles for point estimates), 500 for internality
  (bifolio and, for comparability with the paper, quire).
- Size check: Latin and Italian `norm.txt`, 5 evenly spaced windows of 32,747 tokens (published corpus-C size),
  wrapped into FIT corpus-C line lengths; hapax and order share computed on the first n_fit tokens and on the full
  window. Language corpora differ from VU's controls (ours: data/corpora), so only the fit/pub RATIO is used.
- Fingerprint target: canonical tokens, all locus kinds, composite, FIT reading order. Saved to
  `experiments/W2-a/fit_fingerprint.json` (harness/ is not ours).
- Distance = RMS of z-scores (not sum) so it does not scale with the number of usable components.

## Commands
- `uv run pytest -q tests/test_stats_core.py tests/test_stats_fingerprint.py` -> 16 passed.
- Exploratory (one-off): published conventions on FIT: corpus A 1,966 lines, B 17,060 tokens / 70,944 symbols,
  C 2,038 lines / 16,381 tokens; h1/h2 3.976/2.705; order share 0.48%; edge excess 0.187 bits (y->q 0.089);
  hapax 70.6%; internality uncertain 0.480 (n 1,241), certain 0.044 (n 13,325). No convention variant tuned.
- `uv run python experiments/W2-a/run_reference_check.py > experiments/W2-a/run.log` (full run).

## Errors and changes during the run
- First full run took too long for the 5-minute local rule (canonical glyph splitting 0.7 s per call); stopped
  after the first stage. Fix: `lru_cache` on `to_glyphs` per (token, view); bootstrap reps cut to 500 (cheap
  stats) / 100 x 10 inner shuffles (order, edge, fingerprint) / 300 (internality); driver split into stages
  (`ref`, `int size`, `jk`, `lp`, `fp`, `merge`), each run under `timeout 295`, at most 3 single-core processes.
- FINDING: the with-replacement bifolio bootstrap is badly biased for type-based statistics. Published
  conventions: hapax point 70.6% but bootstrap 95% interval [20.6%, 58.3%]; order share point 0.48% but
  interval [2.6%, 8.1%]. Cause: a bifolio drawn twice turns its hapaxes into repeats and duplicates its exact
  adjacent pairs, which raises observed MI but not the within-line shuffle null. h1/h2/edge intervals contain the
  point and look fine. Fix: added `core.jackknife` (delete-one bifolio, normal interval) for hapax/order share and
  `core.permutation_subsample` (all bifolios in random order) for prefix statistics (types at n, hapax at 15k);
  the fingerprint scale uses these for those components. Both still resample bifolios, never tokens.
- Driver bug: every stage re-initialised `rows`, wiping earlier stages' results. Fixed by writing one part file
  per stage (`reference_check.part_*.json`) and merging (`merge` stage). ref, int/size and jk re-run.
- Line-position stage (`lp`) done: `line_position.json`.
- Parallel run of `ref` and `int size` (with `jk` running too) hit `timeout 295` (exit 124) from CPU contention;
  no part files written. `jk` completed. Per coordinator's 8-turn limit, reps cut to 200 (h1/h2/hapax bootstrap),
  50 x 10 inner shuffles (order/edge bootstrap), 150 (internality) and the stages re-run sequentially;
  then `merge`, `make_report.py`, and the stats tests. `fp` stage run with 100 bootstrap reps x 10 inner shuffles
  (point estimate with 100 shuffles), permutation subsample 500, jackknife 50 shuffles.
- Sequential re-run: `timeout 295` did not stop the processes on this machine (ref ran 7m55s, int/size 6m10s,
  both over the 5-minute rule, still contending with `fp`). ref wrote published + canonical_paragraph rows;
  canonical_all row and the internality bootstrap were NOT completed. `size` re-run alone (fast), `merge`,
  `make_report.py` (patched to mark missing rows "not run (timeout)" and to quote the exploratory internality
  point values). Tests: `uv run pytest -q tests/test_stats_core.py tests/test_stats_fingerprint.py` -> 18 passed.
  Full suite earlier: 462 passed.
- Verdicts: h1 -0.1%, h2 +0.5%, edge -5.0% (within 15%). Order share -40% (0.48-0.53% vs 0.79%): language
  corpora lose 13-25% of order share at half size, predicting ~0.60-0.69%; ours is below that, but the jackknife
  interval [-0.19%, 1.24%] contains both the prediction and 0.79% -> not evidence of a parser bug.
  Hapax +1.3% (within). Internality point values within 0.015 absolute of published.
- UNFINISHED: canonical_all row of the reference table; internality bifolio/quire intervals.
