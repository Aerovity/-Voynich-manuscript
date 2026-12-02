"""A2 line screens S1 (line key), S5 (line edges), S6 (vertical) -- pure numpy functions.

Pre-registration: prereg/A2.yaml (committed at d76f551). Statistics only; no glyph is read as a letter.

Data model (built by the caller, see experiments/A2-line/run.py)::

    LineDoc = list of dicts, one per physical line, in page order (pages contiguous):
        {"page": int, "para": int, "bifolio": int, "tokens": [[glyph, ...], ...]}

All page / paragraph / bifolio ids are ints; lines of a page must be contiguous.

Fixed conventions (chosen before any manuscript number was computed, not tuned):
  S1  page model: add-alpha (alpha = 0.5) multinomial over the glyph inventory, leave-one-line-out;
      class model: Dirichlet prior of weight beta = 50 glyphs centred on the page model, LOO.
      Gain = sum over lines of sum_g n_ig (log2 r_ig - log2 q_ig) / total glyphs (first token removed).
      Null: labels permuted among lines of the same page. One-sided p.
  S5  order-3 Markov glyph model (3 previous glyphs; begin padding, end symbol scored), add-k k = 0.1,
      trained on medial tokens (lines with >= 3 tokens) of all other bifolios. Bits per glyph =
      total bits (incl. end symbol) / number of glyphs. Statistics: bpg(first) - bpg(medial) and
      bpg(last) - bpg(medial). Null: first/last/medial labels permuted within each line, model held
      fixed (it is out-of-bifolio for every token, so no in-sample bias). Two-sided p on |delta|.
  S6  pairs (token j of line i, token j+d of line i+1), same paragraph, d in {-1, 0, +1}; plug-in MI
      of token identities (bits) and mean normalised edit similarity 1 - lev/max(len) over glyphs.
      Null: line i replaced by a random line of the same page other than i+1, i, i+2. One-sided p.
  p-values: (1 + #{null >= obs}) / (1 + B).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

import numpy as np

__all__ = [
    "pool_labels", "perm_within_groups", "s1_gain", "s1_screen",
    "markov_token_bits", "s5_screen", "levenshtein_sim", "plugin_mi", "s6_screen", "bh",
    "line_index_labels",
]

ALPHA = 0.5
BETA = 50.0
K_ADD = 0.1
ORDER = 3


# ---------------------------------------------------------------------------- helpers
def pool_labels(labels: Sequence[str], counts: Counter | None = None, min_lines: int = 20) -> list[str]:
    """Labels with fewer than ``min_lines`` occurrences (in ``counts``, default: in ``labels``) -> 'other'."""
    c = Counter(labels) if counts is None else counts
    return [l if c[l] >= min_lines else "other" for l in labels]


def line_index_labels(paras: Sequence[int]) -> list[str]:
    """Line index within paragraph: '1', '2', '3+', 'last'. A first line is '1' even if it is also last."""
    paras = list(paras)
    out = []
    for i, p in enumerate(paras):
        k = 1
        j = i - 1
        while j >= 0 and paras[j] == p:
            k += 1
            j -= 1
        is_last = i == len(paras) - 1 or paras[i + 1] != p
        out.append("1" if k == 1 else ("last" if is_last else ("2" if k == 2 else "3+")))
    return out


def perm_within_groups(groups: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Index array permuting positions within contiguous blocks of equal ``groups`` (sorted ascending)."""
    return np.lexsort((rng.random(len(groups)), groups))


def bh(pvals: Sequence[float], q: float = 0.10) -> list[bool]:
    """Benjamini-Hochberg step-up decisions."""
    p = np.asarray(pvals, float)
    m = len(p)
    if m == 0:
        return []
    order = np.argsort(p)
    thr = q * np.arange(1, m + 1) / m
    ok = p[order] <= thr
    k = np.max(np.nonzero(ok)[0]) + 1 if ok.any() else 0
    dec = np.zeros(m, bool)
    dec[order[:k]] = True
    return dec.tolist()


def _pval(obs: float, null: np.ndarray) -> float:
    return float((1 + np.sum(null >= obs - 1e-12)) / (1 + len(null)))


def _summ(obs: float, null: np.ndarray, two_sided: bool = False) -> dict:
    if two_sided:
        p = _pval(abs(obs), np.abs(null))
    else:
        p = _pval(obs, null)
    return {
        "statistic": float(obs), "null_mean": float(null.mean()),
        "null_ci95": [float(np.quantile(null, 0.025)), float(np.quantile(null, 0.975))],
        "excess": float(obs - null.mean()), "p": p, "n_perm": int(len(null)),
    }


