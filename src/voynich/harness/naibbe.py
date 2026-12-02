"""Naibbe cipher (Greshko 2025) re-implemented for planted positive controls (task W2-h3).

Source: vendor/naibbe-cipher/ (Greshko, M. A. 2025, "The Naibbe cipher: a substitution cipher that
encrypts Latin and Italian as Voynich Manuscript-like ciphertext", Cryptologia,
https://doi.org/10.1080/01611194.2025.2566408).

Licence notice of the vendored code (reproduced as required):

    Copyright (c) 2025, Michael A. Greshko.
    Permission is hereby granted, free of charge, to any person obtaining a copy of this software,
    datasets, and associated documentation files (the "Software and Datasets"), to deal in the
    Software and Datasets without restriction, including without limitation the rights to use, copy,
    modify, merge, publish, distribute, sublicense, and/or sell copies of the Software and Datasets,
    and to permit persons to whom the Software is furnished to do so, subject to the following
    conditions:
    - The above copyright notice and this permission notice shall be included in all copies or
      substantial portions of the Software and Datasets.
    - Any publications making use of the Software and Datasets, or any substantial portions thereof,
      shall cite the Software and Datasets's original publication (Greshko 2025, above).
    THE SOFTWARE AND DATASETS ARE PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED,
    INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE
    AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
    DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT
    OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE AND DATASETS.

Where each piece comes from:
- glyph tables (414 entries, code ``{state}_{table}_{letter}`` -> EVA string): read at run time from
  ``vendor/naibbe-cipher/references/naibbe_tables.csv`` (not copied into this file).
- table names, card weights (52- and 78-card decks), respacing rule (P(unigram) = 17/36), the
  unigram-collision retry (``UNAMBIGUOUS``) and plaintext cleaning (j->i, k->c, w->uu): ``naibbe.py``.
- 78-card deck default, cross-bigram collision check and ``MAX_BIGRAM_RETRIES = 10000``: ``naibbe_v2.py``.
- decoding (unigram lookup first, then prefix/suffix split): ``decrypt_naibbe.py``; here as an exact
  dictionary lookup over every producible token.

Random draws are made from a ``random.Random`` in exactly the order of the vendored code (respacing
``random()`` calls for the whole line, then a deck ``shuffle``, then one card per table choice with a
fresh shuffled deck when exhausted), so ``random.Random(s)`` here reproduces ``random.seed(s)`` there.
"""

from __future__ import annotations

import csv
import random
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

__all__ = ["VENDOR_DIR", "TABLES_CSV", "ALPHABET", "TABLES", "STATES", "CARD_WEIGHTS", "CLEAN_MAP",
           "load_glyph_map", "clean_text", "NaibbeCipher"]

VENDOR_DIR = Path(__file__).resolve().parents[3] / "vendor" / "naibbe-cipher"
TABLES_CSV = VENDOR_DIR / "references" / "naibbe_tables.csv"
ALPHABET = tuple("abcdefghilmnopqrstuvxyz")          # the 23 letters present in naibbe_tables.csv
TABLES = ("alpha", "beta1", "beta2", "beta3", "gamma1", "gamma2")
STATES = ("unigram", "prefix", "suffix")
CARD_WEIGHTS = {
    52: {"alpha": 20, "beta1": 8, "beta2": 8, "beta3": 8, "gamma1": 4, "gamma2": 4},
    78: {"alpha": 28, "beta1": 14, "beta2": 11, "beta3": 11, "gamma1": 7, "gamma2": 7},
}
CLEAN_MAP = {"w": "uu", "j": "i", "k": "c"}           # naibbe.clean_line


