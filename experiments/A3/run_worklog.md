# A3-run worklog (Modal runner worker)

Task: run the pre-registered A3 screening grid (prereg/A3.yaml, 05aef27) on Modal: 1080 cells x 23 texts,
8 restarts, fold 0, controls=False, seed 408. Run and collect only; no screening rule applied here.

## Code
- `src/voynich/modal_jobs/a3_screen.py` (NEW, shared-dir change flagged to PI): remote function
  `screen_input(arg)`. The gateway only ships functions inside the `voynich` package, so the grouped
  wrapper had to live there. One input = (text, unit-stream file) + all its cells (15 for fixed-space files,
  30 for drop files); input file passed base64-gzip in the arg (~39 KB); the 30 dense LMs baked at /data via
  local_files; calls `voynich.harness.cell.cell_job` unchanged, one LM load per model per container;
  NUMBA_NUM_THREADS=1, NUMBA_CACHE_DIR=/tmp/numba_cache (solver kernels are njit(cache=True)).
  Clock checked between cells (deadline_s, default 3000 s; timeout 3600 s) -> `truncated` flag.
- `experiments/A3/run_modal.py`: dry / smoke / price / run / collect / status.
  The runner's smoke step runs the first input under a 120 s limit, so every `run` batch starts with a
  1-cell, 1-restart probe input (`probe: true`, ignored by ingest). Consequence: the runner's post-smoke
  re-estimate uses the probe time (too low); the binding price check is the initial estimate, which uses
  my measured seconds per solve (`--spi`), plus the driver's own 22/25 USD task checks.
- Raw per-input results -> results/raw/<text>/<scheme_id>.json (rows + keys, merged across jobs);
  `run` skips cells already there; `collect` re-ingests every experiments/A3/modal/A3-screen-*/results.json.

## Log
- dry run (local, null_token_bag, 1 cell bpe16 drop-none latin, 1 restart): ok, solve 12.6 s (incl. numba load), arg 39 KB.
- A3-smoke-001: FAILED in smoke, numba not in image (cost 0.000175 USD). Fix: extra_pip numba==0.68.1, llvmlite==0.50.0 (local versions).
- A3-smoke-002: done. 2 inputs x 2 cells, 1 restart. Solve 5.2/7.7 s first cell (numba compile), 0.57/0.62 s second cell (26.8k/43.5k train units).
- price (runner estimator, 1 core, 1.5 GiB, 100 containers): full grid 24,840 solves = 5.20 USD at 8 s/solve, 12.12 USD at 20 s/solve. Launching ms_fit alone first (b01) with --spi 20 to measure 8-restart solve time.
- 04:05Z launched A3-screen-b01 (ms_fit, 48 inputs + probe, 1080 solves, 49 containers, est 0.53 USD at spi 20). First attempt of the background call failed before launch (log dir missing), nothing reached Modal.
- b01 done: 48/48 inputs ok, 0 truncated, 1080 solves, mean 4.64 s per 8-restart solve, wall 343 s, 48 containers, actual 0.0934 USD (upper bound 0.277). Modal client logged heartbeat timeouts mid-run; no effect on results.
- full-grid price from measured 4.64 s/solve (runner estimator) recorded above in the price output.
- price for the remaining 23,760 solves: 3.00 USD at 4.64 s/solve, 3.72 USD at 6 s/solve (runner estimator, 100 containers). Under 25 USD: launching. b02 = 10 nulls, --spi 6, max 100 containers.
- b02 done: 480/480 inputs ok, 10,800 solves, wall 678 s, 101 containers, actual 0.914 USD (upper bound 1.115). Task total 1.008 USD. Launching b03 = 12 plants, --spi 6, max 100 containers.
- b03 done: 576/576 inputs ok, 12,960 solves, wall 781 s, 101 containers, actual 1.005 USD (initial est 2.06, upper bound 1.28).
- collect 04:37Z: 24,840/24,840 rows, 0 failed, 0 truncated, mean 4.67 s per 8-restart solve. Task Modal actual 2.013 USD (b01 0.093 + b02 0.914 + b03 1.005 + smokes 0.0008). Runner status after: cumulative 2.33 USD.
- Note: HEAD moved during the run (79d42be at first collect, 31087699 at last); the manifest records HEAD at collect time, each job JSON records its own commit.
- No screening rule applied, no ranking, no manuscript scores inspected.
