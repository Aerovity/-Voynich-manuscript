"""Tests for voynich.harness.cell / grid. Synthetic data only (built programmatically)."""

from __future__ import annotations

import itertools
import json
import math
from types import SimpleNamespace

import numpy as np
import pytest

from voynich.harness import cell as hc
from voynich.harness.grid import build_cells
from voynich.solvers import calib
from voynich.solvers.homophonic import Key
from voynich.solvers.lm_dense import build_dense

ALPHA = "abcdefghijklmnop"  # 16 symbols
CFG = {"spaces": "none", "restarts": 2, "iters_per_unit": 1500}


@pytest.fixture(scope="module")
def world():
    rng = np.random.default_rng(408)
    lm = build_dense(calib.markov_source(ALPHA, 3, 120_000, rng), ALPHA, 3, spaced=False)
    ref = lm.bits_per_symbol(calib.markov_source(ALPHA, 3, 10_000, rng))
    plain_tr = calib.markov_source(ALPHA, 3, 16_000, rng)
    plain_dv = calib.markov_source(ALPHA, 3, 4_000, rng)
    k = calib.make_homophonic_key(plain_tr, ALPHA, 26, rng)
    tr, dv = calib.encipher(plain_tr, k, rng), calib.encipher(plain_dv, k, rng)
    return lm, ref, tr, dv


def _job(lm, ref, tr, dv, V, controls=True, space_units=()):
    args = {"train_lines": tr, "dev_lines": dv, "n_units": V, "lm": {"lang": "synthetic"}, "ref_bits": ref,
            "config": CFG, "seeds": [408], "n_cells": 4, "controls": controls, "space_units": list(space_units)}
    return hc.cell_job(args, lm=lm)


def test_inner_split_bifolio_stratified():
    pages = [SimpleNamespace(folio=f"f{i}", bifolio=f"q{i // 8}-{(i // 2) % 4}", currier="AB"[(i // 8) % 2])
             for i in range(80)]
    seen = []
    for f in range(5):
        tr, dv = hc.inner_split(pages, fold=f)
        assert len(tr) + len(dv) == 80 and not {p.folio for p in tr} & {p.folio for p in dv}
        assert not {p.bifolio for p in tr} & {p.bifolio for p in dv}
        assert 12 <= len(dv) <= 20
        assert {p.currier for p in dv} == {"A", "B"}
        seen += [p.folio for p in dv]
    assert sorted(seen) == sorted(p.folio for p in pages)
    assert [p.folio for p in hc.inner_split(pages)[1]] == [p.folio for p in hc.inner_split(pages)[1]]


def _total_prob(bits_fn, V, Lmax):
    lines = [list(t) for L in range(Lmax + 1) for t in itertools.product(range(V + 1), repeat=L)]
    return float(np.sum(2.0 ** -np.asarray(bits_fn(lines))))


def test_baselines_are_proper_codes():
    train = [[0], [1, 0], [2], [0, 1], [1]] * 5
    V = 3  # units 0..2, UNK = 3
    pu = _total_prob(lambda d: hc.unigram_line_bits(train, d, V), V, 7)
    pn = _total_prob(lambda d: hc.ngram_line_bits(train, d, V), V, 7)
    assert 0.97 < pu <= 1 + 1e-9
    assert 0.97 < pn <= 1 + 1e-9


def test_key_score_is_proper_code():
    lm = build_dense(["ab", "ba", "a", "b", "aab"] * 20, "ab", 3, spaced=False)
    key = Key(maps={"0": {"0": "a", "1": "a", "2": "b", "3": None}}, alphabet="ab", spaced=False,
              config={"spaces": "none", "nulls": True}, score=0.0, lm_bits_per_symbol=0.0, restart_scores=[],
              restart_seconds=[], n_units=4, n_symbols=0, moves_per_second=0.0)
    train = [[0, 2], [2, 1], [0], [3, 2], [1, 3, 0]] * 4
    V = 4
    p = _total_prob(lambda d: hc.score_key(key, train, d, V, lm)["line_bits"], V, 6)
    assert 0.95 < p <= 1 + 1e-6


def test_token_bag_keeps_skeleton():
    rng = np.random.default_rng(1)
    lines = [[1, 2, 0, 3, 0, 0, 4, 5, 6], [0, 7, 8], [9]]
    out = hc.token_bag(lines, [0], rng)
    for a, b in zip(lines, out):
        assert [x == 0 for x in a if x == 0] == [x == 0 for x in b if x == 0]
        assert len(hc._segments(a, {0})) == len(hc._segments(b, {0}))
        assert [s for sp, s in hc._segments(a, {0}) if sp] == [s for sp, s in hc._segments(b, {0}) if sp]


def test_planted_cipher_scores(world):
    lm, ref, tr, dv = world
    out = _job(lm, ref, tr, dv, 26, space_units=[0])
    json.dumps(out)
    r = out["runs"][0]
    assert r["gain"] > 0.5
    assert r["gain"] - r["controls"]["shuffle"]["gain"] > 0.4
    assert r["gain_ci95"][0] > r["controls"]["shuffle"]["gain_ci95"][1]
    assert 0.9 < r["nativeness"] < 1.15
    assert r["J"] < out["J_ngram"]
    assert r["net_bits"] == pytest.approx(r["total_gain_bits"] - r["key_bits"] - math.log2(4))
    assert "gain" in r["controls"]["token_bag"]


def test_iid_stream_has_no_gain(world):
    lm, ref, tr, dv = world
    rng = np.random.default_rng(7)
    p = rng.dirichlet(np.ones(26))
    tr_iid = [list(rng.choice(26, size=len(ln), p=p)) for ln in tr]
    dv_iid = [list(rng.choice(26, size=len(ln), p=p)) for ln in dv]
    out = _job(lm, ref, tr_iid, dv_iid, 26, controls=False)
    r = out["runs"][0]
    assert r["gain"] < 0.05
    assert r["J"] >= out["J_ngram"] - 0.05
    assert r["net_bits"] < 0


def test_build_cells_product():
    from voynich.units import UnitScheme
    cells = build_cells([UnitScheme(), UnitScheme(grouping="bpe:32")],
                        [{"lang": "latin", "variant": "spaced-halfA", "order": 3}], [{}, {"restarts": 2}])
    assert len(cells) == 4 and len({c["cell_id"] for c in cells}) == 4
    json.dumps(cells)
