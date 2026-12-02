"""Order screens for pre-registration A2: S3 (lag structure) and S4 (space reliability).

Pure functions on integer-coded data; no I/O, no access to the transliteration.
Input convention: a *text* is ``list[line]``, a line is ``list[token]``, a token is ``list[glyph]``
(glyph = any hashable string). Glyphs and tokens are treated as opaque symbols.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

__all__ = [
    "Coded", "code_text", "within_line_shuffle", "lag_index", "lag_mi", "lag_mi_null",
    "pava_decreasing", "comb_stats", "nonmonotone_test", "comb_test", "bh_reject",
    "unigram_entropy", "s3_screen", "boundary_tables", "space_logodds", "s4_screen",
]

LN2 = np.log(2.0)


# ---------------------------------------------------------------------------------------------
# coding
# ---------------------------------------------------------------------------------------------


@dataclass
class Coded:
    g: np.ndarray        # glyph codes, line stream with spaces removed (lines contiguous)
    g_line: np.ndarray   # line id of every glyph
    t: np.ndarray        # token codes (lines contiguous)
    t_line: np.ndarray   # line id of every token
    n_glyph_types: int
    n_token_types: int


def code_text(text: list[list[list[str]]]) -> Coded:
    """Integer-code glyphs and tokens. Empty lines are kept as ids but contribute nothing."""
    gmap: dict[str, int] = {}
    tmap: dict[tuple, int] = {}
    g, gl, t, tl = [], [], [], []
    for li, line in enumerate(text):
        for tok in line:
            key = tuple(tok)
            t.append(tmap.setdefault(key, len(tmap)))
            tl.append(li)
            for gy in tok:
                g.append(gmap.setdefault(gy, len(gmap)))
                gl.append(li)
    return Coded(np.asarray(g, np.int64), np.asarray(gl, np.int64), np.asarray(t, np.int64),
                 np.asarray(tl, np.int64), len(gmap), len(tmap))


def within_line_shuffle(n_lines_ids: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Permutation index that shuffles positions within each line (line ids sorted, contiguous)."""
    key = n_lines_ids.astype(np.float64) + rng.random(n_lines_ids.size)
    return np.argsort(key, kind="stable")


def lag_index(line_ids: np.ndarray, max_lag: int) -> list[np.ndarray]:
    """For d = 1..max_lag, positions i with i + d in the same line."""
    out = []
    for d in range(1, max_lag + 1):
        if line_ids.size <= d:
            out.append(np.zeros(0, np.int64))
            continue
        out.append(np.nonzero(line_ids[:-d] == line_ids[d:])[0])
    return out


def _H_from_counts(c: np.ndarray, axis=-1) -> np.ndarray:
    """Plug-in entropy (bits) along ``axis`` from count arrays."""
    c = np.asarray(c, np.float64)
    n = c.sum(axis=axis)
    with np.errstate(divide="ignore", invalid="ignore"):
        clog = np.where(c > 0, c * np.log(np.where(c > 0, c, 1.0)), 0.0).sum(axis=axis)
        h = (np.log(np.where(n > 0, n, 1.0)) - clog / np.where(n > 0, n, 1.0)) / LN2
    return np.where(n > 0, h, 0.0)


try:  # optional fast kernel; numpy path below gives identical counts
    from numba import njit

    @njit(cache=True)
    def _joint_counts(x, line_end, L, K):
        J = np.zeros((L, K, K), np.int64)
        n = x.size
        for i in range(n):
            m = line_end[i] - i - 1
            if m > L:
                m = L
            xi = x[i]
            for d in range(1, m + 1):
                J[d - 1, xi, x[i + d]] += 1
        return J
except Exception:  # pragma: no cover
    _joint_counts = None


def _line_end(idx: list[np.ndarray], n: int) -> np.ndarray | None:
    """Recover per-position line end from lag-1 pairs (positions i with i+1 in the same line)."""
    if not idx:
        return None
    same = np.zeros(n, bool)
    same[idx[0]] = True          # i and i+1 share a line
    brk = np.nonzero(~same)[0]   # last position of each line
    ends = brk + 1
    return ends[np.searchsorted(brk, np.arange(n))]


