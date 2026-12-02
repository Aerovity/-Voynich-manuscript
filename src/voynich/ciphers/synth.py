"""Synthetic plaintext for tests and planted-cipher smoke runs.

No real text lives in this package. Test plaintext is a seeded pseudo-language: syllables (CV, CVC, V) drawn from
a small consonant/vowel inventory, a Zipfian word list, and lines of 6-12 words. ``latin_letter_freqs`` is a
table of approximate letter percentages (numbers only), used as the default homophone allotment.
"""

from __future__ import annotations

from collections import Counter
from typing import Sequence

import numpy as np

Lines = list[list[str]]

DEFAULT_CONSONANTS: tuple[str, ...] = tuple("bcdfghlmnprstv")
DEFAULT_VOWELS: tuple[str, ...] = tuple("aeiou")

# Approximate letter percentages of classical/medieval Latin prose (rounded; j/k/w ~ 0).
_LATIN_PCT = {
    "a": 8.9, "b": 1.5, "c": 3.8, "d": 2.7, "e": 11.4, "f": 0.9, "g": 1.2, "h": 0.9, "i": 10.1, "j": 0.05,
    "k": 0.01, "l": 3.1, "m": 5.4, "n": 6.3, "o": 5.4, "p": 2.9, "q": 1.5, "r": 6.7, "s": 7.6, "t": 8.0,
    "u": 8.5, "v": 1.0, "w": 0.01, "x": 0.6, "y": 0.07, "z": 0.01,
}


def latin_letter_freqs() -> dict[str, float]:
    tot = sum(_LATIN_PCT.values())
    return {k: v / tot for k, v in _LATIN_PCT.items()}


def make_lexicon(
    rng: np.random.Generator,
    n_words: int = 300,
    consonants: Sequence[str] = DEFAULT_CONSONANTS,
    vowels: Sequence[str] = DEFAULT_VOWELS,
    syllable_count_probs: Sequence[float] = (0.25, 0.4, 0.25, 0.1),
    syllable_type_probs: Sequence[float] = (0.5, 0.3, 0.2),  # CV, CVC, V
    zipf_s: float = 1.05,
) -> tuple[list[str], np.ndarray]:
    """Distinct pseudo-words (rank order) and their Zipfian probabilities."""
    C, V = list(consonants), list(vowels)
    scp = np.asarray(syllable_count_probs, float)
    stp = np.asarray(syllable_type_probs, float)
    words: list[str] = []
    seen: set[str] = set()
    tries = 0
    while len(words) < n_words:
        tries += 1
        if tries > 200 * n_words:
            raise ValueError("cannot draw enough distinct pseudo-words; enlarge the inventory")
        k = 1 + int(rng.choice(len(scp), p=scp / scp.sum()))
        parts = []
        for _ in range(k):
            t = int(rng.choice(3, p=stp / stp.sum()))
            c1 = C[int(rng.integers(len(C)))]
            v = V[int(rng.integers(len(V)))]
            c2 = C[int(rng.integers(len(C)))]
            parts.append([c1 + v, c1 + v + c2, v][t])
        w = "".join(parts)
        if w not in seen:
            seen.add(w)
            words.append(w)
    ranks = np.arange(1, n_words + 1, dtype=float)
    p = ranks ** (-zipf_s)
    return words, p / p.sum()


def synthetic_text(
    rng: np.random.Generator,
    n_lines: int = 40,
    min_words: int = 6,
    max_words: int = 12,
    lexicon: tuple[list[str], np.ndarray] | None = None,
    **lexicon_kw,
) -> Lines:
    """Lines of 6-12 pseudo-words drawn i.i.d. from a Zipfian lexicon."""
    words, p = lexicon if lexicon is not None else make_lexicon(rng, **lexicon_kw)
    out: Lines = []
    for _ in range(n_lines):
        n = int(rng.integers(min_words, max_words + 1))
        out.append([words[int(i)] for i in rng.choice(len(words), size=n, p=p)])
    return out


def vocab_by_freq(lines: Lines) -> list[str]:
    """Word types sorted by descending count, ties alphabetical."""
    c = Counter(w for line in lines for w in line)
    return [w for w, _ in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))]


def letter_freqs(lines: Lines) -> dict[str, float]:
    c = Counter(ch for line in lines for w in line for ch in w)
    tot = sum(c.values()) or 1
    return {k: v / tot for k, v in sorted(c.items())}
