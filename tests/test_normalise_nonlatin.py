"""Tests for voynich.lm.normalise_nonlatin (W1-c2)."""

from __future__ import annotations

import pytest

from voynich.lm.normalise_nonlatin import (
    ARABIC_MAP, GREEK_MAP, HEBREW_MAP, LANGS, alphabet, normalise,
)


def test_german_folding_and_merges():
    assert normalise("Vnd ſy jungfrawen, Gůt-ß!", "de") == "und sy iungfrawen gut ss"
    assert normalise("Daz buoch dihte ein meíſter.", "de") == "daz buoch dihte ein meister"


def test_german_novowel_drops_empty_words():
    assert normalise("und ein buoch", "de", vowels=False) == "nd n bch"
    assert normalise("ie ein", "de", vowels=False) == "n"


def test_german_alphabet_has_no_j_v():
    a = alphabet("de")
    assert "j" not in a and "v" not in a and len(a) == 24


def test_hebrew_strips_niqqud_and_merges_finals():
    pointed = "דֵעוֹת הַרְבֵּה יֵשׁ"
    assert normalise(pointed, "he") == "dcwt hrbh ye"
    assert normalise("מים", "he") == normalise("ממים".replace("ממ", "מ"), "he")
    assert normalise("ךםןףץ", "he") == "kmnpj"


def test_hebrew_map_one_to_one():
    assert len(HEBREW_MAP) == 22 and len(set(HEBREW_MAP.values())) == 22
    assert normalise("שלום", "he", vowels=False) == normalise("שלום", "he")


def test_arabic_strips_harakat_and_folds_hamza():
    assert normalise("الْقَانُونُ فِي الطِّبِّ", "ar") == "alqanwn fy alTb"
    assert normalise("أَإِآ ؤ ئ ى ة ء", "ar") == "aaa w y y p e"
    assert normalise("كتـــاب", "ar") == "ktab"


def test_arabic_map_one_to_one():
    assert len(set(ARABIC_MAP.values())) == len(ARABIC_MAP) == 30


def test_greek_beta_code_and_final_sigma():
    assert normalise("Περὶ ὕλης ἰατρικῆς", "grc") == "peri ulhs iatrikhs"
    assert normalise("ψυχῇ θεῷ ξένος", "grc") == "yuxh qew cenos"
    assert normalise("ψυχῇ θεῷ", "grc", vowels=False) == "yx q"


def test_greek_alphabet_size():
    assert len(alphabet("grc")) == 24
    assert len(set(GREEK_MAP.values())) == 24


def test_lines_preserved_and_empty_dropped():
    assert normalise("a b\n\n123\nc", "de") == "a b\nc"


def test_output_within_alphabet():
    samples = {"de": "Ain fraw iſt gůt vnd jung 1483.", "he": "בְּרֵאשִׁית בָּרָא (א) 5",
               "ar": "بِسْمِ اللهِ، 12 «قال»", "grc": "Ἐν ἀρχῇ ἦν ὁ λόγος· 3"}
    for lang, s in samples.items():
        out = normalise(s, lang)
        assert set(out) <= set(alphabet(lang)) | {" ", "\n"}, lang


def test_unknown_lang():
    with pytest.raises(ValueError):
        normalise("x", "xx")
    assert set(LANGS) == {"de", "he", "ar", "grc"}
