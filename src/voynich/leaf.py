"""Leaf protocols (contract: docs/INTERFACES.md)."""

from __future__ import annotations

import importlib
from typing import Any, Protocol, Sequence, runtime_checkable

import numpy as np

from voynich.types import Page

__all__ = ["Decoder", "Generator", "load_leaf"]


@runtime_checkable
class Decoder(Protocol):
    h_id: str
    family: str
    language: str

    def fit(self, pages: Sequence[Page], rng: np.random.Generator) -> Any: ...

    def decode(self, key: Any, pages: Sequence[Page]) -> list[list[str]]: ...

    def key_bits(self, key: Any) -> float: ...


@runtime_checkable
class Generator(Protocol):
    h_id: str
    family: str

    def fit(self, pages: Sequence[Page], rng: np.random.Generator) -> Any: ...

    def generate(
        self, params: Any, like: Sequence[Page], rng: np.random.Generator
    ) -> list[Page]: ...

    def param_bits(self, params: Any) -> float: ...


def load_leaf(h_id: str) -> Decoder | Generator:
    """Import ``voynich.leaves.<h_id>`` and return its ``LEAF``."""
    if not h_id.isidentifier():
        raise ValueError(f"h_id {h_id!r} is not a valid module name")
    module = importlib.import_module(f"voynich.leaves.{h_id}")
    try:
        leaf = module.LEAF
    except AttributeError as exc:
        raise AttributeError(f"voynich.leaves.{h_id} does not define LEAF") from exc
    if not isinstance(leaf, (Decoder, Generator)):
        raise TypeError(f"LEAF in voynich.leaves.{h_id} is neither a Decoder nor a Generator")
    return leaf
