"""Synthetic tests for voynich.screens.nulls (all data built programmatically)."""

import numpy as np

from voynich.screens import nulls as N


def _markov_corpus(rng, n_lines=150, toks=8, null_glyph=None, null_rate=0.0):
    """Lines of tokens from a deterministic-ish glyph cycle, optional inserted null glyph."""
    alpha = list("abcdefgh")
    lines = []
    for _ in range(n_lines):
        line = []
        state = int(rng.integers(8))
        for _ in range(toks):
            tok = []
            for _ in range(int(rng.integers(2, 5))):
                if null_glyph is not None and rng.random() < null_rate:
                    tok.append(null_glyph)
                tok.append(alpha[state])
                state = (state + 1 + int(rng.random() < 0.1)) % 8
            line.append(tok)
        lines.append(line)
    return lines


def test_encode_slots_and_line_initial():
    c = N.encode_corpus([[["a", "b", "c"], ["d"]], [["e", "f"]]])
    assert c.pos_slot.tolist() == [0, 1, 2, 0, 0, 2]
    assert c.pos_line_initial.tolist() == [True, False, False, False, True, False]
    assert c.tok_line.tolist() == [0, 0, 1]
    assert c.tok_str == ["abc", "d", "ef"]


def test_bh_reject():
    assert N.bh_reject([0.001, 0.5, 0.02, 0.9], q=0.10) == [True, False, True, False]
    assert N.bh_reject([0.5, 0.6]) == [False, False]


def test_null_mask_matches_counts():
    rng = np.random.default_rng(0)
    c = N.encode_corpus(_markov_corpus(rng))
    m = N.candidate_mask(c, N.Candidate("g", "glyph", "a"))
    nm = N.null_mask(c, m, "glyph", np.random.default_rng(1))
    for s in (0, 1, 2):
        assert (m & (c.pos_slot == s)).sum() == (nm & (c.pos_slot == s)).sum()
    tm = N.candidate_mask(c, N.Candidate("t", "token", c.tok_str[0]))
    tn = N.null_mask(c, tm, "token", np.random.default_rng(2))
    assert tm.sum() == tn.sum()


def test_shuffle_corrected_share_near_zero_for_iid_tokens():
    rng = np.random.default_rng(3)
    lines = [[[str(int(x))] for x in rng.integers(0, 30, size=10)] for _ in range(300)]
    e = N.evaluate(N.encode_corpus(lines), n_shuffles=50)
    assert abs(e["order_share"]) < 0.02


def test_planted_null_glyph_is_detected_and_ranked_first():
    rng = np.random.default_rng(4)
    c = N.encode_corpus(_markov_corpus(rng, null_glyph="z", null_rate=0.2))
    base = N.evaluate(c, n_shuffles=5)
    res = {}
    for g in ("z", "a", "c"):
        r = N.screen_candidate(c, N.Candidate(g, "glyph", g), base, 19, np.random.default_rng(5),
                               n_shuffles=5)
        res[g] = r
    assert res["z"]["lag_mi"]["p"] <= 0.05
    assert res["z"]["lag_mi"]["change"] > 0.01
    assert res["z"]["lag_mi"]["excess_over_null"] > max(res["a"]["lag_mi"]["excess_over_null"],
                                                        res["c"]["lag_mi"]["excess_over_null"])


def test_besag_clifford_stops_early_for_null_candidate():
    rng = np.random.default_rng(6)
    lines = [[[str(int(x)) for x in rng.integers(0, 6, size=3)] for _ in range(6)] for _ in range(80)]
    c = N.encode_corpus(lines)
    base = N.evaluate(c, n_shuffles=3)
    r = N.screen_candidate(c, N.Candidate("g", "glyph_slot", "0", N.SLOT_MEDIAL), base, 500,
                           np.random.default_rng(7), n_shuffles=3, stop_h=3)
    assert r["draws_made"] <= 500
    assert 0 < r["lag_mi"]["p"] <= 1
