# A5-run worklog (prereg/A5.yaml, step 1 only)

- classes.py sha256 checked at start: 44447f552f1041237eff125d93b25a3c21fb1d8fcda82f460850114672927a4c (a5.py checks it on every command).
- Lane: experiments/A5/, plus the remote function src/voynich/modal_jobs/a5_classes.py (as instructed by PI).
- Preprocessing: experiments/A4/run_modal.py `paragraph_only` (imported, unchanged), keep/drop edges; page join;
  inner_split(408, k=5) folds 0/1; fit_split2(mode eva, lam 1.0) on train pages; pool_rare(5); harness unit n-grams.
- Dialects: ms = Currier A/B/other(2); nulls = Currier of the fit page with the same index (asserted same bifolio),
  from load_pages("fit") metadata; two-dialect plant = page halves (as built).
- Variants: __tokshuf = tokens shuffled within each paragraph locus (random.Random(408)) before the split;
  __unitshuf = units shuffled within each page line after pooling (np default_rng(408)).
- Problems encoded locally (`a5.py prep controls`), each prep process kept < 5 min (re-run until all cached).
- Induction on Modal: one input per (problem, K), 4 restarts, time_limit 600 s, A5-dev defaults.
- Modal smoke A5-smoke-062741: 2/2 ok (first attempt failed on Windows console encoding; rerun with PYTHONIOENCODING=utf-8).
- Local probe: Naibbe Latin K=30, 4 restarts = 150 s -> 525 control inputs sent to Modal.
- Controls job A5-controls-063431: 525/525 ok, actual $0.44. Restarts at best: 464/525 runs 4/4, 48 3/4, 12 2/4, 1 1/4.
- power.json: must-pass 12/12 below -0.70 (-0.917..-1.117), must-not-pass 0/9 (max -0.575 verbose_italian); POWER HOLDS.
  Nulls (all cells/folds) -0.398..-0.083. Two-dialect tied -1.203/-1.182. Naibbe tokshuf -0.579/-0.561.
- Then: manuscript prep (load_pages("fit") only) and Modal run of 16 problems x 5 K.
- Manuscript job (A5-manuscript-*): 80/80 ok, $0.07. collect -> 121 rows complete; apply_rule -> verdict killed.
- classes.py sha256 rechecked at end: unchanged. No decoded/mapped manuscript text produced or inspected (class ids only in runs/*.json).
- Deviation notes: the null->Currier map uses page index (asserted equal bifolio) since null folios are renamed;
  must_pass_dialect runs are reported in power.json but (per prereg power line) not counted in the 12.
