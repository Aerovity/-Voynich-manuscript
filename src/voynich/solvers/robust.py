"""Robust search for the homophonic many-to-one key (task A4-search).

Drop-in replacement for ``voynich.solvers.homophonic.solve``: same inputs (unit lines, DenseLM, config,
rng) and the same output (a ``Key`` scored by the SAME objective as homophonic.solve: LM log2-probability of
the decoded text + channel term). Only the search differs:

  1. EM starts (Knight et al. 2006 style): a hidden Markov model whose transitions are the FIXED language
     model and whose emissions P(unit | letter) are learned by Baum-Welch from a random start. Stage a uses
     the bigram marginal of the model (cheap), stage b the full order-3 model (pair states). Transition
     probabilities may be raised to a power (``lm_power``) during EM, as in Knight et al.
  2. Hardening: unit -> argmax_letter posterior count (a many-to-one key).
  3. Polish: the existing annealer kernel (homophonic._anneal) from the hardened key at a low start
     temperature, then greedy sweeps. Exact re-score of the objective.
  4. Selection among starts by the TRAINING objective only.

Extra settings go in ``config["robust"]`` (a dict, removed before SolverConfig is built), see ``DEFAULTS``.
Only spaces="none", nulls=False, a single group are supported (the two-part pipeline setting).
No plaintext is produced or inspected here.
"""
from __future__ import annotations

import math
import time
from collections import Counter
from typing import Sequence

import numpy as np
from numba import njit

from .homophonic import Key, SolverConfig, _anneal, _maps_from_cls, _Problem
from .homophonic import solve as _hsolve  # original annealer (kept even if a caller patches homophonic.solve)

DEFAULTS = {
    "starts": 16,            # EM random starts
    "em2_iters": 40,         # Baum-Welch iterations with the bigram marginal
    "em3_iters": 6,          # Baum-Welch iterations with the order-3 model
    "lm_power": 2.0,         # transitions raised to this power during EM (renormalised)
    "alpha": 0.01,           # additive smoothing of emission counts
    "init_conc": 1.0,        # Dirichlet concentration of the random emission start
    "polish_t0": 0.3,        # annealer start temperature for the polish (units of mean unit frequency)
    "polish_iters_per_unit": 600,
    "final_top": 3,          # best starts (by objective) that get a second, longer polish
    "final_iters_per_unit": 2000,
    "time_limit_s": 1e9,
    "init": "em",            # "em" | "classes" (language-free class induction, then class -> letter solve)
    "roles": None,           # classes init: role id (0 W, 1 P, 2 S) per unit id; None = all one role
    "n_classes": 30,
    "class_restarts": 2,
    "class_time_s": 40.0,
    "class_ils_iters": 30,
    "class_solve_restarts": 8,
    "class_solve_ipu": 3000,
}


# ----------------------------------------------------------------------------- HMM kernels

@njit(cache=True)
def _fb2(lines_u, lptr, T2, start, endp, E, K):
    """Order-2 HMM forward-backward. T2[b, c] (b in 0..K-1), start[c], endp[b]. Returns counts[K, U], ll."""
    U = E.shape[1]
    counts = np.zeros((K, U))
    ll = 0.0
    for li in range(len(lptr) - 1):
        a0, a1 = lptr[li], lptr[li + 1]
        n = a1 - a0
        if n == 0:
            continue
        al = np.zeros((n, K))
        sc = np.zeros(n)
        u = lines_u[a0]
        s = 0.0
        for c in range(K):
            al[0, c] = start[c] * E[c, u]
            s += al[0, c]
        sc[0] = s
        for c in range(K):
            al[0, c] /= s
        for t in range(1, n):
            u = lines_u[a0 + t]
            s = 0.0
            for c in range(K):
                acc = 0.0
                for b in range(K):
                    acc += al[t - 1, b] * T2[b, c]
                al[t, c] = acc * E[c, u]
                s += al[t, c]
            sc[t] = s
            for c in range(K):
                al[t, c] /= s
        z = 0.0
        for b in range(K):
            z += al[n - 1, b] * endp[b]
        ll += math.log(z)
        for t in range(n):
            ll += math.log(sc[t])
        be = np.zeros(K)
        for b in range(K):
            be[b] = endp[b] / z
        for t in range(n - 1, -1, -1):
            u = lines_u[a0 + t]
            for c in range(K):
                counts[c, u] += al[t, c] * be[c]
            if t == 0:
                break
            un = u
            nb = np.zeros(K)
            for b in range(K):
                acc = 0.0
                for c in range(K):
                    acc += T2[b, c] * E[c, un] * be[c]
                nb[b] = acc / sc[t]
            be = nb
    return counts, ll


