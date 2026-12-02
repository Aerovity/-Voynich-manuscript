# W2-h1 worklog — lean scoring harness for decoding attacks

Owner: cryptanalyst. Seed 408. Pages: `load_pages("fit")` only, split inside it by `inner_split`.
No validation / locked pages. No Modal job launched (entry point only, unit-tested locally).
Pre-registration: none applies (tooling task; no hypothesis is scored).

## Reading (turns 1-6)
- docs/INTERFACES.md, experiments/W2-s/worklog.md, solvers/{job,homophonic,lm_dense,calib}.py, units/scheme.py,
  modal_jobs/runner.py (run_map: `local_files={local: "/data/x"}` bakes files into the image).
- Dense models present: latin and italian exist only as `*-halfA.o3.npz` (trained on half A of the 90% train
  split; meta has no `heldout_bits_per_symbol`). The demo therefore uses variant `spaced-halfA`, order 3, and the
  nativeness reference is computed from the corpus 10% held-out lines (same `split_lines`, seed 408).

## Build (turns 7-18)
- Wrote `src/voynich/harness/cell.py`, `grid.py`, `__init__.py` (docstring only; the existing 1-line docstring was
  replaced). Did not touch the pre-existing `harness/nulls.py`, `harness/plants.py`.
- `uv run pytest -q tests/test_harness_cell.py` -> 7 passed in 39 s (first run).
- Inner split on FIT (111 pages): dev sizes per fold 20/26/20/20/25.
- Stream sizes, fold 0, paragraph loci: composite/none V=116, 64,004 train / 22,605 dev units; composite/bpe:32
  V=148, 41,939 / 14,469. The scheme produced no "~" unit, so space_units = ["_"] only.
- `uv run python experiments/W2-h1/demo.py 1500` -> wall 75.5 s, 4 processes; iters_per_unit 1500 (half the
  default) chosen to keep the run under 5 min (estimated ~2-3 min at 3000). Output demo_result.json (keys + numbers,
  no decoded text). Table in README.md.
- `uv run python experiments/W2-h1/synth_check.py` -> synth_check.json (plant gain 1.554 [1.503,1.600], unit acc 1.0,
  nativeness 0.996; iid gain -0.426, nativeness 0.35).
- `grid_jobs` dry run: local_files maps the .npz to /data/<name>; cell_job ran locally on the remote-shaped input
  with path redirected to the local file (payload ~280 KB). No Modal job launched; Modal cost $0.

## Decisions / doubts
- J counts EOL bits in every model (proper code over lines), denominator = units only.
- UNK (unseen held-out unit) is one symbol in all models; in J it is part of the NULL class.
- Within-line shuffle with spaces=fixed is a very weak control (gain -2.6 to -4.0 bits/unit); token-bag is binding.
- Demo seeds: one seed (408), so no between-seed spread; CIs are line-bootstrap only.
- Nativeness can be gamed by collapsing decoded text (iid synthetic: 0.35); J is not.
