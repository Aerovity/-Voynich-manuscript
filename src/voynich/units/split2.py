"""Unsupervised two-part segmentation of ciphertext token types (task A4-dev).

Model: a token is either ONE whole unit (W) or a PREFIX unit followed by a SUFFIX unit (P + S); the
three lexicons are separate. Hard-EM / MDL fit over token TYPES (with their token counts):

    total DL = role cost + corpus cost + lexicon cost
             = N log N - g(nW) - g(nB)                        (role: whole vs bipartite, per token)
             + g(nW) - sum_w g(c_w)                           (whole units | W)
             + g(nB) - sum_p g(c_p) + g(nB) - sum_s g(c_s)    (prefix | B, suffix | B)
             + lam * sum_{entries e of W, P, S} (len(e) + 1) * log2(G + 1)   (spelling, uniform glyphs)
    with g(x) = x log2 x,  nB = number of bipartite tokens.

Coordinate descent: each type in random order is removed and re-assigned to the analysis (whole, or split
after glyph k) with the smallest exact change in DL. Several seeded initialisations; the fit with the
smallest total DL is kept. No plaintext, no truth: the segmenter sees only token strings.

Glyphs: ``mode="eva"`` (single EVA characters, default; Naibbe split points can fall inside composite
glyphs such as ``aiin``) or ``mode="composite"`` (``voynich.glyphs.to_glyphs``).
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from typing import Iterable, Sequence

import numpy as np

WHOLE = -1


def _g(x: float) -> float:
    return x * math.log2(x) if x > 0 else 0.0


def glyphs(token: str, mode: str = "eva") -> tuple:
    if mode == "eva":
        return tuple(token)
    from voynich.glyphs import to_glyphs
    return tuple(to_glyphs(token, "composite"))


@dataclass
class Split2Model:
    mode: str = "eva"
    lam: float = 1.0
    analysis: dict = field(default_factory=dict)      # type string -> WHOLE or split index k (in glyphs)
    counts: dict = field(default_factory=dict)        # type -> token count (training)
    cW: Counter = field(default_factory=Counter)
    cP: Counter = field(default_factory=Counter)
    cS: Counter = field(default_factory=Counter)
    nB: int = 0
    G: int = 1
    dl: float = float("inf")
    seed: int | None = None
    history: list = field(default_factory=list)

    # ---------------------------------------------------------------- cost helpers
    def _lex(self, e: tuple) -> float:
        return self.lam * (len(e) + 1) * math.log2(self.G + 1)

    def _parts(self, gl: tuple, a: int):
        return (gl,) if a == WHOLE else (gl[:a], gl[a:])

    def _delta_add(self, gl: tuple, a: int, c: int) -> float:
        if a == WHOLE:
            w = gl
            d = -(_g(self.cW[w] + c) - _g(self.cW[w]))
            if self.cW[w] == 0:
                d += self._lex(w)
            return d
        p, s = gl[:a], gl[a:]
        d = _g(self.nB + c) - _g(self.nB)
        d -= _g(self.cP[p] + c) - _g(self.cP[p])
        d -= _g(self.cS[s] + c) - _g(self.cS[s])
        if self.cP[p] == 0:
            d += self._lex(p)
        if self.cS[s] == 0:
            d += self._lex(s)
        return d

    def _apply(self, gl: tuple, a: int, c: int) -> None:
        """Add (c>0) or remove (c<0) c tokens of type gl under analysis a."""
        if a == WHOLE:
            self.cW[gl] += c
            if self.cW[gl] == 0:
                del self.cW[gl]
        else:
            p, s = gl[:a], gl[a:]
            self.cP[p] += c
            self.cS[s] += c
            self.nB += c
            if self.cP[p] == 0:
                del self.cP[p]
            if self.cS[s] == 0:
                del self.cS[s]

    def total_dl(self) -> float:
        N = sum(self.counts.values())
        tot = _g(N) + _g(self.nB)
        for C in (self.cW, self.cP, self.cS):
            tot -= sum(_g(v) for v in C.values())
            tot += sum(self._lex(e) for e in C)
        return tot

    def best_analysis(self, gl: tuple, c: int = 1) -> tuple[int, float]:
        best, bd = WHOLE, self._delta_add(gl, WHOLE, c)
        for k in range(1, len(gl)):
            d = self._delta_add(gl, k, c)
            if d < bd - 1e-9:
                best, bd = k, d
        return best, bd

    # ---------------------------------------------------------------- public
    def segment(self, token: str) -> tuple[str, ...]:
        """Role-tagged units of a token: ("W:x",) or ("P:x", "S:y"). Unseen types: best analysis under the
        fitted lexicons (not added to them)."""
        gl = glyphs(token, self.mode)
        a = self.analysis.get(token)
        if a is None:
            a, _ = self.best_analysis(gl, 1)
        if a == WHOLE:
            return ("W:" + "".join(gl),)
        return ("P:" + "".join(gl[:a]), "S:" + "".join(gl[a:]))

    def split_point_chars(self, token: str) -> int:
        """Split position in characters (-1 = whole)."""
        u = self.segment(token)
        return -1 if len(u) == 1 else len(u[0]) - 2

    def summary(self) -> dict:
        nW = sum(self.cW.values())
        return {"mode": self.mode, "lam": self.lam, "seed": self.seed, "dl_bits": self.dl,
                "n_whole_types": len(self.cW), "n_prefix_types": len(self.cP), "n_suffix_types": len(self.cS),
                "n_whole_tokens": nW, "n_bipartite_tokens": self.nB, "n_token_types": len(self.counts)}


def _fit_one(counts: dict, mode: str, lam: float, seed: int, init: str, max_sweeps: int) -> Split2Model:
    rng = np.random.default_rng(seed)
    m = Split2Model(mode=mode, lam=lam, seed=seed)
    m.counts = dict(counts)
    gls = {t: glyphs(t, mode) for t in counts}
    m.G = len({x for gl in gls.values() for x in gl})
    types = sorted(counts)
    for t in types:
        gl = gls[t]
        if init == "whole" or len(gl) < 2:
            a = WHOLE
        elif init == "random":
            a = WHOLE if rng.random() < 0.3 else int(rng.integers(1, len(gl)))
        else:  # "middle"
            a = len(gl) // 2
        m.analysis[t] = a
        m._apply(gl, a, counts[t])
    for sweep in range(max_sweeps):
        changed = 0
        for i in rng.permutation(len(types)):
            t = types[int(i)]
            gl, c, a0 = gls[t], counts[t], m.analysis[t]
            m._apply(gl, a0, -c)
            a, _ = m.best_analysis(gl, c)
            m._apply(gl, a, c)
            m.analysis[t] = a
            changed += int(a != a0)
        m.history.append({"sweep": sweep, "changed": changed})
        if changed == 0:
            break
    m.dl = m.total_dl()
    return m


def fit_split2(tokens: Iterable[str], mode: str = "eva", lam: float = 1.0, seeds: Sequence[int] = (408, 409, 410, 411),
               inits: Sequence[str] = ("random", "middle", "whole"), max_sweeps: int = 30) -> tuple[Split2Model, list]:
    """Fit from several (init, seed) starts; return (best model by DL, list of per-start summaries)."""
    counts = Counter(tokens)
    fits, rows = [], []
    for init in inits:
        for s in (seeds if init == "random" else seeds[:1]):
            m = _fit_one(counts, mode, lam, int(s), init, max_sweeps)
            r = m.summary()
            r["init"] = init
            rows.append(r)
            fits.append(m)
    best = min(fits, key=lambda m: m.dl)
    return best, rows


def unit_lines(model: Split2Model, token_lines: Sequence[Sequence[str]]) -> list[list[str]]:
    """Per line: flat list of role-tagged units."""
    return [[u for t in ln for u in model.segment(t)] for ln in token_lines]