# ---------------------------------------------------------------------------- S1
def _s1_prep(doc, labels):
    vocab = sorted({g for ln in doc for t in ln["tokens"][1:] for g in t})
    vi = {g: i for i, g in enumerate(vocab)}
    L, V = len(doc), max(1, len(vocab))
    X = np.zeros((L, V))
    for i, ln in enumerate(doc):
        for t in ln["tokens"][1:]:
            for g in t:
                X[i, vi[g]] += 1
    page = np.array([ln["page"] for ln in doc])
    _, page = np.unique(page, return_inverse=True)
    labs = sorted(set(labels))
    lab = np.array([labs.index(l) for l in labels])
    G, K = page.max() + 1, len(labs)
    Pg = np.zeros((G, V))
    np.add.at(Pg, page, X)
    Pp = Pg[page] - X
    q = (Pp + ALPHA) / (Pp.sum(1, keepdims=True) + ALPHA * V)
    return X, page, lab, G, K, q


def _s1_from(X, page, lab, G, K, q):
    k = page * K + lab
    order = np.argsort(k, kind="stable")
    ks = k[order]
    starts = np.r_[0, np.nonzero(np.diff(ks))[0] + 1]
    CK = np.zeros((G * K, X.shape[1]))
    CK[ks[starts]] = np.add.reduceat(X[order], starts, axis=0)
    Cc = CK[k] - X
    r = (Cc + BETA * q) / (Cc.sum(1, keepdims=True) + BETA)
    tot = X.sum()
    return float(np.sum(X * (np.log2(r) - np.log2(q))) / tot) if tot else 0.0


def s1_gain(doc, labels) -> float:
    """LOO log-likelihood gain (bits/glyph) of per-(page, label) over per-page multinomial."""
    return _s1_from(*_s1_prep(doc, labels))


def s1_screen(doc, labels, n_perm: int = 1000, seed: int = 408) -> dict:
    X, page, lab, G, K, q = _s1_prep(doc, labels)
    obs = _s1_from(X, page, lab, G, K, q)
    rng = np.random.default_rng(seed)
    null = np.empty(n_perm)
    for b in range(n_perm):
        null[b] = _s1_from(X, page, lab[perm_within_groups(page, rng)], G, K, q)
    out = _summ(obs, null)
    out.update(n_lines=len(doc), n_glyphs=int(X.sum()), n_classes=K)
    return out


# ---------------------------------------------------------------------------- S5
def markov_token_bits(train_tokens_by_group, test_tokens_by_group, order: int = ORDER, k: float = K_ADD):
    """For each group g, bits of each test token of g under an add-k order-``order`` glyph model trained
    on the train tokens of all OTHER groups. Returns {g: np.array of bits}, plus vocabulary size."""
    BOS, EOS = "\x02", "\x03"

    def events(tok):
        s = [BOS] * order + list(tok) + [EOS]
        return [(tuple(s[i - order:i]), s[i]) for i in range(order, len(s))]

    vocab = {EOS}
    for d in (train_tokens_by_group, test_tokens_by_group):
        for toks in d.values():
            for t in toks:
                vocab.update(t)
    V = len(vocab)
    tot_e, tot_c = Counter(), Counter()
    grp_e, grp_c = {}, {}
    for g, toks in train_tokens_by_group.items():
        e, c = Counter(), Counter()
        for t in toks:
            for ctx, x in events(t):
                e[(ctx, x)] += 1
                c[ctx] += 1
        grp_e[g], grp_c[g] = e, c
        tot_e.update(e)
        tot_c.update(c)
    out = {}
    for g, toks in test_tokens_by_group.items():
        e0, c0 = grp_e.get(g, Counter()), grp_c.get(g, Counter())
        bits = np.empty(len(toks))
        for i, t in enumerate(toks):
            s = 0.0
            for ctx, x in events(t):
                num = tot_e[(ctx, x)] - e0[(ctx, x)] + k
                den = tot_c[ctx] - c0[ctx] + k * V
                s -= np.log2(num / den)
            bits[i] = s
        out[g] = bits
    return out


