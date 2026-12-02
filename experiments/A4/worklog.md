# A4-run worklog (Modal runner worker)

Task: run prereg/A4.yaml (79d42be) as written: controls batch, power check, then manuscript batch (if power),
apply the screening rule mechanically. Seeds: split 408, solver 408/409/410/411, fit_split2 defaults.

## Code
- `src/voynich/modal_jobs/a4_twopart.py` (NEW): `run_one(arg)` remote function and `pipeline(...)`.
  `twopart.run_pipeline` uses ONE `seed` for both `inner_split` and the solver, and loads the model as
  `load_dense(lang, "nospace", order)` from the repo path (cannot load "nospace-novowel", and the repo path
  does not exist on Modal). So `pipeline` repeats run_pipeline's steps line for line with the same functions,
  differing only in: inner_split(seed=408) always, solver seed separate; model loaded by file path.
  fit_split2 called with its default seeds/inits. twopart.py, split2.py, solver, harness unchanged.
  Equivalence check (dry): on null_token_bag/latin/fold 0/1 restart, pipeline(solver seed 408) gives
  J, J_ngram, gap_to_ngram, nativeness, restart_scores, n_units IDENTICAL to run_pipeline(seed=408).
- Nativeness reference = model meta heldout_bits_per_symbol (ref_bits None, as run_pipeline). Novowel
  models carry their own meta value (latin_nv 3.2797), so nativeness is relative to the novowel model.
- Run choice among the 4 seeds: max `solver_objective_fit` (= key.score, best restart's training objective;
  higher is better, the same direction cell_job uses for best_seed). Held-out numbers never used.
- `experiments/A4/run_modal.py`: dry / smoke / price / run / collect / status.

## Preprocessing decisions
- Paragraph loci only (voynich.data._locus_kind == "paragraph", same as A3 "kinds:paragraph"); pages with no
  paragraph locus dropped. Applied identically to manuscript, plants and nulls (plants and nulls carry the
  full fit skeleton incl. labels). NOTE: A4-dev ran plants/nulls on all loci; here controls use the same
  paragraph-only preprocessing as the manuscript ("same code, same settings").
- line_edges drop: tokens[1:-1] per paragraph locus; loci with < 3 tokens dropped.
- Scope A/B = page.currier == "A"/"B" on fit pages. Scope-size plants: first N pages (after paragraph
  filtering) where N = number of paragraph-bearing Currier A (resp. B) fit pages.
- Plant truth shipped as token -> (letters, split) restricted to tokens in the shipped pages.

## Log
- dry (local): OK, see equivalence above. 105 paragraph pages in null_token_bag, 447 units, 23.6k train
  units; 1 restart solve 9.6 s (incl. numba compile); arg 133 KB.
- A4-smoke-001 FAILED: Windows console cp1252 cannot print Modal's check mark (cost 0.00018 USD). Fix: run
  drivers with PYTHONIOENCODING=utf-8 PYTHONUTF8=1.
- A4-smoke-002 FAILED: on Modal voynich.paths raises "pyproject.toml not found above /root/voynich" (imported
  via voynich.units/__init__ and voynich.data). Fix inside a4_twopart._setup_numba: write a container-local
  stub /root/pyproject.toml only when none exists (no shared file edited). Cost 0.00036 USD.
- A4-smoke-003: done, 2 probes x 1 restart x 40 pages, 6.9 / 8.6 s wall. Cost 0.00063 USD.
- price (1 core, 2 GiB, 50 containers): controls 356 inputs + manuscript 624 inputs = 0.72 + 1.15 USD at
  spi 60; 1.27 + 2.04 at 120.
- A4-controls-m01 (measurement, 8 inputs = plant_naibbe_latin, latin, folds 0/1, 4 seeds): 8 restarts
  take 14-23 s solve, 16-26 s wall. ALL 8 runs FAIL: D +0.06..+0.14, nativeness 1.22-1.24, held-out letter
  accuracy 0.12-0.19; best restart objective 1434-1744 (A4-dev true-key objective ~11,600). 0/64 restarts.
- Diagnostic (local, 40 s): same wrapper, same plant, ALL loci (A4-dev preprocessing), fold 0, seed 408:
  reproduces A4-dev exactly (restarts 3 and 5 at 11625, D -0.450, acc 0.954). So the difference is the
  paragraph-only preprocessing (20,737 vs 22,963 train units; split assignment also changes because page set
  changes). Not decided by me: the controls batch is run exactly as specified (paragraph only for every
  text); a NOT-pre-registered "diag" batch (4 full plants on all loci, folds 0/1, 4 seeds = 32 inputs) is
  run beside it so the PI can see whether preprocessing or chance explains it. diag rows never enter the
  power decision (apply_rule reports them separately).
- Launched background: controls b01 (348 pending inputs, spi 30, deadline 900 s) then diag d01.
- A4-controls-b01 done (348 inputs, actual 0.132 USD); A4-diag-d01 done (32 inputs, 0.020 USD).
- collect + apply_rule --controls-only: plant_full 6/8 pass (with acc >= 0.90); FAILS: plant_naibbe_latin
  fold 0 and fold 1 (0/4 runs found the key on either fold, acc 0.12-0.19). latin_s409 fold 0 found by 1/4 runs.
  Italian plants 4/4 runs every fold. Wrong language 0/8 pass (D +0.07..+0.25, nat 1.18-1.28). Nulls 0/65 pass
  (D -0.08..+0.50, nat 1.01-1.33). Scope-size plants 0/4 (A) and 0/4 (B), acc 0.03-0.10.
  => full_scope_power FALSE (needs >= 7/8). Per prereg and task: STOP, manuscript batch NOT run. Verdict no_power.
- diag (NOT prereg, all loci): 8/8 plant runs pass, D -0.59..-0.45, nat 1.03-1.09, acc 0.95-0.98.
  So the paragraph-only preprocessing, not the solver, makes plant_naibbe_latin unsolvable in 32 restarts here.
- Total task Modal spend 0.158 USD.
