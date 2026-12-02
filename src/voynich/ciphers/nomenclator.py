"""Family 4: nomenclator (codebook for the N most frequent words + a letter cipher for the rest), optional
second (or K-th) key, and the miscopy noise channel (re-exported from base).

Code/letter separation (``code_marking``):
  reserved  ``n_code_glyphs`` glyphs are reserved (chosen by the key); every code group (and the switch
            marker) starts with a reserved glyph and the letter cipher never uses reserved glyphs, so a token is
            a code group iff its first glyph is reserved. Exactly decodable.
  none      code groups and the letter cipher share the full inventory; the decoder gives code groups priority.
            The encoder re-draws randomised letter-cipher output that collides with a code group (up to 50 times);
            residual collisions (always possible with a deterministic letter cipher) decode wrongly. Not exactly
            decodable; see ``RECOVERABLE``.

Residual (non-codebook) words are encoded by the letter family run by run: a maximal run of consecutive residual
words in a line is passed to the letter family as one mini-line, so a respacing verbose cipher re-cuts the run
freely; the decoder collects maximal runs of non-code tokens and decodes each run as one mini-line.

Key switching (``n_keys`` > 1): each key is an independent codebook + letter key over the same glyph sets.
``switch`` selects the active key: any rule of :mod:`switching` (per line, per page/section via ``units=``) or
``marker``: before each plaintext word, with probability ``switch_rate``, the encoder advances to the next key
(cyclically) and emits the marker token; the state persists across lines; the decoder advances on each marker.
"""

from __future__ import annotations

import math

from .base import (
    DEFAULT_ALPHABET,
    DEFAULT_GLYPHS,
    UNKNOWN,
    CipherError,
    CipherFamily,
    Key,
    Lines,
    check_plain,
    code_table_bits,
    get_family,
    glyphset,
    join,
    log2_comb,
    miscopy,  # noqa: F401  (re-export: the miscopy channel lives in base)
    random_distinct_codes,
    register,
    sample_lengths,
)
from .switching import LINE_RULES, SALT_BITS, line_keys, rule_bits


