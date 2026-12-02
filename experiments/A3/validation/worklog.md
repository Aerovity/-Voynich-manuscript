# A3-val worklog (confirmation step, validation call 1)

Script: experiments/A3/validation/run_val.py. Seeds 408/409/410 x 8 restarts; L* fixed from fold 0.
Null regeneration: token_bag / glyph_markov stats from manuscript fit part, skeleton from validation part; harness nulls API takes one pages arg, so the generator reuses the module's pieces (documented in the script docstring). line_shuffle = nulls.line_shuffle(validation pages).

## Step 0 (fit fold 4 as validation, scheme bpe16 drop-lm keep as_written)
- step0 build: 11 inputs in 51 s; ms_fit train/val units (37719/9745, V 57) identical to the fold-4 grid input; null train parts identical, null val parts regenerated (differ, as designed). Launch A3-val-step0-001 on Modal.
- A3-val-step0-001: 11 inputs + probe ok, wall 336 s, actual 0.0496 USD.
- step0 analyze (result_step0.json): G -0.319, null_excess 0.070 [95% CI -0.203, 0.137], specificity 0.649, shows_life false; per-page recomputation equals harness J/J_uni (max diff 0.0); pooled bifolio sums equal G.
- fold-4 reference (screen_fold4.jsonl, scheme_row with L* fixed): G -0.266, null_excess 0.0985, specificity 0.702 (step0_reference_fold4.txt).
- Difference explained: manuscript inputs identical to fold 4 (J_uni equal); step0 keeps the best-fit seed of 3 (409 for ms), the grid used 408 only; null validation parts regenerated. Exact check: local seed-408 solve on the step-0 manuscript input reproduces the fold-4 G to 0.0e+00 (-0.265992746630). Chain verified -> real run.

## Validation (call 1)
- build val: 33 inputs (3 schemes x 11 texts) in 142 s; 10 regenerated nulls in data/processed/nulls_validation/. Launch A3-val-001 (validation call 1).
- A3-val-001: 33 inputs + probe ok, 1485 solves (3 schemes x 15 models x 11 texts x 3 seeds, 8 restarts), wall 648 s, actual 0.2505 USD (initial est 0.276). Validation call 1 of 3 for each scheme; no re-runs.
- analyze val -> result.json; per-page recomputation equals harness J/J_uni (max diff 0.0); bootstrap 1000 resamples of validation bifolios (seed 408), shared across texts.
- Runner cumulative before: 8.08 USD. Task cost: step0 0.0496 + val 0.2505 = 0.300 USD.
