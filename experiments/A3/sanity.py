"""A3-prep local sanity check: cell_job on 3 cells (one per spacing mode) x 3 texts (manuscript fit, one
plant, one null), 2 restarts, fold 0, no in-cell controls. Proves inputs and cells fit together and times
the solves; extrapolates CPU time of the full grid (1080 cells x texts, 8 restarts).
Manuscript numbers are NOT interpreted here (only that the job ran; no decoded text is produced).

Usage: uv run python experiments/A3/sanity.py
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from cells import build_cells, job_args, load_input  # noqa: E402
from voynich.harness.cell import cell_job  # noqa: E402

TEXTS = ["ms_fit", "plant_homophonic_latin", "null_token_bag"]
SCHEMES = ["bpe16__unit-fixed-spaced__edges-keep__as_written",
           "bpe16__drop-none-nospace__edges-keep__as_written",
           "bpe16__drop-lm-spaced__edges-keep__as_written"]
MODEL = "latin"
OUT = ROOT / "experiments" / "A3" / "sanity.json"


def one(cell: dict, text: str) -> dict:
    idx = json.loads((ROOT / "experiments/A3/inputs_index.json").read_text(encoding="utf-8"))
    e = next(e for e in idx["entries"] if e["text"] == text and e["scheme_id"] == cell["scheme_id"] and e["fold"] == 0)
    inp = load_input(e["path"])
    args = job_args(cell, inp, restarts=2, controls=False)
    t = time.perf_counter()
    r = cell_job(args)
    run = r["runs"][0]
    return {"text": text, "a3_scheme": cell["a3_scheme"], "model": cell["model"], "solver_spaces": cell["config"]["spaces"],
            "space_unit": args["config"].get("space_unit"), "n_units": r["n_units"],
            "n_train_units": r["n_train_units"], "n_heldout_units": r["n_heldout_units"],
            "n_heldout_unk": r["n_heldout_unk"], "seconds_solve": run["seconds_solve"],
            "seconds_total": round(time.perf_counter() - t, 2), "restarts": 2,
            # plant/null scores kept for plumbing checks; the manuscript score is not recorded here
            "gain": None if text == "ms_fit" else run["gain"]}


if __name__ == "__main__":
    cells = {c["a3_scheme"]: c for c in build_cells() if c["model"] == MODEL and c["a3_scheme"] in SCHEMES}
    jobs = [(cells[s], t) for s in SCHEMES for t in TEXTS]
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=4) as ex:
        rows = list(ex.map(one, *zip(*jobs)))
    wall = time.time() - t0
    per = {}
    for sp in ("fixed", "none", "lm"):
        xs = [r["seconds_solve"] for r in rows if r["solver_spaces"] == sp]
        per[sp] = sum(xs) / len(xs)
    idx = json.loads((ROOT / "experiments/A3/inputs_index.json").read_text(encoding="utf-8"))
    n_texts = 23  # prereg: manuscript + 10 nulls + 12 plants
    # 8 restarts ~ 4x the 2-restart time (restarts sequential inside solve). SA moves = 3000 x unit types and
    # a move costs ~ occurrences of the moved unit, so solve time ~ n_train_units: scale each spacing mode by
    # the mean n_train_units over all fold-0 input files of that mode vs the sanity inputs.
    mode_of = {"unit": "fixed"}
    rate = {}
    for sp in ("fixed", "none", "lm"):
        rs = [r for r in rows if r["solver_spaces"] == sp]
        rate[sp] = sum(r["seconds_solve"] for r in rs) / sum(r["n_train_units"] for r in rs)
    ents = idx["entries"]
    mean_unit = sum(e["n_train_units"] for e in ents if e["space_unit"] is not None) / max(1, sum(e["space_unit"] is not None for e in ents))
    mean_drop = sum(e["n_train_units"] for e in ents if e["space_unit"] is None) / max(1, sum(e["space_unit"] is None for e in ents))
    sec_8 = {"fixed": 4 * rate["fixed"] * mean_unit, "none": 4 * rate["none"] * mean_drop, "lm": 4 * rate["lm"] * mean_drop}
    cells_per_mode = 1080 // 3
    cpu_s = sum(cells_per_mode * v for v in sec_8.values()) * n_texts
    out = {"rows": rows, "wall_seconds": round(wall, 1), "mean_solve_seconds_2_restarts": per,
           "extrapolation": {"n_texts": n_texts, "n_solves": 1080 * n_texts, "restarts": 8,
                             "assumption": "solve time linear in restarts and in n_train_units; scoring overhead excluded",
                             "seconds_per_solve_8_restarts": {k: round(v, 1) for k, v in sec_8.items()},
                             "mean_train_units": {"unit": round(mean_unit), "drop": round(mean_drop)},
                             "index_files_used": len(ents), "cpu_hours": round(cpu_s / 3600, 1)}}
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8", newline="")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))
    for r in rows:
        print(r["text"], r["solver_spaces"], r["n_units"], r["n_train_units"], r["seconds_solve"])
