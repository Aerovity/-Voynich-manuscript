"""Synthetic tests for voynich.screens.order (data built programmatically)."""
import numpy as np

from voynich.screens.order import (
    bh_reject, code_text, comb_stats, lag_index, lag_mi, pava_decreasing, s3_screen, s4_screen,
    space_logodds, within_line_shuffle,
)


def _random_text(rng, n_lines=200, alphabet="abcdefgh", toks=(4, 9), tlen=(2, 6)):
    text = []
    for _ in range(n_lines):
        line = []
        for _ in range(rng.integers(*toks)):
            line.append(list(rng.choice(list(alphabet), rng.integers(*tlen))))
        text.append(line)
    return text


def test_shuffle_stays_within_lines():
    rng = np.random.default_rng(1)
    li = np.repeat(np.arange(50), rng.integers(1, 10, 50))
    perm = within_line_shuffle(li, rng)
    assert np.array_equal(li[perm], li)
    assert sorted(perm.tolist()) == list(range(li.size))


def test_lag_mi_deterministic_and_independent():
    rng = np.random.default_rng(2)
    x = np.tile(np.arange(4), 500)
    li = np.zeros(x.size, np.int64)
    mi = lag_mi(x, lag_index(li, 4), 4)
    assert np.allclose(mi, 2.0)  # x[i+d] determined by x[i]
    y = rng.integers(0, 4, 20000)
    mi2 = lag_mi(y, lag_index(np.zeros(y.size, np.int64), 3), 4)
    assert np.all(mi2 < 0.01)


def test_lag_mi_unique_branch_matches_dense():
    rng = np.random.default_rng(3)
    x = rng.integers(0, 6, 3000)
    x[1::2] = x[::2]
    li = np.repeat(np.arange(300), 10)
    idx = lag_index(li, 5)
    dense = lag_mi(x, idx, 6)
    big = lag_mi(x, idx, 5000)  # forces np.unique branch, same data
    assert np.allclose(dense, big)
    from voynich.screens.order import _line_end
    li2 = np.repeat(np.arange(400), rng.integers(1, 15, 400))
    x2 = rng.integers(0, 6, li2.size)
    idx2 = lag_index(li2, 7)
    assert np.allclose(lag_mi(x2, idx2, 6), lag_mi(x2, idx2, 6, _line_end(idx2, x2.size)))


def test_pava_and_comb():
    y = np.array([5.0, 3.0, 4.0, 1.0])
    f = pava_decreasing(y)
    assert np.all(np.diff(f) <= 1e-12) and np.allclose(f, [5, 3.5, 3.5, 1])
    ex = np.where(np.arange(1, 41) % 3 == 0, 1.0, 0.0)
    C, R = comb_stats(ex)
    assert np.isclose(C[1], C.max()) and R[1] == 0  # p = 3 (harmonics 6, 9, 12 tie), residue 0
    assert C[0] < C[1] and C[2] < C[1]


def test_bh():
    p = np.array([0.001, 0.01, 0.03, 0.5, 0.9])
    assert bh_reject(p, 0.10).tolist() == [True, True, True, False, False]
    assert not bh_reject(np.array([0.5, 0.6]), 0.10).any()


def test_s3_flags_glyph_interleave_not_iid():
    rng = np.random.default_rng(4)
    # two independent Markov-like streams interleaved glyph by glyph -> lag 2 > lag 1
    def markov(n):
        s = [0]
        for _ in range(n - 1):
            s.append((s[-1] + 1) % 6 if rng.random() < 0.8 else int(rng.integers(0, 6)))
        return s
    text = []
    for _ in range(150):
        a, b = markov(20), markov(20)
        a = [f"a{v}" for v in a]
        b = [f"b{v}" for v in b]
        g = [x for pair in zip(a, b) for x in pair]
        text.append([g[i:i + 5] for i in range(0, 40, 5)])
    r = s3_screen(text, n_perm=99, glyph_lags=12, token_lags=3, do_tokens=False)
    assert r["flagged"]
    assert any(f["kind"] == "nonmonotone" and f["at"] == 2 for f in r["bh_flags"])
    iid = _random_text(rng)
    r2 = s3_screen(iid, n_perm=99, glyph_lags=12, token_lags=3, do_tokens=True)
    assert not r2["flagged_above_floor"]


def test_code_text_counts():
    text = [[["a", "b"], ["c"]], [["a", "b"]]]
    c = code_text(text)
    assert c.g.size == 5 and c.t.size == 3 and c.n_token_types == 2 and c.n_glyph_types == 3
    assert c.g_line.tolist() == [0, 0, 0, 1, 1]


def test_space_logodds_and_s4():
    rng = np.random.default_rng(5)
    lines, units = [], []
    for i in range(300):
        row = []
        for j in range(6):
            tok = list(rng.choice(list("abcd"), rng.integers(2, 5)))
            if j:
                row.append("," if rng.random() < 0.1 else ".")
            row.append(tok)
        lines.append(row)
        units.append(i % 20)
    r = s4_screen(lines, units, min_count=50, n_boot=20)
    assert r["n_classes"] > 0 and len(r["options"]) == 3
    shares = [o["share_removed"] for o in r["options"]]
    assert shares[0] <= shares[1] <= shares[2]
    lo = space_logodds(np.array([10, 90]), np.array([50, 50]))
    assert lo[0] < 0 < lo[1]
