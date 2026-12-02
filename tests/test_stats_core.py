"""Known-answer tests for voynich.stats.core on synthetic data (no real text)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from voynich.stats import core
from voynich.types import Locus, Page


def _random_lines(n_lines=400, per_line=8, vocab=30, seed=1):
    rng = np.random.default_rng(seed)
    toks = [f"w{i}" for i in range(vocab)]
    return [[toks[j] for j in rng.integers(0, vocab, per_line)] for _ in range(n_lines)]


def test_uniform_source_entropy_is_log2():
    rng = np.random.default_rng(3)
    alphabet = "abcdefgh"
    lines = [["".join(alphabet[i] for i in rng.integers(0, 8, 5)) for _ in range(10)] for _ in range(400)]
    h1, h2 = core.glyph_entropies(lines, view="chars")
    assert h1 == pytest.approx(3.0, abs=0.01)
    assert h2 == pytest.approx(3.0, abs=0.05)


def test_deterministic_cycle_h2_zero_and_spaced_symbols():
    lines = [["abcabc", "abcabc"]]
    h1, h2 = core.glyph_entropies(lines, view="chars")
    assert h1 == pytest.approx(math.log2(3))
    assert h2 == pytest.approx(0.0, abs=1e-12)
    h1s, _ = core.glyph_entropies(lines, view="chars", convention="spaced")
    assert h1s > h1  # '_' and '\n' are counted


def test_independent_tokens_order_share_near_zero():
    res = core.token_order_share(_random_lines(), cap=2000, shuffles=30)
    assert abs(res["share"]) < 0.01


def test_deterministic_token_order_large_share():
    lines = [["x", "y"] * 4 for _ in range(200)] + [["y", "x"] * 4 for _ in range(200)]
    # within a line the order alternates; MI(prev,next) = 1 bit; shuffle destroys most of it
    res = core.token_order_share(lines, shuffles=30)
    assert res["observed_mi_bits"] == pytest.approx(1.0, abs=1e-9)
    assert res["share"] > 0.5


def test_edge_coupling_deterministic_alternation():
    # token type A ends in 'y', B starts with 'q' and ends in 'n', next token starts with 'd';
    # alternating lines: y->q always, n->d always -> 1 bit observed MI, top pair carries half of it
    lines = [["ay", "qn", "dy", "qn", "dy"] for _ in range(300)]
    res = core.edge_coupling(lines, view="chars", shuffles=30)
    assert res["observed_mi_bits"] == pytest.approx(1.0, abs=1e-9)
    assert res["top_pair_bits"] == pytest.approx(0.5, abs=0.02)
    assert res["excess_bits"] > 0.3


def test_edge_coupling_independent_is_near_zero():
    res = core.edge_coupling(_random_lines(seed=5), view="chars", shuffles=30)
    assert abs(res["excess_bits"]) < 0.01


def test_vocabulary_functions():
    lines = [["a", "b", "a"], ["c", "a", "d"]]
    assert core.hapax_share(lines) == pytest.approx(3 / 4)
    assert core.type_token_curve(lines, [1, 3, 6, 7])[:3] == [1.0, 2.0, 4.0]
    assert math.isnan(core.type_token_curve(lines, [7])[0])
    tl = core.token_length_distribution([["ab", "abc"]], view="chars")
    assert tl["mean"] == 2.5 and tl["counts"] == {2: 1, 3: 1}
    assert core.repeat_share([["a", "b", "a", "a"]], window=3) == pytest.approx(2 / 4)
    assert core.repeat_share([["a", "b", "c", "a"]], window=3) == 0.0


def test_composite_view_lengths():
    assert core.token_length_distribution([["chedy"]], view="composite")["mean"] == 4  # C e d y
    assert core.token_length_distribution([["aiin"]], view="composite")["mean"] == 2  # a N


def _page(folio, bif, loci):
    return Page(folio=folio, quire=bif.split("-")[0], bifolio=bif, section="H", currier="A", hand="1",
                loci=tuple(loci))


def _locus(i, flag, toks, seps, folio="f1r"):
    return Locus(locus_id=f"{folio}.{i}", locus_type="P0", unit_flag=flag, tokens=tuple(toks),
                 seps=tuple(seps), raw="")


def test_internality_uncertain_spaces_look_internal():
    rng = np.random.default_rng(7)
    # internal bigrams are only ab, cd, ef, gh; uncertain spaces split inside a word ("a,b"),
    # certain spaces separate whole words (b|d|f|h -> a|c|e|g never occurs inside a word)
    words = ["ab", "cd", "ef", "gh"]
    loci = []
    for i in range(300):
        toks, seps = [], []
        for _ in range(5):
            w = words[rng.integers(0, 4)]
            if rng.random() < 0.3:
                toks += [w[:1], w[1:]]
                seps += [","]
            else:
                toks += [w]
            seps += ["."]
        seps = seps[: len(toks) - 1]
        loci.append(_locus(i, "@" if i % 10 == 0 else "+", toks, seps))
    res = core.separator_internality([_page("f1r", "A-1", loci)], view="chars")
    assert res["uncertain"] > 0.8
    assert res["uncertain"] > res["certain"] + 0.5


def test_line_position_effects():
    loci = [_locus(i, "@" if i % 2 == 0 else "+", ["qa", "ba", "bz"], [".", "."]) for i in range(50)]
    res = core.line_position_effects([_page("f1r", "A-1", loci)], view="chars", min_count=1)
    q = res["glyphs"]["q"]
    assert q["line_initial"]["rate"] == 1.0
    assert q["line_initial"]["enrich_overall"] == pytest.approx(6.0)
    assert q["line_initial"]["enrich_token_initial"] == pytest.approx(3.0)
    assert res["glyphs"]["z"]["line_final"]["enrich_token_final"] == pytest.approx(3.0)
    assert res["n_paragraphs"] == 25


def test_bootstrap_resamples_groups_and_is_deterministic():
    groups = {"g1": [1.0] * 10, "g2": [3.0] * 10, "g3": [5.0] * 10}
    stat = lambda items: {"mean": float(np.mean(items)), "n": len(items)}  # noqa: E731
    a = core.bootstrap(groups, stat, n_boot=200, seed=408)
    b = core.bootstrap(groups, stat, n_boot=200, seed=408)
    assert a == b
    assert a["stats"]["mean"]["point"] == pytest.approx(3.0)
    assert a["stats"]["n"]["sd"] == 0.0           # whole groups drawn: size never changes
    assert 1.0 <= a["stats"]["mean"]["lo"] < 3.0 < a["stats"]["mean"]["hi"] <= 5.0
    c = core.bootstrap(groups, stat, n_boot=200, seed=1)
    assert c != a


def test_lines_by_group():
    p1 = _page("f1r", "A-1", [_locus(1, "@", ["a", "b"], ["."])])
    p2 = _page("f2r", "A-2", [_locus(1, "@", ["c"], [], folio="f2r")])
    g = core.lines_by_group([p1, p2])
    assert g == {"A-1": [["a", "b"]], "A-2": [["c"]]}


def test_jackknife_mean_se_matches_formula():
    groups = {f"g{i}": [float(i)] * 5 for i in range(10)}
    res = core.jackknife(groups, lambda items: float(np.mean(items)))
    vals = np.arange(10.0)
    se = vals.std(ddof=1) / math.sqrt(10)          # jackknife SE of a mean of equal groups = classical SE
    assert res["stats"][""]["sd"] == pytest.approx(se)
    assert res["stats"][""]["point"] == pytest.approx(4.5)


def test_permutation_subsample_prefix_and_invariance():
    groups = {f"g{i}": [[f"t{i}_{j}"] for j in range(10)] for i in range(10)}
    res = core.permutation_subsample(groups, lambda L: {"hap": core.hapax_share(L),
                                                        "first": float(L[0][0].split("_")[0][1:])}, 100, 408)
    assert res["stats"]["hap"]["sd"] == 0.0        # order-invariant statistic: no spread
    assert res["stats"]["first"]["sd"] > 0
    assert res == core.permutation_subsample(groups, lambda L: {"hap": core.hapax_share(L),
                                             "first": float(L[0][0].split("_")[0][1:])}, 100, 408)
