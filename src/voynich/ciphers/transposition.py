"""Family 7: transposition, followed by a monoalphabetic layer (letter -> one glyph) so the output is written in
the caller's glyph inventory.

transpose_reverse   each word reversed. Exact.
transpose_sort      the letters of each word sorted alphabetically (plain_alphabet order). NOT decodable:
                    decode returns the sorted letters, i.e. only the letter multiset of each word is recoverable.
transpose_columnar  within each line, the letter stream (word breaks removed) is written row-wise into a grid of
                    ``n_cols`` columns and read column by column in a keyed column order (incomplete last row
                    allowed); the result is re-cut into tokens with the original word lengths. Exact (the token
                    lengths are visible in the ciphertext).
transpose_route     as columnar, but read along a keyed route: spiral (clockwise from top-left), snake
                    (columns top-down/bottom-up alternately) or diagonal (anti-diagonals). Cells past the end of
                    the stream are skipped. Exact.
"""

from __future__ import annotations

import math

import numpy as np

from .base import (
    DEFAULT_ALPHABET,
    DEFAULT_GLYPHS,
    CipherError,
    CipherFamily,
    Lines,
    check_plain,
    glyphset,
    register,
)
from .substitution import mono_bits, mono_decode_glyphs, mono_encode_word, mono_inverse, mono_table

ROUTES = ("spiral", "snake", "diagonal")


