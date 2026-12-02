"""Solver for the word-internal hypothesis (task A6-dev): units inside tokens -> letters, the token boundary
is a FIXED word space.

Unit scheme: each token (composite glyphs) is cut into chunks of ``chunk`` glyphs; every chunk is tagged
with its position in the token (1, 2, 3, 4+ counted from the start, or from the end with tag="end").
Lines are joined per page (one solver line per page); "_" is the word space between tokens.
Rare units (train count < ``min_count``) pool to "<tag>:*".

Search (``solve``, same inputs/outputs and SAME objective as homophonic.solve with spaces="fixed"):
  method "anneal":  the existing annealer (homophonic.solve) unchanged.
  method "classes": class-start as in robust.py adapted to fixed spaces: language-free class induction
                    (voynich.solvers.classes, role = 0 first chunk, 1 later chunk, 2 word space); class ->
                    letter solve with the annealer (spaces fixed, the space unit's class pinned to space);
                    then polish of the full unit -> letter key (robust._polish). Several starts; the start
                    with the best TRAINING objective is kept.
  method "em":      EM starts adapted to fixed spaces: Baum-Welch of an HMM whose transitions are the FIXED
                    bigram marginal of the spaced order-3 model (raised to ``lm_power``), the word-space state
                    clamped to emit only the space unit; random Dirichlet emission starts; argmax hardening;
                    polish (robust._polish); best start by TRAINING objective. All pages batched in numpy.
No plaintext is produced or inspected here except decode accuracy against a planted truth.
"""
from __future__ import annotations

import time
from collections import Counter
from typing import Sequence

import numpy as np

from voynich.glyphs import to_glyphs

from .homophonic import Key, SolverConfig, _maps_from_cls, _Problem
from .homophonic import solve as _hsolve
from .robust import _polish

SPACE = "_"
WDEFAULTS = {"method": "classes", "starts": 4, "n_classes_extra": 3, "class_restarts": 2, "class_time_s": 30.0,
             "class_ils_iters": 20, "class_solve_restarts": 6, "class_solve_ipu": 2000, "polish_t0": 0.3,
             "polish_ipu": 800, "time_limit_s": 240.0, "em_starts": 12, "em_iters": 40, "lm_power": 2.0,
             "em_alpha": 0.01, "em_row": 120, "final_top": 3, "final_ipu": 2000}


# ----------------------------------------------------------------------------- unit scheme

def token_units(glyphs: Sequence[str], chunk: int = 2, tag: str = "start", maxpos: int = 4) -> list[str]:
    ch = ["".join(glyphs[i:i + chunk]) for i in range(0, len(glyphs), chunk)]
    n = len(ch)
    out = []
    for k, c in enumerate(ch):
        p = min(k + 1, maxpos) if tag == "start" else min(n - k, maxpos)
        out.append(f"{'e' if tag == 'end' else ''}{p}:{c}")
    return out


def page_tokens(pages) -> list[list[str]]:
    return [[t for l in p.loci for t in l.tokens] for p in pages]


def page_unit_lines(pages, chunk: int = 2, tag: str = "start") -> list[list[list[str]]]:
    """Per page: list of tokens, each a list of units."""
    return [[token_units(to_glyphs(t, "composite"), chunk, tag) for t in toks] for toks in page_tokens(pages)]


def flatten(tok_units: list[list[list[str]]]) -> list[list[str]]:
    out = []
    for page in tok_units:
        ln = []
        for i, tu in enumerate(page):
            if i:
                ln.append(SPACE)
            ln.extend(tu)
        out.append(ln)
    return out


def pool_and_encode(train: list[list[str]], others: list[list[list[str]]], min_count: int = 5):
    cnt = Counter(u for ln in train for u in ln)

    def pooled(u):
        return u if (u == SPACE or cnt[u] >= min_count) else u.split(":")[0] + ":*"
    vocab = sorted({pooled(u) for ln in train for u in ln})
    ix = {u: i for i, u in enumerate(vocab)}
    V = len(vocab)

    def enc(lines):
        return [[ix.get(pooled(u), V) for u in ln] for ln in lines]
    return vocab, ix, enc(train), [enc(o) for o in others], pooled