def s5_screen(doc, n_perm: int = 1000, seed: int = 408) -> dict:
    """Edge vs medial bits per glyph; lines with >= 3 tokens only."""
    use = [ln for ln in doc if len(ln["tokens"]) >= 3]
    train, test, meta = {}, {}, []
    for li, ln in enumerate(use):
        b = ln["bifolio"]
        n = len(ln["tokens"])
        for j, t in enumerate(ln["tokens"]):
            lab = 0 if j == 0 else (2 if j == n - 1 else 1)   # 0 first, 1 medial, 2 last
            if lab == 1:
                train.setdefault(b, []).append(t)
            test.setdefault(b, []).append(t)
            meta.append((b, li, lab, len(t)))
    bits_by = markov_token_bits(train, test)
    pos = {b: 0 for b in test}
    bits = np.empty(len(meta))
    for i, (b, _, _, _) in enumerate(meta):
        bits[i] = bits_by[b][pos[b]]
        pos[b] += 1
    line = np.array([m[1] for m in meta])
    lab = np.array([m[2] for m in meta])
    glen = np.array([m[3] for m in meta], float)

    def deltas(lb):
        sb = np.bincount(lb, weights=bits, minlength=3)
        sg = np.bincount(lb, weights=glen, minlength=3)
        bpg = sb / sg
        return bpg, bpg[0] - bpg[1], bpg[2] - bpg[1]

    bpg, d_first, d_last = deltas(lab)
    rng = np.random.default_rng(seed)
    nf, nl = np.empty(n_perm), np.empty(n_perm)
    for b in range(n_perm):
        _, nf[b], nl[b] = deltas(lab[perm_within_groups(line, rng)])
    return {
        "bpg_first": float(bpg[0]), "bpg_medial": float(bpg[1]), "bpg_last": float(bpg[2]),
        "first_minus_medial": _summ(d_first, nf, two_sided=True),
        "last_minus_medial": _summ(d_last, nl, two_sided=True),
        "n_lines": len(use), "n_tokens": len(meta),
    }


# ---------------------------------------------------------------------------- S6
def levenshtein_sim(A: np.ndarray, la: np.ndarray, B: np.ndarray, lb: np.ndarray) -> np.ndarray:
    """Vectorised 1 - lev/max(len) for rows of padded int arrays A, B (n x m); bucketed by max length."""
    mx = np.maximum(la, lb)
    out = np.zeros(len(la))
    for m in np.unique(mx):
        s = mx == m
        mm = max(int(m), 1)
        out[s] = _lev_core(A[s][:, :mm], la[s], B[s][:, :mm], lb[s])
    return out


def _lev_core(A, la, B, lb):
    n, m = A.shape
    if n == 0:
        return np.zeros(0)
    ar = np.arange(n)
    prev = np.tile(np.arange(m + 1, dtype=np.int32), (n, 1))
    res = np.where(la == 0, lb, 0).astype(np.int32)
    for i in range(1, m + 1):
        cur = np.empty_like(prev)
        cur[:, 0] = i
        a = A[:, i - 1]
        for j in range(1, m + 1):
            cur[:, j] = np.minimum(np.minimum(prev[:, j] + 1, cur[:, j - 1] + 1),
                                   prev[:, j - 1] + (a != B[:, j - 1]))
        hit = la == i
        if hit.any():
            res[hit] = cur[ar[hit], lb[hit]]
        prev = cur
    mx = np.maximum(np.maximum(la, lb), 1)
    return 1.0 - res / mx


def plugin_mi(a: np.ndarray, b: np.ndarray, n_types: int | None = None) -> float:
    """Plug-in mutual information (bits) between paired integer labels."""
    n = len(a)
    if n == 0:
        return 0.0
    if n_types is not None:     # fast path: labels already in [0, n_types)
        a = np.asarray(a, np.int64)
        b = np.asarray(b, np.int64)
        cj = np.unique(a * n_types + b, return_counts=True)[1]
        ca, cb = np.bincount(a), np.bincount(b)
        ca, cb = ca[ca > 0], cb[cb > 0]
        pj, pa, pb = cj / n, ca / n, cb / n
        return float(np.sum(pj * np.log2(pj)) - np.sum(pa * np.log2(pa)) - np.sum(pb * np.log2(pb)))
    _, ia = np.unique(a, return_inverse=True)
    _, ib = np.unique(b, return_inverse=True)
    joint = ia.astype(np.int64) * (ib.max() + 1) + ib
    _, cj = np.unique(joint, return_counts=True)
    ca, cb = np.bincount(ia), np.bincount(ib)
    pj = cj / n
    return float(np.sum(pj * np.log2(pj)) - np.sum(ca / n * np.log2(ca / n)) - np.sum(cb / n * np.log2(cb / n)))