@register
class Nomenclator(CipherFamily):
    name = "nomenclator"
    RECOVERABLE = (
        "code_marking=reserved: everything. code_marking=none: everything except residual words whose letter-cipher "
        "token collides with a code group (decoded as the code word)."
    )
    KEY_BITS_FORMULA = (
        "log2 C(q, r) [reserved set] + code bits of marker + sum over keys k of [ sum_codes (log2 Lmax + len*log2 q) "
        "+ letter_family.key_bits(letter key k) ] + 32 if a hash switch rule is used"
    )
    N_FREE_PARAMS_FORMULA = "sum over keys of (N + letter_family.n_free_params) + r + 1"
    SHAPING = (
        "glyphs", "n_codewords", "code_len_probs", "letter_family", "letter_params", "n_keys", "switch",
        "switch_rate", "code_marking", "n_code_glyphs",
    )
    DEFAULTS = {
        "glyphs": list(DEFAULT_GLYPHS),
        "plain_alphabet": list(DEFAULT_ALPHABET),
        "vocab": None,  # word types in descending frequency; the first n_codewords get code groups
        "n_codewords": 50,
        "code_len_probs": {"2": 0.3, "3": 0.4, "4": 0.3},
        "letter_family": "mono",
        "letter_params": {},
        "n_keys": 1,
        "switch": "none",  # none | line_cycle | line_hash | unit_cycle | unit_hash | marker
        "switch_rate": 0.05,
        "code_marking": "reserved",  # reserved | none
        "n_code_glyphs": 4,
    }

    def _make_key(self, rng, p):
        G = list(p["glyphs"])
        glyphset(G)
        if p["vocab"] is None:
            raise CipherError("nomenclator needs vocab= (word types in descending frequency)")
        if p["switch"] not in LINE_RULES + ("marker",):
            raise CipherError(f"unknown switch {p['switch']!r}")
        if p["code_marking"] not in ("reserved", "none"):
            raise CipherError(f"unknown code_marking {p['code_marking']!r}")
        words = list(p["vocab"])[: int(p["n_codewords"])]
        if p["code_marking"] == "reserved":
            r = int(p["n_code_glyphs"])
            if not 1 <= r < len(G):
                raise CipherError("need 1 <= n_code_glyphs < q")
            idx = sorted(int(i) for i in rng.choice(len(G), size=r, replace=False))
            reserved = [G[i] for i in idx]
            letter_glyphs = [g for g in G if g not in reserved]
            first = reserved
        else:
            reserved, letter_glyphs, first = [], G, G
        lf = get_family(p["letter_family"])
        lp = {**p["letter_params"], "glyphs": letter_glyphs, "plain_alphabet": list(p["plain_alphabet"])}
        taken: set = set()
        marker = random_distinct_codes(rng, sample_lengths(rng, 1, p["code_len_probs"]), first, G, taken)[0]
        taken.add(tuple(marker))
        keys = []
        for _ in range(int(p["n_keys"])):
            lens = sample_lengths(rng, len(words), p["code_len_probs"])
            codes = random_distinct_codes(rng, lens, first, G, taken)
            taken.update(tuple(c) for c in codes)
            keys.append({"codebook": dict(zip(words, codes)), "letter_key": lf.random_key(rng, **lp).to_dict()})
        return {"reserved": reserved, "marker": marker, "keys": keys, "salt": int(rng.integers(2**31))}

    # -- helpers ---------------------------------------------------------------------------------------------
    def _letter(self, key):
        lf = get_family(key.params["letter_family"])
        return lf, [Key.from_dict(k["letter_key"]) for k in key.data["keys"]]

    def decodable(self, key):
        lf, lks = self._letter(key)
        return key.params["code_marking"] == "reserved" and all(lf.decodable(k) for k in lks)

    def lossy(self, key):
        lf, lks = self._letter(key)
        return any(lf.lossy(k) for k in lks)

    def _line_keys(self, n, key, units):
        p = key.params
        if p["switch"] == "marker":
            return None
        return line_keys(n, p["switch"], int(p["n_keys"]), key.data["salt"], units)

    # -- encode / decode ----------------------------------------------------------------------------------
    def encode(self, lines, key, rng, *, units=None):
        self._check(key)
        p = key.params
        check_plain(lines, p["plain_alphabet"])
        lf, lks = self._letter(key)
        books = [k["codebook"] for k in key.data["keys"]]
        marker = join(key.data["marker"])
        allcodes = {join(c) for b in books for c in b.values()} | {marker}
        lk_of_line = self._line_keys(len(lines), key, units)
        K, rate = int(p["n_keys"]), float(p["switch_rate"])
        state = 0
        out: Lines = []
        for li, line in enumerate(lines):
            toks: list[str] = []
            run: list[str] = []
            k = state if lk_of_line is None else lk_of_line[li]
            for w in line:
                if lk_of_line is None and K > 1 and rng.random() < rate:
                    if run:
                        toks.extend(self._enc_run(run, lf, lks[k], allcodes, rng))
                        run = []
                    k = (k + 1) % K
                    toks.append(marker)
                if w in books[k]:
                    if run:
                        toks.extend(self._enc_run(run, lf, lks[k], allcodes, rng))
                        run = []
                    toks.append(join(books[k][w]))
                else:
                    run.append(w)
            if run:
                toks.extend(self._enc_run(run, lf, lks[k], allcodes, rng))
            state = k
            out.append(toks)
        return out

    def _enc_run(self, run, lf, lk, allcodes, rng):
        for _ in range(50):
            toks = lf.encode([list(run)], lk, rng)[0]
            if not any(t in allcodes for t in toks):
                return toks
        return toks

    def decode(self, lines, key, *, units=None):
        self._check(key)
        p = key.params
        lf, lks = self._letter(key)
        gs = glyphset(p["glyphs"])
        invs = [{join(c): w for w, c in k["codebook"].items()} for k in key.data["keys"]]
        marker = join(key.data["marker"])
        reserved = set(key.data["reserved"])
        lk_of_line = self._line_keys(len(lines), key, units)
        K = int(p["n_keys"])
        state = 0
        out: Lines = []
        for li, line in enumerate(lines):
            k = state if lk_of_line is None else lk_of_line[li]
            words: list[str] = []
            run: list[str] = []

            def flush(k):
                if run:
                    words.extend(lf.decode([list(run)], lks[k])[0])
                    run.clear()

            for t in line:
                if lk_of_line is None and t == marker:
                    flush(k)
                    k = (k + 1) % K
                elif t in invs[k]:
                    flush(k)
                    words.append(invs[k][t])
                elif reserved and t and gs.parse(t)[0] in reserved:
                    flush(k)
                    words.append(UNKNOWN)
                else:
                    run.append(t)
            flush(k)
            state = k
            out.append(words)
        return out

    def key_bits(self, key):
        p = key.params
        q = len(p["glyphs"])
        lf, lks = self._letter(key)
        allc = [key.data["marker"]] + [c for k in key.data["keys"] for c in k["codebook"].values()]
        Lmax = max([int(x) for x in p["code_len_probs"]] + [len(c) for c in allc])
        bits = code_table_bits([key.data["marker"]], q, Lmax) if int(p["n_keys"]) > 1 and p["switch"] == "marker" else 0.0
        if key.data["reserved"]:
            bits += log2_comb(q, len(key.data["reserved"]))
        for k, lk in zip(key.data["keys"], lks):
            bits += code_table_bits(list(k["codebook"].values()), q, Lmax) + lf.key_bits(lk)
        return bits + rule_bits(p["switch"])

    def n_free_params(self, **params):
        p = self.params(**params)
        lf = get_family(p["letter_family"])
        G = list(p["glyphs"])
        r = int(p["n_code_glyphs"]) if p["code_marking"] == "reserved" else 0
        lp = {**p["letter_params"], "glyphs": G[r:], "plain_alphabet": list(p["plain_alphabet"])}
        n_words = min(int(p["n_codewords"]), len(p["vocab"] or []))
        return int(p["n_keys"]) * (n_words + lf.n_free_params(**lp)) + r + 1


def word_accuracy(plain: Lines, decoded: Lines) -> float:
    """Fraction of plaintext words recovered in order (difflib matching blocks per line, summed)."""
    import difflib

    hit = tot = 0
    for a, b in zip(plain, decoded):
        tot += len(a)
        sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
        hit += sum(m.size for m in sm.get_matching_blocks())
    return hit / tot if tot else 1.0
