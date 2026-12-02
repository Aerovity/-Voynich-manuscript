"""Per-start success rate of a search method on one plant problem (plants only).
usage: method_test.py <text> <model> <fold> <n_starts> <tag> '<robust json>' [time_limit_s]
Each start = robust.solve(starts=1, final_top=1) with its own seed; success = held-out letter acc >= 0.90."""
import json
import sys
import time

import numpy as np

from common import HERE, dump, evaluate, load_lm, problem, prov, umap_from_key


def main():
    text, model, fold, n, tag = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    rc = json.loads(sys.argv[6])
    tlim = float(sys.argv[7]) if len(sys.argv) > 7 else 280
    seg = sys.argv[8] if len(sys.argv) > 8 else "train"
    from voynich.solvers.robust import solve
    t0 = time.perf_counter()
    P = problem(text, fold, seg=seg)
    lm, lmf = load_lm(model)
    rc_run = dict(rc)
    if rc.get("init") == "classes":
        rc_run["roles"] = [{"W": 0, "P": 1, "S": 2}.get(v[0], 0) for v in P["vocab"]]
    rows = []
    for r in range(n):
        if time.perf_counter() - t0 > tlim:
            break
        t = time.perf_counter()
        cfg = {"spaces": "none", "channel_weight": 1.0, "robust": dict({"starts": 1, "final_top": 1}, **rc_run)}
        key = solve(P["train"], lm, cfg, np.random.default_rng([408, r]))
        ev = evaluate(P, umap_from_key(key))
        row = {"start": r, "objective": round(key.score, 1), "cpu_s": round(time.perf_counter() - t, 2), **ev,
               "success": bool(ev.get("acc_dev", 0) >= 0.90)}
        rows.append(row)
        print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in row.items()}), flush=True)
    out = {"seg": seg, "text": text, "model": model, "fold": fold, "tag": tag, "robust": rc, "V": len(P["vocab"]),
           "n_train_units": P["n_train_units"], "starts": rows, "n_success": sum(r["success"] for r in rows),
           "n_run": len(rows), "cpu_s_mean": float(np.mean([r["cpu_s"] for r in rows])) if rows else None,
           "train_sha256": P["sha"], "lm_file": lmf, **prov()}
    dump(HERE / "runs" / f"method_{tag}_{text}_{model}_f{fold}_seg{seg}.json", out)
    print("SUMMARY", out["n_success"], "/", out["n_run"], "cpu_s_mean", out["cpu_s_mean"])


if __name__ == "__main__":
    main()
