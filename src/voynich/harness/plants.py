"""Matched planted ciphers for calibrating decoding attacks (task W2-h2).

A *plant* is real-language plaintext enciphered with a ``voynich.ciphers`` family whose shaping parameters were
chosen by a seeded random search to minimise the fingerprint distance (``voynich.stats.fingerprint``) between the
ciphertext and the manuscript's FIT pages. Output is a list of ``voynich.types.Page`` in EVA, copying the page /
line skeleton of the FIT pages (pages, loci, tokens per locus as far as the cipher allows).

Glyph handling. The cipher works on the manuscript's composite glyphs (``voynich.glyphs.to_glyphs(.., "composite")``;
all composite glyphs with >= 20 FIT occurrences are single characters such as ``o``, ``C``, ``N``). A cipher token
(a string of composite characters) is written to the page in EVA by expanding ``C -> ch``, ``N -> iin`` etc.
Because the composite parse is greedy (``e`` + ``e`` is read back as ``E``, ``i`` + ``n`` as ``I``), a small share of
written tokens re-parse to a different composite sequence than was emitted ("collisions"). The key file stores
the emitted cipher tokens; ``eva_to_cipher_token`` is what a decoder sees. The collision share is reported.

Plaintext is filled line by line: for a skeleton locus with n tokens, round(n / r) plaintext words are taken
(error-diffusion rounding, at least 1 word when n > 0), r = cipher tokens per plaintext word measured by a pilot
encode with the same key. Each output locus therefore corresponds to exactly one plaintext line, which is what
the key file records for scoring recovery.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence
from typing import Any

import numpy as np

from voynich.ciphers import CipherError, get_family
from voynich.glyphs import COMPOSITE_RULES, to_glyphs
from voynich.types import Locus, Page

__all__ = [
    "COMPOSITE_TO_EVA", "glyph_inventory", "cipher_token_to_eva", "eva_to_cipher_token", "skeleton_counts",
    "trim_pages", "fill_skeleton", "plain_lines_for_counts", "sample_params", "make_key", "encode_on_skeleton",
    "FAMILY_GROUPS",
]

COMPOSITE_TO_EVA: dict[str, str] = {dst: src for src, dst in COMPOSITE_RULES}

# search groups: the 4th group draws from both slot-built families
FAMILY_GROUPS: dict[str, tuple[str, ...]] = {
    "homophonic": ("homophonic",),
    "verbose": ("verbose",),
    "nomenclator": ("nomenclator",),
    "slotted": ("numeral", "fractionation"),
}


# ---- glyphs -----------------------------------------------------------------------------------------------

def glyph_inventory(pages: Sequence[Page], min_count: int = 20, exclude: Sequence[str] = ("?",)) -> list[tuple[str, int]]:
    """Composite glyphs with >= min_count occurrences in ``pages``, most frequent first. ``?`` (illegible) is
    excluded by default. Raises if a kept glyph is not a single character (the cipher needs one char per glyph)."""
    c = Counter(g for p in pages for l in p.loci for t in l.tokens for g in to_glyphs(t, "composite"))
    inv = [(g, n) for g, n in sorted(c.items(), key=lambda x: (-x[1], x[0])) if n >= min_count and g not in exclude]
    bad = [g for g, _ in inv if len(g) != 1]
    if bad:
        raise ValueError(f"multi-character composite glyphs in inventory: {bad}")
    return inv


def cipher_token_to_eva(token: str) -> str:
    """Cipher token (one char per composite glyph) -> EVA string."""
    return "".join(COMPOSITE_TO_EVA.get(ch, ch) for ch in token)


def eva_to_cipher_token(eva: str) -> str:
    """EVA token -> cipher token as a decoder sees it (composite re-parse)."""
    return "".join(to_glyphs(eva, "composite"))


# ---- skeleton ---------------------------------------------------------------------------------------------

def skeleton_counts(pages: Sequence[Page]) -> list[int]:
    """Tokens per locus, reading order."""
    return [len(l.tokens) for p in pages for l in p.loci]


def trim_pages(pages: Sequence[Page], max_tokens: int) -> list[Page]:
    """Leading pages of ``pages`` up to about ``max_tokens`` tokens (whole pages)."""
    out, n = [], 0
    for p in pages:
        if n >= max_tokens:
            break
        out.append(p)
        n += sum(len(l.tokens) for l in p.loci)
    return out


def fill_skeleton(pages: Sequence[Page], token_lines: Sequence[Sequence[str]], prefix: str) -> list[Page]:
    """New pages with the skeleton of ``pages`` (one token line per locus, reading order). Folios are
    ``{prefix}_p{index:03d}``; quire, bifolio, section, currier, hand and locus types are copied; separators '.'."""
    n_loci = sum(len(p.loci) for p in pages)
    if len(token_lines) != n_loci:
        raise ValueError(f"{len(token_lines)} token lines for {n_loci} loci")
    out, k = [], 0
    for i, p in enumerate(pages):
        folio = f"{prefix}_p{i + 1:03d}"
        loci = []
        for j, l in enumerate(p.loci):
            toks = tuple(token_lines[k])
            k += 1
            loci.append(Locus(locus_id=f"{folio}.{j + 1}", locus_type=l.locus_type, unit_flag=l.unit_flag,
                              tokens=toks, seps=tuple("." for _ in toks[1:]), raw=".".join(toks)))
        out.append(Page(folio=folio, quire=p.quire, bifolio=p.bifolio, section=p.section, currier=p.currier,
                        hand=p.hand, loci=tuple(loci)))
    return out


def plain_lines_for_counts(words: Sequence[str], counts: Sequence[int], ratio: float, start: int = 0
                           ) -> tuple[list[list[str]], int]:
    """Cut ``words[start:]`` into one plaintext line per skeleton count: round(n / ratio) words with error
    diffusion, >= 1 word when n > 0. Returns (lines, next start). Raises if the words run out."""
    lines, i, carry = [], start, 0.0
    for n in counts:
        if n == 0:
            lines.append([])
            continue
        want = n / ratio + carry
        k = max(1, int(math.floor(want + 0.5)))
        carry = want - k
        if i + k > len(words):
            raise ValueError("plaintext exhausted")
        lines.append(list(words[i:i + k]))
        i += k
    return lines, i


# ---- shaping parameter draws -----------------------------------------------------------------------------

def _dirichlet_probs(rng, keys, alpha=1.0) -> dict:
    w = rng.dirichlet(np.full(len(keys), alpha))
    return {str(k): float(round(x, 4)) for k, x in zip(keys, w)}


def sample_params(group: str, rng: np.random.Generator, inventory: Sequence[str], alphabet: Sequence[str],
                  letter_freqs: dict, vocab: Sequence[str]) -> dict:
    """One random draw of shaping parameters for search group ``group``. Returns {"family", "n_glyphs",
    "params"} where params are the keyword arguments of ``random_key`` (vocab and glyphs added by make_key)."""
    fam = str(rng.choice(FAMILY_GROUPS[group]))
    A = len(alphabet)
    q_all = len(inventory)
    k = int(rng.integers(min(14, q_all), q_all + 1))
    p: dict[str, Any] = {}
    if fam == "homophonic":
        u = int(rng.choice([1, 2], p=[0.5, 0.5]))
        if u == 1:
            k = int(rng.integers(max(A, min(20, q_all)), q_all + 1)) if q_all >= A else q_all
        Q = k ** u
        hmax = Q if u == 1 else min(Q, 400)
        H = int(rng.integers(A, hmax + 1)) if hmax > A else A
        N = int(rng.integers(0, min(Q - H, 40) + 1)) if Q > H else 0
        p = {"unit_len": u, "n_homophones": H, "n_nulls": N, "letter_freqs": letter_freqs,
             "homophone_choice": str(rng.choice(["uniform", "cycle"]))}
        if N > 0:
            p["null_rate"] = float(round(rng.uniform(0, 0.3), 3))
            p["null_token_rate"] = float(round(rng.uniform(0, 0.25), 3))
            lens = [1, 2] if u == 2 else [1, 2, 3, 4]
            p["null_token_len_probs"] = _dirichlet_probs(rng, lens)
    elif fam == "verbose":
        respace = str(rng.choice(["word", "pattern", "symbols", "glyphs"]))
        p = {"n_tables": int(rng.integers(1, 5)), "code_len_probs": _dirichlet_probs(rng, [1, 2, 3]),
             "max_code_len": 4, "table_rule": str(rng.choice(["cycle", "random", "previous"])), "respace": respace}
        if respace == "pattern":
            p["group_pattern"] = [int(x) for x in rng.integers(1, 4, size=int(rng.integers(1, 4)))]
        elif respace == "symbols":
            p["symbols_per_token"] = _dirichlet_probs(rng, [1, 2, 3])
        elif respace == "glyphs":
            lo = int(rng.integers(1, 4))
            p["token_len_probs"] = _dirichlet_probs(rng, list(range(lo, lo + int(rng.integers(3, 6)))), 2.0)
    elif fam == "nomenclator":
        n_keys = int(rng.integers(1, 4))
        marking = str(rng.choice(["reserved", "none"]))
        r = int(rng.integers(1, 5))
        free = k - (r if marking == "reserved" else 0)
        lf = str(rng.choice(["mono", "homophonic"]))
        lu = 1 if free >= A + 1 and rng.random() < 0.5 else 2
        if lu == 1 and free < A:
            lu = 2
        if lf == "mono":
            lp = {"unit_len": lu}
        else:
            Q = free ** lu
            hmax = Q if lu == 1 else min(Q, 300)
            lp = {"unit_len": lu, "n_homophones": int(rng.integers(A, hmax + 1)) if hmax > A else A,
                  "letter_freqs": letter_freqs}
        lo = int(rng.integers(2, 4))  # length-1 code groups make random_distinct_codes very slow
        p = {"n_codewords": int(round(math.exp(rng.uniform(math.log(10), math.log(min(600, len(vocab))))))),
             "code_len_probs": _dirichlet_probs(rng, list(range(lo, lo + int(rng.integers(2, 5))))),
             "letter_family": lf, "letter_params": lp, "n_keys": n_keys,
             "switch": "none" if n_keys == 1 else str(rng.choice(["line_cycle", "line_hash", "marker"])),
             "switch_rate": float(round(rng.uniform(0.01, 0.2), 3)), "code_marking": marking, "n_code_glyphs": r}
    elif fam == "numeral":
        n_slots = int(rng.integers(2, 4))
        target = str(rng.choice(["word", "letter"]))
        radices = [int(x) for x in rng.integers(2, 11 if target == "letter" else 21, size=n_slots)]
        if target == "letter" and int(np.prod(radices)) < A + 2:
            radices = [max(r, 6) for r in radices]
        if target == "word" and int(np.prod(radices)) < A + 2 + 20:
            radices = [max(r, 10) for r in radices]
        split = str(rng.choice(["disjoint", "shared"]))
        p = {"radices": radices, "slot_len_probs": _dirichlet_probs(rng, [1, 2, 3]),
             "zero_empty": bool(rng.random() < 0.5) if split == "disjoint" else False, "slot_split": split,
             "target": target, "order": str(rng.choice(["random", "rank"])), "homophonic": bool(rng.random() < 0.5),
             "letter_freqs": letter_freqs}
    elif fam == "fractionation":
        need = A + 1
        options = [d for d in ([3, 3, 3], [5, 6], [6, 5], [6, 6], [4, 4, 2], [3, 3, 4], [2, 2, 2, 4], [7, 4])
                   if int(np.prod(d)) >= need]
        dims = list(options[int(rng.integers(len(options)))])
        p = {"dims": dims, "letters_per_token": int(rng.choice([1, 1, 2])),
             "mix": "bifid" if len(set(dims)) == 1 and rng.random() < 0.5 else "none",
             "slot_len_probs": _dirichlet_probs(rng, [1, 2, 3]), "word_breaks": str(rng.choice(["word", "space"]))}
    else:
        raise ValueError(f"unknown family {fam!r}")
    return {"family": fam, "n_glyphs": k, "params": p}


def make_key(draw: dict, rng: np.random.Generator, inventory: Sequence[str], alphabet: Sequence[str],
             vocab: Sequence[str]):
    """Key for a draw (glyphs = the n_glyphs most frequent inventory glyphs)."""
    fam = get_family(draw["family"])
    kw = dict(draw["params"])
    kw["glyphs"] = list(inventory[: draw["n_glyphs"]])
    kw["plain_alphabet"] = list(alphabet)
    if draw["family"] == "nomenclator":
        kw["vocab"] = list(vocab)
    elif draw["family"] == "numeral":
        # word target: the table holds the most frequent words that fit (numbers 1..prod-1, minus the speller)
        n_fit = int(np.prod(kw["radices"])) - 1 - (1 + len(alphabet))
        kw["vocab"] = list(vocab)[: max(0, n_fit)]
    return fam, fam.random_key(rng, **kw)


def encode_on_skeleton(fam, key, words: Sequence[str], counts: Sequence[int], rng: np.random.Generator,
                       start: int = 0, pilot_words: int = 400) -> dict:
    """Pilot-encode to get tokens per word, cut plaintext to the skeleton, encode. Returns plain lines,
    cipher lines (cipher tokens), EVA lines, ratio, next word index."""
    pw = list(words[start:start + pilot_words])
    pilot = [pw[i:i + 8] for i in range(0, len(pw), 8)]
    ct = fam.encode(pilot, key, np.random.default_rng(rng.integers(2**32)))
    ratio = max(sum(len(l) for l in ct) / max(1, len(pw)), 1e-3)
    plain, nxt = plain_lines_for_counts(words, counts, ratio, start)
    cipher = fam.encode(plain, key, rng)
    eva = [[cipher_token_to_eva(t) for t in l] for l in cipher]
    return {"plain": plain, "cipher": cipher, "eva": eva, "ratio": ratio, "next": nxt}


def collision_share(cipher: Sequence[Sequence[str]], eva: Sequence[Sequence[str]]) -> float:
    """Share of tokens whose EVA form re-parses to a different composite sequence than was emitted."""
    n = bad = 0
    for cl, el in zip(cipher, eva):
        for c, e in zip(cl, el):
            n += 1
            bad += eva_to_cipher_token(e) != c
    return bad / n if n else float("nan")


__all__ += ["collision_share", "CipherError"]


def reparse_failures(glyphs: Sequence[str], order: int = 3) -> list[tuple[str, ...]]:
    """All glyph tuples of length 2..order whose joined EVA string re-parses to a different composite sequence."""
    import itertools

    bad = []
    for n in range(2, order + 1):
        for tup in itertools.product(glyphs, repeat=n):
            if to_glyphs("".join(COMPOSITE_TO_EVA.get(g, g) for g in tup), "composite") != list(tup):
                bad.append(tup)
    return bad


def collision_free_inventory(glyphs: Sequence[str]) -> tuple[list[str], list[str]]:
    """Drop glyphs (greedily, the one in most failing pairs/triples first) until every pair and triple of the
    remaining inventory survives the EVA -> composite re-parse. Returns (kept in input order, dropped)."""
    keep, dropped = list(glyphs), []
    while True:
        bad = reparse_failures(keep, 3)
        if not bad:
            return keep, dropped
        c = Counter(g for tup in bad for g in tup)
        worst = max(keep, key=lambda g: (c[g], -keep.index(g)))
        keep.remove(worst)
        dropped.append(worst)


__all__ += ["reparse_failures", "collision_free_inventory"]
