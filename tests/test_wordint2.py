"""Round trip of the position-class word cipher (variants d, e) on synthetic words."""
import numpy as np

from voynich.ciphers.wordint2 import decrypt_token, encrypt_word, make_key_d, make_key_e, pos_class, strip_vowels

GLYPHS = [chr(ord("A") + i) for i in range(23)]


def _words(alphabet, rng, n=500):
    return ["".join(alphabet[i] for i in rng.integers(0, len(alphabet), size=rng.integers(1, 9))) for _ in range(n)]


def test_pos_class():
    assert [pos_class(k, 4) for k in range(4)] == [0, 1, 1, 2]
    assert pos_class(0, 1) == 0


def test_round_trip_d():
    rng = np.random.default_rng(408)
    al = "abcdefghilmnopqrstu"
    key = make_key_d(al, GLYPHS, al, rng)
    assert any(len(v) == 2 for t in key.tables for v in t.values())
    for w in _words(al, rng):
        tok = encrypt_word(key, w, rng)
        assert len(tok) == len(w)
        assert decrypt_token(key, tok) == w


def test_round_trip_e():
    rng = np.random.default_rng(409)
    al = "bcdfghlmnpqrstxz"
    key = make_key_e(al, GLYPHS, [al, al[::-1], al], 12, rng)
    rd = key.readings()
    lens = []
    for w in _words(al, rng):
        tok = encrypt_word(key, w, rng)
        lens.append(len(tok) / len(w))
        assert decrypt_token(key, tok, rd) == w
    assert 1.0 < np.mean(lens) < 2.0


def test_strip_vowels():
    assert strip_vowels("xaybz") == "xbz"