def lag_mi(x: np.ndarray, idx: list[np.ndarray], K: int, line_end: np.ndarray | None = None
           ) -> np.ndarray:
    """Plug-in MI (bits) between x[i] and x[i+d] for every lag in ``idx``; returns shape (L,).
    ``line_end`` (exclusive end index of each position's line) enables the numba kernel."""
    L = len(idx)
    if _joint_counts is not None and line_end is not None and K * K * L <= 50_000_000:
        J = _joint_counts(x.astype(np.int64), line_end.astype(np.int64), L, K)
        Hab = _H_from_counts(J.reshape(L, -1))
        Ha = _H_from_counts(J.sum(axis=2))
        Hb = _H_from_counts(J.sum(axis=1))
        return Ha + Hb - Hab
    if K * K * L <= 50_000_000:
        parts = [(d * K * K) + x[ix] * K + x[ix + d + 1] for d, ix in enumerate(idx)]
        codes = np.concatenate(parts) if parts else np.zeros(0, np.int64)
        J = np.bincount(codes, minlength=L * K * K).reshape(L, K, K)
        Hab = _H_from_counts(J.reshape(L, -1))
        Ha = _H_from_counts(J.sum(axis=2))
        Hb = _H_from_counts(J.sum(axis=1))
        return Ha + Hb - Hab
    out = np.zeros(L)
    for d, ix in enumerate(idx):
        a, b = x[ix], x[ix + d + 1]
        if a.size == 0:
            continue
        _, cab = np.unique(a * K + b, return_counts=True)
        out[d] = (_H_from_counts(np.bincount(a)) + _H_from_counts(np.bincount(b))
                  - _H_from_counts(cab))
    return out


def lag_mi_null(x, line_ids, idx, K, n_perm, rng) -> np.ndarray:
    """(n_perm, L) MI under within-line shuffles (lag pair positions are shuffle invariant)."""
    out = np.empty((n_perm, len(idx)))
    le = _line_end(idx, x.size)
    for k in range(n_perm):
        xs = x[within_line_shuffle(line_ids, rng)]
        out[k] = lag_mi(xs, idx, K, le)
    return out


# ---------------------------------------------------------------------------------------------
# tests
# ---------------------------------------------------------------------------------------------


def pava_decreasing(y: np.ndarray) -> np.ndarray:
    """Least-squares non-increasing fit (pool adjacent violators)."""
    y = np.asarray(y, np.float64)
    vals: list[float] = []
    wts: list[int] = []
    for v in y:
        vals.append(float(v))
        wts.append(1)
        while len(vals) > 1 and vals[-2] < vals[-1]:
            w = wts[-2] + wts[-1]
            m = (vals[-2] * wts[-2] + vals[-1] * wts[-1]) / w
            vals[-2:] = [m]
            wts[-2:] = [w]
    return np.repeat(vals, wts)


def comb_stats(excess: np.ndarray, periods=range(2, 13)) -> tuple[np.ndarray, np.ndarray]:
    """Comb statistic per period p on the residual of a non-increasing fit to the excess profile
    (lags 1..L). C(p) = max over residue classes r of mean residual at lags d = r (mod p) minus the
    mean residual over all lags. Returns (C, best residue)."""
    excess = np.asarray(excess, np.float64)
    r = excess - pava_decreasing(excess)
    d = np.arange(1, excess.size + 1)
    C, R = [], []
    for p in periods:
        means = np.array([r[d % p == c].mean() if np.any(d % p == c) else -np.inf for c in range(p)])
        C.append(means.max() - r.mean())
        R.append(int(means.argmax()))
    return np.asarray(C), np.asarray(R)


def nonmonotone_test(obs: np.ndarray, null: np.ndarray) -> dict:
    """Per lag d >= 2: increase of excess over lag d-1, p-value against the shuffle null."""
    mu = null.mean(axis=0)
    ex = obs - mu
    exn = null - mu
    D = ex[1:] - ex[:-1]
    Dn = exn[:, 1:] - exn[:, :-1]
    p = (1 + (Dn >= D[None, :]).sum(axis=0)) / (null.shape[0] + 1)
    return {"lags": list(range(2, obs.size + 1)), "increase": D, "p": p}


