"""Tests for voynich.ivtff.tokenise (W1-a)."""

from __future__ import annotations

import dataclasses
from collections import defaultdict

import pytest

from voynich.ivtff.parser import parse_ivtff, parse_ivtff_text
from voynich.ivtff.tokenise import TokeniseConfig, TokeniseStats, to_pages
from voynich.paths import RAW_DIR
from voynich.types import Page

HEAD = "#=IVTFF Eva- 2.0 M 5\n<f1r>  <! $Q=A $P=A $F=a $B=1 $I=T $L=A $H=1 $C=1>\n"


def _toks(line: str, **cfg):
    f = parse_ivtff_text(HEAD + "<f1r.1,@P0>  " + line + "\n")
    assert f.warnings == []
    loci = to_pages(f, TokeniseConfig(**cfg))[0].loci
    return [(lc.tokens, lc.seps) for lc in loci]


def test_default_is_literal():
    assert _toks("<%>or,y.{ck}ar.@254;a.d?n.[cth:oto]res<!c>.x<$>") == [(
        ("or", "y", "{ck}ar", "@254;a", "d?n", "cthres", "x"),
        (",", ".", ".", ".", ".", "."),
    )]


def test_uncertain_space_options():
    line = "or,y.dal,dy"
    assert _toks(line) == [(("or", "y", "dal", "dy"), (",", ".", ","))]
    assert _toks(line, uncertain_space="join") == [(("ory", "daldy"), (".",))]
    assert _toks(line, uncertain_space="marker") == [(("or,y", "dal,dy"), (".",))]


def test_alternative_options():
    line = "a.ok[a:o:e]in.b.[?:]d"
    assert _toks(line, alternative="first")[0][0] == ("a", "okain", "b", "?d")
    assert _toks(line, alternative="second")[0][0] == ("a", "okoin", "b", "d")
    assert _toks(line, alternative="drop_token") == [(("a", "b"), (".",))]
    assert _toks(line, alternative="keep")[0][0] == ("a", "ok[a:o:e]in", "b", "[?:]d")


def test_ligature_rare_unreadable_options():
    line = "{ck}ey.{c@132;h}.@221;ar.d?n.???"
    assert _toks(line, ligature="strip")[0][0] == ("ckey", "c@132;h", "@221;ar", "d?n", "???")
    assert _toks(line, ligature="strip", rare_glyph="placeholder")[0][0][1:3] == ("c*h", "*ar")
    assert _toks(line, ligature="strip", rare_glyph="char")[0][0][2] == "\xddar"
    assert _toks(line, rare_glyph="drop_token") == [(("{ck}ey", "d?n", "???"), (".", "."))]
    assert _toks(line, unreadable="drop_token") == [(("{ck}ey", "{c@132;h}", "@221;ar"),
                                                     (".", "."))]


def test_drop_keeps_separator_alignment():
    # dropping the middle token removes the separator that follows it
    assert _toks("a,b?.c", unreadable="drop_token") == [(("a", "c"), (",",))]
    assert _toks("a.b,c?", unreadable="drop_token") == [(("a", "b"), (".",))]
    assert _toks("?a,b.c", unreadable="drop_token") == [(("b", "c"), (".",))]


def test_break_options():
    line = "ol<->okes.ar<~>ykeed"
    assert _toks(line) == [(("ol", "okes", "ar", "ykeed"), (".", ".", "."))]
    assert _toks(line, break_sep="raw") == [(("ol", "okes", "ar", "ykeed"), ("-", ".", "~"))]
    assert _toks(line, breaks="ignore") == [(("olokes", "arykeed"), (".",))]
    split = _toks(line, breaks="line_break")
    assert split == [(("ol",), ()), (("okes", "ar"), (".",)), (("ykeed",), ())]


def test_kind_filters_and_page_fields():
    txt = HEAD + ("<f1r.1,@P0>  a.b\n<f1r.2,@Lf>  c\n<f1r.3,@Cc>  d\n<f1r.4,@Ri>  e\n"
                  "<f1r.5,!Lf>  z\n")
    f = parse_ivtff_text(txt)
    pg = to_pages(f)[0]
    assert isinstance(pg, Page)
    assert (pg.folio, pg.quire, pg.bifolio, pg.section, pg.currier, pg.hand) == (
        "f1r", "A", "A-1", "T", "A", "1")
    assert [lc.locus_id for lc in pg.loci] == ["f1r.1", "f1r.2", "f1r.3", "f1r.4", "f1r.5"]
    assert [lc.locus_id for lc in to_pages(f, TokeniseConfig(kinds={"label"}))[0].loci] == [
        "f1r.2", "f1r.5"]
    cfg = TokeniseConfig(kinds={"label"}, include_nonexistent=False)
    assert [lc.locus_id for lc in to_pages(f, cfg)[0].loci] == ["f1r.2"]
    cfg = TokeniseConfig(locus_types={"P0", "Ri"})
    assert [lc.locus_id for lc in to_pages(f, cfg)[0].loci] == ["f1r.1", "f1r.4"]
    assert to_pages(f, TokeniseConfig(kinds={"other"}, drop_empty_pages=True)) == []
    assert pg.loci[0].raw == "<f1r.1,@P0>  a.b"


def test_interlinear_selection():
    txt = ("#=IVTFF Eva- 2.0 M 5\n<f1r>  <! $Q=A $B=1>\n"
           "<f1r.1,@P0;H>  daiin.chol\n<f1r.1,@P0;C>  daiin,chor\n")
    f = parse_ivtff_text(txt)
    with pytest.raises(ValueError):
        to_pages(f)
    assert to_pages(f, TokeniseConfig(transcriber="C"))[0].loci[0].tokens == ("daiin", "chor")


def test_config_is_frozen_and_validated():
    cfg = TokeniseConfig()
    with pytest.raises(dataclasses.FrozenInstanceError):
        cfg.uncertain_space = "join"  # type: ignore[misc]
    with pytest.raises(ValueError):
        TokeniseConfig(uncertain_space="maybe")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        TokeniseConfig(kinds=frozenset({"paragraphs"}))


def test_zl3b_tokens_and_bifolios():
    p = RAW_DIR / "ZL3b-n.txt"
    if not p.is_file():
        pytest.skip("ZL3b not present")
    f = parse_ivtff(p)
    st = TokeniseStats()
    pages = to_pages(f, TokeniseConfig(), st)
    assert len(pages) == 227 and st.empty_tokens == 0 and st.tokens_dropped == {}
    for pg in pages:
        for lc in pg.loci:
            assert len(lc.seps) == max(len(lc.tokens) - 1, 0)
            assert set(lc.seps) <= {".", ","}
    bif = defaultdict(set)
    for pg in pages:
        bif[pg.bifolio].add(pg.folio)
    assert len(bif) == 52
    assert bif["A-1"] == {"f1r", "f1v", "f8r", "f8v"}
    assert bif["T-6"] == {"f108r", "f108v", "f111r", "f111v"}
    # a bifolio never mixes quires, and each folio number belongs to exactly one bifolio
    num = lambda s: s[1:].rstrip("0123456789").rstrip("rv")  # noqa: E731
    owner: dict[str, str] = {}
    for b, folios in bif.items():
        for fo in folios:
            if fo == "fRos":
                continue
            assert owner.setdefault(num(fo), b) == b
