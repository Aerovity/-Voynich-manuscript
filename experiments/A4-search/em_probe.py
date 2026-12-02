"""EM diagnostics (plants only): hardened-key agreement before polish, per EM setting; sanity start from truth.
usage: em_probe.py <text> <model> <fold> '<list of robust dicts>' <n_seeds>"""
import json
import sys
import time

import numpy as np

from common import HERE, dump, evaluate, load_lm, problem, prov


def main():
    text, model, fold = sys.argv[1], sys.argv[2], int(sys.argv[3])
    settings = json.loads(sys.argv[4])
    ns = int(sys.argv[5])
    from voynich.solvers import robust as R
    from voynich.solvers.homophonic import SolverConfig, _Problem
    P = problem(text, fold)
    lm, _ = load_lm(model)
    cfg = SolverConfig(spaces="none")
    prob = _Problem(P["train"], lm, cfg)
    inv = {j: x for (g, x), j in prob.ids.items()}
    lines_u, lptr = R._flat(prob)
    K, U = lm.K, prob.U
    letter = {c: i for i, c in enumerate(lm.alphabet)}
    true_cls = np.array([letter.get(P["true_map"][inv[j]] or "a", 0) for j in range(U)])
    rows = []
    t_all = time.perf_counter()
    for st in settings:
        rc = dict(R.DEFAULTS, **st)
        tabs = R._lm_tables(lm, float(rc["lm_power"]))
        for s in range(ns) if not st.get("from_truth") else [0]:
            t = time.perf_counter()
            rng = np.random.default_rng([408, s])
            if st.get("from_truth"):
                E0 = np.full((K, U), 1e-3)
                E0[true_cls, np.arange(U)] += 1
                E0 /= E0.sum(1, keepdims=True)
                rng = type("R", (), {"dirichlet": staticmethod(lambda a, size: E0)})()
            counts = R._em(lines_u, lptr, U, K, tabs, rc, rng, time.perf_counter() + 250)
            cls = np.argmax(counts, 0)
            um = {inv[j]: lm.alphabet[cls[j]] for j in range(U)}
            ev = evaluate(P, um)
            full = np.zeros(U + 1, dtype=np.int64); full[:U] = cls; full[U] = lm.bnd_idx
            obj = prob.lm_score(full) + prob.aux_score(full)
            row = {"setting": st, "seed": s, "obj_hard": round(obj, 1), "sec": round(time.perf_counter() - t, 1),
                   **{k: round(v, 3) for k, v in ev.items()}}
            rows.append(row)
            print(json.dumps(row), flush=True)
            if time.perf_counter() - t_all > 270:
                break
    dump(HERE / "runs" / f"emprobe_{text}_{model}_f{fold}_{int(time.time())}.json", {"rows": rows, **prov()})


if __name__ == "__main__":
    main()
