"""Matched meaningless texts with the manuscript's surface statistics (task W2-h2).

All nulls copy the page / locus skeleton of the pages they are fitted on (via ``plants.fill_skeleton``):

* ``token_bag``: every token drawn i.i.d. from the token distribution of ``pages``.
* ``glyph_markov``: tokens generated glyph by glyph from an order-2 within-token composite-glyph model of the
  tokens of ``pages`` (start state ``^^``, end symbol ``$``; maximum-likelihood, no smoothing), i.i.d. across
  tokens; written back in EVA.
* ``line_shuffle``: the pages themselves with tokens shuffled within each locus.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence

import numpy as np

from voynich.glyphs import to_glyphs
from voynich.harness.plants import COMPOSITE_TO_EVA, fill_skeleton
from voynich.types import Page

__all__ = ["token_bag", "glyph_markov", "line_shuffle", "fit_glyph_markov", "sample_markov_token", "NULL_KINDS"]

START, END = "^", "$"


def _tokens(pages: Sequence[Page]) -> list[str]:
    return [t for p in pages for l in p.loci for t in l.tokens]


def token_bag(pages: Sequence[Page], rng: np.random.Generator, prefix: str = "null_bag") -> list[Page]:
    c = Counter(_tokens(pages))
    types = sorted(c)
    pr = np.array([c[t] for t in types], dtype=float)
    pr /= pr.sum()
    lines = []
    for p in pages:
        for l in p.loci:
            idx = rng.choice(len(types), size=len(l.tokens), p=pr) if l.tokens else []
            lines.append([types[i] for i in idx])
    return fill_skeleton(pages, lines, prefix)


def fit_glyph_markov(pages: Sequence[Page]) -> dict[tuple[str, str], tuple[list[str], np.ndarray]]:
    """Order-2 model: (g[-2], g[-1]) -> (next symbols, probabilities); END terminates a token."""
    counts: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for t in _tokens(pages):
        g = [START, START] + to_glyphs(t, "composite") + [END]
        for i in range(2, len(g)):
            counts[(g[i - 2], g[i - 1])][g[i]] += 1
    model = {}
    for ctx, c in counts.items():
        syms = sorted(c)
        pr = np.array([c[s] for s in syms], dtype=float)
        model[ctx] = (syms, pr / pr.sum())
    return model


def sample_markov_token(model, rng: np.random.Generator, max_len: int = 30) -> list[str]:
    a, b, out = START, START, []
    while len(out) < max_len:
        syms, pr = model[(a, b)]
        s = syms[int(rng.choice(len(syms), p=pr))]
        if s == END:
            break
        out.append(s)
        a, b = b, s
    return out


def glyph_markov(pages: Sequence[Page], rng: np.random.Generator, prefix: str = "null_markov") -> list[Page]:
    model = fit_glyph_markov(pages)
    lines = []
    for p in pages:
        for l in p.loci:
            lines.append(["".join(COMPOSITE_TO_EVA.get(g, g) for g in sample_markov_token(model, rng))
                          for _ in l.tokens])
    return fill_skeleton(pages, lines, prefix)


def line_shuffle(pages: Sequence[Page], rng: np.random.Generator, prefix: str = "null_lineshuf") -> list[Page]:
    lines = []
    for p in pages:
        for l in p.loci:
            t = list(l.tokens)
            rng.shuffle(t)
            lines.append(t)
    return fill_skeleton(pages, lines, prefix)


NULL_KINDS = {"token_bag": token_bag, "glyph_markov": glyph_markov, "line_shuffle": line_shuffle}
