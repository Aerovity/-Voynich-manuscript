"""Grids of harness cells: scheme x language model x solver config.

``build_cells`` declares the grid (its length is the ``n_cells`` used in every cell's flexibility term);
``run_grid_local`` runs it in local processes; ``grid_jobs`` builds JSON args + ``local_files`` for
``voynich.modal_jobs.runner.run_map(fn="voynich.harness.cell:cell_job", ...)`` (no job is launched here).
"""

from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor
from typing import Sequence

from .cell import SEED, inner_split, prepare_cell, remote_lm_spec, run_cell

__all__ = ["build_cells", "run_grid_local", "grid_jobs"]


def build_cells(schemes: Sequence, lm_specs: Sequence[dict], solver_cfgs: Sequence[dict]) -> list[dict]:
    """Cartesian product; each cell = {"cell_id", "scheme" (dict), "lm" (spec), "config"}."""
    cells = []
    for s in schemes:
        for lm in lm_specs:
            for ci, cfg in enumerate(solver_cfgs):
                cid = f"{s.scheme_id}|{lm['lang']}.{lm.get('variant', 'spaced')}.o{lm.get('order', 3)}|cfg{ci}"
                cells.append({"cell_id": cid, "scheme": s.to_dict(), "lm": dict(lm), "config": dict(cfg)})
    return cells


def _pages(train_pages, dev_pages, fold):
    if train_pages is None or dev_pages is None:
        from voynich.data import load_pages
        train_pages, dev_pages = inner_split(load_pages("fit"), seed=SEED, fold=fold)
    return train_pages, dev_pages


def _run_one(cell, train_pages, dev_pages, seeds, n_cells, controls):
    os.environ.setdefault("NUMBA_NUM_THREADS", "1")
    from voynich.units import UnitScheme
    out = run_cell(UnitScheme.from_dict(cell["scheme"]), cell["lm"], cell["config"], train_pages, dev_pages,
                   seeds=seeds, n_cells=n_cells, controls=controls)
    out["cell_id"] = cell["cell_id"]
    return out


def run_grid_local(cells: Sequence[dict], max_workers: int = 4, *, train_pages=None, dev_pages=None,
                   fold: int = 0, seeds: Sequence[int] = (SEED,), controls: bool = True) -> list[dict]:
    """Run every cell locally (at most ``max_workers`` processes, capped at 4). Pages default to the
    FIT inner split ``fold``. n_cells = len(cells)."""
    train_pages, dev_pages = _pages(train_pages, dev_pages, fold)
    n = len(cells)
    w = max(1, min(int(max_workers), 4, n))
    if w == 1:
        return [_run_one(c, train_pages, dev_pages, list(seeds), n, controls) for c in cells]
    with ProcessPoolExecutor(max_workers=w) as ex:
        futs = [ex.submit(_run_one, c, train_pages, dev_pages, list(seeds), n, controls) for c in cells]
        return [f.result() for f in futs]


def grid_jobs(cells: Sequence[dict], *, train_pages=None, dev_pages=None, fold: int = 0,
              seeds: Sequence[int] = (SEED,), controls: bool = True) -> tuple[list[dict], dict, list[dict]]:
    """(inputs for run_map, local_files for run_map, local contexts incl. vocab per cell).

    Unit lines are produced locally; each input's "lm" points at /data/<file>.npz, baked into the image
    through ``local_files`` (the runner's only data mechanism), with the nativeness reference precomputed."""
    from voynich.units import UnitScheme
    train_pages, dev_pages = _pages(train_pages, dev_pages, fold)
    inputs, files, ctxs = [], {}, []
    for c in cells:
        args, ctx = prepare_cell(UnitScheme.from_dict(c["scheme"]), c["lm"], c["config"], train_pages,
                                 dev_pages, seeds, len(cells), controls)
        spec, lf = remote_lm_spec(c["lm"])
        args["lm"] = spec
        args["ref_bits"] = spec.pop("ref_bits", args["ref_bits"])
        args["tag"] = c["cell_id"]
        files.update(lf)
        inputs.append(args)
        ctx["cell_id"] = c["cell_id"]
        ctxs.append(ctx)
    return inputs, files, ctxs
