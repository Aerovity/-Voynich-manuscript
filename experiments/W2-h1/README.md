# W2-h1: lean scoring harness for decoding attacks

Code: `src/voynich/harness/cell.py` (`inner_split`, `score_key`, `cell_job`, `prepare_cell`, `run_cell`),
`src/voynich/harness/grid.py` (`build_cells`, `run_grid_local`, `grid_jobs`). Tests: `tests/test_harness_cell.py`
(7 tests, about 40 s). Only `load_pages("fit")` is used; validation and locked pages are never touched.

## Exact definitions

**Inner split of FIT.** `inner_split(pages, seed=408, fold=0, k=5)`. Pages are grouped by bifolio. Each bifolio's
stratum is the most common Currier language of its pages ("?" if it has none; ties go to the alphabetically first).
Strata are taken in sorted order. Within each stratum the sorted bifolios are permuted by one
`np.random.default_rng(seed)` and dealt round-robin into k folds, and the deal continues from one stratum to the next.
Fold `fold` is fit-dev, the rest is fit-train. On FIT (111 pages) the dev sizes per fold are 20, 26, 20, 20, 25 pages.

**Unit inventory.** Units are integer-coded on the training stream (`units.to_ints`, ids 0..V-1). Held-out units
never seen in training become one escape symbol, UNK = V. Every model codes UNK as one symbol: the identity of a
new unit is not spelled out. That omitted cost is identical in J, J_uni and J_ngram, so gains and gaps are unaffected.
EOL ends every line in every model.

**Score J of a key, in bits per held-out cipher unit.** The code is sequential. At each position a null flag is
coded. A null position then emits a unit. A non-null position codes the next plaintext symbol (letter, space, or EOL,
which ends the line) with the language model, then emits a unit given that class:

    line bits = LM bits of decoded line (non-null symbols + EOL; order-1 boundary pads)
              + sum_{non-null u} [-log2 P(u | key(u)) - log2(1 - p_null)] - log2(1 - p_null)   (EOL step)
              + sum_{null u}     [-log2 p_null - log2 P(u | NULL)]
    J = sum of line bits over held-out lines / number of held-out units   (EOLs not in the denominator)

The NULL class is the units the key maps to None, plus UNK. All estimates come from the training stream decoded
by the same key, with add-0.5 smoothing:

- `p_null = (n_null + 0.5) / (n_null + n_nonnull + n_lines + 1)`.
- `P(u | c) = (n(c,u) + 0.5) / (n(c) + 0.5 |U_c|)`, where U_c is the set of units the key maps to c.
- U_NULL also contains UNK, so a held-out unit never seen in training gets the smoothed NULL mass.

With the key fixed, every step is a normalised distribution, so this is a proper code. The tests check this by
enumerating every line up to length 6: total probability is in (0.95, 1]. Two approximations remain. The key is not
coded in J; it is counted in the flexibility term. The LM tensor is float32.

**Baselines (same held-out stream and inventory, including UNK and EOL).**
- `J_uni`: unit unigram, `(c + 0.5) / (N + 0.5 (V + 2))`.
- `J_ngram`: order-3 unit n-gram, interpolated Witten-Bell, with J_uni's unigram at the bottom of the recursion.
  This is the "no language needed" ceiling.

`gain = J_uni - J`, `gap_to_ngram = J - J_ngram`. The 95% CIs come from a bootstrap over held-out lines
(1000 resamples, seed = run seed).

**Nativeness.** LM bits per predicted symbol (letters, spaces, EOL) of the decoded held-out lines, divided by the
same model's bits per symbol on the 10% held-out lines of its own corpus (`lm_dense.split_lines`, seed 408; taken
from the model meta when present, otherwise computed locally from `data/corpora/<lang>/norm.txt`, with the SHA
checked against the model meta). The demo models are `*-halfA` (trained on half A of the 90% part), so their 10%
part is still held out.

**Controls (same code path; the key is refitted with the same seed and config).**
- `shuffle`: units shuffled within each line, in training and held-out alike.
- `token_bag`: each token (a maximal run of non-space units) is replaced by an i.i.d. draw from the token
  distribution of its own part. Space runs and line lengths in tokens are kept. This control needs a space unit;
  without one it is reported as unavailable.

