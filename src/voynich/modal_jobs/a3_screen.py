"""A3 screening (prereg/A3.yaml): remote function for ``runner.run_map``.

One input = one (text, unit-stream file) with all the cells that share it. The unit-stream file (gzip JSON
from experiments/A3/make_inputs.py) is passed base64-encoded in the argument; the dense models are baked into
the image at ``arg["lm_dir"]`` through ``local_files``. Each cell is run by
``voynich.harness.cell.cell_job`` (unchanged). The clock is checked between cells: when the next cell would
pass ``deadline_s`` the function returns what is finished with ``truncated: true``.

Written by the A3-run worker because the gateway only ships functions inside the ``voynich`` package.
No decoded text is produced here; keys are returned as the solver's JSON (unit id -> symbol).
"""

from __future__ import annotations

import base64
import gzip
import json
import os
import time


def _setup_numba() -> None:
    os.environ.setdefault("NUMBA_NUM_THREADS", "1")
    if not os.environ.get("NUMBA_CACHE_DIR"):
        d = "/tmp/numba_cache" if os.path.isdir("/tmp") else os.path.join(os.getcwd(), ".numba_cache")
        os.makedirs(d, exist_ok=True)
        os.environ["NUMBA_CACHE_DIR"] = d


def screen_input(arg: dict) -> dict:
    t0 = time.perf_counter()
    _setup_numba()
    from voynich.harness.cell import cell_job
    from voynich.solvers.lm_dense import load_dense

    inp = json.loads(gzip.decompress(base64.b64decode(arg["data_b64"])).decode("utf-8"))
    if inp["scheme_id"] != arg["scheme_id"] or inp["text"] != arg["text"]:
        raise ValueError("input data does not match the declared text/scheme")
    deadline = float(arg.get("deadline_s", 1e9))
    restarts = arg.get("restarts")
    lms: dict = {}
    rows, keys = [], {}
    truncated = False
    max_cell_s = 0.0
    for c in arg["cells"]:
        elapsed = time.perf_counter() - t0
        if rows and elapsed + 1.25 * max_cell_s > deadline:
            truncated = True
            break
        tc = time.perf_counter()
        if c["lm_file"] not in lms:
            lms[c["lm_file"]] = load_dense(os.path.join(arg["lm_dir"], c["lm_file"]))
        cfg = dict(c["config"])
        if restarts is not None:
            cfg["restarts"] = int(restarts)
        job = {"train_lines": inp["train_lines"], "dev_lines": inp["dev_lines"], "n_units": int(inp["n_units"]),
               "lm": {"path": os.path.join(arg["lm_dir"], c["lm_file"])}, "ref_bits": c.get("ref_bits"),
               "config": cfg, "seeds": list(arg.get("seeds", [408])), "n_cells": int(arg.get("n_cells", 1080)),
               "controls": bool(arg.get("controls", False)), "space_units": list(c.get("space_units", [])),
               "tag": {"cell_id": c["cell_id"], "text": arg["text"], "fold": inp["fold"]}}
        r = cell_job(job, lm=lms[c["lm_file"]])
        run = next(x for x in r["runs"] if x["seed"] == r["best_seed"])
        best = float(run["solver_objective_fit"])
        rs = [float(s) for s in run["restart_scores"]]
        rows.append({
            "cell_id": c["cell_id"], "n_units": r["n_units"], "n_train_units": r["n_train_units"],
            "n_heldout_units": r["n_heldout_units"], "n_heldout_unk": r["n_heldout_unk"],
            "J": run["J"], "J_uni": r["J_uni"], "J_ngram": r["J_ngram"], "gain": run["gain"],
            "gain_ci95": run["gain_ci95"], "gap_to_ngram": run["gap_to_ngram"],
            "gap_to_ngram_ci95": run["gap_to_ngram_ci95"], "nativeness": run["nativeness"],
            "key_bits": run["key_bits"], "lm_bits_per_symbol_heldout": run["lm_bits_per_symbol_heldout"],
            "solver_objective_fit": best, "restart_scores": rs,
            "restart_agreement": sum(1 for s in rs if s >= best - 1.0), "n_restarts": len(rs),
            "seconds_solve": run["seconds_solve"], "seconds": round(time.perf_counter() - tc, 3),
            "seed": run["seed"], "config": r["config"], "ref_bits": r["ref_bits"],
            "input_sha256": r["input_sha256"],
        })
        keys[c["cell_id"]] = run["key"]
        max_cell_s = max(max_cell_s, time.perf_counter() - tc)
    return {"text": arg["text"], "scheme_id": arg["scheme_id"], "fold": inp["fold"], "probe": bool(arg.get("probe")),
            "input_file_sha256": arg.get("file_sha256"), "n_cells_requested": len(arg["cells"]),
            "n_cells_done": len(rows), "truncated": truncated, "rows": rows, "keys": keys,
            "data_hashes": inp.get("data_hashes"), "inputs_git_commit": inp.get("git_commit"),
            "seconds_total": round(time.perf_counter() - t0, 3)}
