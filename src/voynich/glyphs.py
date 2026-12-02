"""Glyph views of EVA tokens (prereg/TOKENISATION.yaml, ``glyph_views``).

* ``atomic``: one EVA character per glyph; ``{..}`` (ligature, braces kept) and ``@nnn;`` (rare
  glyph code) are each ONE glyph.
* ``composite``: Rozanova & Temerev's collapse. Scanning left to right, at each position the
  replacements are tried in the frozen order (cth T, ckh K, cph P, cfh F, ch C, sh S, iin N,
  in I, ee E); the first that matches is taken and the scan jumps past it. Otherwise the atomic
  glyph at that position is emitted. So ``iiin`` -> ``i``, ``N``; ``eee`` -> ``E``, ``e``.
  Atomic units ``{..}`` / ``@nnn;`` are never part of a replacement.

``glyph_stream`` flattens pages into glyphs with explicit separator symbols.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from typing import Literal

from voynich.types import Page

__all__ = [
    "to_glyphs", "glyph_stream", "COMPOSITE_RULES", "SEP_CERTAIN", "SEP_UNCERTAIN",
    "SEP_BREAK", "LINE_END", "SEPARATOR_SYMBOLS",
]

COMPOSITE_RULES: tuple[tuple[str, str], ...] = (
    ("cth", "T"), ("ckh", "K"), ("cph", "P"), ("cfh", "F"),
    ("ch", "C"), ("sh", "S"), ("iin", "N"), ("in", "I"), ("ee", "E"),
)

# separator symbols (none of them is an EVA glyph)
SEP_CERTAIN = "."      # certain space
SEP_UNCERTAIN = ","    # uncertain space
SEP_BREAK = "-"        # drawing intrusion <-> / <~> used as a separator
LINE_END = "\n"        # end of locus
_SEP_MAP = {".": SEP_CERTAIN, ",": SEP_UNCERTAIN, "-": SEP_BREAK, "~": SEP_BREAK}
SEPARATOR_SYMBOLS = frozenset({SEP_CERTAIN, SEP_UNCERTAIN, SEP_BREAK, LINE_END})

_ATOM = re.compile(r"\{[^{}]*\}|@\d+;|.", re.DOTALL)


def _atomic(token: str) -> list[str]:
    return _ATOM.findall(token)


def to_glyphs(token: str, view: Literal["atomic", "composite"] = "atomic") -> list[str]:
    """Split one token into glyphs under ``view`` (see module docstring)."""
    atoms = _atomic(token)
    if view == "atomic":
        return atoms
    if view != "composite":
        raise ValueError(f"unknown glyph view {view!r}; expected 'atomic' or 'composite'")
    out: list[str] = []
    i, n = 0, len(atoms)
    while i < n:
        for src, dst in COMPOSITE_RULES:
            k = len(src)
            if i + k <= n and all(len(a) == 1 for a in atoms[i:i + k]) and "".join(atoms[i:i + k]) == src:
                out.append(dst)
                i += k
                break
        else:
            out.append(atoms[i])
            i += 1
    return out


def glyph_stream(
    pages: Iterable[Page],
    view: Literal["atomic", "composite"] = "atomic",
    *,
    kinds: Iterable[str] | None = None,
    separators: bool = True,
    line_end: bool = True,
    merge_breaks: bool = False,
) -> Iterator[str]:
    """Yield the glyphs of ``pages`` in order. Between tokens the separator symbol is yielded
    (``SEP_CERTAIN`` / ``SEP_UNCERTAIN`` / ``SEP_BREAK``) and ``LINE_END`` after each locus.
    ``separators=False`` drops in-line separators; ``line_end=False`` drops line ends;
    ``merge_breaks=True`` reports a drawing break as a certain space. ``kinds`` filters loci as
    in ``voynich.data.lines``."""
    from voynich.data import _locus_kind

    want = None if kinds is None else set(kinds)
    for p in pages:
        for l in p.loci:
            if want is not None and _locus_kind(l.locus_type) not in want and l.locus_type not in want:
                continue
            for i, t in enumerate(l.tokens):
                if i and separators:
                    s = _SEP_MAP.get(l.seps[i - 1], SEP_CERTAIN)
                    yield SEP_CERTAIN if (merge_breaks and s == SEP_BREAK) else s
                yield from to_glyphs(t, view)
            if line_end:
                yield LINE_END