@njit(cache=True)
def _fb3(lines_u, lptr, P3, E, K, bnd):
    """Order-3 HMM forward-backward over pair states (b, c); P3[a, b, c] with a, b in 0..K (K = boundary).
    Returns counts[K, U], ll."""
    U = E.shape[1]
    S = K + 1
    counts = np.zeros((K, U))
    ll = 0.0
    for li in range(len(lptr) - 1):
        a0, a1 = lptr[li], lptr[li + 1]
        n = a1 - a0
        if n == 0:
            continue
        al = np.zeros((n, S, K))
        sc = np.zeros(n)
        u = lines_u[a0]
        s = 0.0
        for c in range(K):
            al[0, bnd, c] = P3[bnd, bnd, c] * E[c, u]
            s += al[0, bnd, c]
        sc[0] = s
        for c in range(K):
            al[0, bnd, c] /= s
        for t in range(1, n):
            u = lines_u[a0 + t]
            s = 0.0
            for b in range(K):
                for c in range(K):
                    acc = 0.0
                    for a in range(S):
                        acc += al[t - 1, a, b] * P3[a, b, c]
                    v = acc * E[c, u]
                    al[t, b, c] = v
                    s += v
            sc[t] = s
            for b in range(S):
                for c in range(K):
                    al[t, b, c] /= s
        z = 0.0
        for b in range(S):
            for c in range(K):
                z += al[n - 1, b, c] * P3[b, c, bnd]
        ll += math.log(z)
        for t in range(n):
            ll += math.log(sc[t])
        be = np.zeros((S, K))
        for b in range(S):
            for c in range(K):
                be[b, c] = P3[b, c, bnd] / z
        for t in range(n - 1, -1, -1):
            u = lines_u[a0 + t]
            for b in range(S):
                for c in range(K):
                    counts[c, u] += al[t, b, c] * be[b, c]
            if t == 0:
                break
            nb = np.zeros((S, K))
            for a in range(S):
                for b in range(K):
                    acc = 0.0
                    for c in range(K):
                        acc += P3[a, b, c] * E[c, u] * be[b, c]
                    nb[a, b] = acc / sc[t]
            be = nb
    return counts, ll


# ----------------------------------------------------------------------------- python side

def _lm_tables(lm, power: float):
    """P3[a, b, c] (order-3 conditional, raised to ``power`` and renormalised over c) and the bigram
    marginal T2[b, c], start[c] = P(c | line start), endp[b] = P(end | b), all over S = K + 1 symbols."""
    S, K, bnd = lm.S, lm.K, lm.bnd_idx
    if lm.order != 3 or lm.spaced or bnd != K:
        raise ValueError("robust.solve needs an unspaced order-3 model")
    P = np.power(2.0, lm.logp.astype(np.float64)).reshape(S, S, S)
    # stationary pair distribution of the (unpowered) chain
    pi = np.full((S, S), 1.0 / (S * S))
    for _ in range(60):
        pi = np.einsum("ab,abc->bc", pi, P)
        pi /= pi.sum()
    pb = pi.sum(0)
    T2full = np.einsum("ab,abc->bc", pi, P) / np.maximum(pb[:, None], 1e-300)

    def pw(x):
        y = np.power(np.maximum(x, 1e-300), power)
        return y / y.sum(-1, keepdims=True)
    P3 = pw(P)
    T2 = pw(T2full)
    start = P3[bnd, bnd, :K] / P3[bnd, bnd, :K].sum()
    return np.ascontiguousarray(P3), np.ascontiguousarray(T2[:K, :K]), start, T2[:K, bnd].copy()