def roles_for(vocab) -> np.ndarray:
    return np.array([2 if u == SPACE else (0 if u.split(":")[0] in ("1", "e1") else 1) for u in vocab],
                    dtype=np.int64)


# ----------------------------------------------------------------------------- search

def _class_start(prob: _Problem, unit_lines, lm, wcfg: dict, roles, space_unit: int, seed: int,
                 t_end: float) -> np.ndarray:
    from .classes import induce_classes
    K = int(lm.K + 1 + wcfg["n_classes_extra"])
    cm = induce_classes([list(map(int, ln)) for ln in unit_lines], roles, K,
                        restarts=int(wcfg["class_restarts"]), seed=seed,
                        time_limit=min(float(wcfg["class_time_s"]), max(t_end - time.perf_counter(), 1.0)),
                        ils_iters=int(wcfg["class_ils_iters"]))
    cs = int(cm.cls[space_unit])
    cl = [[int(cm.cls[x]) for x in ln] for ln in unit_lines]
    key = _hsolve(cl, lm, {"spaces": "fixed", "space_unit": cs, "restarts": int(wcfg["class_solve_restarts"]),
                          "iters_per_unit": int(wcfg["class_solve_ipu"]), "channel_weight": 1.0}, seed)
    m = next(iter(key.maps.values()))
    inv = {c: i for i, c in enumerate(lm.alphabet)}
    out = np.zeros(prob.U + 1, dtype=np.int64)
    for (_g, x), j in prob.ids.items():
        out[j] = inv.get(m.get(str(int(cm.cls[x]))) or "", 0)
    return out


def _bigram_tables(lm, power: float):
    """Bigram transition T[b, c] over the non-boundary symbols (letters + space) from the stationary pair
    distribution of the order-3 model, raised to ``power`` and renormalised; start[c] = P(c | line start)."""
    S, bnd = lm.S, lm.bnd_idx
    P = np.power(2.0, lm.logp.astype(np.float64)).reshape(S, S, S)
    pi = np.full((S, S), 1.0 / (S * S))
    for _ in range(60):
        pi = np.einsum("ab,abc->bc", pi, P)
        pi /= pi.sum()
    T = np.einsum("ab,abc->bc", pi, P) / np.maximum(pi.sum(0)[:, None], 1e-300)
    keep = [i for i in range(S) if i != bnd]
    T = np.power(np.maximum(T[np.ix_(keep, keep)], 1e-300), power)
    T /= T.sum(1, keepdims=True)
    st = np.power(np.maximum(P[bnd, bnd, keep], 1e-300), power)
    return T, st / st.sum(), keep


def _em_start(X, M, V, space_unit, T, st, sp_state, wcfg, rng, t_end):
    """Batched scaled forward-backward. X: (P, L) unit ids, M: (P, L) mask. Returns counts (states, V)."""
    Sx = T.shape[0]
    E = rng.dirichlet(np.ones(V), size=Sx)
    a = float(wcfg["em_alpha"])
    Pn, L = X.shape
    counts = None
    for _it in range(int(wcfg["em_iters"])):
        if time.perf_counter() > t_end:
            break
        E[:, space_unit] = 0.0
        E[sp_state, :] = 0.0
        E[sp_state, space_unit] = 1.0
        E /= E.sum(1, keepdims=True)
        al = np.zeros((Pn, L, Sx))
        f = st[None, :] * E[:, X[:, 0]].T
        f /= f.sum(1, keepdims=True)
        al[:, 0] = f
        for t in range(1, L):
            g = (f @ T) * E[:, X[:, t]].T
            g /= np.maximum(g.sum(1, keepdims=True), 1e-300)
            m = M[:, t][:, None]
            f = np.where(m, g, f)
            al[:, t] = f
        b = np.ones((Pn, Sx))
        counts = np.zeros((V, Sx))
        for t in range(L - 1, -1, -1):
            if t < L - 1:
                nb = (E[:, X[:, t + 1]].T * b) @ T.T
                nb /= np.maximum(nb.sum(1, keepdims=True), 1e-300)
                m = M[:, t + 1][:, None]
                b = np.where(m, nb, b)
            gm = al[:, t] * b
            gm /= np.maximum(gm.sum(1, keepdims=True), 1e-300)
            mt = M[:, t]
            np.add.at(counts, X[mt, t], gm[mt])
        E = counts.T + a
        E /= E.sum(1, keepdims=True)
    return counts.T


