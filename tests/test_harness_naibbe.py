"""Fast tests for voynich.harness.naibbe (synthetic plaintext built programmatically)."""

from __future__ import annotations

import importlib.util
import os
import random

import pytest

from voynich.glyphs import to_glyphs
from voynich.harness import naibbe as N


def _synthetic_lines(seed: int, n: int = 30) -> list[str]:
    r = random.Random(seed)
    return ["".join(r.choice(N.ALPHABET) for _ in range(r.randint(1, 60))) for _ in range(n)]


def test_tables_complete():
    g = N.load_glyph_map()
    assert len(g) == 6 * 3 * 23
    assert all(f"{s}_{t}_{l}" in g for s in N.STATES for t in N.TABLES for l in N.ALPHABET)


def test_clean_text_merges():
    assert N.clean_text("Jewk, 12 x!") == "ieuucx"
    assert set(N.clean_text("".join(chr(c) for c in range(97, 123)))) <= set(N.ALPHABET)


def test_roundtrip_v2_exact_and_unique():
    c = N.NaibbeCipher()
    rd = c.readings()
    assert all(len(v) == 1 for v in rd.values())
    rng = random.Random(408)
    for line in _synthetic_lines(1):
        recs = c.encrypt_line(line, rng)
        assert "".join(r["plain"] for r in recs) == line
        assert all(rd[r["token"]] == {r["plain"]} for r in recs)
        assert all(len(r["tables"]) == len(r["plain"]) for r in recs)


def test_composite_reparse_injective():
    c = N.NaibbeCipher()
    keys = {tuple(to_glyphs(t, "composite")) for t in c.readings()}
    assert len(keys) == len(c.readings())


def test_deterministic_given_seed():
    c1, c2 = N.NaibbeCipher(), N.NaibbeCipher()
    lines = _synthetic_lines(2, 5)
    a = [c1.encrypt_line(l, random.Random(5)) for l in lines]
    b = [c2.encrypt_line(l, random.Random(5)) for l in lines]
    assert a == b


def test_respacing_rate():
    c = N.NaibbeCipher()
    ng = c.respace("a" * 20000, random.Random(3))
    p_uni = sum(len(x) == 1 for x in ng) / len(ng)
    # one draw per output token, so the unigram share of tokens is 17/36
    assert abs(p_uni - 17 / 36) < 0.02


@pytest.mark.skipif(importlib.util.find_spec("pandas") is None, reason="vendored code needs pandas")
def test_matches_vendored_v2_on_synthetic():
    cwd = os.getcwd()
    os.chdir(N.VENDOR_DIR)
    try:
        spec = importlib.util.spec_from_file_location("vendor_naibbe_v2_t", N.VENDOR_DIR / "naibbe_v2.py")
        v = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(v)
    finally:
        os.chdir(cwd)
    lines = _synthetic_lines(4, 20)
    random.seed(77)
    vend = [v.encrypt_naibbe(l, v.naibbe_tables, v.placeholder_to_glyph, use_78=True) for l in lines]
    c, rng = N.NaibbeCipher(), random.Random(77)
    ours = [[r["token"] for r in c.encrypt_line(l, rng)] for l in lines]
    assert ours == vend
