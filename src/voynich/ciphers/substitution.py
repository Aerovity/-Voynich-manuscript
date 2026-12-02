"""Families 1-2: simple monoalphabetic substitution; homophonic substitution with nulls.

Both are word-aligned: one ciphertext token per plaintext word (plus optional null tokens). Each plaintext
letter becomes one *unit* = a fixed-length string of ``unit_len`` glyphs (unit_len = 1: one glyph per letter).
"""

from __future__ import annotations

import math
from typing import Sequence

import numpy as np

from .base import (
    DEFAULT_ALPHABET,
    DEFAULT_GLYPHS,
    UNKNOWN,
    CipherError,
    CipherFamily,
    GlyphSet,
    Key,
    Lines,
    apportion,
    check_plain,
    distinct_units,
    freqs_for,
    glyphset,
    join,
    log2_factorial,
    log2_falling,
    register,
    sample_lengths,
)


# ------------------------------------------------------------------------------------------------------
# Reusable monoalphabetic layer (also used by codebook, transposition, abbreviation families)
# ------------------------------------------------------------------------------------------------------
def mono_table(rng: np.random.Generator, symbols: Sequence[str], glyphs: Sequence[str], unit_len: int = 1) -> dict:
    units = distinct_units(rng, len(symbols), glyphs, unit_len)
    return {s: u for s, u in zip(symbols, units)}


def mono_inverse(table: dict) -> dict:
    return {tuple(v): k for k, v in table.items()}


def mono_encode_word(word: Sequence[str], table: dict) -> str:
    return "".join(join(table[ch]) for ch in word)


def mono_decode_glyphs(gl: Sequence[str], inv: dict, unit_len: int) -> list[str]:
    return [inv.get(tuple(gl[i : i + unit_len]), UNKNOWN) for i in range(0, len(gl), unit_len)]


def mono_decode_token(tok: str, inv: dict, gs: GlyphSet, unit_len: int = 1) -> str:
    return "".join(mono_decode_glyphs(gs.parse(tok), inv, unit_len))


def mono_bits(n_symbols: int, q: int, unit_len: int = 1) -> float:
    return log2_falling(q**unit_len, n_symbols)


# ------------------------------------------------------------------------------------------------------
@register
class Monoalphabetic(CipherFamily):
    name = "mono"
    KEY_BITS_FORMULA = "log2( (q^u)! / (q^u - |A|)! ): injective map of |A| letters into q^u units"
    N_FREE_PARAMS_FORMULA = "|A|"
    SHAPING = ("glyphs", "unit_len")
    DEFAULTS = {"glyphs": list(DEFAULT_GLYPHS), "plain_alphabet": list(DEFAULT_ALPHABET), "unit_len": 1}

    def _make_key(self, rng, p):
        glyphset(p["glyphs"])
        return {"map": mono_table(rng, p["plain_alphabet"], p["glyphs"], int(p["unit_len"]))}

    def encode(self, lines, key, rng, *, units=None):
        self._check(key)
        check_plain(lines, key.params["plain_alphabet"])
        t = key.data["map"]
        return [[mono_encode_word(w, t) for w in line] for line in lines]

    def decode(self, lines, key, *, units=None):
        self._check(key)
        inv, gs, u = mono_inverse(key.data["map"]), glyphset(key.params["glyphs"]), int(key.params["unit_len"])
        return [[mono_decode_token(t, inv, gs, u) for t in line] for line in lines]

    def key_bits(self, key):
        p = key.params
        return mono_bits(len(p["plain_alphabet"]), len(p["glyphs"]), int(p["unit_len"]))

    def n_free_params(self, **params):
        return len(self.params(**params)["plain_alphabet"])