def _flat(prob: _Problem):
    """Lines as internal unit ids (pads and EOL stripped)."""
    seq, kind = prob.seq, prob.kind
    body = seq[kind == 1]
    # line boundaries: kind == 2 marks each line end
    ends = np.nonzero(kind == 2)[0]
    lens, start = [], 0
    pos = np.nonzero(kind == 1)[0]
    j = 0
    for e in ends:
        k = j
        while k < len(pos) and pos[k] < e:
            k += 1
        lens.append(k - j)
        j = k
    lptr = np.zeros(len(lens) + 1, dtype=np.int64)
    np.cumsum(lens, out=lptr[1:])
    return np.ascontiguousarray(body.astype(np.int64)), lptr


def _em(lines_u, lptr, U, K, tabs, rcfg, rng, t_end):
    P3, T2, start, endp = tabs
    a = float(rcfg["alpha"])
    E = rng.dirichlet(np.full(U, float(rcfg["init_conc"])), size=K)
    counts = None
    for it in range(int(rcfg["em2_iters"]) + int(rcfg["em3_iters"])):
        if time.perf_counter() > t_end:
            break
        if it < int(rcfg["em2_iters"]):
            counts, _ = _fb2(lines_u, lptr, T2, start, endp, E, K)
        else:
            counts, _ = _fb3(lines_u, lptr, P3, E, K, K)
        E = counts + a
        E /= E.sum(1, keepdims=True)
    return counts


def _polish(prob: _Problem, cls, cfg: SolverConfig, t0: float, ipu: float, seed: int):
    mean_f = prob.N / max(len(prob.movable), 1)
    homc, ncg = prob.counts(cls)
    lm0 = prob.lm_score(cls)
    allowed = prob.allowed[prob.allowed != prob.NULL]
    big = 10 ** 9
    _anneal(cls, prob.movable, allowed, prob.freq, prob.ugroup, homc, ncg, prob.gtot, 0, prob.grams,
            prob.gcounts, prob.gptr, prob.gidx, prob.seq, prob.kind, prob.optr, prob.opos, prob.L, prob.S,
            prob.n, prob.NULL, prob.nlet, prob.uni, float(cfg.channel_weight), float(cfg.prior_weight),
            big, big, 0.0, -1, int(ipu * len(prob.movable)), float(t0 * mean_f), float(cfg.t1 * mean_f),
            float(cfg.p_swap), int(cfg.polish_sweeps), int(seed), float(lm0))
    return prob.lm_score(cls) + prob.aux_score(cls)


def _class_init(prob: _Problem, unit_lines, lm, rcfg, seed: int, t_end: float) -> np.ndarray:
    """Language-free start: induce classes (voynich.solvers.classes, A5-dev) on the unit stream, solve the
    small class -> letter homophonic problem with the existing annealer, return a letter per internal unit."""
    from .classes import induce_classes
    V = max(max(ln) for ln in unit_lines if ln) + 1
    roles = rcfg.get("roles")
    roles = np.zeros(V, dtype=np.int64) if roles is None else np.asarray(roles, dtype=np.int64)[:V]
    cm = induce_classes([list(map(int, ln)) for ln in unit_lines], roles, int(rcfg["n_classes"]),
                        restarts=int(rcfg["class_restarts"]), seed=seed,
                        time_limit=min(float(rcfg["class_time_s"]), max(t_end - time.perf_counter(), 1.0)),
                        ils_iters=int(rcfg["class_ils_iters"]))
    cl = [[int(cm.cls[x]) for x in ln] for ln in unit_lines]
    key = _hsolve(cl, lm, {"spaces": "none", "restarts": int(rcfg["class_solve_restarts"]),
                          "iters_per_unit": int(rcfg["class_solve_ipu"]), "channel_weight": 1.0}, seed)
    m = next(iter(key.maps.values()))
    inv = {c: i for i, c in enumerate(lm.alphabet)}
    out = np.zeros(prob.U, dtype=np.int64)
    for (g, x), j in prob.ids.items():
        out[j] = inv.get(m.get(str(int(cm.cls[x]))) or lm.alphabet[0], 0)
    return out


