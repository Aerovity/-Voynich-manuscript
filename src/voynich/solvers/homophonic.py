"""Many-to-one (homophonic) substitution solver by simulated annealing.

Problem: ciphertext = lines of integer unit ids. Find ``unit -> symbol`` (letters, optionally
the word space, optionally NULL = deleted) maximising

    objective = LM(decoded)                                         [log2 P, dense n-gram]
              + channel_weight * sum_g [ (N_g - k_g) * H(class shares of non-null units in g) ]
              - prior_weight   * sum_g chi2(class shares vs language unigram) / (2 ln 2)

``channel`` is the maximum-likelihood emission term log2 P(cipher | plain) of a homophonic
channel (homophones drawn i.i.d. given the letter, nulls inserted i.i.d.), up to a constant:
it makes deleting text (NULL) and mapping everything to few letters cost what they should.
Set ``channel_weight=0`` for the classic LM-only objective.

Scoring: without nulls, the decoded n-gram multiset is a function of the unit n-gram table,
so a move of unit u is scored from the distinct unit n-grams containing u (count-table
kernel). With nulls, context depends on which units are deleted; the move is scored by
re-scoring only the windows touched by u's occurrences (position kernel; exact, checked
against a full numba re-score in the tests).

Groups (``config.groups``: one label per line) give each group its own key over one shared
language model: unit u in group g becomes an internal unit (g, u).
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Sequence

import numpy as np
from numba import njit

from .lm_dense import DenseLM

__all__ = ["SolverConfig", "Key", "solve", "decode", "heldout_bits_per_symbol", "key_bits",
           "full_score"]


@dataclass
class SolverConfig:
    spaces: str = "lm"                 # "lm" | "fixed" | "none"
    space_unit: int | None = None      # required for spaces="fixed"
    nulls: bool = False
    max_homophones: int | None = None  # per letter per group (space/null not included)
    max_space_units: int | None = None  # per group, spaces="lm"
    max_null_share: float = 0.5        # share of a group's text that may be deleted
    prior_weight: float = 0.0          # 0 switches the unigram-share prior off
    channel_weight: float = 1.0
    restarts: int = 4
    iters_per_unit: int = 3000         # SA moves per restart = iters_per_unit * n_units
    t0: float = 3.0                    # start temperature, in units of mean unit frequency (bits)
    t1: float = 0.01                   # end temperature, same units
    p_swap: float = 0.25
    polish_sweeps: int = 4
    null_stage_iters_per_unit: int = 300  # nulls=True: stage 2 (null class enabled) after a no-null stage 1
    null_stage_t0: float = 0.3
    groups: list | None = None         # one hashable label per line, or None

    def to_json(self) -> dict:
        d = asdict(self)
        if d["groups"] is not None:
            labs = [str(g) for g in d["groups"]]
            d["groups"] = {"n_lines": len(labs), "labels": sorted(set(labs))}
        return d


@dataclass
class Key:
    maps: dict                  # group label (str) -> {unit id (str): symbol | None}
    alphabet: str
    spaced: bool
    config: dict
    score: float                # objective of the best restart (bits)
    lm_bits_per_symbol: float   # fit-text cross-entropy of the decoded text under the solver LM
    restart_scores: list
    restart_seconds: list
    n_units: int
    n_symbols: int
    moves_per_second: float
    lm_meta: dict = field(default_factory=dict)

    def to_json(self) -> str:
        return json.dumps(asdict(self), sort_keys=True)

    @classmethod
    def from_json(cls, s: str | dict) -> "Key":
        d = json.loads(s) if isinstance(s, str) else dict(s)
        return cls(**d)


# ----------------------------------------------------------------------------- numba kernels

@njit(cache=True)
def _table_delta(u, newc, cls, grams, gcounts, gptr, gidx, L, S, n):
    """gidx here holds, per expanded entry, W = sum of S**(n-1-j) over the slots j where the
    entry's unit is u; the new code is old + (newc - oldc) * W."""
    dc = newc - cls[u]
    d = 0.0
    if n == 4:
        S2 = S * S
        S3 = S2 * S
        for g in range(gptr[u], gptr[u + 1]):
            old = cls[grams[g, 0]] * S3 + cls[grams[g, 1]] * S2 + cls[grams[g, 2]] * S + cls[grams[g, 3]]
            d += gcounts[g] * (L[old + dc * gidx[g]] - L[old])
    elif n == 3:
        S2 = S * S
        for g in range(gptr[u], gptr[u + 1]):
            old = cls[grams[g, 0]] * S2 + cls[grams[g, 1]] * S + cls[grams[g, 2]]
            d += gcounts[g] * (L[old + dc * gidx[g]] - L[old])
    else:
        for g in range(gptr[u], gptr[u + 1]):
            old = 0
            for j in range(n):
                old = old * S + cls[grams[g, j]]
            d += gcounts[g] * (L[old + dc * gidx[g]] - L[old])
    return d


