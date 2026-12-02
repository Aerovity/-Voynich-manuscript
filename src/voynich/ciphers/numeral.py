"""Family 11: positional-numeral code.

Every ciphertext token spells a number in a mixed-radix slot system: ``radices`` = [r_1, ..., r_k] (slot 1 most
significant, the "prefix" slot). Slot s writes its digit with its own prefix-free glyph table; if
``zero_empty[s]`` the digit 0 is written as nothing (an optional slot) - this needs ``slot_split = "disjoint"``
(each slot owns a disjoint random subset of the glyphs) so that a missing slot is recognisable. Number 0 is
never used (it could be an empty token). Numbers 1 .. prod(r)-1 index a table:

target = word    the table lists ``vocab`` words (``order``: random keyed assignment; rank = number is frequency
                 rank (1-based); alpha = alphabetical dictionary order) plus special entries. Unseen words:
                   spell  ESC token, one token per letter (letter entries), ESC token. Exact.
                   unk    the UNK number; decodes to '?'. Lossy on unseen words.
target = letter  each symbol (letters + SPACE between words) is one token; with ``homophonic`` all numbers are
                 shared out by symbol frequency and one is drawn per occurrence. Exact.
"""

from __future__ import annotations

import math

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
    apportion,
    check_plain,
    code_table_bits,
    freqs_for,
    glyphset,
    join,
    kraft_repair,
    log2_factorial,
    log2_falling,
    random_prefix_code,
    register,
    sample_lengths,
)

ESC, UNK, LET = "\x1bESC", "\x1bUNK", "\x1bL"  # internal table entries (cannot clash with words)


