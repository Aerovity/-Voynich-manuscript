"""Normalisation for the non-Romance comparison corpora (task W1-c2).

Pure functions only. ``normalise(text, lang, *, vowels=True)`` maps text in one of
``de`` (Middle High / Early New High German), ``he`` (Hebrew), ``ar`` (Arabic) or
``grc`` (Greek) to a fixed lower-ASCII-ish alphabet, one output line per input line,
words separated by single spaces, empty lines dropped.

Conventions (every mapping is in the tables below):

* ``de``: Unicode NFKD, combining marks dropped (so u-with-superscript-o -> u,
  a-umlaut -> a), lower-cased, long s -> s, r rotunda -> r, sharp s -> ss,
  ae/oe ligatures -> ae/oe, the ``-us`` abbreviation sign -> us; period orthography
  merges u/v -> u and i/j -> i; any other character -> word break.
  Alphabet: 24 letters a-z without j and v. ``vowels=False`` deletes a e i o u y
  (words that become empty are dropped).
* ``he``: consonantal script. Niqqud, cantillation, maqaf/geresh/gershayim and
  every non-Hebrew character are removed (non-letters -> word break), final forms
  merged with medial forms, then each of the 22 letters -> one ASCII character
  (``HEBREW_MAP``). The script writes no vowels, so ``vowels`` is ignored.
* ``ar``: harakat, shadda, sukun, tanwin, superscript alef and tatweel removed;
  hamza carriers folded (alef forms -> ``a``, waw-hamza -> ``w``, ya-hamza -> ``y``),
  alef maqsura -> ``y``; each of the 28 letters + lone hamza + ta marbuta -> one
  ASCII character (``ARABIC_MAP``). Persian/Urdu extra letters folded to the
  nearest Arabic letter (documented in the table). ``vowels`` is ignored.
* ``grc``: NFD, accents/breathings/iota subscript/diaeresis removed, lower-cased,
  final sigma merged, then each of the 24 letters -> one ASCII character
  following TLG Beta Code (``GREEK_MAP``; eta=h, theta=q, xi=c, phi=f, chi=x,
  psi=y, omega=w). ``vowels=False`` deletes a e h i o u w.
"""

from __future__ import annotations

import re
import unicodedata

__all__ = [
    "LANGS",
    "GERMAN_SPECIAL",
    "HEBREW_MAP",
    "HEBREW_FINALS",
    "ARABIC_MAP",
    "ARABIC_FOLD",
    "GREEK_MAP",
    "VOWELS",
    "alphabet",
    "normalise",
    "normalise_word",
]

LANGS = ("de", "he", "ar", "grc")

# --- German -----------------------------------------------------------------
GERMAN_SPECIAL: dict[str, str] = {
    "ſ": "s",   # long s
    "ꝛ": "r",   # r rotunda
    "Ꝛ": "r",
    "ß": "ss",  # sharp s
    "ẞ": "ss",
    "æ": "ae", "Æ": "ae",
    "œ": "oe", "Œ": "oe",
    "ꝰ": "us",  # modifier letter us
    "ꝯ": "con",
    "ø": "o", "Ø": "o",
    "đ": "d", "Đ": "d",
    "ł": "l", "Ł": "l",
    "ı": "i",
    "j": "i",        # period orthography i/j merge
    "v": "u",        # period orthography u/v merge
}
_DE_ALPHA = "abcdefghiklmnopqrstuwxyz"

# --- Hebrew -----------------------------------------------------------------
HEBREW_FINALS: dict[str, str] = {
    "ך": "כ",  # final kaf -> kaf
    "ם": "מ",  # final mem -> mem
    "ן": "נ",  # final nun -> nun
    "ף": "פ",  # final pe -> pe
    "ץ": "צ",  # final tsadi -> tsadi
}
HEBREW_MAP: dict[str, str] = {
    "א": "a",  # alef
    "ב": "b",  # bet
    "ג": "g",  # gimel
    "ד": "d",  # dalet
    "ה": "h",  # he
    "ו": "w",  # vav
    "ז": "z",  # zayin
    "ח": "x",  # het (h-dot)
    "ט": "v",  # tet (t-dot)
    "י": "y",  # yod
    "כ": "k",  # kaf
    "ל": "l",  # lamed
    "מ": "m",  # mem
    "נ": "n",  # nun
    "ס": "s",  # samekh
    "ע": "c",  # ayin
    "פ": "p",  # pe
    "צ": "j",  # tsadi
    "ק": "q",  # qof
    "ר": "r",  # resh
    "ש": "e",  # shin/sin (dot removed, merged)
    "ת": "t",  # tav
}
_HE_LIGATURES = {"װ": "וו", "ױ": "וי", "ײ": "יי",
                 "ﭏ": "אל"}