@njit(cache=True)
def _pos_score(q, u, cu, cls, seq, L, S, n, NULL):
    """log2 P of the symbol at position q given its n-1 previous non-null symbols
    (unit u read as class cu). Caller guarantees q is predicted and non-null."""
    x = seq[q]
    c = cu if x == u else cls[x]
    idx = c
    mult = S
    p = q - 1
    got = 0
    while got < n - 1:
        y = seq[p]
        cy = cu if y == u else cls[y]
        if cy != NULL:
            idx += cy * mult
            mult *= S
            got += 1
        p -= 1
    return L[idx]


@njit(cache=True)
def _region_sum(a, b, u, cu, cls, seq, kind, L, S, n, NULL):
    s = 0.0
    for q in range(a, b + 1):
        if kind[q] == 0:
            continue
        x = seq[q]
        c = cu if x == u else cls[x]
        if c == NULL:
            continue
        s += _pos_score(q, u, cu, cls, seq, L, S, n, NULL)
    return s


@njit(cache=True)
def _region_end(p, u, cls, seq, kind, n, NULL):
    q = p
    cnt = 0
    while cnt < n - 1:
        q += 1
        if kind[q] == 2:
            break
        y = seq[q]
        if y != u and cls[y] != NULL:
            cnt += 1
    return q


@njit(cache=True)
def _pos_delta(u, newc, cls, seq, kind, optr, opos, L, S, n, NULL):
    oldc = cls[u]
    d = 0.0
    a = -1
    b = -2
    for t in range(optr[u], optr[u + 1]):
        p = opos[t]
        r = _region_end(p, u, cls, seq, kind, n, NULL)
        if p > b:
            if b >= a:
                d += _region_sum(a, b, u, newc, cls, seq, kind, L, S, n, NULL) - \
                    _region_sum(a, b, u, oldc, cls, seq, kind, L, S, n, NULL)
            a = p
            b = r
        elif r > b:
            b = r
    if b >= a:
        d += _region_sum(a, b, u, newc, cls, seq, kind, L, S, n, NULL) - \
            _region_sum(a, b, u, oldc, cls, seq, kind, L, S, n, NULL)
    return d


@njit(cache=True)
def _full_score(cls, seq, kind, L, S, n, NULL):
    s = 0.0
    for q in range(len(seq)):
        if kind[q] == 0:
            continue
        if cls[seq[q]] == NULL:
            continue
        s += _pos_score(q, -1, 0, cls, seq, L, S, n, NULL)
    return s


@njit(cache=True)
def _group_term(row, NULL, nlet, uni, cw, pw):
    """channel + prior contribution of one group's class-count row (length NULL+1)."""
    k = row[NULL]
    tot = 0.0
    for c in range(nlet):
        tot += row[c]
    out = 0.0
    if cw != 0.0 and tot > 0:
        h = tot * math.log2(tot)
        for c in range(nlet):
            if row[c] > 0:
                h -= row[c] * math.log2(row[c])
        out += cw * h
    if pw != 0.0 and tot > 0:
        chi = 0.0
        for c in range(nlet):
            e = uni[c] * tot
            if e > 0:
                chi += (row[c] - e) ** 2 / e
        out -= pw * chi / (2.0 * math.log(2.0))
    return out