Both report gain against their own J_uni and J_ngram; `gain_minus_<control>` is also reported.

**Flexibility.** `flex_bits = key_bits(key) + log2(n_cells)`, `total_gain_bits = gain * n_heldout_units`,
`net_bits = total_gain_bits - flex_bits`.

**Outputs.** `run_cell(...)` returns the `cell_job` output plus `scheme_id`, the scheme, the vocab, the train and dev
folios, `data_hashes()` (transliteration SHA-256) and the git commit. `cell_job` returns per-seed runs (key, J,
gain + CI, gap + CI, nativeness, key_bits, flex, net, controls, timings), the input SHA-256s and the seed.

## Remote use (not launched in this task)

`grid_jobs(cells)` builds the inputs and `local_files` for:

    runner.run_map(job_id, h_id, "voynich.harness.cell:cell_job", inputs, local_files=files, ...)

The unit lines are produced locally as integers. Each input's `"lm"` is `{"path": "/data/<file>.npz"}`. The
`.npz` reaches the container through the runner's `local_files` mechanism (`image.add_local_file(local, remote)` in
`runner.build_image`). The nativeness reference is precomputed locally and passed as `ref_bits`, because the corpora
are not shipped. Each payload is about 280 KB for one cell. A local dry run of `cell_job` on such an input (with the
path pointed at the local file) succeeded.

## Demo (smoke test of the harness, not a result)

`uv run python experiments/W2-h1/demo.py 1500` ran in 75 s on 4 processes.

- Data: FIT inner split fold 0 (91 train / 20 dev pages), paragraph loci.
- Solver: `spaces=fixed` (unit "_"), 4 restarts, `iters_per_unit=1500` (half the default, to stay well under
  5 minutes), seed 408.
- `n_cells = 4`. Output: `demo_result.json`. Gains are in bits per unit.

| scheme | LM | V | dev units | J_uni | J | J_ngram | gain [95% CI] | shuffle gain | token-bag gain | nativeness | gap_to_ngram | net bits |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| composite/none | latin o3 | 116 | 22605 | 4.118 | 4.043 | 2.351 | 0.075 [0.040, 0.110] | -2.635 | 0.128 | 1.27 | 1.69 | 1173 |
| composite/none | italian o3 | 116 | 22605 | 4.118 | 4.508 | 2.351 | -0.390 [-0.442, -0.339] | -3.580 | -0.322 | 1.45 | 2.16 | -9327 |
| composite/bpe:32 | latin o3 | 148 | 14469 | 5.089 | 5.384 | 3.695 | -0.295 [-0.338, -0.255] | -3.303 | -0.336 | 1.32 | 1.69 | -4932 |
| composite/bpe:32 | italian o3 | 148 | 14469 | 5.089 | 5.596 | 3.695 | -0.507 [-0.561, -0.454] | -3.981 | -0.499 | 1.54 | 1.90 | -7981 |

What this shows about the harness (not about the manuscript):

- The within-line shuffle is a weak control when the space unit is fixed: shuffled spaces make text that no
  language model likes. Token-bag is the binding control. Real gain minus token-bag gain is -0.053, -0.068, +0.041 and -0.008 for the four cells
  (CIs on the difference are not computed); no cell clearly beats it.
- J stays 1.7 to 2.2 bits per unit above the unit n-gram.

## Synthetic calibration (`synth_check.py`, `synth_check.json`; same setting as the tests)

Setting: planted homophonic cipher, 16-letter order-3 Markov source, 26 units, 16k train / 4k held-out units,
2 restarts.

| case | unit accuracy | gain [95% CI] | J vs J_ngram | shuffle gain | token-bag gain | nativeness |
|---|---|---|---|---|---|---|
| planted cipher | 1.0 | 1.554 [1.503, 1.600] | 3.13 < 3.48 | -0.43 | 1.38 | 1.00 |
| i.i.d. stream | n/a | -0.426 | 4.72 > 4.54 | -0.43 | -0.43 | 0.35 |

On the i.i.d. stream the solver collapses the decoded text to a few frequent letters. That drives nativeness down
to 0.35, but J charges the cost through the channel term. So nativeness alone can be gamed, and J cannot.
