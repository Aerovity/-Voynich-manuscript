"""Family 5: word-level codebook and word-class code.

codebook   every word type in ``vocab`` gets a distinct code group (one token). Unseen words (``unseen``):
             escape  an ESC code group token, then the word spelled as one token by a monoalphabetic letter
                     cipher (one glyph per letter); the token after ESC is always read as spelled. Exact.
             unk     every unseen word becomes the UNK code group; decodes to '?'. Lossy on unseen words.
           ``length_by_rank``: if true the sampled code lengths are sorted so frequent words get short groups.

wordclass  vocab words are assigned to ``n_classes`` classes (random, or ``classes`` = {word: class}); a token
           is class prefix (prefix-free code) + index of the word within its class written in base b = number
           of ``index_glyphs`` with a fixed width per class (ceil(log_b class size), >= 1). Unseen words:
             escape  ESC prefix + the word spelled monoalphabetically, in the same token. Exact.
             unk     the UNK prefix alone; decodes to '?'.
"""

from __future__ import annotations

import math

from .base import (
    DEFAULT_ALPHABET,
    DEFAULT_GLYPHS,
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
    log2_factorial,
    random_distinct_codes,
    random_prefix_code,
    register,
    sample_lengths,
)
from .substitution import mono_bits, mono_decode_token, mono_encode_word, mono_inverse, mono_table


def spell_unit_len(n_letters: int, q: int) -> int:
    """Smallest unit length u with q^u >= n_letters (the escape speller writes each letter as u glyphs)."""
    u = 1
    while q**u < n_letters:
        u += 1
    return u


def _oov_recoverable(lines: Lines, vocab: set, unseen: str) -> Lines:
    if unseen != "unk":
        return [list(l) for l in lines]
    return [[w if w in vocab else UNKNOWN for w in line] for line in lines]


@register
class Codebook(CipherFamily):
    name = "codebook"
    RECOVERABLE = "unseen=escape: everything. unseen=unk: every in-vocabulary word; unseen words -> '?'."
    KEY_BITS_FORMULA = (
        "sum over |V| + 2 code groups of [log2 Lmax + len*log2 q]  (+ log2(q^u!/(q^u-|A|)!) for the escape speller, u = min unit length with q^u >= |A|)"
    )
    N_FREE_PARAMS_FORMULA = "|V| + 2 (+ |A| with escape)"
    SHAPING = ("glyphs", "code_len_probs", "length_by_rank", "unseen")
    DEFAULTS = {
        "glyphs": list(DEFAULT_GLYPHS),
        "plain_alphabet": list(DEFAULT_ALPHABET),
        "vocab": None,
        "code_len_probs": {"2": 0.2, "3": 0.4, "4": 0.3, "5": 0.1},
        "length_by_rank": False,
        "unseen": "escape",  # escape | unk
    }

    def _make_key(self, rng, p):
        G = list(p["glyphs"])
        glyphset(G)
        if p["vocab"] is None:
            raise CipherError("codebook needs vocab=")
        if p["unseen"] not in ("escape", "unk"):
            raise CipherError(f"unknown unseen rule {p['unseen']!r}")
        V = list(p["vocab"])
        lens = sample_lengths(rng, len(V), p["code_len_probs"])
        if p["length_by_rank"]:
            lens = sorted(lens)
        codes = random_distinct_codes(rng, lens, G, G)
        taken = {tuple(c) for c in codes}
        esc, unk = random_distinct_codes(rng, sample_lengths(rng, 2, p["code_len_probs"]), G, G, taken)
        data = {"codes": dict(zip(V, codes)), "esc": esc, "unk": unk}
        if p["unseen"] == "escape":
            data["spell"] = mono_table(rng, p["plain_alphabet"], G, spell_unit_len(len(p["plain_alphabet"]), len(G)))
        return data

    def lossy(self, key):
        return key.params["unseen"] == "unk"

    def recoverable(self, lines, key):
        return _oov_recoverable(lines, set(key.data["codes"]), key.params["unseen"])

    def encode(self, lines, key, rng, *, units=None):
        self._check(key)
        check_plain(lines, key.params["plain_alphabet"])
        codes, esc, unk = key.data["codes"], join(key.data["esc"]), join(key.data["unk"])
        spell = key.data.get("spell")
        out: Lines = []
        for line in lines:
            toks = []
            for w in line:
                if w in codes:
                    toks.append(join(codes[w]))
                elif spell is not None:
                    toks += [esc, mono_encode_word(w, spell)]
                else:
                    toks.append(unk)
            out.append(toks)
        return out

    def decode(self, lines, key, *, units=None):
        self._check(key)
        inv = {join(c): w for w, c in key.data["codes"].items()}
        esc = join(key.data["esc"])
        spell = key.data.get("spell")
        sinv = mono_inverse(spell) if spell else None
        gs = glyphset(key.params["glyphs"])
        out: Lines = []
        for line in lines:
            words, i = [], 0
            while i < len(line):
                t = line[i]
                if t == esc and sinv is not None:
                    if i + 1 < len(line):
                        words.append(mono_decode_token(line[i + 1], sinv, gs, len(next(iter(spell.values())))))
                    i += 2
                    continue
                words.append(inv.get(t, UNKNOWN))
                i += 1
            out.append(words)
        return out

    def key_bits(self, key):
        p = key.params
        q = len(p["glyphs"])
        codes = list(key.data["codes"].values()) + [key.data["esc"], key.data["unk"]]
        Lmax = max([int(x) for x in p["code_len_probs"]] + [len(c) for c in codes])
        bits = code_table_bits(codes, q, Lmax)
        if "spell" in key.data:
            bits += mono_bits(len(p["plain_alphabet"]), q, spell_unit_len(len(p["plain_alphabet"]), q))
        return bits

    def n_free_params(self, **params):
        p = self.params(**params)
        return len(p["vocab"] or []) + 2 + (len(p["plain_alphabet"]) if p["unseen"] == "escape" else 0)