@njit(cache=True)
def _lm_delta(u, newc, cls, mode, grams, gcounts, gptr, gidx, seq, kind, optr, opos, L, S, n, NULL):
    if mode == 0:
        return _table_delta(u, newc, cls, grams, gcounts, gptr, gidx, L, S, n)
    return _pos_delta(u, newc, cls, seq, kind, optr, opos, L, S, n, NULL)


@njit(cache=True)
def _aux_delta(ncg, gu, cu_old, cu_new, f, NULL, nlet, uni, cw, pw, tmp):
    for c in range(NULL + 1):
        tmp[c] = ncg[gu, c]
    before = _group_term(tmp, NULL, nlet, uni, cw, pw)
    tmp[cu_old] -= f
    tmp[cu_new] += f
    return _group_term(tmp, NULL, nlet, uni, cw, pw) - before


@njit(cache=True)
def _feasible(u, c, cls, ugroup, homc, ncg, gtot, maxhom, maxspace, maxnull, space_c, NULL, freq):
    g = ugroup[u]
    if c == NULL:
        return ncg[g, NULL] + freq[u] <= maxnull * gtot[g]
    if c == space_c:
        return homc[g, c] + 1 <= maxspace
    return homc[g, c] + 1 <= maxhom


@njit(cache=True)
def _apply(u, c, cls, ugroup, homc, ncg, freq):
    g = ugroup[u]
    o = cls[u]
    homc[g, o] -= 1
    ncg[g, o] -= freq[u]
    homc[g, c] += 1
    ncg[g, c] += freq[u]
    cls[u] = c


@njit(cache=True)
def _anneal(cls, movable, allowed, freq, ugroup, homc, ncg, gtot, mode,
            grams, gcounts, gptr, gidx, seq, kind, optr, opos, L, S, n, NULL, nlet,
            uni, cw, pw, maxhom, maxspace, maxnull, space_c,
            n_iters, T0, T1, p_swap, polish_sweeps, seed, lm0):
    np.random.seed(seed)
    tmp = np.zeros(NULL + 1, dtype=np.float64)
    lm = lm0
    aux = 0.0
    for g in range(ncg.shape[0]):
        aux += _group_term(ncg[g], NULL, nlet, uni, cw, pw)
    nm = len(movable)
    na = len(allowed)
    ratio = T1 / T0
    for it in range(n_iters):
        T = T0 * ratio ** (it / n_iters)
        u = movable[np.random.randint(nm)]
        cu = cls[u]
        if np.random.random() < p_swap:
            v = movable[np.random.randint(nm)]
            cv = cls[v]
            if cv == cu or u == v:
                continue
            if ugroup[u] != ugroup[v]:
                continue
            g = ugroup[u]
            if cu == NULL:
                if ncg[g, NULL] - freq[u] + freq[v] > maxnull * gtot[g]:
                    continue
            elif cv == NULL:
                if ncg[g, NULL] - freq[v] + freq[u] > maxnull * gtot[g]:
                    continue
            d1 = _lm_delta(u, cv, cls, mode, grams, gcounts, gptr, gidx, seq, kind, optr, opos, L, S, n, NULL)
            a1 = _aux_delta(ncg, g, cu, cv, freq[u], NULL, nlet, uni, cw, pw, tmp)
            _apply(u, cv, cls, ugroup, homc, ncg, freq)
            d2 = _lm_delta(v, cu, cls, mode, grams, gcounts, gptr, gidx, seq, kind, optr, opos, L, S, n, NULL)
            a2 = _aux_delta(ncg, g, cv, cu, freq[v], NULL, nlet, uni, cw, pw, tmp)
            d = d1 + d2 + a1 + a2
            if d >= 0 or np.random.random() < math.exp(d / T):
                _apply(v, cu, cls, ugroup, homc, ncg, freq)
                lm += d1 + d2
                aux += a1 + a2
            else:
                _apply(u, cu, cls, ugroup, homc, ncg, freq)
        else:
            c = allowed[np.random.randint(na)]
            if c == cu:
                continue
            if not _feasible(u, c, cls, ugroup, homc, ncg, gtot, maxhom, maxspace, maxnull, space_c, NULL, freq):
                continue
            d1 = _lm_delta(u, c, cls, mode, grams, gcounts, gptr, gidx, seq, kind, optr, opos, L, S, n, NULL)
            a1 = _aux_delta(ncg, ugroup[u], cu, c, freq[u], NULL, nlet, uni, cw, pw, tmp)
            d = d1 + a1
            if d >= 0 or np.random.random() < math.exp(d / T):
                _apply(u, c, cls, ugroup, homc, ncg, freq)
                lm += d1
                aux += a1
    # greedy polish at T = 0
    for sweep in range(polish_sweeps):
        improved = False
        for i in range(nm):
            u = movable[i]
            cu = cls[u]
            best_d = 1e-9
            best_c = -1
            best_l = 0.0
            best_a = 0.0
            for j in range(na):
                c = allowed[j]
                if c == cu:
                    continue
                if not _feasible(u, c, cls, ugroup, homc, ncg, gtot, maxhom, maxspace, maxnull, space_c, NULL, freq):
                    continue
                d1 = _lm_delta(u, c, cls, mode, grams, gcounts, gptr, gidx, seq, kind, optr, opos, L, S, n, NULL)
                a1 = _aux_delta(ncg, ugroup[u], cu, c, freq[u], NULL, nlet, uni, cw, pw, tmp)
                if d1 + a1 > best_d:
                    best_d = d1 + a1
                    best_c = c
                    best_l = d1
                    best_a = a1
            if best_c >= 0:
                _apply(u, best_c, cls, ugroup, homc, ncg, freq)
                lm += best_l
                aux += best_a
                improved = True
        if not improved:
            break
    return lm, aux


