"""Compatibility cleaners reproducing Rozanova & Temerev's (voynich-units) three corpora, applied to the
``raw`` IVTFF text of ``Locus`` objects obtained through ``voynich.data.load_pages`` (never data/raw).

Only for the reference check (prereg/TOKENISATION.yaml ``reference_check``); never for decoding.
Code references are to vendor/voynich-units (read, not executed); see experiments/W1-b/reference_profile.md §2.

* corpus A (boundary / internality): ``reproduce_headlines.py:58-138``
* corpus B (entropy tokens):         ``reproduce_headlines.py:751-772``
* corpus C (strict lines: order, hapax, edge MI): ``reproduce_space_sensitivity.py:47-91`` with
  ``plant_crib_attack.py:36-47`` markup stripping.
Common: paragraph loci only (locus type starts with 'P'); ``<...>`` deleted (so ``<->`` fuses the
neighbouring tokens); ``[a:b]`` -> a; ``{..}`` deleted with content.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from voynich.types import Page

__all__ = ["vu_collapse", "corpus_a", "corpus_b_tokens", "corpus_c", "BAD_BOUNDARY", "BAD_ENTROPY"]

SUBSTITUTIONS = (("cth", "T"), ("ckh", "K"), ("cph", "P"), ("cfh", "F"), ("ch", "C"), ("sh", "S"),
                 ("iin", "N"), ("in", "I"), ("ee", "E"))
BAD_BOUNDARY = set("?*<>{}[]()|@;:.,0123456789'")
BAD_ENTROPY = set("?*<>{}[]()|")
_TOKEN = re.compile(r"[a-z]+")


def vu_collapse(token: str) -> str:
    """Sequential str.replace collapse (HL:55-58); result is a string, one character per symbol."""
    for a, b in SUBSTITUTIONS:
        token = token.replace(a, b)
    return token


def _body(raw: str) -> str:
    return raw[raw.index(">") + 1:].strip()


def _clean_hl(text: str) -> str:            # HL:61-66 (keeps the apostrophe)
    text = re.sub(r"<[^>]*>", "", text)
    text = re.sub(r"\[([^:\]]*):[^\]]*\]", r"\1", text)
    return re.sub(r"\{[^}]*\}", "", text)


def _clean_pc(text: str) -> str:            # PC:36-40 (drops the apostrophe)
    return _clean_hl(text).replace("'", "")


def _p_loci(pages: Sequence[Page]):
    for p in pages:
        for l in p.loci:
            if l.locus_type.startswith("P"):
                yield p, l


def corpus_a(pages: Sequence[Page], min_valid: int = 4) -> list[dict]:
    """Boundary lines in the format of ``voynich.stats.core.internality_index`` (glyph = character of
    the collapsed string; invalid tokens -> None)."""
    out = []
    for p, l in _p_loci(pages):
        parts = re.split(r"([.,])", _clean_hl(_body(l.raw)))
        toks = [vu_collapse(parts[i].strip()) for i in range(0, len(parts), 2)]
        seps = [parts[i] for i in range(1, len(parts), 2)]
        valid = [bool(t) and not (set(t) & BAD_BOUNDARY) for t in toks]
        if sum(valid) < min_valid:
            continue
        out.append({"page": p.folio, "marker": l.unit_flag, "quire": p.quire, "bifolio": p.bifolio,
                    "tokens": [list(t) if v else None for t, v in zip(toks, valid)], "seps": seps})
    return out


def corpus_b_tokens(pages: Sequence[Page]) -> list[list[str]]:
    """Entropy tokens, collapsed, one list per locus (the published stream concatenates them all)."""
    out = []
    for _, l in _p_loci(pages):
        toks = [vu_collapse(w) for w in re.split(r"[.,]", _clean_hl(_body(l.raw)))
                if w and not (set(w) & BAD_ENTROPY)]
        if toks:
            out.append(toks)
    return out


def corpus_c(pages: Sequence[Page], merge_uncertain: bool = False) -> list[list[str]]:
    """Strict lines: whole locus skipped if any token is not [a-z]+ or it has < 2 tokens. Tokens are
    collapsed (lower-cased first, PC:43-47). ``merge_uncertain`` joins tokens across ',' (ST:72-79)."""
    out = []
    for _, l in _p_loci(pages):
        cleaned = _clean_pc(_body(l.raw)).strip().lower()
        parts = re.split(r"([.,\s]+)", cleaned)
        toks: list[str] = []
        seps: list[str] = []
        ok = True
        for i, part in enumerate(parts):
            if i % 2 == 0:
                if not part:
                    continue
                if not _TOKEN.fullmatch(part):
                    ok = False
                    break
                toks.append(part)
                if len(toks) >= 2 and len(seps) < len(toks) - 1:
                    ok = False
                    break
            elif toks:
                seps.append("u" if "," in part else "c")
        if not ok or len(toks) < 2 or len(seps) < len(toks) - 1:
            continue
        col = [vu_collapse(t) for t in toks]
        if merge_uncertain:
            merged = [col[0]]
            for s, t in zip(seps, col[1:]):
                if s == "u":
                    merged[-1] += t
                else:
                    merged.append(t)
            col = merged
        out.append(col)
    return out
