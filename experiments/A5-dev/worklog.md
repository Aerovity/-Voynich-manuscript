# A5-dev worklog (language-free homophone merging; plants and nulls only)

No manuscript page loaded; no `voynich.data.load_pages` call anywhere in this task. Seed 408 throughout.

## Build
- `src/voynich/solvers/classes.py`: hard class model, order-1 ML objective
  sum f(T[c,c']) - sum f(Trow) + role factor P(r|c,r_prev) + emission P(u|c,r[,d]); exchange algorithm in numba.
  - First delta implementation was wrong (b-local terms evaluated after removing u); replaced by a single-pass
    `_gain(b)` = F(u added to b) - F(u removed), which only touches row/col b. Check: greedy from the true classes on
    synthetic data stays at the truth (0 moves); trajectories identical before/after the rewrite.
  - Plain annealed Gibbs sweeps + random restarts got stuck (synthetic 12-letter source: 1/6 restarts reached the
    truth with 300 sweeps; typical failure = two letters merged + one letter split). Added iterated local search
    (merge two classes, split a third at random, 15 low-T sweeps, accept if better): 4/4 restarts reach the truth.
  - `order=2` = class trigram (Witten-Bell) for held-out scoring on classes induced with the order-1 objective.
  - UNK units: fixed cost = harness add-0.5 unigram P(UNK), context reset (class models only; unit n-grams use
    the harness functions unchanged, which handle UNK through their own smoothing). UNK counts are reported (n_dev_unk).
- `tests/test_classes.py`: 3 tests, synthetic Markov source (12 letters, 3-6 homophones per letter and role),
  31 s. `uv run pytest tests/test_classes.py` -> 3 passed.

## Plants (experiments/A5-dev/make_plants.py)
- Skeleton = `plant_naibbe_latin.pages.json` (already the fit-page skeleton), so no manuscript loading.
- plant_naibbe_german (seed 408, 2nd half of german corpus), plant_naibbe_english (seed 408, 2nd half),
  plant_naibbe_latin_2dialect (seed 410, 2nd half of latin; pages >= 55 of 111 use deck
  {alpha 7, beta1-3 7, gamma1-2 25} instead of the 78-card default). Round-trip: 100% of 19432 tokens
  decode unambiguously to their plaintext under the cipher's reading table.
- Caveat: dialect switch is checked per plaintext line, so a few tokens at the start of page 55 may still use deck A.
- Caveat: the German/English plaintext comes from the same corpora the LMs were built from (as for the existing plants).
- sha256 prefixes: german dd8cd3d83701, english 842718de30b8, latin_2dialect 79e843225728.

## Runs
- Smoke: latin oracle K=23,26, 2 restarts, 20 ILS: K=23 purity 0.994, inv. purity 0.916, 6.26 bits (o2) vs unit
  trigram 7.90; 28 s. (Smoke JSON deleted.)
- Main: `uv run python experiments/A5-dev/batch.py a,c,d,e,f1` (3 jobs at a time, each single-threaded with
  budget 270 s inside the script; logs in experiments/A5-dev/logs/). Settings: K in {15,20,23,26,30,40,60},
  4 restarts, 40 ILS iterations per restart, time split evenly over K; reading at K=26, 8 solver restarts, o3 nospace LM.
- Main batch finished: 32 JSONs in runs/ (a: 8, f1: 4, c: 4, d: 4, e: 12). No job hit an error. make_tables.py appended
  the full tables to results.md. Wall ~70 min with 3 concurrent single-thread jobs, each < 5 min.
- Decision statistic chosen after seeing all runs (development, not pre-registered): D_cls < -0.70.