# ----------------------------------------------------------------------------- python side

def _group_labels(unit_lines, groups) -> list[str]:
    if groups is None:
        return ["0"] * len(unit_lines)
    if len(groups) != len(unit_lines):
        raise ValueError("config.groups must give one label per line")
    return [str(g) for g in groups]


class _Problem:
    """Internal flattened representation shared by solve() and the tests."""

    def __init__(self, unit_lines, lm: DenseLM, config: SolverConfig):
        if config.spaces not in ("lm", "fixed", "none"):
            raise ValueError("spaces must be lm, fixed or none")
        if config.spaces == "none" and lm.spaced:
            raise ValueError('spaces="none" needs an unspaced language model')
        if config.spaces in ("lm", "fixed") and not lm.spaced:
            raise ValueError(f'spaces="{config.spaces}" needs a spaced language model')
        if config.spaces == "fixed" and config.space_unit is None:
            raise ValueError('spaces="fixed" needs config.space_unit')
        self.lm = lm
        self.cfg = config
        n = lm.order
        self.n = n
        labs = _group_labels(unit_lines, config.groups)
        self.group_names = sorted(set(labs))
        gid = {g: i for i, g in enumerate(self.group_names)}
        # internal units
        self.ids: dict[tuple[int, int], int] = {}
        lines_int = []
        for ln, g in zip(unit_lines, labs):
            gi = gid[g]
            row = []
            for x in ln:
                k = (gi, int(x))
                j = self.ids.get(k)
                if j is None:
                    j = self.ids[k] = len(self.ids)
                row.append(j)
            lines_int.append(row)
        U = len(self.ids)
        self.U = U
        self.pad = U
        self.ugroup = np.zeros(U + 1, dtype=np.int64)
        for (gi, _x), j in self.ids.items():
            self.ugroup[j] = gi
        S = lm.S
        self.S = S
        self.NULL = S           # null class id (outside the tensor)
        self.nlet = S - 1       # letters + space (classes counted in channel/prior)
        seq, kind = [], []
        for row in lines_int:
            if not row:
                continue
            seq += [U] * (n - 1) + row + [U]
            kind += [0] * (n - 1) + [1] * len(row) + [2]
        self.seq = np.array(seq, dtype=np.int64)
        self.kind = np.array(kind, dtype=np.int8)
        self.freq = np.bincount(self.seq[self.kind == 1], minlength=U + 1).astype(np.float64)
        self.freq[U] = 0.0
        self.N = float(self.freq.sum())
        G = len(self.group_names)
        self.gtot = np.zeros(G, dtype=np.float64)
        for j in range(U):
            self.gtot[self.ugroup[j]] += self.freq[j]
        # allowed classes and pinned units
        allowed = list(range(lm.K))
        if config.spaces == "lm":
            allowed.append(lm.space_idx)
        if config.nulls:
            allowed.append(self.NULL)
        self.allowed = np.array(allowed, dtype=np.int64)
        self.pinned: dict[int, int] = {U: lm.bnd_idx}
        if config.spaces == "fixed":
            for (gi, x), j in self.ids.items():
                if x == int(config.space_unit):
                    self.pinned[j] = lm.space_idx
        self.movable = np.array([j for j in range(U) if j not in self.pinned], dtype=np.int64)
        self.mode = 1 if config.nulls else 0
        # occurrence CSR (position kernel)
        pos = np.nonzero(self.kind == 1)[0]
        units = self.seq[pos]
        o = np.argsort(units, kind="stable")
        self.opos = pos[o].astype(np.int64)
        self.optr = np.zeros(U + 2, dtype=np.int64)
        np.cumsum(np.bincount(units, minlength=U + 1), out=self.optr[1:])
        # n-gram table (count-table kernel)
        if True:  # table is always built: the no-null stage of a null solve uses it too
            w = np.lib.stride_tricks.sliding_window_view(self.seq, n)
            ok = self.kind[n - 1:] != 0          # window ends on a predicted position
            w = w[ok]
            B = U + 1
            code = np.zeros(len(w), dtype=np.int64)
            for j in range(n):
                code = code * B + w[:, j]
            uc, cnt = np.unique(code, return_counts=True)
            grams = np.zeros((len(uc), n), dtype=np.int64)
            r = uc.copy()
            for j in range(n - 1, -1, -1):
                grams[:, j] = r % B
                r //= B
            self.grams = grams
            self.gcounts = cnt.astype(np.float64)
            pu = np.concatenate([grams[:, j] for j in range(n)])
            pg = np.concatenate([np.arange(len(uc))] * n)
            pc = np.unique(pu * len(uc) + pg)
            pu, pg = pc // len(uc), pc % len(uc)
            # expand: one contiguous row per (unit, gram) entry, so a move scans memory linearly
            ent = grams[pg]
            W = np.zeros(len(pg), dtype=np.int64)
            for j in range(n):
                W += (ent[:, j] == pu) * (lm.S ** (n - 1 - j))
            self.gidx = W
            self.grams = np.ascontiguousarray(ent.astype(np.int32))
            self.gcounts = np.ascontiguousarray(self.gcounts[pg])
            self.gptr = np.zeros(U + 2, dtype=np.int64)
            np.cumsum(np.bincount(pu, minlength=U + 1), out=self.gptr[1:])
        self.uni = np.asarray(lm.unigram, dtype=np.float64)[: self.nlet].copy()
        if self.uni.sum() > 0:
            self.uni /= self.uni.sum()
        self.L = lm.logp

    def counts(self, cls):
        G = len(self.group_names)
        homc = np.zeros((G, self.NULL + 1), dtype=np.int64)
        ncg = np.zeros((G, self.NULL + 1), dtype=np.float64)
        for j in range(self.U):
            homc[self.ugroup[j], cls[j]] += 1
            ncg[self.ugroup[j], cls[j]] += self.freq[j]
        return homc, ncg

    def lm_score(self, cls) -> float:
        return float(_full_score(cls, self.seq, self.kind, self.L, self.S, self.n, self.NULL))

    def aux_score(self, cls) -> float:
        _, ncg = self.counts(cls)
        return float(sum(_group_term(ncg[g], self.NULL, self.nlet, self.uni,
                                     self.cfg.channel_weight, self.cfg.prior_weight)
                         for g in range(ncg.shape[0])))

    def init_cls(self, rng: np.random.Generator) -> np.ndarray:
        cls = np.zeros(self.U + 1, dtype=np.int64)
        for j, c in self.pinned.items():
            cls[j] = c
        letters = [c for c in self.allowed if c != self.NULL]
        p = self.uni[letters] + 1e-3
        p /= p.sum()
        draw = rng.choice(np.array(letters), size=len(self.movable), p=p)
        cls[self.movable] = draw
        return cls

    def delta(self, u, c, cls) -> float:
        return float(_lm_delta(u, c, cls, self.mode, self.grams, self.gcounts, self.gptr, self.gidx,
                               self.seq, self.kind, self.optr, self.opos, self.L, self.S, self.n,
                               self.NULL))


