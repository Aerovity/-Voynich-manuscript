"""Family 3: verbose substitution with respacing.

Each plaintext symbol (letters, plus a word-break symbol SPACE unless ``respace == "word"``) becomes a glyph string
of length 1-3 taken from one of ``n_tables`` tables. The table is chosen per symbol by ``table_rule``:

  cycle     table = position of the symbol in its line mod T   (a fixed rotation, like a volvelle)
  random    table drawn uniformly per symbol                   (dice / cards)
  previous  table = keyed function of the previous plaintext symbol (line start uses a keyed start table)

The union of all tables is ONE prefix-free code (every code string maps to exactly one symbol, whatever table it
came from), so decoding needs the key only, never the table sequence.

Respacing (``respace``) re-draws word breaks, so ciphertext tokens do not align with plaintext words:

  word      no respacing: one token per plaintext word (no SPACE symbol)
  pattern   tokens hold ``group_pattern`` symbols in rotation, e.g. [1, 2] -> 1 symbol, 2 symbols, 1, 2, ...
  symbols   number of symbols per token drawn i.i.d. from ``symbols_per_token``
  glyphs    glyph length of each token drawn from ``token_len_probs``; cuts may fall inside a code string

Respacing works within a line; line breaks are kept. In the non-word modes the plaintext word breaks travel inside
the glyph stream as the SPACE symbol (``space_mode = "encode"``); ``space_mode = "drop"`` omits them (lossy: the
letter stream of each line is recovered, word divisions are not). Decoding concatenates the tokens of a line,
parses with the union prefix code and splits on SPACE.
"""

from __future__ import annotations

import math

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
    random_prefix_code,
    register,
    sample_lengths,
)

START = "^"


