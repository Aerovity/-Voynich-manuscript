"""Screen S2_nulls (prereg/A2.yaml): does deleting a unit class make the rest more structured
than deleting the same amount of random material?

Pure functions on integer-coded corpora. A corpus is a list of lines, each a list of tokens,
each token a list of glyph strings (the caller chooses the glyph view). Nothing here reads data.

Statistics (computed after a deletion):
  (a) ``order_share``: adjacent-token mutual information (plug-in, within line) minus the mean of
      ``n_shuffles`` within-line token shuffles, divided by the plug-in token unigram entropy.
  (b) ``lag_mi``: sum over d = 2..5 of the plug-in mutual information between glyphs at lag d in the
      line glyph stream (spaces removed; pairs never cross a line end).

Conventions (logged in experiments/A2-null/worklog.md):
  * within-token slot of a glyph: ``initial`` = index 0 (single-glyph tokens included),
    ``final`` = last index of a token of length >= 2, ``medial`` = everything else.
  * a token whose glyphs are all deleted disappears; its neighbours become adjacent.
  * token identity after deletion = the remaining glyph sequence.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

import numpy as np
from numba import njit, prange

__all__ = [
    "Corpus", "encode_corpus", "Candidate", "build_candidates", "candidate_mask",
    "null_mask", "evaluate", "screen_candidate", "bh_reject", "GALLOWS",
    "SLOT_INITIAL", "SLOT_MEDIAL", "SLOT_FINAL", "LAGS",
]

SLOT_INITIAL, SLOT_MEDIAL, SLOT_FINAL = 0, 1, 2
LAGS = (2, 3, 4, 5)
GALLOWS = frozenset({"t", "k", "p", "f", "T", "K", "P", "F"})  # plain + bench gallows (composite view)


@dataclass
class Corpus:
    """Integer-coded corpus. Arrays are over glyph positions unless named tok_*."""
    glyphs: list[str]            # glyph id -> glyph string
    G: np.ndarray                # glyph id per position (int64)
    pos_tok: np.ndarray          # token index per position
    pos_slot: np.ndarray         # SLOT_* per position
    pos_line_initial: np.ndarray # bool: first glyph of first token of its line
    tok_start: np.ndarray        # first position of each token
    tok_len: np.ndarray          # glyph count of each token
    tok_line: np.ndarray         # line index of each token
    tok_str: list[str]           # token string (glyphs joined) for each token
    n_lines: int = 0
    extra: dict = field(default_factory=dict)


def encode_corpus(lines: list[list[list[str]]]) -> Corpus:
    """Integer-code a corpus given as lines -> tokens -> glyph lists. Empty tokens are dropped."""
    gid: dict[str, int] = {}
    G, ptok, pslot, plinit = [], [], [], []
    tstart, tlen, tline, tstr = [], [], [], []
    for li, line in enumerate(lines):
        first_in_line = True
        for tok in line:
            if not tok:
                continue
            ti = len(tstart)
            tstart.append(len(G))
            tlen.append(len(tok))
            tline.append(li)
            tstr.append("".join(tok))
            n = len(tok)
            for j, g in enumerate(tok):
                G.append(gid.setdefault(g, len(gid)))
                ptok.append(ti)
                pslot.append(SLOT_INITIAL if j == 0 else (SLOT_FINAL if j == n - 1 else SLOT_MEDIAL))
                plinit.append(first_in_line and j == 0)
            first_in_line = False
    glyphs = [None] * len(gid)
    for g, i in gid.items():
        glyphs[i] = g
    a = lambda x, dt=np.int64: np.asarray(x, dtype=dt)  # noqa: E731
    return Corpus(glyphs, a(G), a(ptok), a(pslot, np.int8), a(plinit, bool), a(tstart), a(tlen),
                  a(tline), tstr, n_lines=len(lines))


# ---- candidates -------------------------------------------------------------------------------


@dataclass(frozen=True)
class Candidate:
    name: str
    kind: str                 # "glyph" | "glyph_slot" | "token" | "line_initial_gallows"
    value: str = ""           # glyph or token string
    slot: int = -1            # for glyph_slot


def build_candidates(c: Corpus, glyph_min_frac: float = 0.005, n_tokens: int = 30) -> list[Candidate]:
    """The fixed prereg list, from frequencies only: every glyph with frequency >= 0.5 percent,
    the 30 most frequent tokens, line-initial gallows, token-final y, token-initial q, token-initial o.
    Ties in token frequency are broken by string order."""
    out: list[Candidate] = []
    gc = np.bincount(c.G, minlength=len(c.glyphs))
    tot = gc.sum()
    for i in sorted(range(len(gc)), key=lambda i: (-gc[i], c.glyphs[i])):
        if gc[i] / tot >= glyph_min_frac:
            out.append(Candidate(f"glyph:{c.glyphs[i]}", "glyph", c.glyphs[i]))
    tc = Counter(c.tok_str)
    for t, _ in sorted(tc.items(), key=lambda kv: (-kv[1], kv[0]))[:n_tokens]:
        out.append(Candidate(f"token:{t}", "token", t))
    out.append(Candidate("line_initial_gallows", "line_initial_gallows"))
    out.append(Candidate("final:y", "glyph_slot", "y", SLOT_FINAL))
    out.append(Candidate("initial:q", "glyph_slot", "q", SLOT_INITIAL))
    out.append(Candidate("initial:o", "glyph_slot", "o", SLOT_INITIAL))
    return out


def _gid(c: Corpus, g: str) -> int:
    try:
        return c.glyphs.index(g)
    except ValueError:
        return -1


def candidate_mask(c: Corpus, cand: Candidate) -> np.ndarray:
    """Boolean deletion mask over glyph positions."""
    if cand.kind == "glyph":
        return c.G == _gid(c, cand.value)
    if cand.kind == "glyph_slot":
        return (c.G == _gid(c, cand.value)) & (c.pos_slot == cand.slot)
    if cand.kind == "line_initial_gallows":
        ids = [i for i, g in enumerate(c.glyphs) if g in GALLOWS]
        return c.pos_line_initial & np.isin(c.G, ids)
    if cand.kind == "token":
        tsel = np.array([s == cand.value for s in c.tok_str], dtype=bool)
        return tsel[c.pos_tok]
    raise ValueError(cand.kind)


def null_mask(c: Corpus, cand_mask: np.ndarray, kind: str, rng: np.random.Generator) -> np.ndarray:
    """Matched random deletion. Token candidates: the same number of tokens per glyph length,
    drawn at random among all tokens of that length. Glyph candidates: the same number of glyph
    positions per within-token slot, drawn among all positions of that slot."""
    out = np.zeros_like(cand_mask)
    if kind == "token":
        deleted_toks = np.unique(c.pos_tok[cand_mask])
        lens = c.tok_len[deleted_toks]
        tsel = np.zeros(len(c.tok_len), dtype=bool)
        for L, n in zip(*np.unique(lens, return_counts=True)):
            pool = np.flatnonzero(c.tok_len == L)
            tsel[rng.choice(pool, size=int(n), replace=False)] = True
        return tsel[c.pos_tok]
    for s in (SLOT_INITIAL, SLOT_MEDIAL, SLOT_FINAL):
        n = int(np.count_nonzero(cand_mask & (c.pos_slot == s)))
        if n:
            pool = np.flatnonzero(c.pos_slot == s)
            out[rng.choice(pool, size=n, replace=False)] = True
    return out


# ---- numba kernels ----------------------------------------------------------------------------


@njit(cache=True)
def _rebuild(G, pos_tok, pos_line, keep, n_tok):
    """Surviving tokens (FNV-1a hash of remaining glyphs, line) and kept glyph stream with lines."""
    h = np.empty(n_tok, dtype=np.uint64)
    alive = np.zeros(n_tok, dtype=np.bool_)
    for t in range(n_tok):
        h[t] = np.uint64(14695981039346656037)
    prime = np.uint64(1099511628211)
    m = 0
    for i in range(G.shape[0]):
        if keep[i]:
            m += 1
    gs = np.empty(m, dtype=np.int64)
    gl = np.empty(m, dtype=np.int64)
    j = 0
    for i in range(G.shape[0]):
        if keep[i]:
            t = pos_tok[i]
            h[t] = (h[t] ^ np.uint64(G[i] + 1)) * prime
            alive[t] = True
            gs[j] = G[i]
            gl[j] = pos_line[i]
            j += 1
    return h, alive, gs, gl


@njit(cache=True)
def _entropy_counts(cnt, total):
    H = 0.0
    for x in cnt:
        if x > 0:
            p = x / total
            H -= p * np.log2(p)
    return H


@njit(cache=True)
def _pair_mi(codes, lines, V, xlx):
    """Plug-in MI of adjacent within-line token pairs (open-addressing hash for the joint)."""
    n = codes.shape[0]
    npairs = 0
    for i in range(n - 1):
        if lines[i] == lines[i + 1]:
            npairs += 1
    if npairs == 0:
        return 0.0
    size = 1
    bits = 0
    while size < 2 * npairs:
        size *= 2
        bits += 1
    shift = np.uint64(64 - max(bits, 1))
    fib = np.uint64(11400714819323198485)
    keys = np.full(size, -1, dtype=np.int64)
    vals = np.zeros(size, dtype=np.int64)
    L = np.zeros(V, dtype=np.int64)
    R = np.zeros(V, dtype=np.int64)
    mask = size - 1
    for i in range(n - 1):
        if lines[i] != lines[i + 1]:
            continue
        a = codes[i]
        b = codes[i + 1]
        L[a] += 1
        R[b] += 1
        k = a * V + b
        s = np.int64((np.uint64(k) * fib) >> shift) & mask
        while keys[s] != -1 and keys[s] != k:
            s = (s + 1) & mask
        keys[s] = k
        vals[s] += 1
    # H = log2 N - (1/N) sum c log2 c, with c log2 c from the lookup table xlx
    N = float(npairs)
    sj = 0.0
    for t in range(size):
        sj += xlx[vals[t]]
    sl = 0.0
    sr = 0.0
    for t in range(V):
        sl += xlx[L[t]]
        sr += xlx[R[t]]
    return np.log2(N) - (sl + sr - sj) / N


@njit(cache=True)
def _shuffle_within_lines(codes, starts, ends, state):
    """Fisher-Yates within each line with an inline xorshift64* generator (state: uint64[1])."""
    out = codes.copy()
    x = state[0]
    for li in range(starts.shape[0]):
        a, b = starts[li], ends[li]
        for i in range(b - 1, a, -1):
            x ^= x >> np.uint64(12)
            x ^= x << np.uint64(25)
            x ^= x >> np.uint64(27)
            r = (x * np.uint64(2685821657736338717)) >> np.uint64(33)
            j = a + np.int64(r % np.uint64(i - a + 1))
            tmp = out[i]
            out[i] = out[j]
            out[j] = tmp
    state[0] = x
    return out


@njit(parallel=True, cache=True)
def _shuffled_mi(codes, lines, starts, ends, V, n_shuf, seed, xlx):
    res = np.empty(n_shuf)
    for s in prange(n_shuf):
        st = np.empty(1, dtype=np.uint64)
        st[0] = (np.uint64(seed) * np.uint64(1000003) + np.uint64(s + 1)) * np.uint64(0x9E3779B97F4A7C15) | np.uint64(1)
        sh = _shuffle_within_lines(codes, starts, ends, st)
        res[s] = _pair_mi(sh, lines, V, xlx)
    return res


@njit(cache=True)
def _lag_mi_sum(gs, gl, K, lag_lo, lag_hi):
    tot = 0.0
    n = gs.shape[0]
    for d in range(lag_lo, lag_hi + 1):
        J = np.zeros(K * K, dtype=np.int64)
        L = np.zeros(K, dtype=np.int64)
        R = np.zeros(K, dtype=np.int64)
        N = 0
        for i in range(n - d):
            if gl[i] == gl[i + d]:
                J[gs[i] * K + gs[i + d]] += 1
                L[gs[i]] += 1
                R[gs[i + d]] += 1
                N += 1
        if N > 0:
            tot += _entropy_counts(L, N) + _entropy_counts(R, N) - _entropy_counts(J, N)
    return tot


# ---- statistics -------------------------------------------------------------------------------


def evaluate(c: Corpus, delete: np.ndarray | None = None, n_shuffles: int = 100,
             seed: int = 408) -> dict:
    """Both statistics after deleting glyph positions ``delete`` (None = nothing deleted)."""
    keep = np.ones(len(c.G), dtype=bool) if delete is None else ~delete
    pos_line = c.tok_line[c.pos_tok]
    h, alive, gs, gl = _rebuild(c.G, c.pos_tok, pos_line, keep, len(c.tok_len))
    tl = c.tok_line[alive]
    _, codes = np.unique(h[alive], return_inverse=True)
    codes = codes.astype(np.int64)
    V = int(codes.max()) + 1 if len(codes) else 1
    if len(codes):
        brk = np.flatnonzero(np.diff(tl)) + 1
        starts = np.concatenate([[0], brk]).astype(np.int64)
        ends = np.concatenate([brk, [len(tl)]]).astype(np.int64)
        n = np.arange(len(codes) + 1, dtype=np.float64)
        xlx = n * np.log2(np.maximum(n, 1.0))
        mi = _pair_mi(codes, tl, V, xlx)
        sh = _shuffled_mi(codes, tl, starts, ends, V, n_shuffles, seed, xlx) if n_shuffles else np.zeros(1)
        Ht = _entropy_counts(np.bincount(codes), float(len(codes)))
    else:
        mi, sh, Ht = 0.0, np.zeros(1), 0.0
    share = (mi - float(sh.mean())) / Ht if Ht > 0 else 0.0
    lag = _lag_mi_sum(gs, gl, len(c.glyphs), LAGS[0], LAGS[-1])
    return {"order_share": float(share), "token_mi": float(mi), "shuffle_mi_mean": float(sh.mean()),
            "token_entropy": float(Ht), "lag_mi": float(lag), "n_tokens": int(len(codes)),
            "n_glyphs": int(len(gs))}


def screen_candidate(c: Corpus, cand: Candidate, base: dict, n_draws: int, rng: np.random.Generator,
                     n_shuffles: int = 100, shuffle_seed: int = 408, stop_h: int | None = None,
                     time_budget_s: float | None = None, cap_if_no_floor: int | None = None) -> dict:
    """Observed statistics after deleting ``cand`` vs up to ``n_draws`` matched random deletions.

    ``stop_h``: Besag-Clifford sequential Monte Carlo; stop once BOTH statistics have at least
    ``stop_h`` null draws >= observed; then p = h / b (b draws made). Otherwise p = (1 + h) / (b + 1).
    ``time_budget_s``: stop early when exceeded (the record says how many draws were made).
    ``cap_if_no_floor``: the effect floors depend only on observed vs undeleted values, so they are known
    before any draw; a candidate meeting neither floor cannot be flagged and gets at most this many draws
    (its p is reported but coarser; this is conservative for BH)."""
    import time as _time
    m = candidate_mask(c, cand)
    n_del = int(m.sum())
    rec = {"candidate": cand.name, "kind": cand.kind, "n_deleted_glyphs": n_del,
           "n_deleted_tokens": int(len(np.unique(c.pos_tok[m]))) if cand.kind == "token" else None}
    if n_del == 0:
        rec["skipped"] = "candidate absent"
        return rec
    obs = evaluate(c, m, n_shuffles, shuffle_seed)
    kind = "token" if cand.kind == "token" else "glyph"
    floor_a = bool(base["order_share"] > 0 and obs["order_share"] >= 1.5 * base["order_share"])
    floor_b = bool(obs["lag_mi"] - base["lag_mi"] >= 0.01)
    if cap_if_no_floor is not None and not (floor_a or floor_b):
        n_draws = min(n_draws, cap_if_no_floor)
    nulls = {"order_share": [], "lag_mi": []}
    t0 = _time.time()
    stop_reason = "max_draws"
    for b in range(n_draws):
        nm = null_mask(c, m, kind, rng)
        e = evaluate(c, nm, n_shuffles, shuffle_seed + 1000 * (b + 1))
        for k in nulls:
            nulls[k].append(e[k])
        if stop_h is not None and all(sum(v >= obs[k] for v in nulls[k]) >= stop_h for k in nulls):
            stop_reason = "besag_clifford"
            break
        if time_budget_s is not None and _time.time() - t0 > time_budget_s:
            stop_reason = "time_budget"
            break
    nb = len(nulls["lag_mi"])
    rec["observed"] = obs
    rec["draws_made"] = nb
    rec["stop_reason"] = stop_reason
    n_draws = nb
    for k in ("order_share", "lag_mi"):
        x = np.asarray(nulls[k])
        h = int(np.count_nonzero(x >= obs[k]))
        rec[k] = {
            "before": base[k], "after": obs[k], "change": obs[k] - base[k],
            "null_mean": float(x.mean()), "null_ci95": [float(np.quantile(x, 0.025)),
                                                        float(np.quantile(x, 0.975))],
            "null_sd": float(x.std(ddof=1)) if n_draws > 1 else 0.0,
            "excess_over_null": obs[k] - float(x.mean()),
            "n_exceed": h,
            "p": float(h / n_draws) if (stop_reason == "besag_clifford") else float((1 + h) / (n_draws + 1)),
        }
    rec["order_share"]["floor_met"] = bool(base["order_share"] > 0
                                           and obs["order_share"] >= 1.5 * base["order_share"])
    rec["lag_mi"]["floor_met"] = bool(obs["lag_mi"] - base["lag_mi"] >= 0.01)
    rec["n_draws"] = n_draws
    return rec


def bh_reject(p: list[float], q: float = 0.10) -> list[bool]:
    """Benjamini-Hochberg step-up at level q."""
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p, kind="stable")
    thr = q * np.arange(1, n + 1) / n
    ok = p[order] <= thr
    k = np.max(np.flatnonzero(ok)) + 1 if ok.any() else 0
    rej = np.zeros(n, dtype=bool)
    rej[order[:k]] = True
    return rej.tolist()
