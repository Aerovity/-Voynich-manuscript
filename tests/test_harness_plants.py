"""Fast synthetic tests for voynich.harness.plants / nulls (W2-h2). No real text, no manuscript data."""

import numpy as np
import pytest

from voynich.glyphs import to_glyphs
from voynich.harness import nulls as N
from voynich.harness import plants as P
from voynich.types import Locus, Page

ALPHA = list("abcdefghiklmnoprstu")


def _pages(rng, n_pages=4, n_lines=5):
    toks = ["qokedy", "daiin", "chol", "shedy", "otar", "okaiin", "cthy", "ol", "chedy", "ar", "ykeey", "dal"]
    out = []
    for i in range(n_pages):
        loci = []
        for j in range(n_lines):
            t = tuple(toks[int(x)] for x in rng.integers(len(toks), size=int(rng.integers(0 if j == 0 else 1, 9))))
            loci.append(Locus(f"f{i}r.{j}", "P0", "@", t, tuple("." for _ in t[1:]), ""))
        out.append(Page(f"f{i}r", "A", f"A-{i // 2}", "H", "A" if i % 2 else "B", "1", tuple(loci)))
    return out


def _words(rng, n):
    return ["".join(ALPHA[int(x)] for x in rng.integers(len(ALPHA), size=int(rng.integers(1, 8)))) for _ in range(n)]


def test_eva_roundtrip_composites():
    for tok in ["oCEdy", "qoKy", "SoNaI", "TPF"]:
        assert P.eva_to_cipher_token(P.cipher_token_to_eva(tok)) == tok
    assert P.eva_to_cipher_token(P.cipher_token_to_eva("ee")) == "E"  # documented collision


def test_inventory_and_skeleton():
    rng = np.random.default_rng(408)
    pages = _pages(rng)
    inv = P.glyph_inventory(pages, 1)
    assert all(len(g) == 1 for g, _ in inv)
    assert [n for _, n in inv] == sorted([n for _, n in inv], reverse=True)
    counts = P.skeleton_counts(pages)
    lines = [["o"] * n for n in counts]
    out = P.fill_skeleton(pages, lines, "plantX")
    assert P.skeleton_counts(out) == counts
    assert out[2].folio == "plantX_p003" and out[1].currier == pages[1].currier
    assert out[1].section == pages[1].section and out[1].bifolio == pages[1].bifolio
    with pytest.raises(ValueError):
        P.fill_skeleton(pages, lines[:-1], "x")


def test_plain_lines_for_counts():
    words = [f"w{i}" for i in range(1000)]
    lines, nxt = P.plain_lines_for_counts(words, [4, 0, 6, 8, 2], 2.0)
    assert [len(l) for l in lines] == [2, 0, 3, 4, 1]
    assert nxt == 10 and lines[2][0] == "w2"


@pytest.mark.parametrize("group", ["homophonic", "verbose", "nomenclator", "slotted"])
def test_plant_draw_roundtrip(group):
    rng = np.random.default_rng(408)
    pages = _pages(rng)
    words = _words(rng, 3000)
    inv = ["o", "y", "a", "d", "C", "l", "k", "r", "t", "q", "S", "s", "p", "m", "K", "T", "f", "P", "g", "F", "x",
           "N", "j", "b", "v", "u", "z"]  # no e/E/i/I/n: no EVA collisions possible
    vocab = sorted(set(words))
    freqs = {a: 1 / len(ALPHA) for a in ALPHA}
    for d in range(6):
        draw = P.sample_params(group, np.random.default_rng([408, d]), inv, ALPHA, freqs, vocab)
        try:
            fam, key = P.make_key(draw, np.random.default_rng([408, d, 1]), inv, ALPHA, vocab)
        except P.CipherError:
            continue
        counts = P.skeleton_counts(pages)
        enc = P.encode_on_skeleton(fam, key, words, counts, np.random.default_rng([408, d, 2]), pilot_words=100)
        assert len(enc["eva"]) == len(counts)
        assert P.collision_share(enc["cipher"], enc["eva"]) == 0.0
        seen = [[P.eva_to_cipher_token(t) for t in l] for l in enc["eva"]]
        assert fam.decode(seen, key) == fam.recoverable(enc["plain"], key)
        out = P.fill_skeleton(pages, enc["eva"], "p")
        assert len(out) == len(pages)
        return
    pytest.fail("no valid draw")


def test_nulls_keep_skeleton():
    rng = np.random.default_rng(408)
    pages = _pages(rng)
    counts = P.skeleton_counts(pages)
    src = {t for p in pages for l in p.loci for t in l.tokens}
    for kind, fn in N.NULL_KINDS.items():
        out = fn(pages, np.random.default_rng(1))
        assert P.skeleton_counts(out) == counts, kind
        toks = [t for p in out for l in p.loci for t in l.tokens]
        if kind != "glyph_markov":
            assert set(toks) <= src
        else:
            assert all(t for t in toks)
    sh = N.line_shuffle(pages, np.random.default_rng(2))
    for a, b in zip(pages, sh):
        for la, lb in zip(a.loci, b.loci):
            assert sorted(la.tokens) == sorted(lb.tokens)


def test_markov_model_only_observed_bigrams():
    rng = np.random.default_rng(408)
    pages = _pages(rng)
    model = N.fit_glyph_markov(pages)
    seen = {(a, b) for p in pages for l in p.loci for t in l.tokens
            for a, b in zip(to_glyphs(t, "composite"), to_glyphs(t, "composite")[1:])}
    for _ in range(200):
        g = N.sample_markov_token(model, rng)
        assert all((a, b) in seen for a, b in zip(g, g[1:]))


def test_collision_free_inventory_roundtrips():
    inv = "o y a d C e l k r t q S E N s i p I m K T f P g n F x".split()
    assert P.reparse_failures(inv, 2)  # the full inventory does collide (e+e, i+n)
    cf, dropped = P.collision_free_inventory(inv)
    assert set(dropped) == {"e", "i"}
    assert P.reparse_failures(cf, 3) == []
    rng = np.random.default_rng(408)
    for _ in range(500):  # longer random strings too
        tok = "".join(cf[int(x)] for x in rng.integers(len(cf), size=int(rng.integers(1, 12))))
        assert P.eva_to_cipher_token(P.cipher_token_to_eva(tok)) == tok
