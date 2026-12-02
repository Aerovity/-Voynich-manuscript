"""Core immutable types (contract: docs/INTERFACES.md)."""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["Locus", "Page"]


@dataclass(frozen=True)
class Locus:
    locus_id: str            # "f1r.1"
    locus_type: str          # IVTFF locus type, e.g. "P0", "Pt", "L0", "C", "R" (as in the file)
    unit_flag: str           # IVTFF unit marker: "@", "+", "*", "=", ...
    tokens: tuple[str, ...]  # tokens after the frozen tokenisation (see prereg/TOKENISATION.yaml)
    seps: tuple[str, ...]    # separator after each token but the last: "." certain, "," uncertain
    raw: str                 # the untouched IVTFF text of the locus


@dataclass(frozen=True)
class Page:
    folio: str               # "f1r", "f85v2" ...
    quire: str               # $Q
    bifolio: str             # quire + "-" + $B, unique per bifolio
    section: str             # $I illustration type
    currier: str | None      # $L
    hand: str | None         # $H
    loci: tuple[Locus, ...]
