"""W1-e: cipher-family library. Plaintext is synthetic (seeded pseudo-language); no real text, no manuscript."""

from __future__ import annotations

import json

import numpy as np
import pytest

from voynich.ciphers import REGISTRY, CipherError, Key, get_family, glyphset, miscopy
from voynich.ciphers.base import kraft_repair, random_prefix_code
from voynich.ciphers.nomenclator import word_accuracy
from voynich.ciphers.synth import letter_freqs, make_lexicon, synthetic_text, vocab_by_freq

MULTI = ["ab", "ac", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "m", "n", "o", "p", "r", "s", "t", "u"]
SMALL = list("ABCDEFGHJK")


def corpus(seed: int = 408, n_lines: int = 12):
    rng = np.random.default_rng(seed)
    lex = make_lexicon(rng, n_words=200)
    return lex, synthetic_text(rng, n_lines=n_lines, lexicon=lex)


LEX, TRAIN = corpus(408, 60)
VOCAB = vocab_by_freq(TRAIN)[:80]  # frequent words only -> test text contains unseen words
LEX_VOCAB = LEX[0]
FREQS = letter_freqs(TRAIN)
UNITS_OF = lambda n: [f"p{i // 3}" for i in range(n)]  # noqa: E731  three lines per "page"

# name -> (family, params). Decodable configurations.
EXACT: dict[str, tuple[str, dict]] = {
    "mono": ("mono", {}),
    "mono_u2_multi": ("mono", {"glyphs": MULTI, "unit_len": 2}),
    "homophonic": ("homophonic", {"glyphs": SMALL, "unit_len": 2, "n_homophones": 60, "n_nulls": 8,
                                  "null_rate": 0.1, "null_token_rate": 0.05, "letter_freqs": FREQS}),
    "homophonic_cycle": ("homophonic", {"homophone_choice": "cycle", "n_homophones": 28, "n_nulls": 2,
                                        "null_rate": 0.05}),
    "verbose_pattern": ("verbose", {"respace": "pattern", "group_pattern": [1, 2], "table_rule": "random"}),
    "verbose_symbols": ("verbose", {"respace": "symbols", "table_rule": "cycle", "n_tables": 2}),
    "verbose_glyphs": ("verbose", {"respace": "glyphs", "table_rule": "previous"}),
    "verbose_word": ("verbose", {"respace": "word", "glyphs": MULTI, "n_tables": 2}),
    "nomen_mono": ("nomenclator", {"vocab": VOCAB, "n_codewords": 40}),
    "nomen_verbose_marker": ("nomenclator", {"vocab": VOCAB, "letter_family": "verbose", "n_keys": 2,
                                             "switch": "marker", "switch_rate": 0.1}),
    "nomen_homo_line": ("nomenclator", {"vocab": VOCAB, "letter_family": "homophonic",
                                        "letter_params": {"n_nulls": 2, "null_rate": 0.05, "n_homophones": 27},
                                        "n_keys": 2, "switch": "line_cycle", "n_code_glyphs": 1}),
    "nomen_unit_hash": ("nomenclator", {"vocab": VOCAB, "n_keys": 3, "switch": "unit_hash", "glyphs": MULTI,
                                        "n_code_glyphs": 3, "letter_params": {"unit_len": 2}}),
    "codebook_escape": ("codebook", {"vocab": VOCAB}),
    "codebook_rank": ("codebook", {"vocab": VOCAB, "length_by_rank": True, "glyphs": MULTI}),
    "wordclass": ("wordclass", {"vocab": VOCAB, "n_classes": 6}),
    "wordclass_idx": ("wordclass", {"vocab": VOCAB, "n_classes": 3, "index_glyphs": list("0123")}),
    "reverse": ("transpose_reverse", {}),
    "columnar": ("transpose_columnar", {"n_cols": 6}),
    "route": ("transpose_route", {"n_cols": 5}),
    "route_spiral": ("transpose_route", {"n_cols": 4, "route": "spiral"}),
    "syllabic": ("syllabic", {}),
    "fract_cube": ("fractionation", {"dims": [3, 3, 3]}),
    "fract_bifid": ("fractionation", {"dims": [6, 6], "letters_per_token": 2, "mix": "bifid",
                                      "word_breaks": "space"}),
    "fract_slots": ("fractionation", {"dims": [3, 3, 3], "slot_glyphs": [list("ABCD"), list("EFGHIJ"), list("KLMN")],
                                      "mix": "bifid"}),
    "numeral_word": ("numeral", {"vocab": VOCAB}),
    "numeral_alpha_ze": ("numeral", {"vocab": VOCAB, "order": "alpha", "zero_empty": [True, False, True]}),
    "numeral_rank_shared": ("numeral", {"vocab": VOCAB, "order": "rank", "slot_split": "shared"}),
    "numeral_letter": ("numeral", {"target": "letter", "homophonic": True, "radices": [4, 5, 6]}),
}
LOSSY: dict[str, tuple[str, dict]] = {
    "verbose_drop": ("verbose", {"space_mode": "drop"}),
    "codebook_unk": ("codebook", {"vocab": VOCAB, "unseen": "unk"}),
    "wordclass_unk": ("wordclass", {"vocab": VOCAB, "unseen": "unk"}),
    "numeral_unk": ("numeral", {"vocab": VOCAB, "unseen": "unk"}),
    "sort": ("transpose_sort", {}),
    "abbrev": ("abbreviation", {"endings": ["us", "um", "is", "ent"]}),
    "abbrev_none": ("abbreviation", {"drop_vowels": "none", "endings": ["a", "e"]}),
}
ALL = {**EXACT, **LOSSY}
SEEDS = range(8)


