"""Family 9: syllabic mapping.

Each plaintext word is cut deterministically into chunks of type V, C, CV or CVC (``syllabify``): a consonant
followed by a vowel opens a CV chunk; the CV chunk takes a following consonant as coda (CVC) only if that
consonant is not itself followed by a vowel; a vowel without onset is a V chunk (no coda); any other consonant is
a C chunk. Every possible chunk over the plaintext alphabet gets its own glyph group from one prefix-free code
whose lengths are set by chunk type (``type_len``; lengthened where needed to satisfy the Kraft inequality).
One ciphertext token per word (concatenated groups). Exact.
"""

from __future__ import annotations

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
    random_prefix_code,
    register,
)


def syllabify(word: str, vowels) -> list[str]:
    V = set(vowels)
    out, i, n = [], 0, len(word)
    while i < n:
        c = word[i]
        if c in V:
            out.append(c)
            i += 1
        elif i + 1 < n and word[i + 1] in V:
            if i + 2 < n and word[i + 2] not in V and not (i + 3 < n and word[i + 3] in V):
                out.append(word[i : i + 3])
                i += 3
            else:
                out.append(word[i : i + 2])
                i += 2
        else:
            out.append(c)
            i += 1
    return out


def chunk_type(ch: str, vowels) -> str:
    return "".join("V" if c in vowels else "C" for c in ch)


@register
class Syllabic(CipherFamily):
    name = "syllabic"
    KEY_BITS_FORMULA = "sum over all |V|+|C|+|C||V|+|C|^2|V| chunk codes of [log2 Lmax + len*log2 q]"
    N_FREE_PARAMS_FORMULA = "|V| + |C| + |C||V| + |C|^2|V|"
    SHAPING = ("glyphs", "type_len", "vowels")
    DEFAULTS = {
        "glyphs": list(DEFAULT_GLYPHS),
        "plain_alphabet": list(DEFAULT_ALPHABET),
        "vowels": list("aeiou"),
        "type_len": {"V": 1, "C": 1, "CV": 2, "CVC": 3},
    }

    @staticmethod
    def chunks(p) -> list[str]:
        V = [a for a in p["plain_alphabet"] if a in p["vowels"]]
        C = [a for a in p["plain_alphabet"] if a not in p["vowels"]]
        if not V:
            raise CipherError("no vowels in plain_alphabet")
        return V + C + [c + v for c in C for v in V] + [c + v + d for c in C for v in V for d in C]

    def _make_key(self, rng, p):
        glyphset(p["glyphs"])
        ch = self.chunks(p)
        vs = set(p["vowels"])
        lens = kraft_repair([int(p["type_len"][chunk_type(c, vs)]) for c in ch], len(p["glyphs"]))
        return {"codes": dict(zip(ch, random_prefix_code(rng, lens, p["glyphs"])))}

    def encode(self, lines, key, rng, *, units=None):
        self._check(key)
        check_plain(lines, key.params["plain_alphabet"])
        codes, vs = key.data["codes"], key.params["vowels"]
        return [["".join(join(codes[c]) for c in syllabify(w, vs)) for w in line] for line in lines]

    def decode(self, lines, key, *, units=None):
        self._check(key)
        parser = PrefixParser({tuple(c): s for s, c in key.data["codes"].items()})
        gs = glyphset(key.params["glyphs"])
        return [["".join(UNKNOWN if s is None else s for s in parser.parse(gs.parse(t))) for t in line]
                for line in lines]

    def key_bits(self, key):
        codes = list(key.data["codes"].values())
        return code_table_bits(codes, len(key.params["glyphs"]))

    def n_free_params(self, **params):
        return len(self.chunks(self.params(**params)))