def _em_cands(prob, unit_lines, lm, wcfg, space_unit, seeds, t_end):
    T, st, keep = _bigram_tables(lm, float(wcfg["lm_power"]))
    sp_state = keep.index(lm.space_idx)
    V = max(max(ln) for ln in unit_lines if ln) + 1
    rows = []
    for ln in unit_lines:            # EM only: cut long page lines at word spaces into rows of <= em_row units
        cur = []
        for x in ln:
            cur.append(int(x))
            if x == space_unit and len(cur) >= int(wcfg["em_row"]):
                rows.append(cur)
                cur = []
        if cur:
            rows.append(cur)
    L = max(len(r) for r in rows)
    X = np.zeros((len(rows), L), dtype=np.int64)
    M = np.zeros((len(rows), L), dtype=bool)
    for i, r in enumerate(rows):
        X[i, :len(r)] = r
        M[i, :len(r)] = True
    for s in seeds:
        if time.perf_counter() > t_end:
            break
        counts = _em_start(X, M, V, space_unit, T, st, sp_state, wcfg, np.random.default_rng(int(s)), t_end)
        best_state = np.argmax(counts, axis=0)
        cls = np.zeros(prob.U + 1, dtype=np.int64)
        for (_g, x), j in prob.ids.items():
            cls[j] = keep[int(best_state[x])]
            if cls[j] == lm.space_idx:
                cls[j] = 0
        yield int(s), cls


def solve(unit_lines: Sequence[Sequence[int]], lm, config: dict | None = None,
          rng: np.random.Generator | int | None = None) -> Key:
    """Drop-in for homophonic.solve (spaces="fixed"). Extra settings in config["wordint"] (see WDEFAULTS)."""
    t_begin = time.perf_counter()
    config = dict(config or {})
    wcfg = dict(WDEFAULTS, **(config.pop("wordint", None) or {}))
    roles = wcfg.pop("roles", None)
    rng = rng if isinstance(rng, np.random.Generator) else np.random.default_rng(408 if rng is None else rng)
    if wcfg["method"] == "anneal":
        return _hsolve(unit_lines, lm, config, rng)
    cfg = SolverConfig(**config)
    if cfg.spaces != "fixed" or cfg.nulls or cfg.groups is not None:
        raise ValueError("wordint.solve (classes) needs spaces='fixed', no nulls, one group")
    prob = _Problem(unit_lines, lm, cfg)
    V = max(max(ln) for ln in unit_lines if ln) + 1
    roles = np.zeros(V, dtype=np.int64) if roles is None else np.asarray(roles, dtype=np.int64)[:V]
    t_end = t_begin + float(wcfg["time_limit_s"])
    seeds = rng.integers(0, 2 ** 31 - 1, size=int(wcfg["starts"]))
    if wcfg["method"] == "em":
        seeds = rng.integers(0, 2 ** 31 - 1, size=int(wcfg["em_starts"]))
        gen = _em_cands(prob, unit_lines, lm, wcfg, int(cfg.space_unit), seeds, t_end)
    else:
        gen = ((int(s), _class_start(prob, unit_lines, lm, wcfg, roles, int(cfg.space_unit), int(s), t_end))
               for s in seeds)
    cands, scores, secs = [], [], []
    t = time.perf_counter()
    for s, cls in gen:
        cls[prob.U] = lm.bnd_idx
        for j, c in prob.pinned.items():
            cls[j] = c
        obj = _polish(prob, cls, cfg, float(wcfg["polish_t0"]), float(wcfg["polish_ipu"]), int(s))
        cands.append((obj, cls.copy(), s))
        scores.append(float(obj))
        secs.append(round(time.perf_counter() - t, 3))
        t = time.perf_counter()
        if time.perf_counter() > t_end:
            break
    cands.sort(key=lambda c: -c[0])
    best = None
    for obj, cls, s in cands[: int(wcfg["final_top"])]:
        c2 = cls.copy()
        o2 = _polish(prob, c2, cfg, float(wcfg["polish_t0"]), float(wcfg["final_ipu"]), s + 1)
        if o2 > obj:
            obj, cls = o2, c2
        if best is None or obj > best[0]:
            best = (obj, cls)
    obj, cls = best
    lm_exact = prob.lm_score(cls)
    n_pred = int((prob.kind == 2).sum() + prob.freq[:prob.U].sum())
    conf = cfg.to_json()
    conf["wordint"] = wcfg
    return Key(maps=_maps_from_cls(prob, cls), alphabet=lm.alphabet, spaced=lm.spaced, config=conf,
               score=float(obj), lm_bits_per_symbol=float(-lm_exact / max(n_pred, 1)), restart_scores=scores,
               restart_seconds=secs, n_units=prob.U, n_symbols=int(prob.N), moves_per_second=0.0,
               lm_meta=dict(lm.meta))