def text(seed: int):
    rng = np.random.default_rng(1000 + seed)
    return synthetic_text(rng, n_lines=9, lexicon=LEX)


def run(name: str, seed: int):
    fam_name, params = ALL[name]
    fam = get_family(fam_name)
    rng = np.random.default_rng(seed)
    key = fam.random_key(rng, **params)
    pt = text(seed)
    units = UNITS_OF(len(pt))
    ct = fam.encode(pt, key, rng, units=units)
    return fam, key, pt, ct, units


@pytest.mark.parametrize("name", sorted(EXACT))
def test_roundtrip_exact(name):
    for seed in SEEDS:
        fam, key, pt, ct, units = run(name, seed)
        assert fam.decodable(key) and not fam.lossy(key)
        assert fam.decode(ct, key, units=units) == pt, (name, seed)


@pytest.mark.parametrize("name", sorted(LOSSY))
def test_lossy_returns_recoverable(name):
    for seed in SEEDS:
        fam, key, pt, ct, units = run(name, seed)
        assert fam.lossy(key)
        assert fam.decode(ct, key, units=units) == fam.recoverable(pt, key), (name, seed)


def test_flags():
    assert not REGISTRY["transpose_sort"].DECODABLE and REGISTRY["transpose_sort"].LOSSY
    assert not REGISTRY["abbreviation"].DECODABLE and REGISTRY["abbreviation"].LOSSY
    for name in ("mono", "homophonic", "verbose", "nomenclator", "codebook", "wordclass", "transpose_reverse",
                 "transpose_columnar", "transpose_route", "syllabic", "fractionation", "numeral",
                 "keyswitch", "positional"):
        assert REGISTRY[name].DECODABLE
    for fam in REGISTRY.values():
        assert fam.KEY_BITS_FORMULA and fam.SHAPING and fam.RECOVERABLE


