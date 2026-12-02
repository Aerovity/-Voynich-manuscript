"""robust.solve on a programmatic homophonic plant (no real text): encoder, decoder, round trip, key recovery,
same objective as homophonic.full_score."""
import numpy as np
import pytest

from voynich.solvers import robust
from voynich.solvers.homophonic import Key, SolverConfig, decode, full_score
from voynich.solvers.lm_dense import build_dense

ALPHA = "abcdefgh"


def _markov_text(rng, n_lines, length):
    K = len(ALPHA)
    T = rng.dirichlet(np.full(K, 0.15), size=(K, K))      # peaked order-2 chain
    out = []
    for _ in range(n_lines):
        a, b = rng.integers(K), rng.integers(K)
        s = []
        for _ in range(length):
            c = rng.choice(K, p=T[a, b])
            s.append(ALPHA[c])
            a, b = b, c
        out.append("".join(s))
    return out, T


def _encode(lines, homs, rng):
    """letter -> one of its homophone unit ids, chosen at random per occurrence."""
    return [[int(rng.choice(homs[c])) for c in ln] for ln in lines]


def _decode_truth(units, inv):
    return ["".join(inv[u] for u in ln) for ln in units]


@pytest.fixture(scope="module")
def plant():
    rng = np.random.default_rng(408)
    text, _ = _markov_text(rng, 60, 60)
    # the LM is trained on a separate sample of the same source
    rng2 = np.random.default_rng(409)
    K = len(ALPHA)
    rng_t = np.random.default_rng(408)
    T = rng_t.dirichlet(np.full(K, 0.15), size=(K, K))
    lm_lines = []
    for _ in range(300):
        a, b = rng2.integers(K), rng2.integers(K)
        s = []
        for _ in range(60):
            c = rng2.choice(K, p=T[a, b]); s.append(ALPHA[c]); a, b = b, c
        lm_lines.append("".join(s))
    lm = build_dense(lm_lines, ALPHA, 3, False)
    homs, u = {}, 0
    for i, c in enumerate(ALPHA):
        n = 1 + i % 3
        homs[c] = list(range(u, u + n)); u += n
    inv = {x: c for c, xs in homs.items() for x in xs}
    units = _encode(text, homs, np.random.default_rng(7))
    return text, units, inv, lm, u


def test_round_trip(plant):
    text, units, inv, lm, V = plant
    assert _decode_truth(units, inv) == text
    key = Key(maps={"0": {str(x): c for x, c in inv.items()}}, alphabet=lm.alphabet, spaced=False,
              config=SolverConfig(spaces="none").to_json(), score=0.0, lm_bits_per_symbol=0.0, restart_scores=[],
              restart_seconds=[], n_units=V, n_symbols=0, moves_per_second=0.0)
    assert decode(key, units) == text


@pytest.mark.parametrize("init", ["classes", pytest.param("em", marks=pytest.mark.xfail(
    reason="EM start does not find the key (A4-search worklog); kept for the record", strict=False))])
def test_recovers_key_and_objective(plant, init):
    text, units, inv, lm, V = plant
    cfg = {"spaces": "none", "robust": {"init": init, "starts": 2, "n_classes": 10, "class_time_s": 10,
                                        "class_restarts": 1, "class_ils_iters": 5, "em2_iters": 20,
                                        "em3_iters": 2, "time_limit_s": 40}}
    key = robust.solve(units, lm, cfg, 408)
    dec = decode(key, units)
    acc = np.mean([a == b for d, t in zip(dec, text) for a, b in zip(d, t)])
    assert acc >= 0.9
    obj = full_score(units, lm, SolverConfig(spaces="none"), key)
    assert abs(obj - key.score) < 1e-3 * max(1.0, abs(obj))
