"""voynich.ciphers: cipher-family library for planted ciphers (positive controls) and decoders.

Importing the package registers every family in :data:`REGISTRY`. See ``experiments/W1-e/families.md``.
"""

from .base import REGISTRY, CipherError, CipherFamily, GlyphSet, Key, family_of, get_family, glyphset, miscopy
from . import substitution, verbose, nomenclator, codebook, wrappers, transposition  # noqa: F401  (register)
from . import abbreviation, syllabic, fractionation, numeral  # noqa: F401  (register)

__all__ = [
    "REGISTRY", "CipherError", "CipherFamily", "GlyphSet", "Key", "family_of", "get_family", "glyphset", "miscopy",
]