def _limits(prob: _Problem, cfg: SolverConfig) -> tuple[int, int, float]:
    big = 10 ** 9
    maxhom = int(cfg.max_homophones) if cfg.max_homophones else big
    maxspace = int(cfg.max_space_units) if cfg.max_space_units else big
    maxnull = float(cfg.max_null_share) if cfg.nulls else 0.0
    return maxhom, maxspace, maxnull


def solve(unit_lines: Sequence[Sequence[int]], lm: DenseLM, config: SolverConfig | dict | None = None,
          rng: np.random.Generator | int | None = None) -> Key:
    cfg = config if isinstance(config, SolverConfig) else SolverConfig(**(config or {}))
    rng = rng if isinstance(rng, np.random.Generator) else np.random.default_rng(408 if rng is None else rng)
    prob = _Problem(unit_lines, lm, cfg)
    maxhom, maxspace, maxnull = _limits(prob, cfg)
    mean_f = prob.N / max(len(prob.movable), 1)
    T0, T1 = cfg.t0 * mean_f, cfg.t1 * mean_f
    n_iters = int(cfg.iters_per_unit * len(prob.movable))
    seeds = rng.integers(0, 2 ** 31 - 1, size=cfg.restarts)
    best = None
    scores, secs = [], []
    total_moves, total_t = 0, 0.0
    for r in range(cfg.restarts):
        t = time.perf_counter()
        cls = prob.init_cls(np.random.default_rng(int(seeds[r])))
        stages = [(0, prob.allowed[prob.allowed != prob.NULL], n_iters, T0)]
        if cfg.nulls:
            stages.append((1, prob.allowed, int(cfg.null_stage_iters_per_unit * len(prob.movable)),
                           cfg.null_stage_t0 * mean_f))
        for si, (mode, allowed, iters, t_start) in enumerate(stages):
            homc, ncg = prob.counts(cls)
            lm0 = prob.lm_score(cls)
            _anneal(cls, prob.movable, allowed, prob.freq, prob.ugroup, homc, ncg, prob.gtot,
                    mode, prob.grams, prob.gcounts, prob.gptr, prob.gidx, prob.seq, prob.kind,
                    prob.optr, prob.opos, prob.L, prob.S, prob.n, prob.NULL, prob.nlet, prob.uni,
                    float(cfg.channel_weight), float(cfg.prior_weight), maxhom, maxspace, maxnull,
                    lm.space_idx, iters, float(t_start), float(T1), float(cfg.p_swap),
                    int(cfg.polish_sweeps), int(seeds[r]) + si, float(lm0))
            total_moves += iters
        dt = time.perf_counter() - t
        # exact re-score (guards against drift of the incremental sums)
        lm_exact = prob.lm_score(cls)
        obj = lm_exact + prob.aux_score(cls)
        scores.append(float(obj))
        secs.append(round(dt, 3))
        total_t += dt
        if best is None or obj > best[0]:
            best = (obj, cls.copy(), lm_exact)
    obj, cls, lm_exact = best
    n_pred = int((prob.kind == 2).sum() + sum(prob.freq[j] for j in range(prob.U) if cls[j] != prob.NULL))
    return Key(maps=_maps_from_cls(prob, cls), alphabet=lm.alphabet, spaced=lm.spaced,
               config=cfg.to_json(), score=float(obj), lm_bits_per_symbol=float(-lm_exact / max(n_pred, 1)),
               restart_scores=scores, restart_seconds=secs, n_units=prob.U, n_symbols=int(prob.N),
               moves_per_second=float(total_moves / max(total_t, 1e-9)), lm_meta=dict(lm.meta))


