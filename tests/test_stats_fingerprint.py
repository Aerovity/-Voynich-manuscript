"""Tests for voynich.stats.fingerprint and voynich.stats.published (synthetic data only)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from voynich.stats import published as pb
from voynich.stats.fingerprint import COMPONENTS, fingerprint, fingerprint_distance
from voynich.types import Locus, Page


def _lines(seed=0, n_lines=2000, per_line=9):
    rng = np.random.default_rng(seed)
    syll = ["qo", "ke", "dy", "ch", "ol", "ai", "in", "ar", "sh", "ee"]
    return [["".join(syll[i] for i in rng.integers(0, 10, rng.integers(1, 4))) for _ in range(per_line)]
            for _ in range(n_lines)]


def test_fingerprint_components_and_determinism():
    L = _lines()
    a = fingerprint(L, shuffles=10)
    assert set(a) == set(COMPONENTS)
    assert a == fingerprint(L, shuffles=10)
    assert a["types_5k"] <= a["types_10k"] <= a["types_15k"]
    assert 0 <= a["hapax_15k"] <= 1 and 0 <= a["repeat3"] <= 1
    assert abs(a["order_share"]) < 0.02 and abs(a["edge_coupling"]) < 0.02


def test_fingerprint_short_text_gives_nan():
    fp = fingerprint(_lines(n_lines=100), shuffles=5)
    assert math.isnan(fp["types_15k"]) and math.isnan(fp["hapax_15k"])


def test_fingerprint_distance():
    t = {k: 1.0 for k in COMPONENTS}
    s = {k: 0.5 for k in COMPONENTS}
    assert fingerprint_distance(t, t, s)["distance"] == 0.0
    f = dict(t, h1=2.0)
    d = fingerprint_distance(f, t, s)
    assert d["z"]["h1"] == pytest.approx(2.0)
    assert d["distance"] == pytest.approx(math.sqrt(4 / len(COMPONENTS)))
    f["h2"] = float("nan")
    assert fingerprint_distance(f, t, s)["n"] == len(COMPONENTS) - 1


def _page(raws):
    loci = tuple(Locus(locus_id=f"f1r.{i}", locus_type=lt, unit_flag="@", tokens=(), seps=(), raw=r)
                 for i, (lt, r) in enumerate(raws))
    return Page(folio="f1r", quire="A", bifolio="A-1", section="H", currier="A", hand="1", loci=loci)


def test_published_cleaners():
    assert pb.vu_collapse("qokeedy") == "qokEdy"
    assert pb.vu_collapse("aiiin") == "aiN"
    pg = _page([("P0", "<f1r.1,@P0>  <%>dar<->shol.qo{ct}dy,ch[a:o]r.chey"),
                ("L0", "<f1r.2,@L0>  okal.dy"),
                ("P0", "<f1r.3,+P0>  dy.qo?.chol")])
    C = pb.corpus_c([pg])
    assert C == [["darSol", "qody", "Car", "Cey"]]           # <-> fuses, {..} deleted, first alternative
    B = pb.corpus_b_tokens([pg])
    assert B == [["darSol", "qody", "Car", "Cey"], ["dy", "Col"]]  # '?' token dropped, line kept
    A = pb.corpus_a([pg], min_valid=2)
    assert A[0]["seps"] == [".", ",", "."] and A[1]["tokens"][1] is None
