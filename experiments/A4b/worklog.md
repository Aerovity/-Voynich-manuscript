# A4b-run worklog (Modal runner worker)

Contract: prereg/A4b.yaml (66f89b8). Code hashes checked before every launch and at collect
(run_modal.check_hashes): robust.py 1eb7388d..., classes.py 44447f55... both matched at start.

## Code
- experiments/A4b/run_modal.py: imports experiments/A4/run_modal.py (unchanged) for texts, paragraph and
  line-edge preprocessing, run list (89 control specs, 156 manuscript specs) and plant truth; remote fn
  voynich.solvers.robust:run_one; robust cfg exactly as prereg (init classes, n_classes 30, starts 3,
  final_top 1, class_restarts 2, class_ils_iters 30, class_time_s 40, class_solve_restarts 8,
  class_solve_ipu 3000, polish_t0 0.3, polish_iters_per_unit 600) + time_limit_s = deadline 780 s;
  container timeout 900 s (15 min). Seeds 408, 409. 1 core, 2 GiB, max 50 containers.
- seg_pages: scope all -> None. Currier scope (manuscript): dev = inner_split(scope pages, 408, k5, fold);
  seg = preprocessed ms__all__<edges> pages whose folio is not in dev. Scope-size plants: same with the
  full paragraph-filtered plant.
- Run choice: max solver_objective_fit (robust.solve keeps `obj > best` = higher is better; cell_job picks
  max too). Held-out numbers never used.
- robust.pipeline returns no key map, so results/keys/ is not produced (robust.py is hash-pinned; not edited).
- experiments/A4b/apply_rule.py: copy of A4's with Currier power requiring acc >= 0.90, the A4b "not
  tested only if nothing passes" wording, units per cell and the per-model context table.

## Log
- A4b-smoke-001: done, 1 null probe, small robust cfg, 30 pages, 11.3 s wall, 0.0004 USD.
- A4b-controls-b01 launched (178 inputs + 1 probe, spi 90 assumed).
- A4b-controls-b01 done: 178/178 ok, 290 s wall, 0.183 USD (est 0.116). One transient Modal heartbeat
  "Deadline exceeded" warning in the log, no failed input.
- collect + apply_rule --controls-only: full plants 8/8 pass with acc >= 0.90 (D -0.60..-0.42, nat
  1.03-1.10, acc 0.93-0.98); wrong language 0/8 (D +0.20..+0.56, nat 1.23-1.41); nulls 0/65 (D -0.04..+0.51,
  nat 1.01-1.33); A-size plants 4/4 (acc 0.90-0.95); B-size plants 1/4 (acc 0.75-0.93; fails on nativeness
  1.18-1.24 or interval). Power: full scope YES, Currier A YES, Currier B NO.
- Hashes re-checked at collect: match. Launching manuscript batch (312 inputs) as the prereg requires.
- A4b-manuscript-b01 done: 312/312 ok. Hashes re-checked at collect: match. apply_rule: 0/26 cells pass on
  fold 0 or fold 1 in any scope; verdict killed (all, A), not tested (B). Task Modal spend 0.414 USD.