@register
class Numeral(CipherFamily):
    name = "numeral"
    RECOVERABLE = "everything, except unseen words under target=word, unseen=unk (-> '?')"
    KEY_BITS_FORMULA = (
        "sum over slot tables of sum_codes [log2 Lmax + len*log2 q_s] + log2(q!/prod q_s!) [disjoint split] + "
        "table assignment: random -> log2((N-1)!/(N-1-n)!), rank/alpha -> 0, homophonic letters -> "
        "log2((N-1)!) - sum log2(h!)"
    )
    N_FREE_PARAMS_FORMULA = "sum(radices) + number of table entries (0 for rank/alpha order)"
    SHAPING = ("glyphs", "radices", "slot_len_probs", "zero_empty", "slot_split", "target", "order", "homophonic")
    DEFAULTS = {
        "glyphs": list(DEFAULT_GLYPHS),
        "plain_alphabet": list(DEFAULT_ALPHABET),
        "radices": [5, 8, 6],
        "slot_len_probs": {"1": 0.7, "2": 0.3},
        "zero_empty": False,  # bool or list of bools per slot
        "slot_split": "disjoint",  # disjoint | shared
        "target": "word",  # word | letter
        "vocab": None,
        "order": "random",  # random | rank | alpha
        "unseen": "spell",  # spell | unk
        "homophonic": False,
        "letter_freqs": None,
    }

    @staticmethod
    def _ze(p) -> list[bool]:
        z = p["zero_empty"]
        k = len(p["radices"])
        return [bool(z)] * k if isinstance(z, bool) else [bool(x) for x in z]

    def _entries(self, p) -> list[str]:
        if p["target"] == "letter":
            return list(p["plain_alphabet"]) + [SPACE]
        if p["vocab"] is None:
            raise CipherError("target=word needs vocab=")
        V = list(p["vocab"])
        if p["order"] == "alpha":
            V = sorted(V)
        sp = [ESC] + [LET + a for a in p["plain_alphabet"]] if p["unseen"] == "spell" else [UNK]
        return V + sp

    def _make_key(self, rng, p):
        G = list(p["glyphs"])
        glyphset(G)
        R = [int(r) for r in p["radices"]]
        N = int(np.prod(R))
        ze = self._ze(p)
        if p["slot_split"] == "disjoint":
            if len(G) < 2 * len(R):
                raise CipherError("disjoint slot split needs >= 2 glyphs per slot")
            perm = [G[int(i)] for i in rng.permutation(len(G))]
            sizes = apportion(len(G), np.ones(len(R)), 2)
            sg, k = [], 0
            for s in sizes:
                sg.append(perm[k : k + s])
                k += s
        else:
            if any(ze):
                raise CipherError("zero_empty slots need slot_split='disjoint'")
            sg = [G for _ in R]
        tables = []
        for r, z, gl in zip(R, ze, sg):
            n = r - 1 if z else r
            lens = kraft_repair(sample_lengths(rng, n, p["slot_len_probs"]), len(gl))
            tables.append(random_prefix_code(rng, lens, gl))
        E = self._entries(p)
        if p["target"] == "letter":
            if p["homophonic"]:
                f = freqs_for(p["plain_alphabet"], p["letter_freqs"])
                w = np.concatenate([f * 0.85, [0.15]])
                counts = apportion(N - 1, w, 1)
            else:
                counts = [1] * len(E)
            if sum(counts) > N - 1:
                raise CipherError(f"{sum(counts)} numbers needed, only {N - 1} available")
            nums = [int(x) + 1 for x in rng.choice(N - 1, size=sum(counts), replace=False)]
            table, k = {}, 0
            for e, c in zip(E, counts):
                table[e] = nums[k : k + c]
                k += c
        else:
            if len(E) > N - 1:
                raise CipherError(f"{len(E)} table entries need more than prod(radices)-1 = {N - 1} numbers")
            if p["order"] == "random":
                nums = [int(x) + 1 for x in rng.choice(N - 1, size=len(E), replace=False)]
            else:
                nums = list(range(1, len(E) + 1))
            table = {e: [n] for e, n in zip(E, nums)}
        return {"slot_glyphs": sg, "slots": tables, "table": table}

    # -- number <-> token ------------------------------------------------------------------------------
    def _spell(self, n: int, key) -> str:
        R = [int(r) for r in key.params["radices"]]
        ze = self._ze(key.params)
        digs = []
        for r in reversed(R):
            digs.append(n % r)
            n //= r
        digs.reverse()
        out = []
        for s, d in enumerate(digs):
            if ze[s]:
                if d:
                    out.append(join(key.data["slots"][s][d - 1]))
            else:
                out.append(join(key.data["slots"][s][d]))
        return "".join(out)

    def _parsers(self, key):
        ze = self._ze(key.params)
        return [
            PrefixParser({tuple(c): (i + 1 if z else i) for i, c in enumerate(t)})
            for t, z in zip(key.data["slots"], ze)
        ]

    def _read(self, gl: list[str], key, parsers) -> int | None:
        R = [int(r) for r in key.params["radices"]]
        ze = self._ze(key.params)
        i, n = 0, 0
        for s, r in enumerate(R):
            d, j = parsers[s].parse_one(gl, i) if i < len(gl) else (None, i)
            if d is None:
                if not ze[s]:
                    return None
                d, j = 0, i
            n, i = n * r + d, j
        return n if i == len(gl) else None

    # -- encode / decode ----------------------------------------------------------------------------------
    def lossy(self, key):
        return key.params["target"] == "word" and key.params["unseen"] == "unk"

    def recoverable(self, lines, key):
        if not self.lossy(key):
            return [list(l) for l in lines]
        known = set(key.data["table"])
        return [[w if w in known else UNKNOWN for w in line] for line in lines]

    def encode(self, lines, key, rng, *, units=None):
        self._check(key)
        p = key.params
        check_plain(lines, p["plain_alphabet"])
        tab = key.data["table"]

        def tok(e):
            nums = tab[e]
            return self._spell(nums[int(rng.integers(len(nums)))] if len(nums) > 1 else nums[0], key)

        out: Lines = []
        for line in lines:
            toks = []
            if p["target"] == "letter":
                for j, w in enumerate(line):
                    if j:
                        toks.append(tok(SPACE))
                    toks += [tok(ch) for ch in w]
            else:
                for w in line:
                    if w in tab and w not in (ESC, UNK):
                        toks.append(tok(w))
                    elif p["unseen"] == "spell":
                        toks += [tok(ESC)] + [tok(LET + ch) for ch in w] + [tok(ESC)]
                    else:
                        toks.append(tok(UNK))
            out.append(toks)
        return out

    def decode(self, lines, key, *, units=None):
        self._check(key)
        gs = glyphset(key.params["glyphs"])
        parsers = self._parsers(key)
        inv = {n: e for e, ns in key.data["table"].items() for n in ns}
        out: Lines = []
        for line in lines:
            ents = []
            for t in line:
                n = self._read(gs.parse(t), key, parsers)
                ents.append(inv.get(n, UNKNOWN) if n is not None else UNKNOWN)
            if key.params["target"] == "letter":
                out.append([w for w in "".join(ents).split(SPACE) if w])
                continue
            words, spelling = [], None
            for e in ents:
                if e == ESC:
                    if spelling is None:
                        spelling = []
                    else:
                        words.append("".join(spelling) or UNKNOWN)
                        spelling = None
                elif spelling is not None:
                    spelling.append(e[len(LET):] if e.startswith(LET) else UNKNOWN)
                else:
                    words.append(UNKNOWN if e in (ESC, UNK) or e.startswith(LET) else e)
            if spelling:
                words.append("".join(spelling))
            out.append(words)
        return out

    def key_bits(self, key):
        p, d = key.params, key.data
        R = [int(r) for r in p["radices"]]
        N = int(np.prod(R))
        Lmax = max(int(x) for x in p["slot_len_probs"])
        bits = 0.0
        for t, gl in zip(d["slots"], d["slot_glyphs"]):
            bits += code_table_bits(t, len(gl), max(Lmax, max(len(c) for c in t)))
        if p["slot_split"] == "disjoint":
            bits += log2_factorial(len(p["glyphs"])) - sum(log2_factorial(len(g)) for g in d["slot_glyphs"])
        hs = [len(v) for v in d["table"].values()]
        if p["target"] == "letter":
            bits += log2_falling(N - 1, sum(hs)) - sum(log2_factorial(h) for h in hs)
        elif p["order"] == "random":
            bits += log2_falling(N - 1, len(hs))
        return bits

    def n_free_params(self, **params):
        p = self.params(**params)
        n = sum(int(r) for r in p["radices"])
        if p["target"] == "letter" or p["order"] == "random":
            n += len(self._entries(p))
        return n