@register
class WordClass(CipherFamily):
    name = "wordclass"
    RECOVERABLE = Codebook.RECOVERABLE
    KEY_BITS_FORMULA = (
        "prefix code bits [sum (log2 Lmax + len*log2 q) over C+2 prefixes] + |V|*log2 C [class membership] "
        "+ sum_c log2(n_c!) [order within class] + log2(b!) [digit glyphs] (+ log2(q^u!/(q^u-|A|)!) with escape)"
    )
    N_FREE_PARAMS_FORMULA = "C + 2 + |V| (+ |A| with escape)"
    SHAPING = ("glyphs", "n_classes", "prefix_len_probs", "index_glyphs", "unseen", "class_assign")
    DEFAULTS = {
        "glyphs": list(DEFAULT_GLYPHS),
        "plain_alphabet": list(DEFAULT_ALPHABET),
        "vocab": None,
        "n_classes": 8,
        "class_assign": "random",  # random | given
        "classes": None,  # {word: class index} when class_assign == "given"
        "prefix_len_probs": {"1": 0.5, "2": 0.5},
        "index_glyphs": None,  # None -> all glyphs
        "unseen": "escape",
    }

    def _make_key(self, rng, p):
        G = list(p["glyphs"])
        glyphset(G)
        if p["vocab"] is None:
            raise CipherError("wordclass needs vocab=")
        V, C = list(p["vocab"]), int(p["n_classes"])
        if p["class_assign"] == "given":
            cls_of = [int(p["classes"][w]) for w in V]
        else:
            cls_of = [int(c) for c in rng.integers(C, size=len(V))]
        classes: list[list[str]] = [[] for _ in range(C)]
        for w, c in zip(V, cls_of):
            classes[c].append(w)
        classes = [[c[i] for i in rng.permutation(len(c))] for c in classes]
        lens = kraft_repair(sample_lengths(rng, C + 2, p["prefix_len_probs"]), len(G))
        prefixes = random_prefix_code(rng, lens, G)
        IG = list(p["index_glyphs"]) if p["index_glyphs"] is not None else G
        if len(IG) < 2:
            raise CipherError("need >= 2 index glyphs")
        digits = [IG[i] for i in rng.permutation(len(IG))]
        data = {"classes": classes, "prefixes": prefixes[:C], "esc": prefixes[C], "unk": prefixes[C + 1],
                "digits": digits}
        if p["unseen"] == "escape":
            data["spell"] = mono_table(rng, p["plain_alphabet"], G, spell_unit_len(len(p["plain_alphabet"]), len(G)))
        return data

    @staticmethod
    def _width(n: int, b: int) -> int:
        w = 1
        while b**w < n:
            w += 1
        return w

    def lossy(self, key):
        return key.params["unseen"] == "unk"

    def recoverable(self, lines, key):
        return _oov_recoverable(lines, {w for c in key.data["classes"] for w in c}, key.params["unseen"])

    def encode(self, lines, key, rng, *, units=None):
        self._check(key)
        check_plain(lines, key.params["plain_alphabet"])
        d = key.data
        b = len(d["digits"])
        where = {w: (ci, i) for ci, c in enumerate(d["classes"]) for i, w in enumerate(c)}
        spell = d.get("spell")
        out: Lines = []
        for line in lines:
            toks = []
            for w in line:
                if w in where:
                    ci, i = where[w]
                    wd = self._width(len(d["classes"][ci]), b)
                    digs = []
                    for _ in range(wd):
                        digs.append(d["digits"][i % b])
                        i //= b
                    toks.append(join(d["prefixes"][ci]) + join(digs[::-1]))
                elif spell is not None:
                    toks.append(join(d["esc"]) + mono_encode_word(w, spell))
                else:
                    toks.append(join(d["unk"]))
            out.append(toks)
        return out

    def decode(self, lines, key, *, units=None):
        self._check(key)
        d = key.data
        b = len(d["digits"])
        gs = glyphset(key.params["glyphs"])
        table = {tuple(c): ci for ci, c in enumerate(d["prefixes"])}
        table[tuple(d["esc"])] = "esc"
        table[tuple(d["unk"])] = "unk"
        parser = PrefixParser(table)
        dval = {g: i for i, g in enumerate(d["digits"])}
        sinv = mono_inverse(d["spell"]) if "spell" in d else None
        out: Lines = []
        for line in lines:
            words = []
            for t in line:
                gl = gs.parse(t)
                sym, j = parser.parse_one(gl, 0)
                rest = gl[j:]
                if sym is None:
                    words.append(UNKNOWN)
                elif sym == "esc":
                    words.append(mono_decode_token(join(rest), sinv, gs, len(next(iter(d["spell"].values())))) if sinv else UNKNOWN)
                elif sym == "unk":
                    words.append(UNKNOWN)
                else:
                    cl = d["classes"][sym]
                    if len(rest) != self._width(len(cl), b) or any(g not in dval for g in rest):
                        words.append(UNKNOWN)
                        continue
                    i = 0
                    for g in rest:
                        i = i * b + dval[g]
                    words.append(cl[i] if i < len(cl) else UNKNOWN)
            out.append(words)
        return out

    def key_bits(self, key):
        p, d = key.params, key.data
        q = len(p["glyphs"])
        C = int(p["n_classes"])
        pre = d["prefixes"] + [d["esc"], d["unk"]]
        bits = code_table_bits(pre, q, max([int(x) for x in p["prefix_len_probs"]] + [len(c) for c in pre]))
        nV = sum(len(c) for c in d["classes"])
        bits += nV * math.log2(C) + sum(log2_factorial(len(c)) for c in d["classes"])
        bits += log2_factorial(len(d["digits"]))
        if "spell" in d:
            bits += mono_bits(len(p["plain_alphabet"]), q, spell_unit_len(len(p["plain_alphabet"]), q))
        return bits

    def n_free_params(self, **params):
        p = self.params(**params)
        return int(p["n_classes"]) + 2 + len(p["vocab"] or []) + (
            len(p["plain_alphabet"]) if p["unseen"] == "escape" else 0
        )
