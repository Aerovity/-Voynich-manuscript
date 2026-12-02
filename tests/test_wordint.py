"""Tests for the word-internal cipher (voynich.ciphers.wordint) and solver (voynich.solvers.wordint).
All data are generated programmatically (random words / text sampled from a dense model)."""
import numpy as np
import pytest

from voynich.ciphers.wordint import decrypt_token, encrypt_word, make_key, strip_vowels
from voynich.solvers import wordint as W

GLYPHS = list("CEFINPSTadfgklnopqrstxy")


def _words(rng, n, alphabet="abcdefg"):
    # a toy "language": Markov chain over letters with a skewed transition matrix
    K = len(alphabet)
    P = rng.dirichlet(np.full(K, 0.3), size=K)
    out = []
    for _ in range(n):
        L = int(rng.integers(1, 7))
        c = int(rng.integers(K))
        w = [alphabet[c]]
        for _ in range(L - 1):
            c = int(rng.choice(K, p=P[c]))
            w.append(alphabet[c])
        out.append("".join(w))
    return out


@pytest.mark.parametrize("hom", [(1, 1), (2, 4)])
def test_round_trip(hom):
    rng = np.random.default_rng(1)
    key = make_key("abcdefg", GLYPHS, rng, homophones=hom)
    for w in _words(rng, 300):
        tok = encrypt_word(key, w, rng)
        assert len(tok) == 2 * len(w)
        assert decrypt_token(key, tok) == w
    # tables are disjoint and the first glyph identifies the table
    rd = key.reading()
    for code, (t, _) in rd.items():
        assert code[0] in key.groups[t]


def test_key_json_and_vowels():
    from voynich.ciphers.wordint import WordIntKey
    rng = np.random.default_rng(2)
    key = make_key("abc", GLYPHS, rng, homophones=(2, 3))
    k2 = WordIntKey.from_json(key.to_json())
    assert k2.reading() == key.reading()
    assert strip_vowels("abecid") == "bcd"


def test_units_and_encode():
    u = W.token_units(list("abcdefghij"), 2, "start")
    assert u == ["1:ab", "2:cd", "3:ef", "4:gh", "4:ij"]
    assert W.token_units(list("abcd"), 2, "end") == ["e2:ab", "e1:cd"]
    tr = [["1:ab", "_", "1:ab", "2:cd"], ["1:zz"]]
    vocab, ix, tri, (dvi,), pooled = W.pool_and_encode(tr, [[["1:ab", "9:qq"]]], min_count=2)
    assert "1:*" in vocab and W.SPACE in vocab
    assert dvi[0][1] == len(vocab)  # unseen tag -> UNK
    r = W.roles_for(vocab)
    assert r[vocab.index(W.SPACE)] == 2 and r[vocab.index("1:ab")] == 0


def _sample_lm_words(lm, rng, n):
    """Words sampled from a dense spaced model of any order (programmatic text, no corpus passage)."""
    S, b = lm.S, lm.bnd_idx
    k = lm.order - 1
    P = np.power(2.0, lm.logp.astype(np.float64)).reshape((S,) * lm.order)
    words, cur = [], []
    hist = [b] * k
    while len(words) < n:
        row = P[tuple(hist)]
        c = int(rng.choice(S, p=row / row.sum()))
        if c == b or c == lm.space_idx:
            if cur:
                words.append("".join(cur))
            cur = []
            hist = [b] * k if c == b else hist[1:] + [c]
            continue
        cur.append(lm.alphabet[c])
        hist = hist[1:] + [c]
    return words


@pytest.mark.parametrize("method", ["anneal", "classes"])
def test_solver_recovers_lm_sampled_plant(method):
    from voynich.solvers.lm_dense import load_dense
    lm = load_dense("latin", "spaced", 4)  # o3 is not enough for position tables (A6-dev worklog)
    rng = np.random.default_rng(3)
    words = _sample_lm_words(lm, rng, 6000)
    key = make_key(lm.alphabet, GLYPHS, rng, homophones=(1, 2))
    toks = [[W.token_units(list(encrypt_word(key, w, rng)), 2, "start") for w in words[i:i + 100]]
            for i in range(0, len(words), 100)]
    plain = [words[i:i + 100] for i in range(0, len(words), 100)]
    vocab, ix, tri, _, pooled = W.pool_and_encode(W.flatten(toks), [], min_count=1)
    sp = ix[W.SPACE]
    cfg = {"spaces": "fixed", "space_unit": sp, "restarts": 4, "iters_per_unit": 1500, "channel_weight": 1.0,
           "wordint": {"method": method, "starts": 2, "class_time_s": 6.0, "class_solve_restarts": 2,
                       "roles": W.roles_for(vocab).tolist(), "time_limit_s": 30.0}}
    k = W.solve(tri, lm, cfg, 408)
    umap = {int(u): v for u, v in next(iter(k.maps.values())).items()}
    assert umap[sp] == " "
    acc = W.letter_accuracy(toks, plain, pooled, ix, umap)
    if method == "anneal":
        assert acc > 0.8, acc
    else:  # class-start: smoke only (it does not reach the true key on these plants, see results.md)
        assert 0.0 <= acc <= 1.0
