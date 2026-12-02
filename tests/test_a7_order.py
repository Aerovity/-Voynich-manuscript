"""A7 order statistic: synthetic data only (no real text)."""
import numpy as np

from voynich.modal_jobs.a7_order import pool_lines, shuffle_within, t_stat


def _class_bigram_text(n_lines, seed, n_cls=4, per_cls=15, L=8):
    rng = np.random.default_rng(seed)
    trans = np.full((n_cls, n_cls), 0.02)
    for c in range(n_cls):
        trans[c, (c + 1) % n_cls] = 1.0
    trans /= trans.sum(1, keepdims=True)
    emit = np.random.default_rng(1).dirichlet(np.ones(per_cls), size=n_cls)
    lines = []
    for _ in range(n_lines):
        c = int(rng.integers(n_cls))
        ln = []
        for _ in range(L):
            ln.append(c * per_cls + int(rng.choice(per_cls, p=emit[c])))
            c = int(rng.choice(n_cls, p=trans[c]))
        lines.append(ln)
    return lines


def test_pooling_rare():
    tr, dv, V, st = pool_lines([[1, 1, 2]], [[1, 3]], pool_min=2)
    assert V == 2 and tr == [[0, 0, 1]] and dv == [[0, 1]]


def test_t_positive_and_shuffle_null():
    tr, dv = _class_bigram_text(400, 408), _class_bigram_text(100, 999)
    kw = dict(K_list=(4,), pool_min=2, restarts=1, time_limit=20.0)
    r = t_stat(tr, dv, **kw)
    assert r["T"] > 0.5, r["T"]
    r0 = t_stat(shuffle_within(tr, 7), shuffle_within(dv, 8), **kw)
    assert abs(r0["T"]) < 0.1, r0["T"]