def objective(unit_lines, lm, space_unit: int, umap: dict) -> float:
    """Training objective (homophonic, spaces fixed) of a unit -> letter map {unit id: letter}."""
    cfg = SolverConfig(spaces="fixed", space_unit=space_unit, channel_weight=1.0)
    prob = _Problem(unit_lines, lm, cfg)
    inv = {c: i for i, c in enumerate(lm.alphabet)}
    cls = np.zeros(prob.U + 1, dtype=np.int64)
    cls[prob.U] = lm.bnd_idx
    for (_g, x), j in prob.ids.items():
        cls[j] = lm.space_idx if x == space_unit else inv.get(umap.get(x, ""), 0)
    return prob.lm_score(cls) + prob.aux_score(cls)


# ----------------------------------------------------------------------------- pipeline (harness scoring)

def letter_accuracy(dev_tok_units, dev_words, pooled, ix, umap) -> float:
    """Share of held-out plaintext letters right; position k of a token's units vs letter k of its word."""
    ok = tot = 0
    for pg_u, pg_w in zip(dev_tok_units, dev_words):
        for tu, w in zip(pg_u, pg_w):
            rd = [umap.get(ix.get(pooled(u), -1)) or "?" for u in tu]
            tot += len(w)
            ok += sum(a == b for a, b in zip(rd, w))
    return ok / max(tot, 1)