def _maps_from_cls(prob: _Problem, cls) -> dict:
    maps: dict = {g: {} for g in prob.group_names}
    for (gi, x), j in sorted(prob.ids.items()):
        c = int(cls[j])
        maps[prob.group_names[gi]][str(x)] = None if c == prob.NULL else prob.lm.symbol(c)
    return maps


def decode(key: Key, unit_lines: Sequence[Sequence[int]], groups: Sequence | None = None) -> list[str]:
    """Decoded line strings. Units unseen when the key was fitted decode to nothing."""
    if groups is None and len(key.maps) > 1:
        raise ValueError("this key has several groups: pass groups=")
    labs = _group_labels(unit_lines, groups) if groups is not None else [next(iter(key.maps))] * len(unit_lines)
    out = []
    for ln, g in zip(unit_lines, labs):
        m = key.maps[g]
        out.append("".join((m.get(str(int(x))) or "") for x in ln))
    return out


def heldout_bits_per_symbol(key: Key, unit_lines: Sequence[Sequence[int]], lm: DenseLM,
                            groups: Sequence | None = None) -> float:
    """Cross-entropy (bits per predicted symbol incl. one end-of-line per line) of the decoded
    lines under ``lm``. Lines that decode to nothing are skipped."""
    return lm.bits_per_symbol(decode(key, unit_lines, groups))


