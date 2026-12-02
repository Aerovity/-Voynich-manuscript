"""Tests for voynich.solvers (dense LM, homophonic solver, job wrapper). Synthetic data only."""

from __future__ import annotations

import json
import time

import numpy as np
import pytest

from voynich.solvers import calib
from voynich.solvers.homophonic import (Key, SolverConfig, _Problem, cls_from_key, decode, full_score,
                                        heldout_bits_per_symbol, key_bits, solve)
from voynich.solvers.lm_dense import build_dense, split_lines

ALPHA = "abcdefghijklmnopqrst"   # 20 symbols


@pytest.fixture(scope="module")
def source():
    rng = np.random.default_rng(408)
    train = calib.markov_source(ALPHA, 3, 300_000, rng)
    lm = build_dense(train, ALPHA, 3, spaced=False)
    plain = calib.markov_source(ALPHA, 3, 30_000, rng)
    held = calib.markov_source(ALPHA, 3, 5_000, rng)
    return lm, plain, held, rng


def _plant(plain, M, rng, nulls=0.0):
    k = calib.make_homophonic_key(plain, ALPHA, M, rng)
    ul = calib.encipher(plain, k, rng)
    nu = []
    if nulls:
        nu = list(range(M, M + 5))
        ul = calib.add_nulls(ul, nu, nulls, rng)
    return k, ul, calib.true_map(k, nu)


def test_dense_lm_normalised_and_split():
    lines = [f"{'ab' * (i % 5 + 1)} {'ba' * (i % 3 + 1)}" for i in range(200)]
    lm = build_dense(lines, "ab", 4, spaced=True)
    P = np.exp2(lm.logp.astype(np.float64)).reshape((lm.S,) * 4)
    assert np.allclose(P.sum(-1), 1.0, atol=1e-5)
    tr, he = split_lines([str(i) for i in range(1000)])
    assert len(he) > 50 and not set(tr) & set(he)
    assert split_lines([str(i) for i in range(1000)]) == (tr, he)


def test_recovers_homophonic_m50(source):
    lm, plain, held, _ = source
    rng = np.random.default_rng(1)
    k, ul, truth = _plant(plain, 50, rng)
    t = time.time()
    key = solve(ul, lm, SolverConfig(spaces="none", restarts=3, iters_per_unit=500), np.random.default_rng(7))
    assert time.time() - t < 60
    assert calib.unit_accuracy(key, truth) >= 0.9


def test_recovers_with_nulls(source):
    lm, plain, held, _ = source
    rng = np.random.default_rng(2)
    k, ul, truth = _plant(plain, 50, rng, nulls=0.10)
    key = solve(ul, lm, SolverConfig(spaces="none", nulls=True, restarts=3, iters_per_unit=500),
                np.random.default_rng(7))
    assert calib.unit_accuracy(key, truth) >= 0.8


def test_incremental_delta_exact(source):
    lm, plain, _, _ = source
    rng = np.random.default_rng(3)
    for nulls in (False, True):
        k, ul, truth = _plant(plain[:200], 40, rng, nulls=0.1 if nulls else 0.0)
        prob = _Problem(ul, lm, SolverConfig(spaces="none", nulls=nulls))
        cls = prob.init_cls(rng)
        if nulls:
            cls[prob.movable[:6]] = prob.NULL
        for _ in range(30):
            u = int(rng.choice(prob.movable))
            c = int(rng.choice(prob.allowed))
            d = prob.delta(u, c, cls)
            c2 = cls.copy()
            c2[u] = c
            assert abs(d - (prob.lm_score(c2) - prob.lm_score(cls))) < 1e-2


def test_deterministic(source):
    lm, plain, _, _ = source
    k, ul, truth = _plant(plain[:150], 40, np.random.default_rng(4))
    cfg = SolverConfig(spaces="none", restarts=2, iters_per_unit=100)
    a = solve(ul, lm, cfg, np.random.default_rng(11))
    b = solve(ul, lm, cfg, np.random.default_rng(11))
    assert a.maps == b.maps and a.restart_scores == b.restart_scores


def test_two_groups(source):
    lm, plain, _, _ = source
    rng = np.random.default_rng(5)
    half = len(plain) // 2
    k1, u1, t1 = _plant(plain[:half], 40, rng)
    k2, u2, t2 = _plant(plain[half:], 40, rng)
    groups = ["A"] * len(u1) + ["B"] * len(u2)
    key = solve(u1 + u2, lm, SolverConfig(spaces="none", restarts=3, iters_per_unit=500, groups=groups),
                np.random.default_rng(7))
    assert set(key.maps) == {"A", "B"}
    assert calib.unit_accuracy(key, t1, "A") >= 0.85
    assert calib.unit_accuracy(key, t2, "B") >= 0.85
    out = decode(key, u1[:3] + u2[:3], ["A"] * 3 + ["B"] * 3)
    assert out[0] == plain[0] and out[3] == plain[half]


