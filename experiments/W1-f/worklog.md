# W1-f worklog -- Modal gateway with cost guard

Date: 2026-12-02. Seed 408 (recorded in the smoke job's meta; the job is deterministic). No manuscript
data touched; no locked folios read. No git commands other than `git rev-parse HEAD` (inside the runner).

## Reading
- `CLAUDE.md`, `docs/INTERFACES.md`, `src/voynich/modal_jobs/hello.py`, `src/voynich/paths.py`,
  `pyproject.toml`, `.lab/ledger/modal.csv` (read only: one row W0-hello $0.0002).
- Modal 1.7.0 API checked from the installed package: `App.function` signature (timeout, max_containers,
  scaledown_window 2..3600, region, nonpreemptible default False, include_source), `Image.debian_slim`,
  `uv_pip_install`, `add_local_python_source`, `add_local_file`, `FunctionCall.get(timeout)`/`cancel`,
  and `_runtime/user_code_imports.py` (a global function decorated inside another function is supported:
  the container imports the module and falls back to an ad-hoc App).

## Decisions
- Remote side is a stdlib-only trampoline `voynich.modal_jobs._remote.invoke` that imports the target
  `"voynich.x:f"`, returns result + timings + `MODAL_TASK_ID`. The per-job App is built inside
  `run_map` (resources vary per job); not `serialized=True`, so no cloudpickle/version coupling.
- `include_source=False`: only the image's `add_local_python_source("voynich")` (default ignore = only
  `*.py`) is shipped. `assert_shippable` refuses `.lab/locked/**` and `*.key`, also scans directories.
- Cumulative spend also counts ledger rows whose job_id has no JSON (W0-hello), so status shows $0.0002
  of pre-runner spend. Ledger is never written.
- Planned seconds/container = ceil(n/c)*s_per_input + 30 s cold start + scaledown window.
- actual_usd = sum over containers of (last output - module import + scaledown + 5 s boot allowance)
  x rates, no 1.3. Falls back to wall-clock x max_containers (labelled UPPER BOUND) when timings are
  missing. Image build time is not in actual_usd (Modal bills builds separately; small).
- Duplicate job ids refused (keeps the accounting append-only).
- Smoke 120 s limit is enforced client-side from first spawn (spawn + get(timeout) + cancel).

## Commands
1. `uv run pytest -q` -> first run 2 failed (find_spec raising for missing parent package; message
   wording) -> fixed -> **70 passed** (26 scaffold + 44 new).
2. `uv run python -m voynich.modal_jobs.runner status` -> cumulative 0.0002 before the job.
3. `uv run python experiments/W1-f/run_smoke.py` -> image built in 8.1 s, app ap-318Rmyu3HoxuXlF5wooE4b,
   results [285, 328350, 332833500, 333283335000] (correct). est_usd 0.001367 initial / 0.001294
   re-estimated; wall clock 41.4 s; 2 containers, 12.2 s and 11.9 s billed-seconds estimate;
   actual_usd 0.000343 (upper bound 0.001177).
4. `status` after: cumulative 0.000543, remaining 99.999457, jobs 2 (1 JSON + 1 ledger-only).

## Windows notes
- Modal's rich output prints a check-mark glyph; ran with `PYTHONIOENCODING=utf-8` to be safe in Git Bash.
- No path issues with spaces: no mounts of the project folder, all paths via pathlib.