def key_bits(key: Key) -> float:
    """Description length of the key: each unit chooses one of the allowed classes."""
    cfg = key.config
    n_cls = len(key.alphabet) + (1 if cfg.get("spaces") == "lm" else 0) + (1 if cfg.get("nulls") else 0)
    free = sum(len(m) for m in key.maps.values())
    if cfg.get("spaces") == "fixed":
        free -= len(key.maps)
    return float(free * math.log2(max(n_cls, 1)))


def full_score(unit_lines, lm: DenseLM, config: SolverConfig, key: Key) -> float:
    """Objective of a given key (for tests and calibration)."""
    prob = _Problem(unit_lines, lm, config)
    cls = cls_from_key(prob, key)
    return prob.lm_score(cls) + prob.aux_score(cls)


def cls_from_key(prob: _Problem, key: Key) -> np.ndarray:
    inv = {prob.lm.symbol(i): i for i in range(prob.S - 1)}
    cls = np.zeros(prob.U + 1, dtype=np.int64)
    cls[prob.U] = prob.lm.bnd_idx
    for (gi, x), j in prob.ids.items():
        s = key.maps[prob.group_names[gi]].get(str(x))
        cls[j] = prob.NULL if s is None else inv[s]
    return cls


def warmup() -> None:
    """Compile the numba kernels on a tiny problem (cache=True keeps them on disk)."""
    from .lm_dense import build_dense
    lm = build_dense(["ab ba ab", "ba ab"], "ab", 3, True)
    lines = [[0, 1, 2, 1, 0], [1, 0, 2, 0, 1]]
    solve(lines, lm, SolverConfig(restarts=1, iters_per_unit=10), 1)
    solve(lines, lm, SolverConfig(restarts=1, iters_per_unit=10, nulls=True), 1)
