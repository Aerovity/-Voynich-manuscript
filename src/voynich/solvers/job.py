"""JSON-in / JSON-out wrapper for remote (Modal) solves via voynich.modal_jobs.runner.run_map.

args = {
  "unit_lines": [[int, ...], ...],                 # ciphertext (fit)
  "lm": {"path": "/data/latin.spaced.o4.npz"}      # or {"lang": "latin", "variant": "spaced", "order": 4}
  "config": {...SolverConfig fields...},
  "seeds": [408, ...],                             # one independent solve per seed (default [408])
  "heldout_lines": [[int, ...], ...],              # optional: scored with each key
  "heldout_groups": [...],                         # optional group labels for heldout_lines
  "score_lm": {...same form as "lm"...},           # optional: model for held-out scoring
  "tag": "anything"                                # echoed back
}
returns {"tag", "runs": [{"seed", "key": <Key dict>, "heldout_bits_per_symbol", "key_bits", "seconds"}]}
"""

from __future__ import annotations

import json
import time

import numpy as np


def _load_lm(spec: dict):
    from .lm_dense import load_dense
    if "path" in spec:
        return load_dense(spec["path"])
    return load_dense(spec["lang"], spec.get("variant", "spaced"), int(spec.get("order", 4)))


def solve_job(args: dict) -> dict:
    from .homophonic import SolverConfig, heldout_bits_per_symbol, key_bits, solve
    lm = _load_lm(args["lm"])
    score_lm = _load_lm(args["score_lm"]) if args.get("score_lm") else lm
    cfg = SolverConfig(**args.get("config", {}))
    runs = []
    for seed in args.get("seeds", [408]):
        t = time.perf_counter()
        key = solve(args["unit_lines"], lm, cfg, np.random.default_rng(int(seed)))
        r = {"seed": int(seed), "key": json.loads(key.to_json()), "key_bits": key_bits(key),
             "seconds": round(time.perf_counter() - t, 3)}
        if args.get("heldout_lines") is not None:
            r["heldout_bits_per_symbol"] = heldout_bits_per_symbol(
                key, args["heldout_lines"], score_lm, args.get("heldout_groups"))
        runs.append(r)
    return {"tag": args.get("tag"), "runs": runs}
