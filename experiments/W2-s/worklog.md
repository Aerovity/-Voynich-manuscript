# W2-s worklog — homophonic solver + power curve

Owner: cryptanalyst. Seed 408 throughout. No Voynich text loaded in this task (no `voynich.data`,
nothing under `data/raw` or `data/processed/pages*`). Pre-registration: none applies (tooling and
calibration task; no hypothesis is scored on the manuscript).

## Files
- `src/voynich/solvers/lm_dense.py` — dense KN tensors, deterministic 90/10 line split (seed 408), `build_all()`.
- `src/voynich/solvers/homophonic.py` — `solve / decode / heldout_bits_per_symbol / key_bits`, `Key`, `SolverConfig`.
- `src/voynich/solvers/calib.py` — own minimal plant generator (Markov source, homophonic key, nulls, shuffles, accuracy).
- `src/voynich/solvers/job.py` — `solve_job(args) -> dict` for `runner.run_map`.
- `tests/test_solvers.py` — 10 tests.
- `experiments/W2-s/power_curve.py`, `power_curve.json`, `power_curve.md`, `power_curve.log`.
- `experiments/W2-s/smoke_synth.py`, `prof.py` — tuning/benchmark scripts (synthetic only).
- `data/processed/lm_dense/<lang>.<spaced|nospace>.o{3,4}.npz` (build_all) and
  `<lang>.<variant>-halfA.o3.npz` (power-curve models trained on half A of the training split).

## Commands
- `uv run python -m voynich.solvers.lm_dense` (build_all; slow on arabic/hebrew/german/latin because of
  pure-numpy line loop, several minutes, CPU shared with other workers).
- `uv run python experiments/W2-s/smoke_synth.py [nulls] [cw0] <ipu>` with env R (restarts), T0, T1.
- `uv run pytest -q tests/test_solvers.py` -> 10 passed in 94 s.
- `uv run python experiments/W2-s/power_curve.py 4` (4 worker processes).

## Decisions
1. **Objective = joint likelihood, not LM-only.** On the seeded synthetic source the classic LM-only
   objective is degenerate: mapping all 50 units to one letter scores -49,411 bits vs -71,563 for the true
   key (unit accuracy 0.10). Adding the ML channel term log2 P(cipher|plain) of a homophonic channel
   (= (N-k)·H(class shares) up to a constant; k = deleted units) makes the true key the optimum
   (42,304 bits, recovered exactly). `channel_weight=1` default; `0` gives the classic objective.
   The same term is what makes NULL deletion priced correctly (deleting text is otherwise free gain).
2. **Incremental scoring.** No nulls: count-table kernel over distinct unit n-grams, expanded per unit to
   contiguous rows with a precomputed slot weight W (new code = old + (c_new - c_old)·W). Nulls: exact
   position kernel that re-scores only the windows touched by the moved unit's occurrences (merged
   regions up to n-1 non-null, non-u symbols after each occurrence). Both verified against a full numba
   re-score (max abs error 1e-4 bits, float32 tensor). The final score of every restart is a full re-score.
3. **Nulls solved in two stages** per restart: stage 1 without the NULL class (fast table kernel, full SA),
   stage 2 with NULL enabled from the stage-1 key (300 moves/unit, T0 = 0.3·mean unit frequency).
   Single-stage SA with NULL from a random start fell into a deletion-heavy attractor in 3/4 restarts.
4. **Temperature** in bits scaled by the mean unit frequency: T0 = 3.0, T1 = 0.01. T0 = 0.5 failed in
   1–2 of 4 restarts on the synthetic plant; T0 >= 2 succeeded 4/4.
5. Groups = disjoint internal unit sets (g, u) over one shared LM; channel/prior terms per group;
   swaps only within a group.
6. Prior: chi-square of class shares vs. the LM unigram (bits, weight `prior_weight`, default 0 = off).
   `max_homophones`, `max_space_units`, `max_null_share` (default 0.5) are hard constraints on moves.
7. Dense LM smoothing: interpolated KN with one discount per order (not modified KN); boundary `#`
   pads line starts and is predicted as end-of-line. Alphabet = characters with >= 20 occurrences in the
   training part; rarer characters are dropped from text.

## Speed (machine shared with other workers; numbers noisy)
- Raw numba: 1e8 float adds in 0.62 s on this box.
- Count-table delta, synthetic M=50, N=33k, order 3: ~1,300 entries per unit, 19k–33k deltas/s in numba.
- Position (null) delta: ~2–5k deltas/s.

## Power curve (run 1)
- `uv run python experiments/W2-s/power_curve.py 4`: 56 cells, wall 284 s, solver CPU 753 s. 53/56 recovered (text acc 1.0); 3 search failures; 91/112 restarts reached the best. Then `uv run python experiments/W2-s/make_md.py`.

## Errors / abandoned
- Scratchpad path in the environment text did not exist for bash; benchmark scripts kept in experiments/W2-s.

## build_all (run 1)
- Took 76 min single-process (over the 5-min local rule; I did not anticipate it). Cause: a per-line
  `np.bincount(minlength=S**4)` allocation in `build_dense`. Fixed afterwards (one bincount over all codes);
  the 34 tensors already written are unaffected (same counts). Held-out bits/sym (o4, spaced): english 2.05,
  italian 2.10, greek 2.22, latin 2.28, occitan 2.36, old_french 2.43, german 2.53, hebrew 2.55; arabic o4 nospace 2.95.
- Full suite: `uv run pytest -q` -> all passed (504 other tests + 10 solver tests).
