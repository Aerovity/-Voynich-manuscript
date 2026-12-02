"""Tests for voynich.units.scheme (W2-u). Synthetic pages only, built programmatically."""
import copy
import json
import random

import pytest

from voynich.glyphs import to_glyphs
from voynich.types import Locus, Page
from voynich.units.scheme import (
    SPACE, SPACE_UNCERTAIN, UnitScheme, _composite_groups, apply, fit, named_schemes, to_ints,
)

ALPH = ["q", "o", "k", "ch", "sh", "e", "ee", "d", "y", "a", "iin", "in", "l", "r", "t", "cth", "s"]


def _pages(seed=1, n_pages=4, n_lines=6):
    rng = random.Random(seed)
    pages = []
    for pi in range(n_pages):
        loci = []
        for li in range(n_lines):
            toks = tuple("".join(rng.choice(ALPH) for _ in range(rng.randint(1, 5)))
                         for _ in range(rng.randint(1, 8)))
            seps = tuple(rng.choice([".", ".", ",", "-"]) for _ in toks[1:])
            ltype = "P0" if li < n_lines - 1 else "L0"
            raw = ("<%>" if li == 0 else "") + ".".join(toks)
            loci.append(Locus(f"f{pi}r.{li + 1}", ltype, "@", toks, seps, raw))
        pages.append(Page(f"f{pi}r", "A", f"A-{pi}", "H", "A" if pi % 2 else "B", "1", tuple(loci)))
    return pages


GROUPINGS = ["none", "bpe:0", "bpe:8", "bpe:40", "slots", "mdl:10", "mdl:40"]


@pytest.mark.parametrize("view", ["atomic", "composite"])
@pytest.mark.parametrize("grouping", GROUPINGS)
def test_units_reconstruct_tokens(view, grouping):
    pages = _pages()
    sc = UnitScheme(view, grouping, "unit")
    uls = apply(sc, fit(sc, pages), pages)
    loci = [l for p in pages for l in p.loci]
    assert len(uls) == len(loci)
    for ul, l in zip(uls, loci):
        words, cur = [], []
        for u in ul.units:
            if u == SPACE:
                words.append(cur)
                cur = []
            else:
                cur.append(u)
        words.append(cur)
        assert ["".join(w) for w in words] == ["".join(to_glyphs(t, view)) for t in l.tokens]


@pytest.mark.parametrize("grouping", GROUPINGS)
@pytest.mark.parametrize("spaces", ["drop", "drop_uncertain", "mark"])
def test_line_concatenation_other_space_modes(grouping, spaces):
    pages = _pages(seed=3)
    sc = UnitScheme("composite", grouping, spaces)
    uls = apply(sc, fit(sc, pages), pages)
    for ul, l in zip(uls, [l for p in pages for l in p.loci]):
        got = "".join(u for u in ul.units if u not in (SPACE, SPACE_UNCERTAIN))
        assert got == "".join("".join(to_glyphs(t, "composite")) for t in l.tokens)
        if spaces == "drop":
            assert SPACE not in ul.units


def test_space_modes_symbols():
    pages = _pages(seed=5)[:1]
    loci = pages[0].loci
    n_comma = sum(s == "," for x in loci for s in x.seps)
    n_all = sum(len(x.seps) for x in loci)

    def count(spaces, sym):
        sc = UnitScheme("atomic", "none", spaces)
        return sum(u == sym for ul in apply(sc, fit(sc, pages), pages) for u in ul.units)

    assert count("unit", SPACE) == n_all
    assert count("drop_uncertain", SPACE) == n_all - n_comma
    assert count("mark", SPACE_UNCERTAIN) == n_comma
    assert count("drop", SPACE) == 0


@pytest.mark.parametrize("view", ["atomic", "composite"])
@pytest.mark.parametrize("spaces", ["unit", "drop"])
def test_bpe_zero_equals_none(view, spaces):
    pages = _pages(seed=7)
    a = UnitScheme(view, "bpe:0", spaces)
    b = UnitScheme(view, "none", spaces)
    assert [u.units for u in apply(a, fit(a, pages), pages)] == [u.units for u in apply(b, fit(b, pages), pages)]