def test_shuffled_control_no_better_than_chance(source):
    lm, plain, held, _ = source
    rng = np.random.default_rng(6)
    k, ul, truth = _plant(plain[:250], 50, rng)   # ~10k symbols
    held_ul = calib.encipher(held, k, rng)
    shuf = calib.shuffle_within_lines(ul, rng)
    cfg = SolverConfig(spaces="none", restarts=2, iters_per_unit=300)
    ks = solve(shuf, lm, cfg, np.random.default_rng(7))
    kt = solve(ul, lm, cfg, np.random.default_rng(7))
    # chance = best order-0 code: each unit decoded to its most likely letter under a random key
    chance = []
    for s in range(3):
        kr = Key.from_json(ks.to_json())
        r = np.random.default_rng(100 + s)
        kr.maps = {"0": {u: ALPHA[int(r.integers(20))] for u in kr.maps["0"]}}
        chance.append(heldout_bits_per_symbol(kr, held_ul, lm))
    h_shuf = heldout_bits_per_symbol(ks, held_ul, lm)
    h_true = heldout_bits_per_symbol(kt, held_ul, lm)
    h_plain = lm.bits_per_symbol(held)
    assert h_true < h_plain + 0.05
    assert h_shuf > h_true + 0.5            # the control is far from a real solve
    unigram_only = -np.sum(lm.unigram[:20] / lm.unigram[:20].sum() * np.log2(lm.unigram[:20] / lm.unigram[:20].sum()))
    assert h_shuf > min(unigram_only, min(chance)) - 0.6


def test_key_json_roundtrip(source):
    lm, plain, _, _ = source
    k, ul, truth = _plant(plain[:100], 30, np.random.default_rng(8))
    key = solve(ul, lm, SolverConfig(spaces="none", nulls=True, restarts=1, iters_per_unit=50,
                                     null_stage_iters_per_unit=20), np.random.default_rng(1))
    k2 = Key.from_json(json.loads(json.dumps(json.loads(key.to_json()))))
    assert k2 == key
    assert decode(k2, ul) == decode(key, ul)
    assert key_bits(key) > 0
    cfg = SolverConfig(spaces="none", nulls=True)
    assert abs(full_score(ul, lm, cfg, key) - key.score) < 1e-3


def test_spaces_modes():
    rng = np.random.default_rng(9)
    words = ["".join(ALPHA[int(x)] for x in rng.integers(0, 8, size=int(rng.integers(2, 6)))) for _ in range(60)]
    lines = [" ".join(words[int(i)] for i in rng.integers(0, 60, size=8)) for _ in range(3000)]
    lm = build_dense(lines, ALPHA[:8], 3, spaced=True)
    plain = lines[:400]
    k = calib.make_homophonic_key(plain, ALPHA[:8] + " ", 20, rng)
    ul = calib.encipher(plain, k, rng)
    truth = calib.true_map(k)
    key = solve(ul, lm, SolverConfig(spaces="lm", restarts=2, iters_per_unit=300), np.random.default_rng(1))
    assert calib.unit_accuracy(key, truth) >= 0.9
    # fixed: re-encipher with a single space unit and pin it
    k2 = dict(k)
    k2[" "] = [99]
    ul2 = calib.encipher(plain, k2, rng)
    key2 = solve(ul2, lm, SolverConfig(spaces="fixed", space_unit=99, restarts=1, iters_per_unit=300),
                 np.random.default_rng(1))
    assert key2.maps["0"]["99"] == " "
    with pytest.raises(ValueError):
        solve(ul, lm, SolverConfig(spaces="none"), 1)


def test_job_roundtrip(tmp_path, source):
    from voynich.solvers.job import solve_job
    lm, plain, held, _ = source
    p = tmp_path / "m.npz"
    lm.save(p)
    k, ul, truth = _plant(plain[:100], 30, np.random.default_rng(10))
    out = solve_job({"unit_lines": ul, "lm": {"path": str(p)}, "seeds": [1, 2],
                     "config": {"spaces": "none", "restarts": 1, "iters_per_unit": 50},
                     "heldout_lines": ul[:10]})
    json.dumps(out)
    assert len(out["runs"]) == 2 and "heldout_bits_per_symbol" in out["runs"][0]
