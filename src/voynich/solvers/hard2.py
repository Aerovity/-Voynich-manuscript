"""A4c-dev: the A4b two-part pipeline (voynich.solvers.robust.pipeline) with three exposed knobs and a
split-half key-agreement statistic. robust.py / twopart.py / split2.py / classes.py are imported, not edited.

Knobs (defaults reproduce robust.pipeline exactly): ``min_count`` (rare-unit pooling threshold, A4b 5),
the language model (caller passes any dense LM, e.g. order 4), and ``robust_cfg`` (starts / polish lengths).
Extra output: ``split_half``: two keys fitted independently (same unit inventory, same config) on two disjoint
random halves of the TRAINING pages; agreement = occurrence-weighted share of units present in both halves that
get the same letter; chance = sum_l qA(l) qB(l); kappa = (agree - chance) / (1 - chance). No held-out page is
used by the split-half keys.
"""
from __future__ import annotations

import time
from collections import Counter

import numpy as np

from . import robust as R

__all__ = ["pipeline", "key_agreement", "text_accuracy_m", "run_one"]


def text_accuracy_m(model, tokens, truth, ix, umap, V, pool_counts, min_count: int) -> float:
    """twopart.text_accuracy with the pooling threshold ``min_count`` (twopart hard-codes 5)."""
    ok = tot = 0
    for t in tokens:
        tl = truth[t][0]
        out = []
        for u in model.segment(t):
            if pool_counts[u] < min_count:
                u = u[:2] + "*"
            s = umap.get(ix.get(u, V))
            out.append(s if isinstance(s, str) else "?")
        r = "".join(out)
        tot += len(tl)
        ok += sum(a == b for a, b in zip(r, tl))
    return ok / max(tot, 1)


def key_agreement(map_a: dict, map_b: dict, cnt_a: Counter, cnt_b: Counter) -> dict:
    common = [u for u in cnt_a if u in cnt_b and map_a.get(u) is not None and map_b.get(u) is not None]
    if not common:
        return {"agree": None, "chance": None, "kappa": None, "n_units": 0}
    w = np.array([cnt_a[u] + cnt_b[u] for u in common], float)
    same = np.array([map_a[u] == map_b[u] for u in common], float)
    agree = float((w * same).sum() / w.sum())
    qa, qb = Counter(), Counter()
    for u, x in zip(common, w):
        qa[map_a[u]] += x
        qb[map_b[u]] += x
    chance = float(sum(qa[l] * qb[l] for l in qa) / w.sum() ** 2)
    return {"agree": agree, "chance": chance, "kappa": (agree - chance) / (1 - chance) if chance < 1 else None,
            "n_units": len(common), "n_occ": int(w.sum())}


def solve_o4(unit_lines, lm, config=None, rng=None, *, lm3=None):
    """Order-4 refinement: robust.solve with the order-3 model ``lm3`` (robust.solve accepts order 3 only), then
    the same annealing polish (robust._polish, final_iters_per_unit) under the order-4 model ``lm``. The returned
    key's score is the order-4 training objective."""
    from .homophonic import Key, SolverConfig, _maps_from_cls, _Problem
    key3 = R.solve(unit_lines, lm3, dict(config or {}), rng)
    conf = dict(config or {})
    rcfg = dict(R.DEFAULTS, **(conf.pop("robust", None) or {}))
    cfg = SolverConfig(**conf)
    prob = _Problem(unit_lines, lm, cfg)
    sym = {lm.symbol(i): i for i in range(lm.K)}
    cls = np.zeros(prob.U + 1, dtype=np.int64)
    cls[prob.U] = lm.bnd_idx
    m = next(iter(key3.maps.values()))
    for (gi, x), j in prob.ids.items():
        c = m.get(str(x))
        cls[j] = sym.get(c, 0) if c is not None else 0
    seed = int(rng) if isinstance(rng, (int, np.integer)) else 408
    obj = R._polish(prob, cls, cfg, float(rcfg["polish_t0"]), float(rcfg["final_iters_per_unit"]), seed + 2)
    lm_exact = prob.lm_score(cls)
    n_pred = int((prob.kind == 2).sum() + prob.freq[:prob.U].sum())
    c2 = cfg.to_json()
    c2["robust"] = rcfg
    return Key(maps=_maps_from_cls(prob, cls), alphabet=lm.alphabet, spaced=lm.spaced, config=c2, score=float(obj),
               lm_bits_per_symbol=float(-lm_exact / max(n_pred, 1)), restart_scores=key3.restart_scores,
               restart_seconds=key3.restart_seconds, n_units=prob.U, n_symbols=int(prob.N), moves_per_second=0.0,
               lm_meta=dict(lm.meta))