@pytest.mark.parametrize("sc", [UnitScheme("composite", g, "unit") for g in GROUPINGS]
                         + [UnitScheme("atomic", "mdl:20", "drop", "line_initial", "reverse_lines")])
def test_determinism_and_purity(sc):
    pages = _pages(seed=11)
    st1, st2 = fit(sc, pages), fit(sc, pages)
    assert json.dumps(st1, sort_keys=True) == json.dumps(st2, sort_keys=True)
    frozen = copy.deepcopy(st1)
    r1 = apply(sc, st1, pages)
    assert st1 == frozen                      # apply does not mutate state
    apply(sc, st1, _pages(seed=12))           # applying elsewhere does not change later results
    assert apply(sc, st1, pages) == r1
    st_rt = json.loads(json.dumps(st1))       # state is JSON-serialisable and round-trips
    assert apply(sc, st_rt, pages) == r1


def test_scheme_json_roundtrip_and_ids():
    grid = named_schemes()
    assert 40 <= len(grid) <= 60
    ids = [s.scheme_id for s in grid]
    assert len(set(ids)) == len(ids)
    for s in grid:
        s2 = UnitScheme.from_json(s.to_json())
        assert s2 == s and s2.scheme_id == s.scheme_id
    assert UnitScheme("composite", "bpe:32", "unit", scope=("kinds:paragraph",)).scheme_id == \
        "composite__bpe32__unit__none__as_written__kinds-paragraph"
    assert UnitScheme(scope=("currier:A", "kinds:paragraph")) == UnitScheme(scope=("kinds:paragraph", "currier:A"))


def test_state_rejects_other_scheme():
    pages = _pages()
    a, b = UnitScheme(grouping="bpe:8"), UnitScheme(grouping="bpe:9")
    with pytest.raises(ValueError):
        apply(b, fit(a, pages), pages)


def test_scope_filters():
    pages = _pages()
    a = UnitScheme(scope=("currier:A",))
    assert all(u.currier == "A" for u in apply(a, fit(a, pages), pages))
    para = UnitScheme(scope=("kinds:paragraph",))
    ul = apply(para, fit(para, pages), pages)
    assert ul and all(u.kind == "paragraph" for u in ul)


def test_nulls_and_order():
    pages = _pages(seed=2)
    base = UnitScheme("composite", "none", "unit")
    b = apply(base, fit(base, pages), pages)
    li = UnitScheme("composite", "none", "unit", "line_initial")
    for x, y in zip(b, apply(li, fit(li, pages), pages)):
        rest = list(x.units[1:])
        if rest and rest[0] == SPACE:   # first token was one glyph: token and its space vanish
            rest = rest[1:]
        assert rest == list(y.units)
    pi = UnitScheme("composite", "none", "unit", "para_initial")
    nd = sum(len(x.units) - len(y.units) for x, y in zip(b, apply(pi, fit(pi, pages), pages)))
    assert nd >= len(pages)
    un = UnitScheme("composite", "none", "unit", "units:y+o")
    assert all(u not in ("y", "o") for ul in apply(un, fit(un, pages), pages) for u in ul.units)
    rl = UnitScheme("composite", "none", "unit", order="reverse_lines")
    assert [x.units[::-1] for x in b] == [y.units for y in apply(rl, fit(rl, pages), pages)]
    rt = UnitScheme("composite", "none", "unit", order="reverse_tokens")
    got = apply(rt, fit(rt, pages), pages)
    assert all(sorted(x.units) == sorted(y.units) for x, y in zip(b, got))


def test_to_ints():
    pages = _pages()
    sc = UnitScheme("composite", "bpe:8", "unit")
    uls = apply(sc, fit(sc, pages), pages)
    ints, vocab = to_ints(uls)
    assert [[vocab[i] for i in row] for row in ints] == [list(u.units) for u in uls]
    assert len(set(vocab)) == len(vocab)