def comb_test(obs: np.ndarray, null: np.ndarray, periods=range(2, 13)) -> dict:
    """Comb test with a max-statistic (over periods) permutation null on standardised C(p)."""
    periods = list(periods)
    mu = null.mean(axis=0)
    C_obs, R_obs = comb_stats(obs - mu, periods)
    Cn = np.array([comb_stats(row - mu, periods)[0] for row in null])
    m, s = Cn.mean(axis=0), Cn.std(axis=0, ddof=1)
    s = np.where(s > 0, s, 1e-12)
    z_obs = (C_obs - m) / s
    Tn = ((Cn - m) / s).max(axis=1)
    p = (1 + (Tn[None, :] >= z_obs[:, None]).sum(axis=1)) / (null.shape[0] + 1)
    # mean raw excess over the elevated residue class (lags >= 2) for the effect floor
    ex = obs - mu
    d = np.arange(1, obs.size + 1)
    elev = [float(ex[(d % pp == rr) & (d >= 2)].mean()) for pp, rr in zip(periods, R_obs)]
    return {"periods": periods, "C": C_obs, "residue": R_obs, "z": z_obs, "p_max": p,
            "elevated_mean_excess": np.asarray(elev)}


def bh_reject(p: np.ndarray, q: float = 0.10) -> np.ndarray:
    """Benjamini-Hochberg step-up decisions."""
    p = np.asarray(p, np.float64)
    m = p.size
    if m == 0:
        return np.zeros(0, bool)
    order = np.argsort(p)
    thr = q * np.arange(1, m + 1) / m
    ok = p[order] <= thr
    k = np.nonzero(ok)[0].max() + 1 if ok.any() else 0
    rej = np.zeros(m, bool)
    rej[order[:k]] = True
    return rej


def unigram_entropy(x: np.ndarray) -> float:
    return float(_H_from_counts(np.bincount(x))) if x.size else 0.0


def s3_screen(text, *, n_perm=1000, seed=408, glyph_lags=40, token_lags=20, q=0.10,
              floor_glyph=0.01, floor_token=0.05, do_tokens=True) -> dict:
    """Full S3 on one text (one scope, one glyph view)."""
    rng = np.random.default_rng(seed)
    c = code_text(text)
    res: dict = {"n_glyphs": int(c.g.size), "n_tokens": int(c.t.size),
                 "n_glyph_types": c.n_glyph_types, "n_token_types": c.n_token_types}
    tests = []  # (stream, kind, label, p, effect, floor)
    streams = [("glyph", c.g, c.g_line, c.n_glyph_types, glyph_lags, floor_glyph)]
    if do_tokens:
        streams.append(("token", c.t, c.t_line, c.n_token_types, token_lags, floor_token))
    for name, x, li, K, L, floor in streams:
        idx = lag_index(li, L)
        obs = lag_mi(x, idx, K)
        null = lag_mi_null(x, li, idx, K, n_perm, rng)
        mu = null.mean(axis=0)
        ex = obs - mu
        nm = nonmonotone_test(obs, null)
        cb = comb_test(obs, null)
        p_lag = (1 + (null >= obs[None, :]).sum(axis=0)) / (n_perm + 1)
        res[name] = {
            "lags": list(range(1, L + 1)), "n_pairs": [int(i.size) for i in idx],
            "mi": obs.tolist(), "null_mean": mu.tolist(),
            "null_lo": np.quantile(null, 0.025, axis=0).tolist(),
            "null_hi": np.quantile(null, 0.975, axis=0).tolist(),
            "excess": ex.tolist(), "p_excess_gt0": p_lag.tolist(),
            "nonmonotone": {"lags": nm["lags"], "increase": nm["increase"].tolist(),
                            "p": nm["p"].tolist()},
            "comb": {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in cb.items()},
            "entropy": unigram_entropy(x),
        }
        for j, d in enumerate(nm["lags"]):
            tests.append((name, "nonmonotone", d, float(nm["p"][j]), float(ex[d - 1]), floor))
        for j, pp in enumerate(cb["periods"]):
            tests.append((name, "comb", pp, float(cb["p_max"][j]),
                          float(cb["elevated_mean_excess"][j]), floor))
    rej = bh_reject(np.array([t[3] for t in tests]), q)
    flags = []
    for t, r in zip(tests, rej):
        if r:
            flags.append({"stream": t[0], "kind": t[1], "at": t[2], "p": t[3],
                          "effect_bits": t[4], "floor_bits": t[5], "above_floor": t[4] >= t[5]})
    res["n_tests"] = len(tests)
    res["bh_flags"] = flags
    res["flagged"] = bool(flags)
    res["flagged_above_floor"] = any(f["above_floor"] for f in flags)
    return res