def load_glyph_map(path: Path = TABLES_CSV) -> dict[str, str]:
    """code -> EVA glyph string, from the vendored CSV."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {row["code"]: row["glyphs"] for row in csv.DictReader(f)}


_LIGATURES = {"æ": "ae", "Æ": "ae", "œ": "oe", "Œ": "oe", "ð": "d", "Ð": "d", "þ": "th", "Þ": "th",
              "ł": "l", "Ł": "l", "ß": "ss", "ø": "o", "Ø": "o"}


def clean_text(text: str) -> str:
    """Same as vendored ``naibbe.clean_line``: strip diacritics (NFD), expand ligatures, keep letters,
    then w->uu, j->i, k->c, lower case. Any remaining character outside the 23-letter alphabet is
    dropped (the vendored code would pass it through as an unknown code)."""
    nfd = unicodedata.normalize("NFD", text)
    s = "".join(c for c in nfd if unicodedata.category(c) != "Mn")
    s = "".join(_LIGATURES.get(c, c) for c in s)
    s = "".join(c for c in s if c.isalpha()).upper().replace("W", "UU").replace("J", "I").replace("K", "C")
    return "".join(c for c in s.lower() if c in ALPHABET)


@dataclass
class NaibbeCipher:
    glyph_map: dict[str, str] = field(default_factory=load_glyph_map)
    deck_size: int = 78            # 78 = naibbe_v2.py default; 52 = naibbe.py default
    respacing: int = 17            # P(unigram) = respacing / 36
    unambiguous: bool = True
    cross_bigram_check: bool = True   # naibbe_v2.py; False reproduces naibbe.py
    max_retries: int | None = 10000   # naibbe_v2.py; None = unbounded loop as in naibbe.py

    def __post_init__(self) -> None:
        g = self.glyph_map
        self.unigram_glyphs = {v for k, v in g.items() if k.startswith("unigram_")}
        cat: dict[str, set] = defaultdict(set)
        for t1 in TABLES:
            for l1 in ALPHABET:
                p = f"prefix_{t1}_{l1}"
                for t2 in TABLES:
                    for l2 in ALPHABET:
                        s = f"suffix_{t2}_{l2}"
                        cat[g.get(p, p) + g.get(s, s)].add((p, s))
        self.bigram_catalog = dict(cat)
        self.retries = 0
        self.fallbacks = 0

    # ---- randomness (same call order as the vendored code) ---------------------------------------
    def _deck(self, rng: random.Random) -> list[str]:
        deck = [t for t, n in CARD_WEIGHTS[self.deck_size].items() for _ in range(n)]
        rng.shuffle(deck)
        return deck

    def respace(self, text: str, rng: random.Random) -> list[str]:
        text = text.lower().replace(" ", "")
        i, out = 0, []
        while i < len(text):
            if i == len(text) - 1 or rng.random() < (self.respacing / 36):
                out.append(text[i])
                i += 1
            else:
                out.append(text[i:i + 2])
                i += 2
        return out

    def encrypt_line(self, text: str, rng: random.Random) -> list[dict]:
        """Encrypt one cleaned plaintext line. Returns one record per ciphertext token:
        {"token", "plain", "state" ("unigram"/"bigram"), "tables" (1 or 2 names), "retries"}."""
        g = self.glyph_map
        ngrams = self.respace(text, rng)
        deck = self._deck(rng)
        idx = 0

        def card() -> str:
            nonlocal deck, idx
            if idx >= len(deck):
                deck = self._deck(rng)
                idx = 0
            idx += 1
            return deck[idx - 1]

        out = []
        for ng in ngrams:
            if len(ng) == 1:
                t = card()
                code = f"unigram_{t}_{ng}"
                out.append({"token": g.get(code, code), "plain": ng, "state": "unigram", "tables": [t],
                            "retries": 0})
                continue
            tries = 0
            while True:
                tp = card()
                cp = f"prefix_{tp}_{ng[0]}"
                ts = card()
                cs = f"suffix_{ts}_{ng[1]}"
                comb = g.get(cp, cp) + g.get(cs, cs)
                if not self.unambiguous:
                    break
                bad = comb in self.unigram_glyphs
                if not bad and self.cross_bigram_check:
                    bad = any(pair != (cp, cs) for pair in self.bigram_catalog.get(comb, ()))
                if not bad:
                    break
                tries += 1
                self.retries += 1
                if self.max_retries is not None and tries >= self.max_retries:
                    self.fallbacks += 1
                    break
            out.append({"token": comb, "plain": ng, "state": "bigram", "tables": [tp, ts], "retries": tries})
        return out

    # ---- decoding --------------------------------------------------------------------------------
    def readings(self) -> dict[str, set[str]]:
        """Every token the cipher can emit -> set of plaintext readings (unigram glyphs and all
        prefix+suffix concatenations the encryption rule would accept)."""
        g = self.glyph_map
        r: dict[str, set[str]] = defaultdict(set)
        for k, v in g.items():
            if k.startswith("unigram_"):
                r[v].add(k.split("_")[-1])
        for comb, pairs in self.bigram_catalog.items():
            if self.unambiguous and (comb in self.unigram_glyphs or (self.cross_bigram_check and len(pairs) > 1)):
                continue
            for p, s in pairs:
                r[comb].add(p.split("_")[-1] + s.split("_")[-1])
        return dict(r)