# --- Arabic -----------------------------------------------------------------
ARABIC_FOLD: dict[str, str] = {
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",  # alef forms
    "ٲ": "ا", "ٳ": "ا",
    "ؤ": "و",  # waw with hamza -> waw
    "ئ": "ي",  # ya with hamza -> ya
    "ى": "ي",  # alef maqsura -> ya
    "ی": "ي", "ے": "ي",  # Farsi/Urdu ya -> ya
    "ک": "ك",  # keheh -> kaf
    "گ": "ك",  # gaf -> kaf
    "پ": "ب",  # pe -> ba
    "چ": "ج",  # tcheh -> jim
    "ژ": "ز",  # jeh -> zay
    "ڤ": "ف",  # veh -> fa
    "ہ": "ه", "ھ": "ه", "ە": "ه",  # heh forms -> ha
    "ۀ": "ة",  # heh with ya -> ta marbuta
}
ARABIC_MAP: dict[str, str] = {
    "ا": "a",  # alef (all seats folded)
    "ب": "b",  # ba
    "ت": "t",  # ta
    "ث": "v",  # tha
    "ج": "j",  # jim
    "ح": "H",  # ha (h-dot)
    "خ": "x",  # kha
    "د": "d",  # dal
    "ذ": "V",  # dhal
    "ر": "r",  # ra
    "ز": "z",  # zay
    "س": "s",  # sin
    "ش": "X",  # shin
    "ص": "S",  # sad
    "ض": "D",  # dad
    "ط": "T",  # ta (t-dot)
    "ظ": "Z",  # za (z-dot)
    "ع": "c",  # ayn
    "غ": "g",  # ghayn
    "ف": "f",  # fa
    "ق": "q",  # qaf
    "ك": "k",  # kaf
    "ل": "l",  # lam
    "م": "m",  # mim
    "ن": "n",  # nun
    "ه": "h",  # ha
    "و": "w",  # waw
    "ي": "y",  # ya
    "ء": "e",  # lone hamza
    "ة": "p",  # ta marbuta
}

# --- Greek ------------------------------------------------------------------
GREEK_MAP: dict[str, str] = {
    "α": "a", "β": "b", "γ": "g", "δ": "d", "ε": "e",
    "ζ": "z", "η": "h", "θ": "q", "ι": "i", "κ": "k",
    "λ": "l", "μ": "m", "ν": "n", "ξ": "c", "ο": "o",
    "π": "p", "ρ": "r", "σ": "s", "ς": "s", "τ": "t",
    "υ": "u", "φ": "f", "χ": "x", "ψ": "y", "ω": "w",
    "ϲ": "s",  # lunate sigma
    "ϐ": "b", "ϑ": "q", "ϕ": "f", "ϖ": "p", "ϰ": "k", "ϱ": "r",
}

VOWELS: dict[str, str] = {"de": "aeiouy", "grc": "aehiouw", "he": "", "ar": ""}


def alphabet(lang: str, *, vowels: bool = True) -> str:
    """Sorted output alphabet (excluding space) for ``lang``."""
    if lang == "de":
        a = _DE_ALPHA
    elif lang == "he":
        a = "".join(HEBREW_MAP.values())
    elif lang == "ar":
        a = "".join(ARABIC_MAP.values())
    elif lang == "grc":
        a = "".join(set(GREEK_MAP.values()))
    else:
        raise ValueError(f"unknown lang {lang!r}; expected one of {LANGS}")
    if not vowels:
        a = "".join(c for c in a if c not in VOWELS[lang])
    return "".join(sorted(set(a)))


def _de_word_chars(text: str) -> str:
    out = []
    for ch in unicodedata.normalize("NFKD", text):
        if unicodedata.combining(ch):
            continue
        low = ch.lower()
        low = GERMAN_SPECIAL.get(low, GERMAN_SPECIAL.get(ch, low))
        out.append(low)
    s = "".join(out)
    # second pass: NFKD output of special chars (e.g. 'v' after lowercasing) is handled above;
    # apostrophes and abbreviation marks inside words are deleted, not word breaks
    s = re.sub(r"['’ʼ`´]", "", s)
    return re.sub(r"[^a-z]+", " ", s)


def _he_chars(text: str) -> str:
    out = []
    for ch in text:
        ch = _HE_LIGATURES.get(ch, ch)
        for c in ch:
            if unicodedata.combining(c) or "֑" <= c <= "ׇ" and c not in "־׀׃׆":
                continue  # niqqud, cantillation, shin/sin dots, rafe
            if c in "׳״\"'":  # geresh, gershayim and ASCII stand-ins are deleted
                continue
            c = HEBREW_FINALS.get(c, c)
            out.append(HEBREW_MAP.get(c, " "))
    return "".join(out)


_AR_DROP = set("ـٰ") | {chr(c) for c in range(0x064B, 0x0660)} | {
    chr(c) for c in range(0x06D6, 0x06EE)} | {chr(c) for c in range(0x0610, 0x061B)}


def _ar_chars(text: str) -> str:
    out = []
    for c in text:
        if c in _AR_DROP:
            continue
        c = ARABIC_FOLD.get(c, c)
        out.append(ARABIC_MAP.get(c, " "))
    return "".join(out)


def _grc_chars(text: str) -> str:
    out = []
    for c in unicodedata.normalize("NFD", text):
        if unicodedata.combining(c):
            continue
        out.append(GREEK_MAP.get(c.lower(), " "))
    return "".join(out)


_FUNCS = {"de": _de_word_chars, "he": _he_chars, "ar": _ar_chars, "grc": _grc_chars}


def normalise_word(word: str, lang: str, *, vowels: bool = True) -> str:
    """Normalise a single token; may return '' or several space-separated words."""
    return normalise(word, lang, vowels=vowels)


def normalise(text: str, lang: str, *, vowels: bool = True) -> str:
    """Normalise ``text`` line by line; returns lines joined by '\\n' (no trailing newline)."""
    if lang not in _FUNCS:
        raise ValueError(f"unknown lang {lang!r}; expected one of {LANGS}")
    f = _FUNCS[lang]
    vset = VOWELS[lang] if not vowels else ""
    lines = []
    for line in text.splitlines():
        words = f(line).split()
        if vset:
            words = ["".join(ch for ch in w if ch not in vset) for w in words]
            words = [w for w in words if w]
        if words:
            lines.append(" ".join(words))
    return "\n".join(lines)