def test_composite_groups_match_glyphs():
    rng = random.Random(4)
    for _ in range(300):
        tok = "".join(rng.choice(ALPH + ["i", "c", "h"]) for _ in range(rng.randint(1, 7)))
        g = _composite_groups(to_glyphs(tok, "atomic"))
        assert len(g) == len(to_glyphs(tok, "composite")) and "".join(g) == tok


# ---- A3-prep additions: nulls="line_edges" and rare-unit pooling (min_count) -----------------------


def test_existing_scheme_ids_and_json_unchanged():
    sc = UnitScheme("composite", "bpe:16", "drop", "none", "as_written", ("kinds:paragraph",))
    assert sc.scheme_id == "composite__bpe16__drop__none__as_written__kinds-paragraph"
    assert "min_count" not in sc.to_dict()
    assert UnitScheme.from_json(sc.to_json()) == sc
    for s in named_schemes():
        assert "__min" not in s.scheme_id and "min_count" not in s.to_json()


def test_line_edges_drops_first_and_last_token():
    pages = _pages(seed=3, n_lines=10)
    sc = UnitScheme("composite", "none", "unit", "line_edges")
    out = apply(sc, fit(sc, pages), pages)
    by_id = {ul.locus_id: ul for ul in out}
    for p in pages:
        for l in p.loci:
            if len(l.tokens) < 3:
                assert l.locus_id not in by_id
                continue
            inner = l.tokens[1:-1]
            exp = []
            for i, t in enumerate(inner):
                if i:
                    exp.append(SPACE)
                exp.extend(to_glyphs(t, "composite"))
            assert list(by_id[l.locus_id].units) == exp
            assert by_id[l.locus_id].n_tokens == len(inner)


def test_line_edges_keeps_inner_separators():
    toks = ("qo", "ke", "dy", "ar", "ol")
    seps = (".", ",", ".", ",")
    pages = [Page("f1r", "A", "A-1", "H", "A", "1", (Locus("f1r.1", "P0", "@", toks, seps, "x"),))]
    sc = UnitScheme("composite", "none", "drop_uncertain", "line_edges")
    (ul,) = apply(sc, fit(sc, pages), pages)
    # inner tokens ke , dy . ar  ->  "ke" and "dy" joined, then a space before "ar"
    assert "".join(ul.units) == "kedy" + SPACE + "ar"


@pytest.mark.parametrize("grouping", ["none", "bpe:8", "slots"])
def test_min_count_pools_rare_and_unseen_units(grouping):
    from collections import Counter
    from voynich.units.scheme import OTHER
    train, test = _pages(seed=5, n_pages=4), _pages(seed=6, n_pages=2)
    base = UnitScheme("composite", grouping, "unit")
    pooled = UnitScheme("composite", grouping, "unit", min_count=5)
    assert pooled.scheme_id == base.scheme_id + "__min5"
    st0, st = fit(base, train), fit(pooled, train)
    c = Counter(u for ul in apply(base, st0, train) for u in ul.units)
    for pages in (train, test):
        a0, a1 = apply(base, st0, pages), apply(pooled, st, pages)
        assert [ul.locus_id for ul in a0] == [ul.locus_id for ul in a1]
        for u0, u1 in zip(a0, a1):
            assert len(u0.units) == len(u1.units)
            for x, y in zip(u0.units, u1.units):
                assert y == (x if c.get(x, 0) >= 5 else OTHER)
    assert UnitScheme.from_json(pooled.to_json()) == pooled
    json.dumps(st)


def test_min_count_zero_is_identity():
    pages = _pages(seed=7)
    a = UnitScheme("composite", "bpe:8", "drop")
    b = UnitScheme("composite", "bpe:8", "drop", min_count=0)
    assert a == b and a.scheme_id == b.scheme_id
    assert apply(a, fit(a, pages), pages) == apply(b, fit(b, pages), pages)
