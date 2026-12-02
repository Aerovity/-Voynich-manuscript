"""Tests for voynich.ivtff.parser (W1-a)."""

from __future__ import annotations

from collections import Counter

import pytest

from voynich.ivtff.parser import (
    IvtffError,
    lex_text,
    locus_kind,
    parse_ivtff,
    parse_ivtff_text,
    serialise_elements,
    serialise_locus,
)
from voynich.paths import RAW_DIR

ZL = RAW_DIR / "ZL3b-n.txt"
IVTFF_FILES = ["ZL3b-n.txt", "IT2a-n.txt", "RF1b-e.txt"]

F1R = """#=IVTFF Eva- 2.0 M 5
# a file comment
<f1r>      <! $Q=A $P=A $F=a $B=1 $I=T $L=A $H=1 $C=1 $X=V>
# page comment
<f1r.1,@P0>       <%>fachys.ykal.ar.ataiin.shol.shory.[cth:oto]res.y.kor.sholdy<!@254;>
<f1r.2,+P0>       sory.ckhar.or,y.kair.chtaiin.shar.ase.cthar.cthar,dan
<f1r.6,=Pt>       ydaraishy<$>
<f1r.7,*P0>       <%><!@252;>odar.{c'y}.shol...
"""


def _need(name: str):
    p = RAW_DIR / name
    if not p.is_file():
        pytest.skip(f"raw file {name} not present (data/raw is not committed)")
    return p


# --- hand-made ------------------------------------------------------------------------------
def test_f1r_sample_structure():
    f = parse_ivtff_text(F1R)
    assert f.header.alphabet == "Eva-" and f.header.version == "2.0" and f.header.origin == "M"
    assert f.header.extra == " 5"
    assert f.comments == [(2, "# a file comment")]
    assert len(f.pages) == 1
    pg = f.pages[0]
    assert pg.folio == "f1r"
    assert pg.variables == dict(Q="A", P="A", F="a", B="1", I="T", L="A", H="1", C="1", X="V")
    assert pg.comments == [(4, "# page comment")]
    ids = [(lc.locus_id, lc.number, lc.unit_flag, lc.locus_type, lc.line_no) for lc in pg.loci]
    assert ids == [("f1r.1", 1, "@", "P0", 5), ("f1r.2", 2, "+", "P0", 6),
                   ("f1r.6", 6, "=", "Pt", 7), ("f1r.7", 7, "*", "P0", 8)]
    l1 = pg.loci[0]
    kinds = [e.kind for e in l1.elements]
    assert kinds[0] == "WS" and kinds[1] == "PARA_START" and kinds[-1] == "COMMENT"
    alt = [e for e in l1.elements if e.kind == "ALT"][0]
    assert [serialise_elements(o) for o in alt.options] == ["cth", "oto"]
    assert l1.elements[-1].value == "@254;"  # rare code inside a comment stays a comment
    assert sum(e.kind == "USPACE" for e in pg.loci[1].elements) == 2
    assert pg.loci[2].elements[-1].kind == "PARA_END"
    lig = [e for e in pg.loci[3].elements if e.kind == "LIGATURE"][0]
    assert serialise_elements(lig.options[0]) == "c'y"
    # "..." = three certain spaces in a row: lexed, not dropped
    assert [e.kind for e in pg.loci[3].elements[-3:]] == ["SPACE"] * 3
    assert f.warnings == []
    for lc in pg.loci:
        assert serialise_locus(lc) == lc.raw


def test_lexer_constructs():
    w: list[str] = []
    s = "qo[a:o:?]k{c@132;h}<->d<~>y???.?a,b<!x/y>@200;<@H=2>"
    el = lex_text(s, w)
    assert w == []
    assert serialise_elements(el) == s
    kinds = Counter(e.kind for e in el)
    assert kinds["ALT"] == 1 and kinds["LIGATURE"] == 1 and kinds["BREAK"] == 2
    assert kinds["UNREADABLE_RUN"] == 1 and kinds["UNREADABLE"] == 1 and kinds["RARE"] == 1
    assert kinds["TAG"] == 1 and kinds["COMMENT"] == 1
    alt = [e for e in el if e.kind == "ALT"][0]
    assert len(alt.options) == 3
    assert lex_text("[?:]")[0].options[1] == ()  # empty alternative (occurs in ZL3b)


@pytest.mark.parametrize("bad", ["a|b", "a]b", "a<#>b", "[ab", "{ab", "a;b", "@12;x", "a:b"])
def test_unknown_constructs_are_reported_not_dropped(bad):
    w: list[str] = []
    el = lex_text(bad, w)
    assert serialise_elements(el) == bad
    if bad != "a|b":  # '|' is not special in IVTFF 2.0: it lexes as a glyph
        assert w, bad
        assert any(e.kind == "UNKNOWN" for e in el)


