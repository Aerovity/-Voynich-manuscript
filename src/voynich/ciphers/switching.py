"""Rules that choose which of K keys is active on each line.

``units`` is one observable label per line (page or section id) supplied by the caller at both encode and
decode time; it is side information, not key material. Hash rules use a keyed salt (counted as 32 key bits).

Rules:
  none        always key 0
  line_cycle  key = line index mod K
  line_hash   key = H(salt, line index) mod K   (keyed pseudo-random per line)
  unit_cycle  key = (order of first appearance of the line's unit label) mod K   (alternate page/section)
  unit_hash   key = H(salt, unit label) mod K   (keyed pseudo-random per page/section)
  marker      (only families that implement it) a marker token in the ciphertext advances the key
"""

from __future__ import annotations

import hashlib
from typing import Sequence

from .base import CipherError

LINE_RULES = ("none", "line_cycle", "line_hash", "unit_cycle", "unit_hash")
SALT_BITS = 32


def stable_hash(salt: int, label: object) -> int:
    h = hashlib.sha256(f"{int(salt)}:{label}".encode("utf-8")).digest()
    return int.from_bytes(h[:8], "big")


def rule_bits(rule: str) -> float:
    return float(SALT_BITS) if rule in ("line_hash", "unit_hash") else 0.0


def line_keys(n_lines: int, rule: str, K: int, salt: int, units: Sequence | None) -> list[int]:
    if K < 1:
        raise CipherError("need at least one key")
    if rule == "none" or K == 1:
        return [0] * n_lines
    if rule == "line_cycle":
        return [i % K for i in range(n_lines)]
    if rule == "line_hash":
        return [stable_hash(salt, i) % K for i in range(n_lines)]
    if rule in ("unit_cycle", "unit_hash"):
        if units is None or len(units) != n_lines:
            raise CipherError(f"switch rule {rule!r} needs units= with one label per line")
        if rule == "unit_hash":
            return [stable_hash(salt, u) % K for u in units]
        order: dict = {}
        for u in units:
            if u not in order:
                order[u] = len(order)
        return [order[u] % K for u in units]
    raise CipherError(f"unknown switch rule {rule!r}; known: {LINE_RULES}")


def subset(seq: Sequence | None, idx: list[int]) -> list | None:
    return None if seq is None else [seq[i] for i in idx]