def s6_screen(doc, n_perm: int = 1000, seed: int = 408, offsets=(-1, 0, 1)) -> dict:
    L = len(doc)
    types = {}
    for ln in doc:
        for t in ln["tokens"]:
            types.setdefault(tuple(t), len(types))
    gl = sorted({g for t in types for g in t})
    gi = {g: i for i, g in enumerate(gl)}
    m = max((len(t) for t in types), default=1)
    TG = np.full((len(types), m), -1, np.int32)
    TL = np.zeros(len(types), np.int32)
    for t, i in types.items():
        TL[i] = len(t)
        TG[i, : len(t)] = [gi[g] for g in t]
    J = max(len(ln["tokens"]) for ln in doc)
    T = np.full((L, J + 2), -1, np.int64)        # column c holds token c-1 (one pad column each side)
    for i, ln in enumerate(doc):
        T[i, 1: 1 + len(ln["tokens"])] = [types[tuple(t)] for t in ln["tokens"]]
    page = np.array([ln["page"] for ln in doc])
    para = np.array([ln["para"] for ln in doc])
    # real pairs (upper i, lower i+1) with at least one null candidate
    up, lo, cand_start, cand_n, cand = [], [], [], [], []
    for i in range(L - 1):
        if para[i] != para[i + 1] or page[i] != page[i + 1]:
            continue
        b = i + 1
        c = [r for r in np.nonzero(page == page[b])[0] if r not in (b - 1, b, b + 1)]
        if not c:
            continue
        up.append(i); lo.append(b); cand_start.append(len(cand)); cand_n.append(len(c)); cand.extend(c)
    up, lo = np.array(up, int), np.array(lo, int)
    cand_start, cand_n, cand = np.array(cand_start), np.array(cand_n), np.array(cand, int)
    cols = np.arange(1, J + 1)
    # Precompute, for every (upper line a, lower line b) of the lower lines' pages, the per-position
    # similarity sums and valid-pair counts for each offset (exact; avoids edit distance per permutation).
    lo_set = np.unique(lo)
    A_idx, B_idx = [], []
    for b in lo_set:
        same = np.nonzero(page == page[b])[0]
        same = same[same != b]
        A_idx.append(same); B_idx.append(np.full(len(same), b))
    A_idx, B_idx = np.concatenate(A_idx).astype(int), np.concatenate(B_idx).astype(int)
    keys = A_idx * L + B_idx
    korder = np.argsort(keys)
    skeys = keys[korder]

    def row_of(a, b):
        return korder[np.searchsorted(skeys, np.asarray(a) * L + np.asarray(b))]

    sim_sum = np.zeros((len(offsets), len(A_idx)))
    nT = len(types)
    for k, d in enumerate(offsets):
        a = T[A_idx][:, cols + d]
        bb = T[B_idx][:, cols]
        ok = (a >= 0) & (bb >= 0)
        code = a[ok] * nT + bb[ok]
        uc, inv = np.unique(code, return_inverse=True)       # edit distance once per distinct type pair
        ua, ub = uc // nT, uc % nT
        usim = levenshtein_sim(TG[ua], TL[ua], TG[ub], TL[ub])
        sim = np.zeros(a.shape)
        sim[ok] = usim[inv]
        sim_sum[k] = sim.sum(1)
    real_rows = row_of(up, lo)
    lower_of_cand = np.repeat(lo, cand_n)
    cand_rows = row_of(cand, lower_of_cand)

    def stats(upper, rows):
        out = []
        for k, d in enumerate(offsets):
            a = T[upper][:, cols + d]
            bb = T[lo][:, cols]
            ok = (a >= 0) & (bb >= 0)
            n = int(ok.sum())
            out.append((plugin_mi(a[ok], bb[ok], nT), float(sim_sum[k, rows].sum() / n) if n else 0.0, n))
        return out

    obs = stats(up, real_rows)
    rng = np.random.default_rng(seed)
    nulls = np.empty((n_perm, len(offsets), 2))
    for b in range(n_perm):
        ci = cand_start + (rng.random(len(lo)) * cand_n).astype(int)
        for k, (mi, sm, _) in enumerate(stats(cand[ci], cand_rows[ci])):
            nulls[b, k] = (mi, sm)
    res = {"n_line_pairs": int(len(lo))}
    for k, d in enumerate(offsets):
        res[f"offset_{d:+d}"] = {
            "mi": _summ(obs[k][0], nulls[:, k, 0]),
            "sim": _summ(obs[k][1], nulls[:, k, 1]),
            "n_token_pairs": obs[k][2],
        }
    return res
