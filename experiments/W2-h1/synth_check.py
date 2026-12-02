"""Synthetic calibration numbers of the harness (same world as tests/test_harness_cell.py). Seed 408."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np


def main() -> None:
    from voynich.harness import cell as hc
    from voynich.solvers import calib
    from voynich.solvers.homophonic import Key
    from voynich.solvers.lm_dense import build_dense
    A = "abcdefghijklmnop"
    rng = np.random.default_rng(408)
    lm = build_dense(calib.markov_source(A, 3, 120_000, rng), A, 3, spaced=False)
    ref = lm.bits_per_symbol(calib.markov_source(A, 3, 10_000, rng))
    ptr, pdv = calib.markov_source(A, 3, 16_000, rng), calib.markov_source(A, 3, 4_000, rng)
    k = calib.make_homophonic_key(ptr, A, 26, rng)
    tr, dv = calib.encipher(ptr, k, rng), calib.encipher(pdv, k, rng)
    p = np.random.default_rng(7).dirichlet(np.ones(26))
    r2 = np.random.default_rng(7)
    tri = [list(r2.choice(26, size=len(x), p=p)) for x in tr]
    dvi = [list(r2.choice(26, size=len(x), p=p)) for x in dv]
    cfg = {"spaces": "none", "restarts": 2, "iters_per_unit": 1500}
    out = {}
    for name, (a, b) in {"plant": (tr, dv), "iid": (tri, dvi)}.items():
        o = hc.cell_job({"train_lines": a, "dev_lines": b, "n_units": 26, "lm": {"lang": "synthetic"},
                         "ref_bits": ref, "config": cfg, "seeds": [408], "n_cells": 4, "controls": True,
                         "space_units": [0]}, lm=lm)
        r = o["runs"][0]
        out[name] = {"J_uni": o["J_uni"], "J": r["J"], "J_ngram": o["J_ngram"], "gain": r["gain"],
                     "gain_ci95": r["gain_ci95"], "shuffle_gain": r["controls"]["shuffle"]["gain"],
                     "token_bag_gain": r["controls"]["token_bag"]["gain"], "nativeness": r["nativeness"],
                     "unit_accuracy": (calib.unit_accuracy(Key.from_json(r["key"]), calib.true_map(k))
                                       if name == "plant" else None),
                     "net_bits": r["net_bits"]}
        print(name, json.dumps(out[name]))
    (Path(__file__).resolve().parent / "synth_check.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