def run_text(pages, lm, lm_spec: dict, *, fold: int, method: str, truth: dict | None = None, chunk: int = 2,
             tag: str = "start", controls: bool = True, seed: int = 408, wcfg: dict | None = None,
             anneal_restarts: int = 8) -> dict:
    """Inner split (seed 408, k=5), units, unchanged harness cell_job with homophonic.solve swapped for
    wordint.solve for the duration of the call. ``truth``: folio -> list of plaintext words (reading order)."""
    from voynich.harness.cell import cell_job, inner_split
    from voynich.solvers import homophonic as H
    tr_pages, dv_pages = inner_split(pages, seed=408, fold=fold, k=5)
    tr_tu, dv_tu = page_unit_lines(tr_pages, chunk, tag), page_unit_lines(dv_pages, chunk, tag)
    vocab, ix, tr_i, (dv_i,), pooled = pool_and_encode(flatten(tr_tu), [flatten(dv_tu)])
    V = len(vocab)
    sp = ix[SPACE]
    wc = dict(wcfg or {}, method=method, roles=roles_for(vocab).tolist())
    cfg = {"spaces": "fixed", "space_unit": sp, "restarts": anneal_restarts, "channel_weight": 1.0, "wordint": wc}
    args = {"train_lines": tr_i, "dev_lines": dv_i, "n_units": V, "lm": lm_spec, "ref_bits": None,
            "config": cfg, "seeds": [seed], "controls": controls, "space_units": [sp], "tag": "A6-dev"}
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
                                        "solver_objective_fit", "lm_bits_per_symbol_heldout",
                                        "gain_minus_shuffle", "gain_minus_token_bag")})
    out["controls"] = {k: {kk: v.get(kk) for kk in ("gain", "gap_to_ngram", "nativeness", "J")}
                       for k, v in run["controls"].items() if isinstance(v, dict)}
    out.update({"n_train_pages": len(tr_pages), "n_dev_pages": len(dv_pages), "fold": fold, "method": method,
                "chunk": chunk, "tag": tag, "seed": seed})
    umap = {int(k): v for k, v in next(iter(run["key"]["maps"].values())).items()}
    out["unit_map"] = {vocab[k]: v for k, v in umap.items() if k < V}
    if truth is not None:
        dv_words = [truth[p.folio] for p in dv_pages]
        out["letter_acc_dev"] = letter_accuracy(dv_tu, dv_words, pooled, ix, umap)
        # true key on the same units: majority letter per unit over train tokens -> training objective
        votes: dict = {}
        for pg_u, pg_w in zip(tr_tu, [truth[p.folio] for p in tr_pages]):
            for tu, w in zip(pg_u, pg_w):
                for u, c in zip(tu, w):
                    votes.setdefault(ix[pooled(u)], Counter())[c] += 1
        tmap = {u: c.most_common(1)[0][0] for u, c in votes.items()}
        out["true_key_objective_fit"] = objective(tr_i, lm, sp, tmap)
        out["found_key_objective_fit"] = objective(tr_i, lm, sp, umap)
        out["true_key_letter_acc_dev"] = letter_accuracy(dv_tu, dv_words, pooled, ix, tmap)
    return out


def split_half_agreement(pages, lm, *, method: str, chunk: int = 2, tag: str = "start", seed: int = 408,
                         wcfg: dict | None = None, halves_seed: int = 408) -> dict:
    """Keys fitted on disjoint bifolio halves (as reviews/A3/keyagree.py: bifolios permuted with seed 408);
    frequency-weighted agreement of unit -> letter maps over units seen in both halves (space excluded),
    with chance agreement and kappa."""
    bifs = sorted({p.bifolio for p in pages})
    perm = np.random.default_rng(halves_seed).permutation(len(bifs))
    a = {bifs[i] for i in perm[: len(bifs) // 2]}
    A, B = [p for p in pages if p.bifolio in a], [p for p in pages if p.bifolio not in a]
    full = flatten(page_unit_lines(pages, chunk, tag))
    vocab, ix, full_i, (ai, bi), _ = pool_and_encode(full, [flatten(page_unit_lines(A, chunk, tag)),
                                                            flatten(page_unit_lines(B, chunk, tag))])
    sp = ix[SPACE]
    wc = dict(wcfg or {}, method=method, roles=roles_for(vocab).tolist())
    maps = []
    for lines in (ai, bi):
        k = solve(lines, lm, {"spaces": "fixed", "space_unit": sp, "restarts": 8, "channel_weight": 1.0,
                              "wordint": dict(wc)}, np.random.default_rng(seed))
        maps.append({int(u): v for u, v in next(iter(k.maps.values())).items()})
    w = Counter(u for ln in full_i for u in ln if u != sp)
    units = [u for u in w if u in maps[0] and u in maps[1]]
    W = sum(w[u] for u in units)
    agree = sum(w[u] for u in units if maps[0][u] == maps[1][u]) / W
    q1, q2 = Counter(), Counter()
    for u in units:
        q1[maps[0][u]] += w[u] / W
        q2[maps[1][u]] += w[u] / W
    ch = sum(q1[x] * q2[x] for x in q1)
    return {"agree": agree, "chance": ch, "kappa": (agree - ch) / (1 - ch), "n_units": len(units),
            "weight_share": W / sum(w.values()), "n_pages_A": len(A), "n_pages_B": len(B)}
