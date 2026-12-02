"""Leaf A1: is Currier B the Currier A system under a one-to-one glyph relabelling?

Pre-registration: prereg/A1.yaml. This module is a pure relabelling test between two glyph
streams; no glyph is ever read as a letter of any language.

Internal symbol space (per experiment): searchable glyph ids 0..q-1, then OTHER (=q, pooled
rare / unseen glyphs, fixed), WB (=q+1, token boundary, fixed), BOS (=q+2, history padding,
fixed), EOL (=q+3, end of line, fixed). A key is an int array of length q+4 that permutes
0..q-1 and fixes the four specials. ``key[source] = target``.

A stream is a list of lines; a line is a list of tokens; a token is a list of glyph ids.
The character LM (voynich.lm.ngram.CharNgramLM, order 4) works on strings, so glyph id i is
coded as the private character chr(0x100 + i) and WB as a space (coding table: ``code_char``).
The model is expanded into a dense log2-probability tensor T[a, b, c, d] over the internal
space; the score of a key on a stream is sum(count * T[key-mapped 4-gram]).
"""

from __future__ import annotations

import math
import os
from collections import Counter

import numpy as np

os.environ.setdefault("NUMBA_NUM_THREADS", "4")
import numba  # noqa: E402
from numba import njit, prange  # noqa: E402

from voynich.lm.ngram import BOS as LM_BOS, EOL as LM_EOL, UNK as LM_UNK, WB as LM_WB, CharNgramLM  # noqa: E402

ORDER = 4
CODE_BASE = 0x100


# ---------------------------------------------------------------------------- symbol space


class Space:
    """Searchable inventory of q glyph labels plus four fixed specials."""

    def __init__(self, labels: list[str]):
        self.labels = list(labels)
        self.q = len(labels)
        self.OTHER, self.WB, self.BOS, self.EOL = self.q, self.q + 1, self.q + 2, self.q + 3
        self.S = self.q + 4
        self.index = {g: i for i, g in enumerate(self.labels)}

    def gid(self, g: str) -> int:
        return self.index.get(g, self.OTHER)

    def code_char(self, i: int) -> str:
        return chr(CODE_BASE + i)

    def identity(self) -> np.ndarray:
        return np.arange(self.S, dtype=np.int64)

    def coding_table(self) -> dict:
        t = {self.labels[i]: f"U+{CODE_BASE + i:04X}" for i in range(self.q)}
        t["<OTHER>"] = f"U+{CODE_BASE + self.q:04X}"
        t["<WB>"] = "space"
        return t


def build_space(counters: list[Counter], min_count: int = 5) -> tuple[Space, list[str]]:
    """Searchable labels = glyphs with >= min_count occurrences in at least one counter.
    Returns the space and the pooled labels (mapped to OTHER)."""
    keep = set()
    allg = set()
    for c in counters:
        allg |= set(c)
        keep |= {g for g, n in c.items() if n >= min_count}
    tot = Counter()
    for c in counters:
        tot.update(c)
    labels = sorted(keep, key=lambda g: (-tot[g], g))
    pooled = sorted(allg - keep)
    return Space(labels), pooled


def encode(stream: list[list[list[str]]], sp: Space) -> list[list[list[int]]]:
    return [[[sp.gid(g) for g in tok] for tok in line] for line in stream if line]


def glyph_counts(stream_ids, n: int) -> np.ndarray:
    c = np.zeros(n, dtype=np.int64)
    for line in stream_ids:
        for tok in line:
            for g in tok:
                c[g] += 1
    return c


def line_body(line: list[list[int]], sp: Space) -> list[int]:
    out: list[int] = []
    for i, tok in enumerate(line):
        if i:
            out.append(sp.WB)
        out.extend(tok)
    return out


def to_strings(stream_ids, sp: Space, key: np.ndarray | None = None) -> list[str]:
    out = []
    for line in stream_ids:
        if not line:
            continue
        toks = []
        for tok in line:
            toks.append("".join(sp.code_char(int(key[g]) if key is not None else g) for g in tok))
        out.append(" ".join(toks))
    return out


