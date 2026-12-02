"""A3-prep: the 1080 cells of prereg/A3.yaml (72 schemes x 15 models) -> experiments/A3/cells.json.

A cell = (A3 scheme, language model). The scheme fixes the spacing triple (scheme spaces, solver spaces,
LM variant); the model is one of 15 (8 candidates, 5 vowel-less candidates, English and vowel-less English
as reference only). The LM file is <lang>.<variant>.o3.npz with variant = spaced|nospace, plus "-novowel"
for the vowel-less models.

Solver config (prereg): voynich.solvers.homophonic.SolverConfig with restarts=8, channel_weight=1,
nulls=False, spaces in {fixed, none, lm}, all other fields at their defaults; order 3 is the LM order.
For spaces="fixed" the solver needs the id of the space unit: it is NOT in cells.json (ids depend on the
input file); ``job_args`` fills it from the input file's ``space_unit`` (the id of "_" in the training
vocabulary) and refuses a fixed cell whose input has none.

Usage: uv run python experiments/A3/cells.py   (writes cells.json)
"""
from __future__ import annotations

import gzip
import json
import math
import sys
from dataclasses import fields
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from make_inputs import a3_schemes  # noqa: E402
from voynich.solvers.homophonic import SolverConfig  # noqa: E402

ORDER = 3
RESTARTS = 8
CANDIDATES = ["latin", "italian", "occitan", "old_french", "german", "hebrew", "arabic", "greek"]
VOWEL_LESS = ["latin", "italian", "occitan", "old_french", "german"]
GROUPS = {"latin": "romance", "italian": "romance", "occitan": "romance", "old_french": "romance",
          "german": "german", "hebrew": "hebrew", "arabic": "arabic", "greek": "greek", "english": "english"}
OUT = ROOT / "experiments" / "A3" / "cells.json"


def models() -> list[dict]:
    m = [{"model": l, "lang": l, "novowel": False, "eligible": True} for l in CANDIDATES]
    m += [{"model": f"{l}-novowel", "lang": l, "novowel": True, "eligible": True} for l in VOWEL_LESS]
    m += [{"model": "english", "lang": "english", "novowel": False, "eligible": False},
          {"model": "english-novowel", "lang": "english", "novowel": True, "eligible": False}]
    for x in m:
        x["group"] = GROUPS[x["lang"]]
    assert len(m) == 15
    return m


def solver_config(solver_spaces: str) -> dict:
    cfg = SolverConfig(spaces=solver_spaces, space_unit=None, nulls=False, channel_weight=1.0, restarts=RESTARTS)
    return cfg.to_json()


def build_cells() -> list[dict]:
    cells = []
    for s in a3_schemes():
        _sch_spaces, solver_spaces, lm_variant = s["spacing"]
        for m in models():
            variant = lm_variant + ("-novowel" if m["novowel"] else "")
            cells.append({
                "cell_id": f"{s['a3_scheme']}__{m['model']}",
                "a3_scheme": s["a3_scheme"], "scheme_id": s["scheme_id"], "spacing": s["spacing"],
                "grouping": s["grouping"], "line_edges": s["line_edges"], "order": s["order"],
                "model": m["model"], "group": m["group"], "eligible": m["eligible"],
                "lm": {"lang": m["lang"], "variant": variant, "order": ORDER},
                "lm_file": f"{m['lang']}.{variant}.o{ORDER}.npz",
                "config": solver_config(solver_spaces),
                "space_unit": "from input file" if solver_spaces == "fixed" else None,
            })
    assert len(cells) == 1080 and len({c["cell_id"] for c in cells}) == 1080
    return cells


def load_input(path: str | Path) -> dict:
    p = Path(path)
    p = p if p.is_absolute() else ROOT / p
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return json.load(f)


def job_args(cell: dict, inp: dict, *, restarts: int | None = None, seeds=(408,), n_cells: int = 1080,
             controls: bool = False, lm_spec: dict | None = None) -> dict:
    """cell_job args for one (cell, input file). ``inp`` = the loaded input record."""
    if inp["scheme_id"] != cell["scheme_id"]:
        raise ValueError("input file is for another scheme")
    cfg = dict(cell["config"])
    if restarts is not None:
        cfg["restarts"] = int(restarts)
    if cfg["spaces"] == "fixed":
        if inp.get("space_unit") is None:
            raise ValueError("spaces=fixed but the input has no space unit")
        cfg["space_unit"] = int(inp["space_unit"])
    space_units = [int(inp["space_unit"])] if inp.get("space_unit") is not None else []
    return {"train_lines": inp["train_lines"], "dev_lines": inp["dev_lines"], "n_units": int(inp["n_units"]),
            "lm": lm_spec or dict(cell["lm"]), "config": cfg, "seeds": list(seeds), "n_cells": n_cells,
            "controls": controls, "space_units": space_units,
            "tag": {"cell_id": cell["cell_id"], "text": inp["text"], "fold": inp["fold"]}}


if __name__ == "__main__":
    known = {f.name for f in fields(SolverConfig)}
    cells = build_cells()
    assert all(set(c["config"]) <= known for c in cells)
    missing = sorted({c["lm_file"] for c in cells if not (ROOT / "data/processed/lm_dense" / c["lm_file"]).exists()})
    OUT.write_text(json.dumps({"prereg": "prereg/A3.yaml", "n_cells": len(cells), "n_schemes": 72, "n_models": 15,
                               "flexibility_bits_cell_choice": math.log2(len(cells)), "models": models(),
                               "lm_files_missing": missing, "cells": cells}, indent=1),
                   encoding="utf-8", newline="")
    print(f"{len(cells)} cells, {len({c['lm_file'] for c in cells})} LM files, missing {missing} -> {OUT}")