@register
class Verbose(CipherFamily):
    name = "verbose"
    KEY_BITS_FORMULA = (
        "sum over the T*|S| codes of [log2(Lmax) + len*log2(q)]  (+ (|S|+1)*log2(T) for table_rule=previous); "
        "S = letters (+ SPACE unless respace=word)"
    )
    N_FREE_PARAMS_FORMULA = "T*|S| (+ |S|+1 for table_rule=previous)"
    SHAPING = (
        "glyphs", "n_tables", "code_len_probs", "table_rule", "respace", "group_pattern", "symbols_per_token",
        "token_len_probs", "space_mode",
    )
    DEFAULTS = {
        "glyphs": list(DEFAULT_GLYPHS),
        "plain_alphabet": list(DEFAULT_ALPHABET),
        "n_tables": 3,
        "code_len_probs": {"1": 0.25, "2": 0.5, "3": 0.25},
        "max_code_len": 3,
        "table_rule": "random",  # cycle | random | previous
        "respace": "pattern",  # word | pattern | symbols | glyphs
        "group_pattern": [1, 2],
        "symbols_per_token": {"1": 0.4, "2": 0.4, "3": 0.2},
        "token_len_probs": {"3": 0.2, "4": 0.3, "5": 0.3, "6": 0.2},
        "space_mode": "encode",  # encode | drop
    }

    @staticmethod
    def symbols(p: dict) -> list[str]:
        A = list(p["plain_alphabet"])
        if SPACE in A or START in A:
            raise CipherError("plain_alphabet may not contain ' ' or '^'")
        return A if p["respace"] == "word" or p["space_mode"] == "drop" else A + [SPACE]

    def _make_key(self, rng, p):
        glyphset(p["glyphs"])
        if p["table_rule"] not in ("cycle", "random", "previous"):
            raise CipherError(f"unknown table_rule {p['table_rule']!r}")
        if p["respace"] not in ("word", "pattern", "symbols", "glyphs"):
            raise CipherError(f"unknown respace {p['respace']!r}")
        S, T, q = self.symbols(p), int(p["n_tables"]), len(p["glyphs"])
        lens = kraft_repair(sample_lengths(rng, T * len(S), p["code_len_probs"]), q)
        if max(lens) > int(p["max_code_len"]):
            raise CipherError(
                f"{T} tables x {len(S)} symbols do not fit a prefix code of max length {p['max_code_len']} over "
                f"{q} glyphs; use fewer tables, more glyphs or longer codes"
            )
        codes = random_prefix_code(rng, lens, p["glyphs"])
        tables = [{s: codes[t * len(S) + i] for i, s in enumerate(S)} for t in range(T)]
        data = {"tables": tables}
        if p["table_rule"] == "previous":
            data["prev_table"] = {s: int(rng.integers(T)) for s in [START] + S}
        return data

    def lossy(self, key):
        return key.params["respace"] != "word" and key.params["space_mode"] == "drop"

    def recoverable(self, lines, key):
        if self.lossy(key):
            return [["".join(line)] if line else [] for line in lines]
        return [list(l) for l in lines]

    def encode(self, lines, key, rng, *, units=None):
        self._check(key)
        p = key.params
        check_plain(lines, p["plain_alphabet"])
        tables, T, rule = key.data["tables"], int(p["n_tables"]), p["table_rule"]
        prev_t = key.data.get("prev_table")
        word_mode = p["respace"] == "word"
        use_space = not word_mode and p["space_mode"] == "encode"
        out: Lines = []
        for line in lines:
            syms: list[str] = []
            bounds: list[int] = []  # symbol count of each word (word mode)
            for j, w in enumerate(line):
                if use_space and j > 0:
                    syms.append(SPACE)
                syms.extend(w)
                bounds.append(len(w))
            codes, prev = [], START
            for i, s in enumerate(syms):
                if rule == "cycle":
                    t = i % T
                elif rule == "random":
                    t = int(rng.integers(T))
                else:
                    t = prev_t[prev]
                codes.append(tables[t][s])
                prev = s
            out.append(self._cut(codes, bounds, p, rng))
        return out

    @staticmethod
    def _cut(codes: list[list[str]], bounds: list[int], p: dict, rng) -> list[str]:
        mode = p["respace"]
        toks: list[str] = []
        if not codes:
            return toks
        if mode == "word":
            k = 0
            for b in bounds:
                toks.append("".join(join(c) for c in codes[k : k + b]))
                k += b
            return toks
        if mode in ("pattern", "symbols"):
            i, j = 0, 0
            pat = [int(x) for x in p["group_pattern"]]
            while i < len(codes):
                n = pat[j % len(pat)] if mode == "pattern" else sample_lengths(rng, 1, p["symbols_per_token"])[0]
                j += 1
                toks.append("".join(join(c) for c in codes[i : i + n]))
                i += n
            return toks
        stream = [g for c in codes for g in c]
        i = 0
        while i < len(stream):
            n = sample_lengths(rng, 1, p["token_len_probs"])[0]
            toks.append(join(stream[i : i + n]))
            i += n
        return toks

    def _parser(self, key) -> PrefixParser:
        table = {}
        for tab in key.data["tables"]:
            for s, c in tab.items():
                table[tuple(c)] = s
        return PrefixParser(table)

    def decode(self, lines, key, *, units=None):
        self._check(key)
        p = key.params
        gs, parser = glyphset(p["glyphs"]), self._parser(key)
        out: Lines = []
        for line in lines:
            if p["respace"] == "word":
                out.append(["".join(UNKNOWN if s is None else s for s in parser.parse(gs.parse(t))) for t in line])
                continue
            gl = [g for t in line for g in gs.parse(t)]
            text = "".join(UNKNOWN if s is None else s for s in parser.parse(gl))
            if self.lossy(key):
                out.append([text] if text else [])
            else:
                out.append([w for w in text.split(SPACE) if w])
        return out

    def key_bits(self, key):
        p = key.params
        codes = [c for tab in key.data["tables"] for c in tab.values()]
        bits = code_table_bits(codes, len(p["glyphs"]), int(p["max_code_len"]))
        if "prev_table" in key.data:
            bits += len(key.data["prev_table"]) * math.log2(int(p["n_tables"]))
        return bits

    def n_free_params(self, **params):
        p = self.params(**params)
        S = self.symbols(p)
        n = int(p["n_tables"]) * len(S)
        return n + (len(S) + 1 if p["table_rule"] == "previous" else 0)