def apply_key(stream_ids, key: np.ndarray):
    return [[[int(key[g]) for g in tok] for tok in line] for line in stream_ids]


# ---------------------------------------------------------------------------- 4-gram tables


def grams(stream_ids, sp: Space, groups: list | None = None):
    """All 4-grams (positions predicting body symbols, WB and EOL) as an (n, 4) int array,
    plus the group id of each position (for bootstrap) if ``groups`` (one per line) is given."""
    rows, gid = [], []
    for li, line in enumerate(stream_ids):
        if not line:
            continue
        s = [sp.BOS] * (ORDER - 1) + line_body(line, sp) + [sp.EOL]
        for i in range(ORDER - 1, len(s)):
            rows.append(s[i - 3:i + 1])
            if groups is not None:
                gid.append(groups[li])
    G = np.asarray(rows, dtype=np.int64).reshape(-1, 4)
    return (G, np.asarray(gid)) if groups is not None else G


def unique_grams(G: np.ndarray, S: int):
    flat = ((G[:, 0] * S + G[:, 1]) * S + G[:, 2]) * S + G[:, 3]
    u, c = np.unique(flat, return_counts=True)
    out = np.empty((len(u), 4), dtype=np.int64)
    r = u.copy()
    for j in (3, 2, 1, 0):
        out[:, j] = r % S
        r //= S
    return out, c.astype(np.float64)


def fit_lm(stream_ids, sp: Space) -> CharNgramLM:
    return CharNgramLM(order=ORDER).fit(to_strings(stream_ids, sp))


def dense_table(lm: CharNgramLM, sp: Space) -> np.ndarray:
    """log2 P(d | a b c) for all internal ids, float64 array (S, S, S, S). Reproduces the MKN
    interpolation of voynich.lm.ngram exactly (checked against bits_per_char in tests)."""
    core = lm._check()
    alpha = list(lm.alphabet)
    msyms = alpha + [LM_WB, LM_EOL, LM_UNK, LM_BOS]
    M = len(msyms)
    mi = {c: i for i, c in enumerate(msyms)}
    base = 1.0 / (len(alpha) + 3)
    P = np.full((M,), base)  # level 0
    for k in range(1, ORDER + 1):
        lower = P  # shape (M,)*(k-1) ending in w -> P_{k-1}[h_{k-2}.., w]
        new = np.broadcast_to(lower, (M,) * k).copy() if k > 1 else lower.copy()
        num: dict = {}
        for g, c in core.levels[k].items():
            h = g[:-1]
            num.setdefault(h, []).append((mi[g[-1]], c - core.discounts[k][min(c, 3) - 1]))
        for h, (total, gm) in core.stats[k].items():
            hidx = tuple(mi[ch] for ch in h)
            low = lower[hidx[1:]] if k > 1 else lower
            row = gm * low
            for w, v in num.get(h, ()):
                row[w] += v
            row = row / total
            if k > 1:
                new[hidx] = row
            else:
                new = row
        P = new
    a_set = set(alpha)
    ix = []
    for i in range(sp.S):
        if i == sp.WB:
            ix.append(mi[LM_WB])
        elif i == sp.BOS:
            ix.append(mi[LM_BOS])
        elif i == sp.EOL:
            ix.append(mi[LM_EOL])
        else:
            ch = sp.code_char(i)
            ix.append(mi[ch] if ch in a_set else mi[LM_UNK])
    ix = np.asarray(ix)
    T = P[np.ix_(ix, ix, ix, ix)]
    with np.errstate(divide="ignore"):
        return np.log2(T)


# ---------------------------------------------------------------------------- scoring


def score(T: np.ndarray, G: np.ndarray, C: np.ndarray, key: np.ndarray) -> float:
    K = key[G]
    return float(np.sum(C * T[K[:, 0], K[:, 1], K[:, 2], K[:, 3]]))


def bits_per_symbol(T, G, key) -> float:
    K = key[G]
    return float(-np.mean(T[K[:, 0], K[:, 1], K[:, 2], K[:, 3]]))


def pos_logp(T, G, key) -> np.ndarray:
    K = key[G]
    return T[K[:, 0], K[:, 1], K[:, 2], K[:, 3]]


