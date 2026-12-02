"""Smoke/tuning run on the seeded synthetic order-3 source (no real text)."""
import sys, time
import numpy as np
from voynich.solvers.lm_dense import build_dense
from voynich.solvers.homophonic import SolverConfig, solve, _Problem, cls_from_key, heldout_bits_per_symbol
from voynich.solvers import calib

ALPHA = "abcdefghijklmnopqrst"

def main(nulls=False, M=50, N=30000, restarts=2, ipu=3000, cw=1.0, order=3):
    rng = np.random.default_rng(408)
    train = calib.markov_source(ALPHA, 3, 300_000, rng)
    lm = build_dense(train, ALPHA, order, spaced=False)
    plain = calib.markov_source(ALPHA, 3, N, rng)
    k = calib.make_homophonic_key(plain, ALPHA, M, rng)
    ul = calib.encipher(plain, k, rng)
    nullu = []
    if nulls:
        nullu = list(range(M, M + 5))
        ul = calib.add_nulls(ul, nullu, 0.10, rng)
    truth = calib.true_map(k, nullu)
    import os
    cfg = SolverConfig(spaces="none", nulls=nulls, restarts=restarts, iters_per_unit=ipu, channel_weight=cw, t0=float(os.environ.get("T0","3.0")), t1=float(os.environ.get("T1","0.01")))
    t = time.time()
    key = solve(ul, lm, cfg, np.random.default_rng(1))
    dt = time.time() - t
    print(f"nulls={nulls} M={M} cw={cw} unit_acc={calib.unit_accuracy(key, truth):.3f} "
          f"text_acc={calib.text_accuracy(key, ul, truth):.3f} t={dt:.1f}s mps={key.moves_per_second:.0f} "
          f"scores={[round(s) for s in key.restart_scores]}")
    from voynich.solvers.homophonic import Key, full_score
    import copy
    tk = copy.deepcopy(key); tk.maps = {"0": truth}
    print("true obj", full_score(ul, lm, cfg, tk), "found", key.score, "heldout found/true",
          heldout_bits_per_symbol(key, ul, lm), heldout_bits_per_symbol(tk, ul, lm))
    from collections import Counter
    print("found class counts", Counter(key.maps["0"].values()).most_common(6))
    # exactness of incremental deltas vs full rescore
    prob = _Problem(ul, lm, cfg)
    cls = cls_from_key(prob, key)
    r = np.random.default_rng(3)
    errs = []
    for _ in range(20):
        u = int(r.integers(prob.U)); c = int(r.choice(prob.allowed))
        d = prob.delta(u, c, cls)
        c2 = cls.copy(); c2[u] = c
        errs.append(abs(d - (prob.lm_score(c2) - prob.lm_score(cls))))
    print("max delta err", max(errs))

if __name__ == "__main__":
    a = sys.argv[1:]
    main(nulls="nulls" in a, cw=0.0 if "cw0" in a else 1.0, ipu=int(a[-1]) if a and a[-1].isdigit() else 3000, restarts=int(__import__("os").environ.get("R","2")))
