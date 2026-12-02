"""Idea 1: where do failed restarts of the existing annealer end? (plants only)
usage: diagnose.py <text> <model> <fold> <n_restarts> [time_limit_s]"""
import sys
import time

import numpy as np

from common import HERE, dump, evaluate, load_lm, problem, prov, true_cls_objective, umap_from_key


def main():
    text, model, fold, nr = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    tlim = float(sys.argv[5]) if len(sys.argv) > 5 else 280
    from voynich.solvers.homophonic import solve
    t0 = time.perf_counter()
    P = problem(text, fold)
    lm, lmf = load_lm(model)
    cfg = {"spaces": "none", "restarts": 1, "channel_weight": 1.0}
    rows = []
    for r in range(nr):
        if time.perf_counter() - t0 > tlim:
            break
        t = time.perf_counter()
        key = solve(P["train"], lm, cfg, np.random.default_rng([408, r]))
        row = {"restart": r, "objective": key.score, "seconds": round(time.perf_counter() - t, 2),
               **evaluate(P, umap_from_key(key))}
        rows.append(row)
        print(row, flush=True)
    out = {"text": text, "model": model, "fold": fold, "V": len(P["vocab"]), "n_train_units": P["n_train_units"],
           "n_pages": P["n_pages"], "objective_true_key": true_cls_objective(P, lm), "restarts": rows,
           "true_key_eval": evaluate(P, {u: s for u, s in P["true_map"].items()}),
           "train_sha256": P["sha"], "lm_file": lmf, **prov()}
    dump(HERE / "runs" / f"diag_{text}_{model}_f{fold}.json", out)
    print({k: out[k] for k in ("V", "n_train_units", "n_pages", "objective_true_key", "true_key_eval")})


if __name__ == "__main__":
    main()
