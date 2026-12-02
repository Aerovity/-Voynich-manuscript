"""Word-internal position-class cipher, variants d and e (task A6c-dev).

Each plaintext word becomes ONE cipher token. The letter's position class inside the word picks the table:
class 0 = first letter (also a one-letter word), class 2 = last letter, class 1 = every other letter.

All three tables share ONE code shape set over the glyph inventory, so a token segments uniquely
(prefix-free code set) and the class of each code follows from its position:
  variant d: every code is ONE glyph; each letter gets 1 code, leftover glyphs become a 2nd homophone of
             the most frequent letters (1 or 2 homophones per letter and class).
  variant e: codes are 1 or 2 glyphs: ``singles`` glyphs are 1-glyph codes, the other glyphs are prefixes
             of 2-glyph codes (prefix + any glyph); per class the most frequent letters get the 1-glyph codes.
             Intended for vowel-less plaintext (``strip_vowels``).
Keys are drawn at random; no real text is stored here.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

import numpy as np

VOWELS = frozenset("aeiouy")


def strip_vowels(word: str) -> str:
    return "".join(c for c in word if c not in VOWELS)


def pos_class(k: int, n: int) -> int:
    """Class of letter k (0-based) of an n-letter word: 0 first, 2 last, 1 other."""
    if k == 0:
        return 0
    return 2 if k == n - 1 else 1


@dataclass
class PosClassKey:
    alphabet: str
    tables: list            # tables[c][letter] = list of codes (strings of glyph chars)
    singles: list           # 1-glyph code glyphs
    prefixes: list          # first glyphs of 2-glyph codes
    variant: str
    meta: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        return {"alphabet": self.alphabet, "tables": self.tables, "singles": self.singles,
                "prefixes": self.prefixes, "variant": self.variant, "meta": self.meta}

    @classmethod
    def from_json(cls, d: dict) -> "PosClassKey":
        return cls(d["alphabet"], d["tables"], d["singles"], d["prefixes"], d["variant"], d.get("meta", {}))

    def readings(self) -> list[dict]:
        """Per class: code -> letter (codes unique within a class)."""
        out = []
        for tab in self.tables:
            rd = {}
            for letter, codes in tab.items():
                for c in codes:
                    if c in rd:
                        raise ValueError(f"code {c!r} used twice in one class")
                    rd[c] = letter
            out.append(rd)
        return out


def make_key_d(alphabet: str, glyphs: Sequence[str], freq_order: str, rng: np.random.Generator) -> PosClassKey:
    """Variant d. ``freq_order``: alphabet letters from most to least frequent (gets the spare homophones)."""
    g = list(glyphs)
    if len(g) < len(alphabet):
        raise ValueError("inventory smaller than the alphabet")
    tables = []
    for _c in range(3):
        perm = [g[i] for i in rng.permutation(len(g))]
        tab = {a: [perm[i]] for i, a in enumerate(alphabet)}
        for j, extra in enumerate(perm[len(alphabet):]):
            tab[freq_order[j % len(freq_order)]].append(extra)
        tables.append(tab)
    return PosClassKey(alphabet, tables, list(g), [], "d")


def make_key_e(alphabet: str, glyphs: Sequence[str], class_freq: Sequence[str], n_singles: int,
               rng: np.random.Generator) -> PosClassKey:
    """Variant e. ``class_freq[c]``: letters of class c from most to least frequent; the top ``n_singles``
    get the 1-glyph codes, the rest 2-glyph codes (prefix + glyph), all drawn at random per class."""
    g = list(glyphs)
    perm = [g[i] for i in rng.permutation(len(g))]
    singles, prefixes = perm[:n_singles], perm[n_singles:]
    doubles = [p + x for p in prefixes for x in g]
    if len(alphabet) - n_singles > len(doubles) or not prefixes and n_singles < len(alphabet):
        raise ValueError("not enough codes")
    tables = []
    for c in range(3):
        order = list(class_freq[c]) + [a for a in alphabet if a not in class_freq[c]]
        s = [singles[i] for i in rng.permutation(len(singles))]
        d = [doubles[i] for i in rng.permutation(len(doubles))]
        tab = {}
        for i, a in enumerate(order):
            tab[a] = [s[i]] if i < n_singles else [d[i - n_singles]]
        tables.append(tab)
    return PosClassKey(alphabet, tables, singles, prefixes, "e")


def encrypt_word(key: PosClassKey, word: str, rng: np.random.Generator) -> str:
    n = len(word)
    out = []
    for k, ch in enumerate(word):
        codes = key.tables[pos_class(k, n)][ch]
        out.append(codes[int(rng.integers(len(codes)))] if len(codes) > 1 else codes[0])
    return "".join(out)


def segment(key: PosClassKey, token: str) -> list[str]:
    """Unique segmentation into codes (prefix-free shared shape set)."""
    pre = set(key.prefixes)
    out, i = [], 0
    while i < len(token):
        L = 2 if token[i] in pre else 1
        if i + L > len(token):
            raise ValueError("token ends inside a code")
        out.append(token[i:i + L])
        i += L
    return out


def decrypt_token(key: PosClassKey, token: str, readings: list | None = None) -> str:
    rd = readings if readings is not None else key.readings()
    codes = segment(key, token)
    n = len(codes)
    return "".join(rd[pos_class(k, n)][c] for k, c in enumerate(codes))
