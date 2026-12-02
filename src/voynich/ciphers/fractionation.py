"""Family 10: fractionation.

Symbols (letters + SPACE) are placed at keyed cells of a grid with ``dims`` (2-D square/rectangle or 3-D cube);
each symbol becomes its coordinate tuple. A *group* of ``letters_per_token`` = m symbols gives m*d digits, written
into m*d consecutive slots; slot s spells its digit with its own prefix-free table (``dims[s % d]`` entries,
lengths from ``slot_len_probs``, over ``slot_glyphs[s % d]`` or all glyphs). With d = 3 and m = 1 a group is
prefix-slot + core-slot + suffix-slot.

``mix``: none = coordinates of a symbol stay together; bifid = within the unit being encoded (a line or a word)
all first coordinates are written, then all second coordinates, ... and regrouped d at a time (Bifid-style
fractionation, so one group mixes coordinates of different letters; needs equal dims).

``word_breaks``:
  space  the line's symbol stream (words joined by SPACE, padded with SPACE to a multiple of m) is cut into
         groups; one token per group. Tokens do not align with words.
  word   each word (padded with SPACE to a multiple of m) is encoded on its own; one token per word, holding all
         of that word's groups.
Decode parses slot by slot; trailing pad SPACEs are dropped. Exact.
"""

from __future__ import annotations

import numpy as np

from .base import (
    DEFAULT_ALPHABET,
    DEFAULT_GLYPHS,
    SPACE,
    UNKNOWN,
    CipherError,
    CipherFamily,
    Lines,
    PrefixParser,
    check_plain,
    code_table_bits,
    glyphset,
    join,
    kraft_repair,
    log2_falling,
    random_prefix_code,
    register,
    sample_lengths,
)


def _coords(cell: int, dims: list[int]) -> list[int]:
    out = []
    for d in reversed(dims):
        out.append(cell % d)
        cell //= d
    return out[::-1]


def _cell(coords: list[int], dims: list[int]) -> int:
    c = 0
    for x, d in zip(coords, dims):
        if not 0 <= x < d:
            return -1
        c = c * d + x
    return c