@pytest.mark.parametrize("name", sorted(ALL))
def test_key_json_roundtrip_and_cipher_alphabet(name):
    fam, key, pt, ct, units = run(name, 3)
    k2 = Key.from_json(key.to_json())
    assert k2 == key and k2.to_json() == key.to_json()
    json.loads(key.to_json())
    assert fam.decode(ct, k2, units=units) == fam.decode(ct, key, units=units)
    gs = glyphset(fam.glyphs(key))
    for line in ct:
        for t in line:
            assert t and gs.parse(t, strict=True)
    assert fam.key_bits(key) > 0
    n = fam.n_free_params(**ALL[name][1])
    assert isinstance(n, int) and n > 0


@pytest.mark.parametrize("name", sorted(ALL))
def test_determinism(name):
    a = run(name, 5)
    b = run(name, 5)
    assert a[1] == b[1] and a[3] == b[3]
    c = run(name, 6)
    assert c[1] != a[1]


@pytest.mark.parametrize("name", sorted(ALL))
def test_decode_survives_miscopy(name):
    fam, key, pt, ct, units = run(name, 2)
    noisy = miscopy(ct, 0.5, np.random.default_rng(9), glyphs=fam.glyphs(key))
    dec = fam.decode(noisy, key, units=units)
    assert len(dec) == len(pt)


def _bits(fam, **params):
    return fam.key_bits(fam.random_key(np.random.default_rng(0), **params))


def test_key_bits_monotone_in_table_size():
    def mono_inc(xs):
        return all(b > a for a, b in zip(xs, xs[1:]))

    h = get_family("homophonic")
    assert mono_inc([_bits(h, glyphs=SMALL, unit_len=2, n_homophones=n) for n in (26, 40, 60, 80)])
    assert mono_inc([_bits(get_family("mono"), glyphs=SMALL, unit_len=u) for u in (2, 3)])
    v = get_family("verbose")
    assert mono_inc([_bits(v, n_tables=t) for t in (1, 2, 3)])
    cb = get_family("codebook")
    assert mono_inc([_bits(cb, vocab=VOCAB[:n]) for n in (10, 40, 80)])
    nm = get_family("nomenclator")
    assert mono_inc([_bits(nm, vocab=VOCAB, n_codewords=n) for n in (10, 40, 80)])
    assert mono_inc([_bits(nm, vocab=VOCAB, n_keys=k) for k in (1, 2, 3)])
    wc = get_family("wordclass")
    assert mono_inc([_bits(wc, vocab=VOCAB[:n]) for n in (10, 40, 80)])
    fr = get_family("fractionation")
    assert mono_inc([_bits(fr, dims=d) for d in ([3, 3, 3], [4, 4, 4], [5, 5, 5])])
    nu = get_family("numeral")
    assert mono_inc([_bits(nu, vocab=VOCAB[:n]) for n in (10, 40, 80)])
    ks = get_family("keyswitch")
    assert mono_inc([_bits(ks, n_keys=k) for k in (1, 2, 4)])


@pytest.mark.parametrize("rate", [0.02, 0.1, 0.3, 0.7])
def test_miscopy_rate(rate):
    rng = np.random.default_rng(int(rate * 1000))
    fam = get_family("mono")
    key = fam.random_key(rng)
    pt = synthetic_text(rng, n_lines=600, lexicon=LEX)
    ct = fam.encode(pt, key, rng)
    noisy = miscopy(ct, rate, rng, glyphs=fam.glyphs(key))
    n = sum(len(l) for l in ct)
    changed = sum(a != b for la, lb in zip(ct, noisy) for a, b in zip(la, lb))
    assert [len(l) for l in noisy] == [len(l) for l in ct]
    sd = (rate * (1 - rate) / n) ** 0.5
    assert abs(changed / n - rate) < 4 * sd + 1e-9


def test_miscopy_zero_identity_and_multichar():
    rng = np.random.default_rng(1)
    fam = get_family("mono")
    key = fam.random_key(rng, glyphs=MULTI, unit_len=2)
    ct = fam.encode(text(0), key, rng)
    assert miscopy(ct, 0.0, rng, glyphs=MULTI) == ct
    noisy = miscopy(ct, 1.0, rng, glyphs=MULTI)
    gs = glyphset(MULTI)
    assert all(gs.parse(t, strict=True) for l in noisy for t in l)