# ---------------------------------------------------------------------------------------------
# S4
# ---------------------------------------------------------------------------------------------


def boundary_tables(lines_with_seps, units, seps=(".", ",")):
    """Count glyph pairs inside tokens and across separators.

    ``lines_with_seps``: list of lines, each ``[tok, sep, tok, sep, ...]`` with tokens as glyph lists.
    ``units``: one resampling unit label (e.g. bifolio) per line.
    Returns dict with glyph index, unit index and count arrays:
      inside[u, a, b], across[s, u, a, b] (s indexes ``seps``), plus boundary records
      (unit, sep index, a, b) for every counted space.
    """
    gmap: dict[str, int] = {}
    umap: dict = {}
    ins, acr = [], []
    for line, u in zip(lines_with_seps, units):
        ui = umap.setdefault(u, len(umap))
        toks = line[0::2]
        sp = line[1::2]
        for tok in toks:
            cg = [gmap.setdefault(g, len(gmap)) for g in tok]
            for a, b in zip(cg[:-1], cg[1:]):
                ins.append((ui, a, b))
        for i, s in enumerate(sp):
            if s not in seps or not toks[i] or not toks[i + 1]:
                continue
            a = gmap.setdefault(toks[i][-1], len(gmap))
            b = gmap.setdefault(toks[i + 1][0], len(gmap))
            acr.append((ui, seps.index(s), a, b))
    K, U = len(gmap), len(umap)
    inside = np.zeros((U, K, K), np.int64)
    across = np.zeros((len(seps), U, K, K), np.int64)
    if ins:
        a = np.asarray(ins)
        np.add.at(inside, (a[:, 0], a[:, 1], a[:, 2]), 1)
    rec = np.asarray(acr, np.int64).reshape(-1, 4)
    if rec.size:
        np.add.at(across, (rec[:, 1], rec[:, 0], rec[:, 2], rec[:, 3]), 1)
    glyphs = [None] * K
    for g, i in gmap.items():
        glyphs[i] = g
    return {"glyphs": glyphs, "units": list(umap), "inside": inside, "across": across,
            "records": rec, "seps": list(seps)}


def space_logodds(n_in: np.ndarray, n_ac: np.ndarray) -> np.ndarray:
    """Log-odds ratio (natural log, +0.5 smoothing): pair share among inside-token bigrams versus
    its share among across-space bigrams. 0 = equally common in both relative to the totals."""
    N_in, N_ac = n_in.sum(), n_ac.sum()
    return (np.log((n_in + 0.5) / (N_in - n_in + 0.5))
            - np.log((n_ac + 0.5) / (N_ac - n_ac + 0.5)))


