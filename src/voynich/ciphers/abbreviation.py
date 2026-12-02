"""Family 8: abbreviation / tachygraphy. LOSSY and not decodable to the original plaintext.

Per word: (1) suspension: if the word ends in one of the ``endings`` (longest match first) and at least
``min_stem`` letters remain, the ending is replaced by its suspension sign; (2) vowel dropping: with
``drop_vowels = "internal"`` every vowel of the stem except a word-initial one is dropped with probability
``vowel_drop_rate`` (1.0 = always, deterministic). Letters and signs are then written by a monoalphabetic layer
(one glyph each). Decode inverts the letter layer and expands signs to their endings; dropped vowels are not
restored. ``recoverable(x)`` = the abbreviated-then-expanded form (defined when vowel_drop_rate is 0 or 1).
"""

from __future__ import annotations

from .base import (
    DEFAULT_ALPHABET,
    DEFAULT_GLYPHS,
    UNKNOWN,
    CipherError,
    CipherFamily,
    Lines,
    check_plain,
    glyphset,
    join,
    register,
)
from .substitution import mono_bits, mono_inverse, mono_table

SIGN = "+"  # sign symbols are "+" + ending (multi-character, so they cannot clash with single-letter symbols)


@register
class Abbreviation(CipherFamily):
    name = "abbreviation"
    DECODABLE = False
    LOSSY = True
    RECOVERABLE = (
        "consonant skeleton of each word (vowels after the first letter dropped if drop_vowels=internal) with "
        "suspended endings restored; the original vowels are lost"
    )
    KEY_BITS_FORMULA = "log2(q!/(q-|A|-|E|)!): mono layer over letters + |E| suspension signs (endings are given)"
    N_FREE_PARAMS_FORMULA = "|A| + |E|"
    SHAPING = ("glyphs", "vowels", "drop_vowels", "vowel_drop_rate", "endings", "min_stem")
    DEFAULTS = {
        "glyphs": list(DEFAULT_GLYPHS),
        "plain_alphabet": list(DEFAULT_ALPHABET),
        "vowels": list("aeiou"),
        "drop_vowels": "internal",  # none | internal
        "vowel_drop_rate": 1.0,
        "endings": [],  # plaintext endings suspended by a sign, e.g. frequent final letter groups of the corpus
        "min_stem": 2,
    }

    def _symbols(self, p):
        return list(p["plain_alphabet"]) + [SIGN + e for e in p["endings"]]

    def _make_key(self, rng, p):
        glyphset(p["glyphs"])
        if p["drop_vowels"] not in ("none", "internal"):
            raise CipherError(f"unknown drop_vowels {p['drop_vowels']!r}")
        return {"map": mono_table(rng, self._symbols(p), p["glyphs"], 1)}

    def _abbrev(self, w: str, p: dict, rng) -> list[str]:
        ends = sorted(p["endings"], key=lambda e: (-len(e), e))
        sign = None
        for e in ends:
            if w.endswith(e) and len(w) - len(e) >= int(p["min_stem"]):
                sign, w = SIGN + e, w[: len(w) - len(e)]
                break
        vow = set(p["vowels"])
        rate = float(p["vowel_drop_rate"])
        syms = []
        for i, ch in enumerate(w):
            if p["drop_vowels"] == "internal" and i > 0 and ch in vow:
                if rate >= 1.0 or (rate > 0 and rng is not None and rng.random() < rate):
                    continue
                if rng is None and 0 < rate < 1:
                    raise CipherError("recoverable() is defined only for vowel_drop_rate 0 or 1")
            syms.append(ch)
        if sign:
            syms.append(sign)
        return syms

    def recoverable(self, lines, key):
        p = key.params
        return [["".join(s[1:] if s.startswith(SIGN) else s for s in self._abbrev(w, p, None)) for w in line]
                for line in lines]

    def encode(self, lines, key, rng, *, units=None):
        self._check(key)
        p = key.params
        check_plain(lines, p["plain_alphabet"])
        t = key.data["map"]
        return [["".join(join(t[s]) for s in self._abbrev(w, p, rng)) for w in line] for line in lines]

    def decode(self, lines, key, *, units=None):
        self._check(key)
        inv, gs = mono_inverse(key.data["map"]), glyphset(key.params["glyphs"])
        out: Lines = []
        for line in lines:
            words = []
            for t in line:
                s = [inv.get((g,), UNKNOWN) for g in gs.parse(t)]
                words.append("".join(x[1:] if x.startswith(SIGN) else x for x in s))
            out.append(words)
        return out

    def key_bits(self, key):
        p = key.params
        return mono_bits(len(self._symbols(p)), len(p["glyphs"]))

    def n_free_params(self, **params):
        return len(self._symbols(self.params(**params)))
