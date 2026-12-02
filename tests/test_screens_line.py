"""Synthetic tests for voynich.screens.line (built programmatically; no real text)."""

import numpy as np

from voynich.screens.line import (
    bh, levenshtein_sim, line_index_labels, perm_within_groups, plugin_mi, pool_labels,
    s1_screen, s5_screen, s6_screen,
)

GL = list("abcdefghij")


def _rand_doc(rng, n_pages=6, lines_per_page=30, keyed=False, edge=False, vertical=False):
    doc = []
    p_a = rng.dirichlet(np.ones(len(GL)) * 0.5)
    p_b = rng.dirichlet(np.ones(len(GL)) * 0.5)
    base = rng.dirichlet(np.ones(len(GL)))
    for pg in range(n_pages):
        prev = None
        for li in range(lines_per_page):
            k = rng.integers(2)
            p = (p_a if k else p_b) if keyed else base
            n = rng.integers(4, 8)
            toks = [list(rng.choice(GL, size=rng.integers(2, 6), p=p)) for _ in range(n)]
            if keyed:
                toks = [["X" if k else "Y"]] + toks
            if edge:
                toks[0] = ["Z", "Z"] + toks[0]
            if vertical and prev is not None:
                for j in range(min(len(prev), len(toks))):
                    toks[j] = list(prev[j])
                    if rng.random() < 0.5:
                        prev = None
                        break
            prev = toks if vertical else None
            doc.append({"page": pg, "para": pg * 10 + li // 10, "bifolio": pg // 2, "tokens": toks})
    return doc


def test_bh_and_pool_and_index():
    assert bh([0.001, 0.5, 0.02], q=0.1) == [True, False, True]
    assert pool_labels(["a"] * 20 + ["b"] * 3) == ["a"] * 20 + ["other"] * 3
    assert line_index_labels([1, 1, 1, 1, 2, 3, 3]) == ["1", "2", "3+", "last", "1", "1", "last"]


def test_perm_within_groups_keeps_groups():
    g = np.array([0, 0, 0, 1, 1, 2])
    idx = perm_within_groups(g, np.random.default_rng(1))
    assert np.array_equal(g[idx], g)


def test_levenshtein_and_mi():
    A = np.array([[0, 1, 2], [0, 1, -1], [3, -1, -1]])
    B = np.array([[0, 1, 2], [1, 1, -1], [4, 5, -1]])
    s = levenshtein_sim(A, np.array([3, 2, 1]), B, np.array([3, 2, 2]))
    assert np.allclose(s, [1.0, 0.5, 0.0])
    x = np.arange(64) % 4
    assert abs(plugin_mi(x, x) - 2.0) < 1e-9
    assert abs(plugin_mi(x, np.zeros(64, int))) < 1e-9


def test_s1_detects_key_and_not_plain():
    rng = np.random.default_rng(0)
    keyed = _rand_doc(rng, keyed=True)
    labels = [ln["tokens"][1][0] if False else ln["tokens"][0][0] for ln in keyed]
    r = s1_screen(keyed, labels, n_perm=99)
    assert r["p"] <= 0.02 and r["excess"] > 0.05
    plain = _rand_doc(rng)
    r0 = s1_screen(plain, [ln["tokens"][0][0] for ln in plain], n_perm=99)
    assert r0["excess"] < 0.02


def test_s5_detects_edges():
    rng = np.random.default_rng(1)
    r = s5_screen(_rand_doc(rng, edge=True), n_perm=99)
    assert r["first_minus_medial"]["p"] <= 0.02 and r["first_minus_medial"]["statistic"] > 0.1
    r0 = s5_screen(_rand_doc(rng), n_perm=99)
    assert abs(r0["first_minus_medial"]["statistic"]) < 0.1


def test_s6_detects_vertical():
    rng = np.random.default_rng(2)
    r = s6_screen(_rand_doc(rng, vertical=True), n_perm=49)
    assert r["offset_+0"]["sim"]["p"] <= 0.05 and r["offset_+0"]["sim"]["excess"] > 0.02
    r0 = s6_screen(_rand_doc(rng), n_perm=49)
    assert r0["offset_+0"]["sim"]["excess"] < 0.02