# ------------------------------------------------------------------------------------------------------
@register
class Homophonic(CipherFamily):
    name = "homophonic"
    KEY_BITS_FORMULA = (
        "log2( Q! / (Q-H-N)! ) - sum_a log2(h_a!) - log2(N!), Q = q^u units, H homophones (h_a for letter a, "
        "apportioned by letter frequency, >= 1 each), N null units: an unordered homophone set per letter + a null set"
    )
    N_FREE_PARAMS_FORMULA = "H + N"
    SHAPING = (
        "glyphs", "unit_len", "n_homophones", "letter_freqs", "n_nulls", "null_rate", "null_token_rate",
        "null_token_len_probs", "homophone_choice",
    )
    DEFAULTS = {
        "glyphs": list(DEFAULT_GLYPHS),
        "plain_alphabet": list(DEFAULT_ALPHABET),
        "unit_len": 1,
        "n_homophones": None,  # None -> all units not used as nulls
        "letter_freqs": None,  # None -> approximate Latin letter frequencies
        "n_nulls": 0,
        "null_rate": 0.0,  # per letter: probability of inserting a null unit before it (inside the token)
        "null_token_rate": 0.0,  # per token: probability of inserting a whole null token before it
        "null_token_len_probs": {"1": 0.3, "2": 0.4, "3": 0.3},  # in units
        "homophone_choice": "uniform",  # uniform | cycle (round-robin per letter)
    }

    def _make_key(self, rng, p):
        glyphset(p["glyphs"])
        A, u = p["plain_alphabet"], int(p["unit_len"])
        Q = len(p["glyphs"]) ** u
        N = int(p["n_nulls"])
        H = int(p["n_homophones"]) if p["n_homophones"] is not None else Q - N
        if H < len(A) or H + N > Q:
            raise CipherError(f"need |A|={len(A)} <= H={H} and H+N={H + N} <= Q={Q}")
        if N == 0 and (p["null_rate"] > 0 or p["null_token_rate"] > 0):
            raise CipherError("null_rate / null_token_rate > 0 need n_nulls > 0")
        counts = apportion(H, freqs_for(A, p["letter_freqs"]), 1)
        units = distinct_units(rng, H + N, p["glyphs"], u)
        homs, k = {}, 0
        for a, c in zip(A, counts):
            homs[a] = units[k : k + c]
            k += c
        return {"homophones": homs, "nulls": units[k:]}

    def encode(self, lines, key, rng, *, units=None):
        self._check(key)
        p = key.params
        check_plain(lines, p["plain_alphabet"])
        homs, nulls = key.data["homophones"], key.data["nulls"]
        nr, ntr = float(p["null_rate"]), float(p["null_token_rate"])
        cyc = p["homophone_choice"] == "cycle"
        ctr: dict[str, int] = {}
        out: Lines = []
        for line in lines:
            new = []
            for w in line:
                if ntr > 0 and rng.random() < ntr:
                    n = sample_lengths(rng, 1, p["null_token_len_probs"])[0]
                    new.append("".join(join(nulls[int(rng.integers(len(nulls)))]) for _ in range(n)))
                parts = []
                for ch in w:
                    if nr > 0 and rng.random() < nr:
                        parts.append(join(nulls[int(rng.integers(len(nulls)))]))
                    h = homs[ch]
                    if cyc:
                        i = ctr.get(ch, 0)
                        ctr[ch] = i + 1
                        parts.append(join(h[i % len(h)]))
                    else:
                        parts.append(join(h[int(rng.integers(len(h)))]))
                new.append("".join(parts))
            out.append(new)
        return out

    def decode(self, lines, key, *, units=None):
        self._check(key)
        u = int(key.params["unit_len"])
        gs = glyphset(key.params["glyphs"])
        inv = {tuple(c): a for a, cs in key.data["homophones"].items() for c in cs}
        nulls = {tuple(c) for c in key.data["nulls"]}
        out: Lines = []
        for line in lines:
            new = []
            for t in line:
                gl = gs.parse(t)
                s = "".join(
                    inv.get(tuple(gl[i : i + u]), UNKNOWN)
                    for i in range(0, len(gl), u)
                    if tuple(gl[i : i + u]) not in nulls
                )
                if s:
                    new.append(s)
            out.append(new)
        return out

    def key_bits(self, key):
        p = key.params
        Q = len(p["glyphs"]) ** int(p["unit_len"])
        hs = [len(v) for v in key.data["homophones"].values()]
        N = len(key.data["nulls"])
        return log2_falling(Q, sum(hs) + N) - sum(log2_factorial(h) for h in hs) - log2_factorial(N)

    def n_free_params(self, **params):
        p = self.params(**params)
        Q = len(p["glyphs"]) ** int(p["unit_len"])
        N = int(p["n_nulls"])
        H = int(p["n_homophones"]) if p["n_homophones"] is not None else Q - N
        return H + N
