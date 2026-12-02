"""Word-internal position-table cipher (task A6-dev, hypothesis A6).

Each plaintext word becomes ONE cipher token. Letter k (0-based) of a word is written with table
min(k, n_tables - 1); every table maps a letter to one or more codes (homophones). A code is a fixed-length
string of ``code_len`` composite glyphs (one character per composite glyph, as in voynich.harness.plants).
Tables are disjoint: the FIRST glyph of every code of table t comes from table t's own glyph group (like
the manuscript's slots), so a code identifies its table. Decoding is deterministic: cut the token into
chunks of ``code_len`` glyphs and look each chunk up (codes are unique across tables).

Optional vowel removal is a plaintext transform applied before encryption (see ``strip_vowels``).
No real text is stored here; keys are drawn at random from a glyph inventory.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

import numpy as np

VOWELS = frozenset("aeiouy")


def strip_vowels(word: str) -> str:
    return "".join(c for c in word if c not in VOWELS)


@dataclass
class WordIntKey:
    alphabet: str
    tables: list            # tables[t][letter] = list of codes (strings of code_len glyph chars)
    groups: list            # groups[t] = glyph chars allowed as first glyph of table t
    code_len: int = 2
    homophones: tuple = (1, 1)
    meta: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        return {"alphabet": self.alphabet, "tables": self.tables, "groups": self.groups,
                "code_len": self.code_len, "homophones": list(self.homophones), "meta": self.meta}

    @classmethod
    def from_json(cls, d: dict) -> "WordIntKey":
        return cls(d["alphabet"], d["tables"], d["groups"], int(d["code_len"]), tuple(d["homophones"]),
                   d.get("meta", {}))

    def reading(self) -> dict:
        """code -> (table, letter)."""
        out = {}
        for t, tab in enumerate(self.tables):
            for letter, codes in tab.items():
                for c in codes:
                    if c in out:
                        raise ValueError(f"code {c!r} used twice")
                    out[c] = (t, letter)
        return out


def make_key(alphabet: str, glyphs: Sequence[str], rng: np.random.Generator, n_tables: int = 4,
             homophones: tuple = (1, 1), code_len: int = 2) -> WordIntKey:
    """Random key: glyphs are split into ``n_tables`` disjoint first-glyph groups; table t's codes are
    first-glyph-in-group-t followed by any ``code_len - 1`` glyphs. Each letter gets a uniform number of
    homophones in [homophones[0], homophones[1]]."""
    g = list(glyphs)
    perm = [g[i] for i in rng.permutation(len(g))]
    groups = [perm[t::n_tables] for t in range(n_tables)]
    tables = []
    for t in range(n_tables):
        pool = list(groups[t])
        for _ in range(code_len - 1):
            pool = [p + x for p in pool for x in g]
        pool = [pool[i] for i in rng.permutation(len(pool))]
        need = {c: int(rng.integers(homophones[0], homophones[1] + 1)) for c in alphabet}
        if sum(need.values()) > len(pool):
            raise ValueError("not enough codes for this table")
        tab, k = {}, 0
        for c in alphabet:
            tab[c] = pool[k:k + need[c]]
            k += need[c]
        tables.append(tab)
    return WordIntKey(alphabet, tables, groups, code_len, tuple(homophones))


def encrypt_word(key: WordIntKey, word: str, rng: np.random.Generator) -> str:
    out = []
    nt = len(key.tables)
    for k, ch in enumerate(word):
        codes = key.tables[min(k, nt - 1)][ch]
        out.append(codes[int(rng.integers(len(codes)))] if len(codes) > 1 else codes[0])
    return "".join(out)


def decrypt_token(key: WordIntKey, token: str, reading: dict | None = None) -> str:
    rd = reading if reading is not None else key.reading()
    L = key.code_len
    if len(token) % L:
        raise ValueError("token length is not a multiple of the code length")
    out = []
    for k in range(0, len(token), L):
        t, letter = rd[token[k:k + L]]
        if t != min(k // L, len(key.tables) - 1):
            raise ValueError("code from the wrong table for its position")
        out.append(letter)
    return "".join(out)
