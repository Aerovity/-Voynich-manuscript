"""W2-h1 demo: smoke test of the lean harness on the FIT inner split, fold 0 (no validation / locked pages).

2 schemes x 2 language models, 4 restarts, seed 408, both controls. Numbers are a smoke test, not a result.
Never prints or saves decoded text.

    uv run python experiments/W2-h1/demo.py [iters_per_unit]
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

OUT = Path(__file__).resolve().parent / "demo_result.json"


def main() -> None:
    from voynich.data import load_pages
    from voynich.harness.cell import inner_split
    from voynich.harness.grid import build_cells, run_grid_local
    from voynich.units import UnitScheme

    ipu = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    scope = ("kinds:paragraph",)
    schemes = [UnitScheme(view="composite", grouping="none", spaces="unit", scope=scope),
               UnitScheme(view="composite", grouping="bpe:32", spaces="unit", scope=scope)]
    lms = [{"lang": "latin", "variant": "spaced-halfA", "order": 3},
           {"lang": "italian", "variant": "spaced-halfA", "order": 3}]
    cfgs = [{"spaces": "fixed", "space_unit": "_", "restarts": 4, "iters_per_unit": ipu}]
    cells = build_cells(schemes, lms, cfgs)
    tr, dv = inner_split(load_pages("fit"), seed=408, fold=0, k=5)
    t = time.perf_counter()
    res = run_grid_local(cells, max_workers=4, train_pages=tr, dev_pages=dv, seeds=(408,), controls=True)
    wall = time.perf_counter() - t
    out = {"task": "W2-h1", "split": "fit (inner split fold 0 of 5, seed 408)", "seed": 408,
           "n_train_pages": len(tr), "n_dev_pages": len(dv), "wall_seconds": round(wall, 1),
           "note": "harness smoke test; not a result", "cells": res}
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
    print(f"wall {wall:.1f}s  train pages {len(tr)}  dev pages {len(dv)}")
    print("| cell | V | heldout units | J_uni | J | J_ngram | gain [95% CI] | shuffle gain | token-bag gain "
          "| nativeness | gap_to_ngram | key_bits | net_bits |")
    print("|" + "---|" * 13)
    for c in res:
        r = c["runs"][0]
        sh, tb = r["controls"]["shuffle"], r["controls"]["token_bag"]
        print(f"| {c['cell_id']} | {c['n_units']} | {c['n_heldout_units']} | {c['J_uni']:.3f} | {r['J']:.3f} | "
              f"{c['J_ngram']:.3f} | {r['gain']:.3f} [{r['gain_ci95'][0]:.3f}, {r['gain_ci95'][1]:.3f}] | "
              f"{sh['gain']:.3f} | {tb.get('gain', float('nan')):.3f} | {r['nativeness']:.3f} | "
              f"{r['gap_to_ngram']:.3f} | {r['key_bits']:.0f} | {r['net_bits']:.0f} |")


if __name__ == "__main__":
    main()
