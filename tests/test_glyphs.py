"""W1-g: glyph views on hand-made tokens (prereg/TOKENISATION.yaml glyph_views)."""

from __future__ import annotations

import pytest

from voynich.glyphs import (LINE_END, SEP_BREAK, SEP_CERTAIN, SEP_UNCERTAIN, glyph_stream,
                            to_glyphs)
from voynich.types import Locus, Page


def test_atomic():
    assert to_glyphs("qokeedy") == list("qokeedy")
    assert to_glyphs("a{ck}h@221;o") == ["a", "{ck}", "h", "@221;", "o"]
    assert to_glyphs("?a'") == ["?", "a", "'"]
    assert to_glyphs("") == []


@pytest.mark.parametrize("tok,want", [
    ("iiin", ["i", "N"]),
    ("iin", ["N"]),
    ("ain", ["a", "I"]),
    ("cth", ["T"]), ("ckh", ["K"]), ("cph", ["P"]), ("cfh", ["F"]),
    ("chedy", ["C", "e", "d", "y"]),
    ("shee", ["S", "E"]),
    ("eee", ["E", "e"]),
    ("eeee", ["E", "E"]),
    ("qocthey", ["q", "o", "T", "e", "y"]),
    ("cheeiin", ["C", "E", "N"]),
    ("ch{ck}h", ["C", "{ck}", "h"]),       # a ligature is never part of a replacement
    ("c@221;h", ["c", "@221;", "h"]),
    ("ckhh", ["K", "h"]),
])
def test_composite(tok, want):
    assert to_glyphs(tok, "composite") == want


def test_bad_view():
    with pytest.raises(ValueError):
        to_glyphs("a", "bogus")


def _page():
    l1 = Locus("f1r.1", "P0", "@", ("chol", "dain", "ok", "y"), (".", ",", "-"), "")
    l2 = Locus("f1r.2", "L0", "@", ("otey",), (), "")
    return Page("f1r", "A", "A-1", "H", "A", "1", (l1, l2))


def test_glyph_stream():
    g = list(glyph_stream([_page()], "composite"))
    assert g == ["C", "o", "l", SEP_CERTAIN, "d", "a", "I", SEP_UNCERTAIN, "o", "k", SEP_BREAK,
                 "y", LINE_END, "o", "t", "e", "y", LINE_END]
    g2 = list(glyph_stream([_page()], "atomic", kinds=["paragraph"], line_end=False,
                           merge_breaks=True))
    assert g2 == list("chol") + ["."] + list("dain") + [","] + list("ok") + ["."] + ["y"]
    g3 = list(glyph_stream([_page()], "atomic", separators=False, line_end=False))
    assert "".join(g3) == "choldainokyotey"