def gram_lists(Gu: np.ndarray, q: int):
    """CSR lists: for each searchable glyph, the unique-gram indices containing it."""
    lists = [[] for _ in range(q)]
    for n, row in enumerate(Gu):
        for s in set(int(x) for x in row):
            if s < q:
                lists[s].append(n)
    ptr = np.zeros(q + 1, dtype=np.int64)
    for s in range(q):
        ptr[s + 1] = ptr[s] + len(lists[s])
    idx = np.fromiter((n for l in lists for n in l), dtype=np.int64, count=int(ptr[-1]))
    return ptr, idx


# ---------------------------------------------------------------------------- annealer


@njit(cache=True)
def _mapped(s, x, y, key):
    if s == x:
        return key[y]
    if s == y:
        return key[x]
    return key[s]


@njit(cache=True)
def swap_delta(T, Gu, C, ptr, idx, key, x, y):
    d = 0.0
    for j in range(ptr[x], ptr[x + 1]):
        n = idx[j]
        a, b, c, e = Gu[n, 0], Gu[n, 1], Gu[n, 2], Gu[n, 3]
        old = T[key[a], key[b], key[c], key[e]]
        new = T[_mapped(a, x, y, key), _mapped(b, x, y, key), _mapped(c, x, y, key), _mapped(e, x, y, key)]
        d += C[n] * (new - old)
    for j in range(ptr[y], ptr[y + 1]):
        n = idx[j]
        a, b, c, e = Gu[n, 0], Gu[n, 1], Gu[n, 2], Gu[n, 3]
        if a == x or b == x or c == x or e == x:
            continue
        old = T[key[a], key[b], key[c], key[e]]
        new = T[_mapped(a, x, y, key), _mapped(b, x, y, key), _mapped(c, x, y, key), _mapped(e, x, y, key)]
        d += C[n] * (new - old)
    return d


@njit(cache=True)
def _full_score(T, Gu, C, key):
    s = 0.0
    for n in range(Gu.shape[0]):
        s += C[n] * T[key[Gu[n, 0]], key[Gu[n, 1]], key[Gu[n, 2]], key[Gu[n, 3]]]
    return s


@njit(cache=True)
def _anneal_one(T, Gu, C, ptr, idx, key0, q, n_swaps, t0, t1, seed):
    np.random.seed(seed)
    key = key0.copy()
    cur = _full_score(T, Gu, C, key)
    best = cur
    best_key = key.copy()
    ratio = t1 / t0
    for it in range(n_swaps):
        temp = t0 * ratio ** (it / max(n_swaps - 1, 1))
        x = np.random.randint(q)
        y = np.random.randint(q - 1)
        if y >= x:
            y += 1
        d = swap_delta(T, Gu, C, ptr, idx, key, x, y)
        if d >= 0.0 or np.random.random() < math.exp(d / temp):
            kx = key[x]
            key[x] = key[y]
            key[y] = kx
            cur += d
            if cur > best:
                best = cur
                best_key[:] = key
    return best_key, _full_score(T, Gu, C, best_key)


@njit(parallel=True, cache=True)
def _anneal_many(T, Gu, C, ptr, idx, inits, q, n_swaps, t0, t1, seeds):
    R = inits.shape[0]
    keys = np.empty_like(inits)
    scores = np.empty(R)
    for r in prange(R):
        k, s = _anneal_one(T, Gu, C, ptr, idx, inits[r], q, n_swaps, t0, t1, seeds[r])
        keys[r] = k
        scores[r] = s
    return keys, scores


def freq_rank_key(src_counts: np.ndarray, tgt_counts: np.ndarray, sp: Space) -> np.ndarray:
    """Map the i-th most frequent source glyph onto the i-th most frequent target glyph."""
    q = sp.q
    so = sorted(range(q), key=lambda g: (-src_counts[g], g))
    to = sorted(range(q), key=lambda g: (-tgt_counts[g], g))
    key = sp.identity()
    for s, t in zip(so, to):
        key[s] = t
    return key