def pipeline(pages, lm, lm_spec: dict, *, solver_seed: int, fold: int, truth: dict | None = None,
             robust_cfg: dict | None = None, min_count: int = 5, split_half: bool = True,
             half_time_s: float = 240.0, split_seed: int = 408, lm3=None) -> dict:
    import functools
    solver = R.solve if lm3 is None else functools.partial(solve_o4, lm3=lm3)
    from voynich.harness.cell import cell_job, inner_split
    from voynich.solvers import homophonic as H
    from voynich.solvers import twopart as tp
    from voynich.units.split2 import fit_split2, unit_lines
    tr_pages, dv_pages = inner_split(pages, seed=split_seed, fold=fold, k=5)
    tr_tok, dv_tok = tp.token_lines(tr_pages, "page"), tp.token_lines(dv_pages, "page")
    model, _ = fit_split2([t for ln in tr_tok for t in ln], mode="eva", lam=1.0)
    tr_u, dv_u = unit_lines(model, tr_tok), unit_lines(model, dv_tok)
    pool_counts = Counter(u for ln in tr_u for u in ln)
    tr_p, (dv_p,) = tp.pool_rare(tr_u, [dv_u], min_count=min_count)
    vocab, tr_i, dv_i = tp.encode(tr_p, dv_p)
    V = len(vocab)
    rc = dict(robust_cfg or {})
    if rc.get("init", R.DEFAULTS["init"]) == "classes":
        rc["roles"] = [R.ROLE_IDS.get(v[0], 0) for v in vocab]
    cfg = dict(tp.SOLVER_CFG, robust=rc)
    args = {"train_lines": tr_i, "dev_lines": dv_i, "n_units": V, "lm": lm_spec, "ref_bits": None,
            "config": cfg, "seeds": [int(solver_seed)], "controls": False, "space_units": [], "tag": "A4c"}
    orig = H.solve
    H.solve = solver
    try:
        res = cell_job(args, lm=lm)
    finally:
        H.solve = orig
    run = res["runs"][0]
    out = {k: res[k] for k in ("J_uni", "J_ngram", "n_units", "n_train_units", "n_heldout_units", "n_heldout_unk")}
    out.update({k: run.get(k) for k in ("J", "gain", "gain_ci95", "gap_to_ngram", "gap_to_ngram_ci95", "nativeness",
                                        "key_bits", "restart_scores", "seconds_solve", "solver_objective_fit",
                                        "lm_bits_per_symbol_heldout")})
    out.update({"n_train_pages": len(tr_pages), "n_dev_pages": len(dv_pages), "min_count": min_count,
                "robust_cfg": {k: v for k, v in rc.items() if k != "roles"}, "solver_seed": int(solver_seed),
                "fold": fold, "split_seed": split_seed})
    umap = tp.unit_letter_map(run["key"], V)
    out["key_units"] = {str(vocab[i]): (umap.get(i) if isinstance(umap.get(i), str) else None) for i in range(V)}
    if truth is not None:
        ix = {u: i for i, u in enumerate(vocab)}
        dvf = [t for ln in dv_tok for t in ln]
        out["text_acc_dev"] = text_accuracy_m(model, dvf, truth, ix, umap, V, pool_counts, min_count)
    if split_half:
        lines = [ln for ln in tr_i if ln]
        perm = np.random.default_rng([split_seed, fold, 7]).permutation(len(lines))
        halves = [[lines[i] for i in perm[: len(perm) // 2]], [lines[i] for i in perm[len(perm) // 2:]]]
        maps, cnts = [], []
        for h in halves:
            hc = dict(cfg, robust=dict(rc, time_limit_s=min(float(rc.get("time_limit_s", 1e9)), half_time_s)))
            key = solver(h, lm, hc, rng=int(solver_seed))
            m = next(iter(key.maps.values()))
            maps.append({int(k): v for k, v in m.items()})
            cnts.append(Counter(x for ln in h for x in ln if x < V))
        out["split_half"] = key_agreement(maps[0], maps[1], cnts[0], cnts[1])
        out["split_half"]["half_keys"] = [{str(vocab[k]): v for k, v in m.items() if k < V} for m in maps]
        out["split_half"]["half_counts"] = [{str(vocab[k]): int(n) for k, n in c.items()} for c in cnts]
        out["split_half"]["n_lines"] = [len(h) for h in halves]
    return out


def run_one(arg: dict) -> dict:
    """Modal entry: as robust.run_one plus "min_count", "split_half"."""
    import json as _json
    import os
    from voynich.modal_jobs.a4_twopart import _setup_numba, decode_blob
    t0 = time.perf_counter()
    _setup_numba()
    from voynich.data import pages_from_json
    from voynich.solvers.lm_dense import load_dense
    pages = pages_from_json(_json.dumps(decode_blob(arg["pages_b64"])))
    truth = None
    if arg.get("truth_b64"):
        truth = {t: (v[0], int(v[1])) for t, v in decode_blob(arg["truth_b64"]).items()}
    path = os.path.join(arg["lm_dir"], arg["lm_file"])
    lm = load_dense(path)
    lm3 = load_dense(os.path.join(arg["lm_dir"], arg["lm3_file"])) if arg.get("lm3_file") else None
    rc = dict(arg.get("robust") or {})
    rc.setdefault("time_limit_s", float(arg.get("deadline_s", 1e9)))
    out = pipeline(pages, lm, {"path": path}, solver_seed=int(arg["seed"]), fold=int(arg["fold"]), truth=truth,
                   robust_cfg=rc, min_count=int(arg.get("min_count", 5)), split_half=bool(arg.get("split_half", True)), lm3=lm3)
    out.update({"run_id": arg["run_id"], "text": arg["text"], "lm_file": arg["lm_file"], "tag": arg.get("tag"),
                "pages_sha256": arg.get("pages_sha256"), "seconds_wall": round(time.perf_counter() - t0, 3)})
    return out
