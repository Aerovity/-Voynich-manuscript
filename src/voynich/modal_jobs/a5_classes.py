"""A5 (prereg/A5.yaml) step 1: remote function for ``runner.run_map``.

One input = one (text, cell, fold, K): encoded unit lines (ids only, prepared locally by
experiments/A5/prep.py), roles per unit, optional dialect labels per line. Runs
``voynich.solvers.classes.induce_classes`` (order 1, A5-dev defaults, 4 restarts) and returns held-out
order-1/2 class bits per unit, restart log-likelihoods and the class id per unit. No text of any kind is
decoded. Written by the A5-run worker.
"""
from __future__ import annotations

import time


def run_one(arg: dict) -> dict:
    """arg: run_id, K, restarts, time_limit_s, seed, blob (gzip/base64 JSON: train, dev, roles, gtr, gdv,
    unit_truth (plants, unit id -> letter) or null)."""
    t0 = time.perf_counter()
    from voynich.modal_jobs.a4_twopart import _setup_numba, decode_blob
    _setup_numba()
    import numpy as np
    from voynich.solvers import classes as C

    P = decode_blob(arg["blob"])
    tr, dv, roles = P["train"], P["dev"], np.asarray(P["roles"], dtype=np.int64)
    gtr, gdv = P.get("gtr"), P.get("gdv")
    K = int(arg["K"])
    m = C.induce_classes(tr, roles, K, restarts=int(arg.get("restarts", 4)), seed=int(arg.get("seed", 408)),
                         groups=gtr, time_limit=float(arg.get("time_limit_s", 600)))
    best = max(m.restart_logliks)
    out = {"run_id": arg["run_id"], "K": K, "tag": arg.get("tag"),
           "bits_o2": C.heldout_bits_per_unit(m, dv, gdv, 2), "bits_o1": C.heldout_bits_per_unit(m, dv, gdv, 1),
           "restart_logliks": m.restart_logliks, "ils_accepted": m.ils_accepted,
           "n_restarts_done": len(m.restart_logliks),
           "n_restarts_at_best": int(sum(abs(x - best) <= 1e-3 * abs(best) for x in m.restart_logliks)),
           "train_loglik_nats": m.train_loglik_nats, "cls": [int(c) for c in m.cls],
           "seconds_induce": round(m.seconds, 2)}
    ut = P.get("unit_truth")
    if ut:
        w = np.bincount([x for l in tr for x in l], minlength=len(roles)).astype(float)
        out.update(C.purity_stats(m.cls, {int(k): v for k, v in ut.items()}, w))
    out["seconds_wall"] = round(time.perf_counter() - t0, 2)
    return out