def s4_screen(lines_with_seps, units, *, min_count=50, n_boot=200, seed=408,
              percentiles=(90, 75, 50)) -> dict:
    tb = boundary_tables(lines_with_seps, units)
    inside_u, across_su = tb["inside"], tb["across"]
    n_in = inside_u.sum(axis=0)
    ac_s = across_su.sum(axis=1)          # (S, K, K)
    n_ac = ac_s.sum(axis=0)
    glyphs = tb["glyphs"]
    out: dict = {"n_spaces": {s: int(ac_s[i].sum()) for i, s in enumerate(tb["seps"])},
                 "n_inside_bigrams": int(n_in.sum()), "n_units": len(tb["units"])}
    lo = space_logodds(n_in, n_ac)
    cls = np.argwhere(n_ac >= min_count)
    rows = []
    for a, b in cls:
        row = {"left_last": glyphs[a], "right_first": glyphs[b], "n_across": int(n_ac[a, b]),
               "n_inside": int(n_in[a, b]), "logodds": float(lo[a, b])}
        for i, s in enumerate(tb["seps"]):
            row[f"n_across_{s}"] = int(ac_s[i, a, b])
            row[f"logodds_{s}"] = (float(space_logodds(n_in, ac_s[i])[a, b])
                                   if ac_s[i, a, b] >= min_count else None)
        rows.append(row)
    # bootstrap by unit
    rng = np.random.default_rng(seed)
    U = inside_u.shape[0]
    acr_u = across_su.sum(axis=0)
    boot = np.zeros((n_boot, len(rows)))
    for k in range(n_boot):
        w = np.bincount(rng.integers(0, U, U), minlength=U)
        bi = np.tensordot(w, inside_u, axes=1)
        ba = np.tensordot(w, acr_u, axes=1)
        bl = space_logodds(bi, ba)
        boot[k] = [bl[a, b] for a, b in cls]
    for j, row in enumerate(rows):
        row["ci_lo"] = float(np.quantile(boot[:, j], 0.025))
        row["ci_hi"] = float(np.quantile(boot[:, j], 0.975))
    order = np.argsort([-r["logodds"] for r in rows])
    rows = [rows[i] for i in order]
    boot = boot[:, order]
    for r_i, row in enumerate(rows):
        row["rank"] = r_i + 1
    vals = np.array([r["logodds"] for r in rows])
    rec = tb["records"]
    total_spaces = int(rec.shape[0])
    options = []
    for pc in percentiles:
        if not rows:
            break
        t = float(np.percentile(vals, pc))
        sel = {(r["left_last"], r["right_first"]) for r in rows if r["logodds"] > t}
        sel_idx = {(glyphs.index(a), glyphs.index(b)) for a, b in sel}
        n_rm = int(sum(int(n_ac[a, b]) for a, b in sel_idx))
        n_rm_s = {s: int(sum(int(ac_s[i, a, b]) for a, b in sel_idx)) for i, s in enumerate(tb["seps"])}
        # stability: Jaccard of bootstrap-selected classes (same percentile rule) with the full set
        jac = []
        selmask = vals > t
        for k in range(n_boot):
            tb_k = np.percentile(boot[k], pc)
            m = boot[k] > tb_k
            jac.append((m & selmask).sum() / max(1, (m | selmask).sum()))
        options.append({"percentile": pc, "threshold_logodds": t, "n_classes": len(sel),
                        "classes": sorted(f"{a}|{b}" for a, b in sel),
                        "spaces_removed": n_rm, "share_removed": n_rm / max(1, total_spaces),
                        "spaces_removed_by_sep": n_rm_s,
                        "bootstrap_jaccard_mean": float(np.mean(jac)),
                        "bootstrap_jaccard_ci": [float(np.quantile(jac, 0.025)),
                                                 float(np.quantile(jac, 0.975))]})
    # rank stability: Spearman between full ranks and each bootstrap
    sp = []
    if len(rows) > 2:
        full_rank = np.argsort(np.argsort(-vals))
        for k in range(n_boot):
            br = np.argsort(np.argsort(-boot[k]))
            sp.append(np.corrcoef(full_rank, br)[0, 1])
    out.update({"n_classes": len(rows), "classes": rows, "options": options,
                "total_spaces": total_spaces,
                "rank_spearman_boot_mean": float(np.mean(sp)) if sp else None,
                "rank_spearman_boot_ci": ([float(np.quantile(sp, 0.025)), float(np.quantile(sp, 0.975))]
                                          if sp else None)})
    return out