def test_strict_raises_and_bad_lines_warn():
    txt = "#=IVTFF Eva- 2.0 M 5\n<f1r>  <! $Q=A>\n<f1r.1,@P0>  a]b\nxyz\n<f2r.1,@Q9> a\n"
    f = parse_ivtff_text(txt)
    assert len(f.warnings) >= 4  # stray ']', bad first char, page mismatch, unknown type
    with pytest.raises(IvtffError):
        parse_ivtff_text(txt, strict=True)
    with pytest.raises(IvtffError):
        parse_ivtff_text("<1r.1>fa19s.9,hae\n")


def test_continuation_and_interlinear_and_tags():
    txt = (
        "#=IVTFF Eva- 2.0 M 5\n"
        "<f115r>  <! $Q=T $H=@>\n"
        "<f115r.1,@P0;H>  <%><@H=2>qokedy.dal /\n"
        "/ chedy<$>\n"
        "<f115r.1,@P0;C>  qokedy.dar.chedy\n"
        "<f115r.2,+P0;H>  <@H=3>ol.or\n"
    )
    f = parse_ivtff_text(txt)
    assert f.warnings == []
    assert f.transcribers == ("C", "H")
    lc = f.pages[0].loci
    assert lc[0].raw == "<f115r.1,@P0;H>  <%><@H=2>qokedy.dal /\n/ chedy<$>"
    assert any(e.kind == "CONT" for e in lc[0].elements)
    assert all(serialise_locus(x) == x.raw for x in lc)
    assert dict(lc[0].tags)["H"] == "2" and dict(lc[2].tags)["H"] == "3"
    assert dict(lc[1].tags)["H"] == "2"  # tag stays set for following lines


def test_alternative_locus_ids():
    f = parse_ivtff_text("#=IVTFF Eva- 2.0 D 5\n<AA001>  daiin\n<AA002;Z> chol\n<AB001> sho\n")
    assert [p.folio for p in f.pages] == ["AA", "AB"]
    assert f.pages[0].loci[1].transcriber == "Z"
    assert all(serialise_locus(x) == x.raw for x in f.loci())


def test_locus_kind():
    for t in ["P0", "P1", "Pb", "Pc", "Pr", "Pt"]:
        assert locus_kind(t) == "paragraph"
    for t in ["L0", "La", "Lc", "Lf", "Ln", "Lp", "Ls", "Lt", "Lx", "Lz"]:
        assert locus_kind(t) == "label"
    assert locus_kind("Ca") == locus_kind("Cc") == "circular"
    assert locus_kind("Ri") == locus_kind("Ro") == "radial"
    assert locus_kind("Xy") == locus_kind("") == "other"


# --- real files -----------------------------------------------------------------------------
@pytest.mark.parametrize("name", IVTFF_FILES)
def test_every_line_parses_cleanly_and_round_trips(name):
    p = _need(name)
    f = parse_ivtff(p)
    assert f.warnings == []
    unknown = [lc.locus_id for lc in f.loci() for e in lc.elements if e.kind == "UNKNOWN"]
    assert unknown == []
    # every non-comment line accounted for: page headers + locus lines
    lines = p.read_text(encoding="utf-8").split("\n")[1:]
    data_lines = [ln for ln in lines if ln and not ln.startswith("#")]
    n_comment = sum(1 for ln in lines if ln.startswith("#"))
    assert len(data_lines) == len(f.pages) + len(f.loci())
    assert n_comment == len(f.comments) + sum(len(pg.comments) for pg in f.pages)
    # byte-for-byte round trip of every locus line, in order
    rebuilt = [serialise_locus(lc) for lc in f.loci()]
    original = [ln for ln in data_lines if "." in ln.split(">", 1)[0]]  # locus, not page header
    assert rebuilt == original


def test_voyn101_is_not_ivtff():
    p = _need("voyn_101.txt")
    with pytest.raises(IvtffError):
        parse_ivtff(p)


def test_zl3b_counts():
    f = parse_ivtff(_need("ZL3b-n.txt"))
    assert f.header.alphabet == "Eva-" and f.header.version == "2.0"
    assert len(f.pages) == 227
    assert len(f.loci()) == 5385
    var_counts = Counter(k for pg in f.pages for k in pg.variables)
    # the W0 scout counted 228 for Q/P/I (it included the commented-out header of f101r2)
    assert dict(var_counts) == {"Q": 227, "P": 227, "I": 227, "B": 227, "H": 227, "F": 226,
                                "L": 197, "C": 160, "X": 24}
    assert [pg.folio for pg in f.pages if "F" not in pg.variables] == ["fRos"]
    assert f.transcribers == ()
    h = Counter(pg.variables["H"] for pg in f.pages)
    assert h["@"] == 1  # f115r: hand set by <@H=2>/<@H=3> text tags
