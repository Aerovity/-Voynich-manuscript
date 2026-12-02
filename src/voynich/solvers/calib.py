"""Minimal plant generator and scoring for solver calibration (independent of voynich.ciphers).

All text is produced programmatically or read from data/corpora; nothing is hard-coded.
"""

from __future__ import annotations

from collections import Counter
from typing import Sequence

import numpy as np

from .homophonic import Key

__all__ = ["markov_source", "make_homophonic_key", "encipher", "add_nulls",
           "unit_accuracy", "text_accuracy", "shuffle_within_lines"]


def markov_source(alphabet: str, order: int, n_symbols: int, rng: np.random.Generator,
                  line_len: int = 40, concentration: float = 0.15, table_seed: int = 408) -> list[str]:
    """Lines drawn from a seeded order-``order`` Markov chain over ``alphabet`` (no spaces).
    The transition table depends only on ``table_seed``; ``rng`` draws the text."""
    K = len(alphabet)
    trng = np.random.default_rng(table_seed)
    base = trng.dirichlet(np.full(K, 1.0))  # skewed unigram
    shape = (K,) * (order - 1)
    P = trng.dirichlet(concentration * K * base, size=int(np.prod(shape))).reshape(shape + (K,))
    P = np.maximum(P, 1e-12)
    P /= P.sum(-1, keepdims=True)
    cum = P.cumsum(-1)
    out, n = [], 0
    while n < n_symbols:
        L = min(line_len, n_symbols - n)
        h = list(rng.integers(0, K, size=order - 1))
        u = rng.random(L)
        s = []
        for i in range(L):
            row = cum[tuple(h)]
            c = int(min(np.searchsorted(row, u[i]), K - 1))
            s.append(c)
            h = h[1:] + [c]
        out.append("".join(alphabet[c] for c in s))
        n += L
    return out


def make_homophonic_key(text_lines: Sequence[str], symbols: str, M: int,
                        rng: np.random.Generator) -> dict[str, list[int]]:
    """symbol -> list of unit ids (ids 0..M-1, randomly permuted). Every symbol in ``symbols``
    gets one unit; the rest go to the symbol with the largest frequency per unit."""
    cc = Counter()
    for ln in text_lines:
        cc.update(ln)
    syms = list(symbols)
    if M < len(syms):
        raise ValueError(f"M={M} < number of symbols {len(syms)}")
    f = np.array([cc.get(s, 0) + 0.5 for s in syms], dtype=float)
    k = np.ones(len(syms), dtype=int)
    for _ in range(M - len(syms)):
        k[int(np.argmax(f / k))] += 1
    ids = rng.permutation(M)
    out, pos = {}, 0
    for s, kk in zip(syms, k):
        out[s] = [int(x) for x in ids[pos:pos + kk]]
        pos += kk
    return out


def encipher(text_lines: Sequence[str], key: dict[str, list[int]], rng: np.random.Generator) -> list[list[int]]:
    """Each symbol occurrence -> a uniformly drawn homophone. Symbols without units are dropped."""
    out = []
    for ln in text_lines:
        row = []
        for ch in ln:
            h = key.get(ch)
            if h:
                row.append(h[int(rng.integers(len(h)))])
        out.append(row)
    return out


def add_nulls(unit_lines: Sequence[Sequence[int]], null_units: Sequence[int], share: float,
              rng: np.random.Generator) -> list[list[int]]:
    """Insert null units so that about ``share`` of the output stream is nulls."""
    p = share / (1.0 - share)
    out = []
    for ln in unit_lines:
        row = []
        for x in ln:
            while rng.random() < p:
                row.append(int(null_units[int(rng.integers(len(null_units)))]))
            row.append(int(x))
        out.append(row)
    return out


def true_map(key: dict[str, list[int]], null_units: Sequence[int] = ()) -> dict[str, str | None]:
    m: dict[str, str | None] = {str(u): s for s, us in key.items() for u in us}
    for u in null_units:
        m[str(u)] = None
    return m


def unit_accuracy(key: Key, truth: dict[str, str | None], group: str | None = None) -> float:
    m = key.maps[group if group is not None else next(iter(key.maps))]
    units = [u for u in m if u in truth]
    return float(np.mean([m[u] == truth[u] for u in units])) if units else float("nan")


def text_accuracy(key: Key, unit_lines: Sequence[Sequence[int]], truth: dict[str, str | None],
                  group: str | None = None) -> float:
    m = key.maps[group if group is not None else next(iter(key.maps))]
    ok = tot = 0
    for ln in unit_lines:
        for x in ln:
            s = str(int(x))
            tot += 1
            ok += int(m.get(s, "\0") == truth.get(s))
    return ok / tot if tot else float("nan")


def shuffle_within_lines(unit_lines: Sequence[Sequence[int]], rng: np.random.Generator) -> list[list[int]]:
    return [list(rng.permutation(np.asarray(ln, dtype=np.int64)).tolist()) for ln in unit_lines]
