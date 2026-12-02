"""Trivial pure functions used to smoke-test the runner end to end (no data, no Voynichese)."""

from __future__ import annotations


def sum_of_squares(arg: dict) -> dict:
    """``{"n": k}`` -> ``{"n": k, "value": sum(i*i for i in range(k))}``."""
    n = int(arg["n"])
    return {"n": n, "value": sum(i * i for i in range(n))}


def boom(arg: dict) -> dict:
    """Always raises; used by tests for the failure path."""
    raise ValueError(f"planted failure for {arg!r}")