def columnar_order(n: int, order: list[int]) -> list[int]:
    W = len(order)
    rows = -(-n // W)
    return [r * W + c for c in order for r in range(rows) if r * W + c < n]


def route_order(n: int, W: int, route: str) -> list[int]:
    rows = max(1, -(-n // W))
    if route == "snake":
        out = []
        for c in range(W):
            rr = range(rows) if c % 2 == 0 else range(rows - 1, -1, -1)
            out += [r * W + c for r in rr]
    elif route == "diagonal":
        out = [r * W + c for s in range(rows + W - 1) for r in range(rows) for c in [s - r] if 0 <= c < W]
    elif route == "spiral":
        out = []
        top, bot, left, right = 0, rows - 1, 0, W - 1
        while top <= bot and left <= right:
            out += [top * W + c for c in range(left, right + 1)]
            out += [r * W + right for r in range(top + 1, bot + 1)]
            if top < bot:
                out += [bot * W + c for c in range(right - 1, left - 1, -1)]
            if left < right:
                out += [r * W + left for r in range(bot - 1, top, -1)]
            top, bot, left, right = top + 1, bot - 1, left + 1, right - 1
    else:
        raise CipherError(f"unknown route {route!r}")
    return [i for i in out if i < n]


class _Transposition(CipherFamily):
    SHAPING = ("glyphs",)
    DEFAULTS = {"glyphs": list(DEFAULT_GLYPHS), "plain_alphabet": list(DEFAULT_ALPHABET)}
    KEY_BITS_FORMULA = "log2(q!/(q-|A|)!)  [mono layer]"
    N_FREE_PARAMS_FORMULA = "|A|"

    def _make_key(self, rng, p):
        glyphset(p["glyphs"])
        return {"map": mono_table(rng, p["plain_alphabet"], p["glyphs"], 1)}

    def _perm(self, n: int, key) -> list[int]:  # line-level permutation; cipher[i] = plain[perm[i]]
        raise NotImplementedError

    def _word(self, w: str, key) -> str:  # word-level rule
        return w

    def _line_level(self) -> bool:
        return False

    def encode(self, lines, key, rng, *, units=None):
        self._check(key)
        check_plain(lines, key.params["plain_alphabet"])
        t = key.data["map"]
        out: Lines = []
        for line in lines:
            if self._line_level():
                s = "".join(line)
                perm = self._perm(len(s), key)
                s = "".join(s[i] for i in perm)
                words, k = [], 0
                for w in line:
                    words.append(s[k : k + len(w)])
                    k += len(w)
            else:
                words = [self._word(w, key) for w in line]
            out.append([mono_encode_word(w, t) for w in words])
        return out

    def decode(self, lines, key, *, units=None):
        self._check(key)
        inv, gs = mono_inverse(key.data["map"]), glyphset(key.params["glyphs"])
        out: Lines = []
        for line in lines:
            dec = [mono_decode_glyphs(gs.parse(t), inv, 1) for t in line]
            if self._line_level():
                s = [ch for d in dec for ch in d]
                perm = self._perm(len(s), key)
                plain = [""] * len(s)
                for i, j in enumerate(perm):
                    plain[j] = s[i]
                words, k = [], 0
                for d in dec:
                    words.append("".join(plain[k : k + len(d)]))
                    k += len(d)
                out.append(words)
            else:
                out.append([self._unword("".join(d), key) for d in dec])
        return out

    def _unword(self, w: str, key) -> str:
        return w

    def key_bits(self, key):
        p = key.params
        return mono_bits(len(p["plain_alphabet"]), len(p["glyphs"]))

    def n_free_params(self, **params):
        return len(self.params(**params)["plain_alphabet"])


@register
class Reverse(_Transposition):
    name = "transpose_reverse"

    def _word(self, w, key):
        return w[::-1]

    def _unword(self, w, key):
        return w[::-1]


@register
class SortLetters(_Transposition):
    name = "transpose_sort"
    DECODABLE = False
    LOSSY = True
    RECOVERABLE = "the multiset of letters of each word (decode returns the letters in sorted order)"

    def _order(self, key):
        return {a: i for i, a in enumerate(key.params["plain_alphabet"])}

    def _word(self, w, key):
        o = self._order(key)
        return "".join(sorted(w, key=lambda c: o[c]))

    def recoverable(self, lines, key):
        return [[self._word(w, key) for w in line] for line in lines]


@register
class Columnar(_Transposition):
    name = "transpose_columnar"
    KEY_BITS_FORMULA = "log2(W!) [column order] + log2(q!/(q-|A|)!)  [mono layer]"
    N_FREE_PARAMS_FORMULA = "W + |A|"
    SHAPING = ("glyphs", "n_cols")
    DEFAULTS = {**_Transposition.DEFAULTS, "n_cols": 7}

    def _make_key(self, rng, p):
        d = super()._make_key(rng, p)
        d["order"] = [int(i) for i in rng.permutation(int(p["n_cols"]))]
        return d

    def _line_level(self):
        return True

    def _perm(self, n, key):
        return columnar_order(n, key.data["order"])

    def key_bits(self, key):
        return super().key_bits(key) + math.lgamma(int(key.params["n_cols"]) + 1) / math.log(2)

    def n_free_params(self, **params):
        p = self.params(**params)
        return len(p["plain_alphabet"]) + int(p["n_cols"])


@register
class Route(_Transposition):
    name = "transpose_route"
    KEY_BITS_FORMULA = "log2(3) [route] + log2(q!/(q-|A|)!)  [mono layer]"
    N_FREE_PARAMS_FORMULA = "1 + |A|"
    SHAPING = ("glyphs", "n_cols", "route")
    DEFAULTS = {**_Transposition.DEFAULTS, "n_cols": 7, "route": None}  # route None -> keyed choice

    def _make_key(self, rng, p):
        d = super()._make_key(rng, p)
        d["route"] = p["route"] if p["route"] is not None else ROUTES[int(rng.integers(len(ROUTES)))]
        if d["route"] not in ROUTES:
            raise CipherError(f"unknown route {d['route']!r}")
        return d

    def _line_level(self):
        return True

    def _perm(self, n, key):
        return route_order(n, int(key.params["n_cols"]), key.data["route"])

    def key_bits(self, key):
        return super().key_bits(key) + (math.log2(len(ROUTES)) if key.params["route"] is None else 0.0)

    def n_free_params(self, **params):
        return len(self.params(**params)["plain_alphabet"]) + 1