@register
class Fractionation(CipherFamily):
    name = "fractionation"
    KEY_BITS_FORMULA = (
        "log2(cells!/(cells-|S|)!) [placement of |S| = |A|+1 symbols] + sum over m*d slot tables of "
        "sum_codes [log2 Lmax + len*log2 q_slot]"
    )
    N_FREE_PARAMS_FORMULA = "|S| + m * sum(dims)"
    SHAPING = ("glyphs", "dims", "letters_per_token", "mix", "slot_len_probs", "slot_glyphs", "word_breaks")
    DEFAULTS = {
        "glyphs": list(DEFAULT_GLYPHS),
        "plain_alphabet": list(DEFAULT_ALPHABET),
        "dims": [3, 3, 3],
        "letters_per_token": 1,
        "mix": "none",  # none | bifid
        "slot_len_probs": {"1": 0.7, "2": 0.3},
        "slot_glyphs": None,  # None or a list of d glyph lists (one per coordinate)
        "word_breaks": "word",  # word | space
    }

    def _symbols(self, p):
        A = list(p["plain_alphabet"])
        if SPACE in A:
            raise CipherError("plain_alphabet may not contain ' '")
        return A + [SPACE]

    def _slot_glyphs(self, p, s):
        d = len(p["dims"])
        return list(p["slot_glyphs"][s % d]) if p["slot_glyphs"] is not None else list(p["glyphs"])

    def _make_key(self, rng, p):
        glyphset(p["glyphs"])
        dims = [int(x) for x in p["dims"]]
        S = self._symbols(p)
        cells = int(np.prod(dims))
        if cells < len(S):
            raise CipherError(f"grid {dims} has {cells} cells < {len(S)} symbols")
        if p["mix"] not in ("none", "bifid") or p["word_breaks"] not in ("word", "space"):
            raise CipherError("bad mix / word_breaks")
        if p["mix"] == "bifid" and len(set(dims)) != 1:
            raise CipherError("mix='bifid' needs equal dims (a square or cube): mixed coordinates share slot tables")
        place = rng.choice(cells, size=len(S), replace=False)
        m, d = int(p["letters_per_token"]), len(dims)
        tables = []
        for s in range(m * d):
            G = self._slot_glyphs(p, s)
            lens = kraft_repair(sample_lengths(rng, dims[s % d], p["slot_len_probs"]), len(G))
            tables.append(random_prefix_code(rng, lens, G))
        return {"cell": {a: int(c) for a, c in zip(S, place)}, "slots": tables}

    def _encode_unit(self, syms: list[str], key) -> list[str]:
        """Symbols (length multiple of m) -> list of group strings."""
        p = key.params
        dims = [int(x) for x in p["dims"]]
        d, m = len(dims), int(p["letters_per_token"])
        co = np.array([_coords(key.data["cell"][s], dims) for s in syms], dtype=int).reshape(len(syms), d)
        if p["mix"] == "bifid":
            co = co.T.reshape(-1).reshape(len(syms), d)
        flat = co.reshape(-1)
        groups = []
        for g in range(len(syms) // m):
            digs = flat[g * m * d : (g + 1) * m * d]
            groups.append("".join(join(key.data["slots"][s][int(x)]) for s, x in enumerate(digs)))
        return groups

    def _pad(self, syms, m):
        return syms + [SPACE] * (-len(syms) % m)

    def encode(self, lines, key, rng, *, units=None):
        self._check(key)
        p = key.params
        check_plain(lines, p["plain_alphabet"])
        m = int(p["letters_per_token"])
        out: Lines = []
        for line in lines:
            if p["word_breaks"] == "word":
                out.append(["".join(self._encode_unit(self._pad(list(w), m), key)) for w in line])
            else:
                syms = list(SPACE.join(line))
                out.append(self._encode_unit(self._pad(syms, m), key) if syms else [])
        return out

    def _decode_digits(self, gl: list[str], key, parsers) -> list[int] | None:
        """Parse a glyph list into whole groups of digits; None on failure."""
        i, digs, s = 0, [], 0
        n_slots = len(parsers)
        while i < len(gl):
            sym, j = parsers[s % n_slots].parse_one(gl, i)
            if sym is None:
                return None
            digs.append(sym)
            i, s = j, s + 1
        if s % n_slots:
            return None
        return digs

    def _decode_unit(self, digs: list[int] | None, n_groups: int, key) -> list[str]:
        p = key.params
        dims = [int(x) for x in p["dims"]]
        d, m = len(dims), int(p["letters_per_token"])
        if digs is None:
            return [UNKNOWN] * (n_groups * m)
        n = len(digs) // d
        co = np.array(digs, dtype=int).reshape(n, d)
        if p["mix"] == "bifid":
            co = co.reshape(-1).reshape(d, n).T
        inv = {c: a for a, c in key.data["cell"].items()}
        return [inv.get(_cell(list(r), dims), UNKNOWN) for r in co]

    def decode(self, lines, key, *, units=None):
        self._check(key)
        p = key.params
        gs = glyphset(p["glyphs"])
        parsers = [PrefixParser({tuple(c): v for v, c in enumerate(t)}) for t in key.data["slots"]]
        out: Lines = []
        for line in lines:
            if p["word_breaks"] == "word":
                words = []
                for t in line:
                    digs = self._decode_digits(gs.parse(t), key, parsers)
                    syms = self._decode_unit(digs, 1, key)
                    words.append("".join(syms).rstrip(SPACE) or UNKNOWN)
                out.append(words)
            else:
                allg: list[int] = []
                for t in line:
                    dg = self._decode_digits(gs.parse(t), key, parsers)
                    # a damaged group (miscopy) is replaced by an out-of-grid marker -> '?'
                    allg += dg if dg is not None else [-1] * len(parsers)
                syms = self._decode_unit(allg, len(line), key)
                out.append([w for w in "".join(syms).split(SPACE) if w])
        return out

    def key_bits(self, key):
        p = key.params
        dims = [int(x) for x in p["dims"]]
        bits = log2_falling(int(np.prod(dims)), len(self._symbols(p)))
        Lmax = max(int(x) for x in p["slot_len_probs"])
        for s, t in enumerate(key.data["slots"]):
            bits += code_table_bits(t, len(self._slot_glyphs(p, s)), max(Lmax, max(len(c) for c in t)))
        return bits

    def n_free_params(self, **params):
        p = self.params(**params)
        return len(self._symbols(p)) + int(p["letters_per_token"]) * sum(int(x) for x in p["dims"])
