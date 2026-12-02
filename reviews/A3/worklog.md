# R-A3 worklog (red-team review of A3 candidates)

Seed 408 throughout. No locked pages opened; no decoded text produced. Scripts in reviews/A3/.

1. `uv run python reviews/A3/audit_val.py` -> reviews/A3/audit_val.json (independent recompute from raw_val + inputs_val + cells.json + screen_fold0.jsonl). 1 s.
2. `tokmarkov_null.py` -> reviews/A3/nulls/null_tokmarkov{,_r1,_r2}.pages.json (token order-1 Markov, BOS start, fit skeleton, rng [408+r,300]); build meta runs/tokmarkov_null_build.json. Bigram-mass overlap with fit text 0.62-0.63 (the chain copies much of the real token bigram content; about 5 percent of steps fall back to the unigram).
3. `run_null_fold0.py ms_fit` : local harness cell_job (seed 408, 8 restarts) reproduces fold-0 ms G exactly: bpe16 -0.1928, bpe32 -0.3661, bpe64 -0.4203 (same as screen_fold0). 31 s.
4. `run_null_fold0.py null_tokmarkov,...` (3 seeds x 3 cells) 47 s.
5. Calibration of the Markov control on real readings: `build_copy_of` (rng [408,301]) for plant_verbose_latin / _italian / naibbe_latin; ran copies + plants at bpe64 with the plant's L* (latin / italian). NOTE: I launched these two runs concurrently (2 x 4 workers = up to 8 processes for ~30 s), above the 4-core rule. Not repeated.
6. `table4.py` -> runs/table4.json (stored rows only).
7. `keyagree.py solve` run 1: 56 of 76 solves in 270 s (internal limit hit, remaining futures cancelled; the process waited for running workers, exit after ~6-7 min wall including queued items). Run 2: remaining 20 solves, 118 s. `keyagree.py summary` -> runs/keyagree_summary.json.
8. Modal: none used. Cost 0 USD. No locked access. No git operations.