def solve(unit_lines: Sequence[Sequence[int]], lm, config: dict | None = None,
          rng: np.random.Generator | int | None = None) -> Key:
    t_begin = time.perf_counter()
    config = dict(config or {})
    rcfg = dict(DEFAULTS, **(config.pop("robust", None) or {}))
    cfg = SolverConfig(**config)
    if cfg.spaces != "none" or cfg.nulls or cfg.groups is not None:
        raise ValueError("robust.solve supports spaces='none', nulls=False, one group only")
    rng = rng if isinstance(rng, np.random.Generator) else np.random.default_rng(408 if rng is None else rng)
    prob = _Problem(unit_lines, lm, cfg)
    K, U = lm.K, prob.U
    lines_u, lptr = _flat(prob)
    tabs = _lm_tables(lm, float(rcfg["lm_power"]))
    t_end = t_begin + float(rcfg["time_limit_s"])
    seeds = rng.integers(0, 2 ** 31 - 1, size=int(rcfg["starts"]))
    cands, scores, secs = [], [], []
    for s in seeds:
        if time.perf_counter() > t_end and cands:
            break
        t = time.perf_counter()
        r = np.random.default_rng(int(s))
        cls = np.zeros(U + 1, dtype=np.int64)
        cls[U] = lm.bnd_idx
        if rcfg["init"] == "classes":
            cls[:U] = _class_init(prob, unit_lines, lm, rcfg, int(s), t_end)
        else:
            counts = _em(lines_u, lptr, U, K, tabs, rcfg, r, t_end)
            cls[:U] = np.argmax(counts, axis=0)
        obj = _polish(prob, cls, cfg, float(rcfg["polish_t0"]), float(rcfg["polish_iters_per_unit"]), int(s))
        cands.append((obj, cls.copy(), int(s)))
        scores.append(float(obj))
        secs.append(round(time.perf_counter() - t, 3))
    cands.sort(key=lambda x: -x[0])
    best = None
    for obj, cls, s in cands[: int(rcfg["final_top"])]:
        if int(rcfg["final_iters_per_unit"]) > 0 and time.perf_counter() < t_end:
            c2 = cls.copy()
            o2 = _polish(prob, c2, cfg, float(rcfg["polish_t0"]), float(rcfg["final_iters_per_unit"]), s + 1)
            if o2 > obj:
                obj, cls = o2, c2
        if best is None or obj > best[0]:
            best = (obj, cls)
    obj, cls = best
    lm_exact = prob.lm_score(cls)
    n_pred = int((prob.kind == 2).sum() + prob.freq[:U].sum())
    conf = cfg.to_json()
    conf["robust"] = rcfg
    return Key(maps=_maps_from_cls(prob, cls), alphabet=lm.alphabet, spaced=lm.spaced, config=conf,
               score=float(obj), lm_bits_per_symbol=float(-lm_exact / max(n_pred, 1)), restart_scores=scores,
               restart_seconds=secs, n_units=prob.U, n_symbols=int(prob.N),
               moves_per_second=0.0, lm_meta=dict(lm.meta))


# ----------------------------------------------------------------------------- pipeline + Modal entry point

ROLE_IDS = {"W": 0, "P": 1, "S": 2}


