"""Period-orthography normalisation for western Latin-script comparison corpora.

Pure functions, standard library only (``scripts/fetch_corpora_west.py`` imports this
module and must stay stdlib-only).

Pipeline of :func:`normalise` (applied in this order):

1. Unicode NFC, then special letters folded with :data:`SPECIAL_LETTERS`
   (ae/oe ligatures, long s, thorn, eth, ...).
2. Diacritics folded: NFKD decomposition, combining marks dropped.
3. Lower-case.
4. Apostrophes (editorial in all of these languages) deleted *without* a space, so
   Italian ``l'amore`` -> ``lamore`` as a scribe would have written it.
5. Period merges: ``v -> u`` (:data:`U_V_MERGE`) and ``j -> i`` (:data:`I_J_MERGE`).
   Applied to every language in this module, including the English control.
6. Everything that is not ``a-z`` (digits, punctuation, ``&``, editorial brackets,
   remaining symbols) becomes a space; whitespace collapsed.
7. If ``vowels=False``: letters in :data:`VOWELS` deleted inside each word and words
   left empty are dropped.

Abbreviations are not expanded: a suspension printed as ``dñs`` becomes ``dns``.
"""

from __future__ import annotations

import re
import unicodedata

LANGS: tuple[str, ...] = ("latin", "italian", "occitan", "catalan", "old_french", "english")

#: u/v merge in the medieval manner (one letter-shape, two values).
U_V_MERGE: dict[str, str] = {"v": "u"}
#: i/j merge in the medieval manner.
I_J_MERGE: dict[str, str] = {"j": "i"}

#: Letters that NFKD does not decompose to ASCII.
SPECIAL_LETTERS: dict[str, str] = {
    "æ": "ae", "Æ": "ae", "œ": "oe", "Œ": "oe",
    "ſ": "s", "ß": "ss", "ø": "o", "Ø": "o",
    "þ": "th", "Þ": "th", "ð": "d", "Ð": "d", "ȝ": "gh", "Ȝ": "gh",
    "ł": "l", "Ł": "l", "đ": "d", "Đ": "d", "ı": "i", "ꝛ": "r",
}

#: Vowel letters removed by ``vowels=False`` (after the merges, so consonantal
#: u/i are removed too; ``y`` counts as a vowel in every language here).
VOWELS: frozenset[str] = frozenset("aeiouy")

_APOSTROPHES = "'’‘ʼ´`"
_APOS_RE = re.compile("[" + re.escape(_APOSTROPHES) + "]")
_NON_LETTER_RE = re.compile(r"[^a-z]+")
_MERGE_TABLE = str.maketrans({**U_V_MERGE, **I_J_MERGE})
_SPECIAL_TABLE = str.maketrans(SPECIAL_LETTERS)
_SENT_SPLIT_RE = re.compile(r"[\n\r.!?;:·•¶⁊]+")


def fold_diacritics(text: str) -> str:
    """Fold special letters and strip combining diacritics (``è`` -> ``e``)."""
    text = unicodedata.normalize("NFC", text).translate(_SPECIAL_TABLE)
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def merge_period_letters(text: str) -> str:
    """Apply the u/v and i/j merges to lower-case text."""
    return text.translate(_MERGE_TABLE)


def strip_vowels(text: str) -> str:
    """Remove :data:`VOWELS` from each word; drop words that become empty."""
    words = ("".join(c for c in w if c not in VOWELS) for w in text.split())
    return " ".join(w for w in words if w)


def normalise(text: str, lang: str, *, vowels: bool = True) -> str:
    """Normalise ``text`` to period orthography; returns space-separated words.

    ``lang`` must be one of :data:`LANGS`. Newlines are not preserved (use
    :func:`split_sentences` first and normalise line by line).
    """
    if lang not in LANGS:
        raise ValueError(f"unknown language {lang!r}; expected one of {LANGS}")
    text = fold_diacritics(text).lower()
    text = _APOS_RE.sub("", text)
    text = merge_period_letters(text)
    text = _NON_LETTER_RE.sub(" ", text).strip()
    if not vowels:
        text = strip_vowels(text)
    return text


def split_sentences(text: str) -> list[str]:
    """Split raw text into sentence/line units on newlines and strong punctuation."""
    return [s for s in (p.strip() for p in _SENT_SPLIT_RE.split(text)) if s]


def normalise_lines(text: str, lang: str, *, vowels: bool = True) -> list[str]:
    """Split ``text`` into units and normalise each; empty units are dropped."""
    out = []
    for unit in split_sentences(text):
        n = normalise(unit, lang, vowels=vowels)
        if n:
            out.append(n)
    return out
