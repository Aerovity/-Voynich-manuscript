"""Tests for leaf A1 (synthetic data built programmatically)."""

from collections import Counter

import numpy as np
import pytest

from voynich.leaves import A1


def _synthetic(n_lines, seed, n_sym=12):
    """Lines of tokens from a fixed random 2nd-order Markov source over labels g0..g{n-1}."""
    src = np.random.default_rng(1)  # fixed source parameters
    trans = src.dirichlet(np.full(n_sym, 0.15), size=(n_sym, n_sym))
    start = src.dirichlet(np.full(n_sym, 0.3))
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n_lines):
        line = []
        for _ in range(rng.integers(4, 9)):
            L = int(rng.integers(2, 7))
            a = int(rng.choice(n_sym, p=start))
            b = int(rng.choice(n_sym, p=trans[a, a]))
            tok = [a, b]
            while len(tok) < L:
                tok.append(int(rng.choice(n_sym, p=trans[tok[-2], tok[-1]])))
            line.append([f"g{x}" for x in tok[:L]])
        out.append(line)
    return out


@pytest.fixture(scope="module")
def setup():
    train = _synthetic(600, 11)
    other = _synthetic(400, 12)
    cnt = Counter(g for l in train + other for t in l for g in t)
    sp, pooled = A1.build_space([cnt])
    tr = A1.encode(train, sp)
    ot = A1.encode(other, sp)
    lm = A1.fit_lm(tr, sp)
    T = A1.dense_table(lm, sp)
    return sp, tr, ot, lm, T


def test_dense_table_matches_lm(setup):
    sp, tr, ot, lm, T = setup
    G = A1.grams(ot, sp)
    mine = A1.bits_per_symbol(T, G, sp.identity())
    ref = lm.bits_per_char(A1.to_strings(ot, sp))
    assert mine == pytest.approx(ref, rel=1e-9)
    # also under a non-identity key (unknown labels -> UNK path exercised)
    key = A1.random_perm_key(sp, np.random.default_rng(3))
    mine = A1.bits_per_symbol(T, G, key)
    ref = lm.bits_per_char(A1.to_strings(ot, sp, key))
    assert mine == pytest.approx(ref, rel=1e-9)


def test_swap_delta_matches_full_rescore(setup):
    sp, tr, ot, lm, T = setup
    Gu, C = A1.unique_grams(A1.grams(ot, sp), sp.S)
    ptr, idx = A1.gram_lists(Gu, sp.q)
    rng = np.random.default_rng(5)
    key = A1.random_perm_key(sp, rng)
    for _ in range(20):
        x, y = rng.choice(sp.q, 2, replace=False)
        d = A1.swap_delta(T, Gu, C, ptr, idx, key, int(x), int(y))
        k2 = key.copy(); k2[x], k2[y] = key[y], key[x]
        assert d == pytest.approx(A1.score(T, Gu, C, k2) - A1.score(T, Gu, C, key), abs=1e-6)


def test_encode_decode_roundtrip(setup):
    sp, tr, ot, lm, T = setup
    sigma = A1.random_perm_key(sp, np.random.default_rng(7))
    inv = np.argsort(sigma)
    assert A1.apply_key(A1.apply_key(ot, sigma), inv) == ot
    sh = A1.shuffle_within_lines(ot, np.random.default_rng(1))
    assert [[len(t) for t in l] for l in sh] == [[len(t) for t in l] for l in ot]
    assert [sorted(g for t in l for g in t) for l in sh] == [sorted(g for t in l for g in t) for l in ot]


def test_annealer_recovers_plant(setup):
    sp, tr, ot, lm, T = setup
    sigma = A1.random_perm_key(sp, np.random.default_rng(9))
    cipher = A1.apply_key(ot, sigma)
    res = A1.solve(T, cipher, sp, A1.glyph_counts(tr, sp.S), restarts=8, n_swaps=4000)
    plain_counts = A1.glyph_counts(ot, sp.S)
    assert A1.recovery_share(res["key"], sigma, plain_counts, sp) >= 0.95
    G = A1.grams(cipher, sp)
    h_id = A1.bits_per_symbol(T, G, sp.identity())
    h_perm = A1.bits_per_symbol(T, G, res["key"])
    assert h_perm < h_id - 0.5