def pipeline(pages, lm, lm_spec: dict, *, solver_seed: int, fold: int, truth: dict | None = None,
             robust_cfg: dict | None = None, seg_pages=None, split_seed: int = 408) -> dict:
    """``voynich.modal_jobs.a4_twopart.pipeline`` with the solve step replaced by ``robust.solve``.
    Scoring (cell_job: J, J_ngram, D interval, nativeness) is unchanged: cell_job calls
    homophonic.solve, which is swapped for robust.solve for the duration of the call only.
    ``seg_pages``: if given, split2 is fitted on these pages' tokens (ciphertext only) instead of the train
    pages; the caller must exclude this run's dev pages. None = the A4 pipeline exactly."""
    from voynich.harness.cell import cell_job, inner_split
    from voynich.solvers import homophonic as H
    from voynich.solvers import twopart as tp
    from voynich.units.split2 import fit_split2, unit_lines
    tr_pages, dv_pages = inner_split(pages, seed=split_seed, fold=fold, k=5)
    tr_tok, dv_tok = tp.token_lines(tr_pages, "page"), tp.token_lines(dv_pages, "page")
    seg_tok = tr_tok if seg_pages is None else tp.token_lines(seg_pages, "page")
    model, fit_rows = fit_split2([t for ln in seg_tok for t in ln], mode="eva", lam=1.0)
    tr_u, dv_u = unit_lines(model, tr_tok), unit_lines(model, dv_tok)
    pool_counts = Counter(u for ln in tr_u for u in ln)
    tr_p, (dv_p,) = tp.pool_rare(tr_u, [dv_u])
    vocab, tr_i, dv_i = tp.encode(tr_p, dv_p)
    V = len(vocab)
    rc = dict(robust_cfg or {})
    if rc.get("init", DEFAULTS["init"]) == "classes":
        rc["roles"] = [ROLE_IDS.get(v[0], 0) for v in vocab]
    cfg = dict(tp.SOLVER_CFG, robust=rc)
    args = {"train_lines": tr_i, "dev_lines": dv_i, "n_units": V, "lm": lm_spec, "ref_bits": None,
            "config": cfg, "seeds": [int(solver_seed)], "controls": False, "space_units": [], "tag": "A4-search"}
    orig = H.solve
    H.solve = solve
    try:
        res = cell_job(args, lm=lm)
    finally:
        H.solve = orig
    run = res["runs"][0]
    out = {k: res[k] for k in ("J_uni", "J_ngram", "n_units", "n_train_units", "n_heldout_units",
                               "n_heldout_unk", "input_sha256")}
    out.update({k: run.get(k) for k in ("J", "gain", "gain_ci95", "gap_to_ngram", "gap_to_ngram_ci95",
                                        "nativeness", "key_bits", "restart_scores", "seconds_solve",
                                        "solver_objective_fit", "lm_bits_per_symbol_heldout")})
    out["n_train_pages"], out["n_dev_pages"] = len(tr_pages), len(dv_pages)
    out["robust_cfg"] = {k: v for k, v in rc.items() if k != "roles"}
    out["seg_fit"] = "train" if seg_pages is None else f"{len(seg_pages)} pages"
    out["split_seed"], out["solver_seed"], out["fold"] = split_seed, int(solver_seed), fold
    umap = tp.unit_letter_map(run["key"], V)
    if truth is not None:
        ix = {u: i for i, u in enumerate(vocab)}
        dvf = [t for ln in dv_tok for t in ln]
        out["text_acc_dev"] = tp.text_accuracy(model, dvf, truth, ix, umap, V, pool_counts)
        out["seg_acc_dev"] = tp.seg_accuracy(model, dvf, truth)
    return out


def run_one(arg: dict) -> dict:
    """Modal entry (runner.run_map): arg as a4_twopart.run_one plus "robust" (dict) and optional
    "seg_pages_b64" (gzip JSON page dicts used only to fit the segmentation)."""
    import json as _json
    import os
    from voynich.modal_jobs.a4_twopart import _setup_numba, decode_blob
    t0 = time.perf_counter()
    _setup_numba()
    from voynich.data import pages_from_json
    from voynich.solvers.lm_dense import load_dense
    pages = pages_from_json(_json.dumps(decode_blob(arg["pages_b64"])))
    seg = pages_from_json(_json.dumps(decode_blob(arg["seg_pages_b64"]))) if arg.get("seg_pages_b64") else None
    truth = None
    if arg.get("truth_b64"):
        truth = {t: (v[0], int(v[1])) for t, v in decode_blob(arg["truth_b64"]).items()}
    path = os.path.join(arg["lm_dir"], arg["lm_file"])
    lm = load_dense(path)
    rc = dict(arg.get("robust") or {})
    rc.setdefault("time_limit_s", float(arg.get("deadline_s", 1e9)))
    out = pipeline(pages, lm, {"path": path}, solver_seed=int(arg["seed"]), fold=int(arg["fold"]), truth=truth,
                   robust_cfg=rc, seg_pages=seg)
    out.update({"run_id": arg["run_id"], "text": arg["text"], "lm_file": arg["lm_file"], "tag": arg.get("tag"),
                "pages_sha256": arg.get("pages_sha256"), "seconds_wall": round(time.perf_counter() - t0, 3)})
    return out