def test_nomenclator_recovery_degrades_with_rate():
    fam = get_family("nomenclator")
    accs = []
    for rate in (0.0, 0.1, 0.4):
        vals = []
        for seed in range(4):
            rng = np.random.default_rng(seed)
            key = fam.random_key(rng, vocab=VOCAB)
            pt = synthetic_text(rng, n_lines=30, lexicon=LEX)
            ct = miscopy(fam.encode(pt, key, rng), rate, rng, glyphs=fam.glyphs(key))
            vals.append(word_accuracy(pt, fam.decode(ct, key)))
        accs.append(float(np.mean(vals)))
    assert accs[0] == 1.0 and accs[0] > accs[1] > accs[2]


def test_verbose_respacing_breaks_word_alignment():
    fam, key, pt, ct, _ = run("verbose_glyphs", 0)
    assert sum(len(l) for l in ct) != sum(len(l) for l in pt)
    fam, key, pt, ct, _ = run("verbose_pattern", 0)
    # tokens hold 1, 2, 1, 2, ... symbols, so token count ~ 2/3 of (letters + spaces)
    n_sym = sum(sum(len(w) for w in l) + len(l) - 1 for l in pt)
    assert abs(sum(len(l) for l in ct) - n_sym * 2 / 3) <= len(pt)


def test_nomenclator_structure():
    fam, key, pt, ct, units = run("nomen_verbose_marker", 1)
    marker = "".join(key.data["marker"])
    assert any(t == marker for l in ct for t in l)
    reserved = set(key.data["reserved"])
    codes = {"".join(c) for k in key.data["keys"] for c in k["codebook"].values()} | {marker}
    gs = glyphset(fam.glyphs(key))
    for l in ct:
        for t in l:
            assert (gs.parse(t)[0] in reserved) == (t in codes)


def test_nomenclator_no_marking_mostly_recovers():
    fam = get_family("nomenclator")
    rng = np.random.default_rng(0)
    key = fam.random_key(rng, vocab=VOCAB, code_marking="none", letter_family="verbose")
    assert not fam.decodable(key)
    pt = text(0)
    assert word_accuracy(pt, fam.decode(fam.encode(pt, key, rng), key)) > 0.95


def test_unit_switching_needs_units():
    fam = get_family("keyswitch")
    key = fam.random_key(np.random.default_rng(0), switch="unit_cycle")
    with pytest.raises(CipherError):
        fam.encode(text(0), key, np.random.default_rng(0))


def test_glyphset_rejects_ambiguous_inventory():
    with pytest.raises(CipherError):
        glyphset(["c", "h", "ch"])
    with pytest.raises(CipherError):
        glyphset(["a", "a"])


def test_random_prefix_code_is_prefix_free():
    rng = np.random.default_rng(0)
    for q in (2, 3, 7, 30):
        lens = kraft_repair([int(x) for x in rng.integers(1, 5, size=60)], q)
        codes = [tuple(c) for c in random_prefix_code(rng, lens, [str(i) for i in range(q)])]
        assert [len(c) for c in codes] == lens
        s = set(codes)
        assert len(s) == len(codes)
        for c in codes:
            assert not any(c[:i] in s for i in range(1, len(c)))


def test_plaintext_outside_alphabet_rejected():
    fam = get_family("mono")
    key = fam.random_key(np.random.default_rng(0), plain_alphabet=list("abc"))
    with pytest.raises(CipherError):
        fam.encode([["abd"]], key, np.random.default_rng(0))


def test_unknown_param_rejected():
    with pytest.raises(CipherError):
        get_family("mono").random_key(np.random.default_rng(0), nonsense=1)