def solve(T, src_ids, sp: Space, tgt_counts: np.ndarray, *, restarts: int = 50,
          n_swaps: int = 20000, t0: float = 1.0, t1: float = 0.01, seed: int = 408) -> dict:
    """Swap annealing (prereg A1): half the restarts from identity, half from frequency rank.
    Temperature acts on the total log2-likelihood of the mapped source stream."""
    G = grams(src_ids, sp)
    Gu, C = unique_grams(G, sp.S)
    ptr, idx = gram_lists(Gu, sp.q)
    src_counts = glyph_counts(src_ids, sp.S)
    ident, fr = sp.identity(), freq_rank_key(src_counts, tgt_counts, sp)
    inits = np.stack([ident if r < restarts // 2 else fr for r in range(restarts)]).astype(np.int64)
    seeds = np.asarray([seed * 1000 + r for r in range(restarts)], dtype=np.int64)
    numba.set_num_threads(min(4, numba.config.NUMBA_NUM_THREADS))
    keys, scores = _anneal_many(np.ascontiguousarray(T), Gu, C, ptr, idx, inits, sp.q,
                                n_swaps, t0, t1, seeds)
    b = int(np.argmax(scores))
    return {"key": keys[b].copy(), "score": float(scores[b]), "scores": scores.tolist(),
            "n_symbols": int(C.sum()), "identity_score": score(T, Gu, C, ident),
            "n_same_as_best": int(sum(np.array_equal(k, keys[b]) for k in keys))}


# ---------------------------------------------------------------------------- metrics


def closure(h_id: float, h_perm: float, h_self: float) -> float:
    den = h_id - h_self
    return float((h_id - h_perm) / den) if den != 0 else float("nan")


def bootstrap_closure(lp_id, lp_perm, lp_self, groups, n_boot=500, seed=408):
    """95% interval of closure by resampling groups (bifolios) with replacement."""
    ug, inv = np.unique(groups, return_inverse=True)
    g = len(ug)
    sid = np.bincount(inv, weights=-lp_id, minlength=g)
    spm = np.bincount(inv, weights=-lp_perm, minlength=g)
    sse = np.bincount(inv, weights=-lp_self, minlength=g)
    n = np.bincount(inv, minlength=g).astype(float)
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n_boot):
        w = np.bincount(rng.integers(0, g, g), minlength=g)
        N = (w * n).sum()
        out.append(closure((w * sid).sum() / N, (w * spm).sum() / N, (w * sse).sum() / N))
    out = np.asarray(out)
    return [float(np.nanpercentile(out, 2.5)), float(np.nanpercentile(out, 97.5))], g


def key_change(key: np.ndarray, counts: np.ndarray, sp: Space) -> dict:
    moved = [g for g in range(sp.q) if key[g] != g]
    tot = counts[: sp.q + 1].sum()
    return {"glyphs_moved": len(moved), "share_occurrences_moved": float(counts[moved].sum() / tot) if tot else 0.0,
            "moved": [[sp.labels[g], sp.labels[int(key[g])]] for g in moved]}


def recovery_share(key: np.ndarray, sigma: np.ndarray, plain_counts: np.ndarray, sp: Space) -> float:
    """Share of plaintext glyph occurrences (searchable + OTHER) whose cipher label maps back."""
    ok = np.array([key[sigma[g]] == g for g in range(sp.q + 1)])
    c = plain_counts[: sp.q + 1]
    return float(c[ok].sum() / c.sum())


def random_perm_key(sp: Space, rng: np.random.Generator) -> np.ndarray:
    k = sp.identity()
    k[: sp.q] = rng.permutation(sp.q)
    return k


def shuffle_within_lines(stream: list, rng: np.random.Generator) -> list:
    """Shuffle glyphs within each line, keeping token lengths (boundaries) in place."""
    out = []
    for line in stream:
        flat = [g for tok in line for g in tok]
        perm = rng.permutation(len(flat))
        flat = [flat[i] for i in perm]
        new, p = [], 0
        for tok in line:
            new.append(flat[p:p + len(tok)])
            p += len(tok)
        out.append(new)
    return out


def log2_factorial(q: int) -> float:
    return math.lgamma(q + 1) / math.log(2)
