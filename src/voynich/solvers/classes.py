"""Language-free homophone merging (task A5-dev): induce a partition of role-tagged cipher units into K
classes such that a class model predicts the unit stream well.

Model (order 1, used for induction):
    P(u_i | history) = P(c_i | c_{i-1}) * P(r_i | c_i, r_{i-1}) * P(u_i | c_i, r_i [, dialect])
with c_i = c(u_i) (hard clustering), r_i the role of u_i (W/P/S, fixed per unit) and r_{i-1} in
{W, P, S, BOS}. Lines are bounded by a boundary class B = K. The role factor makes the model a proper
distribution over units (the unit carries its role), so held-out bits are comparable with unit n-grams.

Induction maximises the training log-likelihood (ML counts) with an exchange algorithm (one unit moves
to another class, exact incremental update, numba), annealed Gibbs sweeps then greedy sweeps, restarts.
``order=2`` scores held-out data with an interpolated class-trigram on top of classes induced with the
order-1 objective (the induction objective itself is order 1).

Tied dialects (``groups``): transitions and role factor shared; emissions P(u | c, r, d) per dialect d,
backed off (Witten-Bell) to the pooled emission at held-out time.

Development code for PLANTS and NULLS only.
"""
from __future__ import annotations

import math
import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Sequence

import numpy as np
from numba import njit

ROLE_IX = {"W": 0, "P": 1, "S": 2}
BOS_ROLE = 3


@njit(cache=True)
def _f(x):
    return x * math.log(x) if x > 0 else 0.0


@njit(cache=True)
def _cross_sum(T, a):
    """sum f over row a and column a of T (cell (a,a) once)."""
    n = T.shape[0]
    s = 0.0
    for j in range(n):
        s += _f(T[a, j])
        if j != a:
            s += _f(T[j, a])
    return s


@njit(cache=True)
def _objective(cls, T, Trow, Rr, Rrp, E):
    s = 0.0
    n = T.shape[0]
    for i in range(n):
        s -= _f(Trow[i])
        for j in range(n):
            s += _f(T[i, j])
    for c in range(Rr.shape[0]):
        for p in range(Rr.shape[1]):
            s -= _f(Rrp[c, p])
            for r in range(Rr.shape[2]):
                s += _f(Rr[c, p, r])
        for r in range(E.shape[1]):
            for d in range(E.shape[2]):
                s -= _f(E[c, r, d])
    return s


@njit(cache=True)
def _remove(u, a, cls, outc, inc, selfc, nocc, role, rpc, nd, T, Trow, Rr, Rrp, E):
    K1 = T.shape[0]
    for j in range(K1):
        T[a, j] -= outc[u, j]
        T[j, a] -= inc[u, j]
    T[a, a] += selfc[u]
    Trow[a] -= nocc[u]
    r = role[u]
    for p in range(4):
        Rr[a, p, r] -= rpc[u, p]
        Rrp[a, p] -= rpc[u, p]
    for d in range(E.shape[2]):
        E[a, r, d] -= nd[u, d]


@njit(cache=True)
def _add(u, b, a_old, cls, outc, inc, selfc, nocc, role, rpc, nd, T, Trow, Rr, Rrp, E, sign):
    """Add (sign=+1) or take back (sign=-1) unit u to class b, given u was removed from a_old (its own
    entries in outc/inc still sit at a_old)."""
    K1 = T.shape[0]
    s = selfc[u]
    for j in range(K1):
        o = outc[u, j] - (s if j == a_old else 0.0)
        i = inc[u, j] - (s if j == a_old else 0.0)
        T[b, j] += sign * o
        if j != b:
            T[j, b] += sign * i
        else:
            T[b, b] += sign * i
    T[b, b] += sign * s
    Trow[b] += sign * nocc[u]
    r = role[u]
    for p in range(4):
        Rr[b, p, r] += sign * rpc[u, p]
        Rrp[b, p] += sign * rpc[u, p]
    for d in range(E.shape[2]):
        E[b, r, d] += sign * nd[u, d]


@njit(cache=True)
def _local(b, u, T, Trow, Rr, Rrp, E, role):
    """Objective terms touching class b (transitions row/col b, role and emission entries of b, role u)."""
    s = _cross_sum(T, b) - _f(Trow[b])
    for p in range(4):
        s -= _f(Rrp[b, p])
        for r in range(3):
            s += _f(Rr[b, p, r])
    for r in range(3):
        for d in range(E.shape[2]):
            s -= _f(E[b, r, d])
    return s


@njit(cache=True)
def _gain(u, b, a_old, outc, inc, selfc, nocc, role, rpc, nd, T, Trow, Rr, Rrp, E):
    """F(after adding removed unit u to class b) - F(removed state); only row/col b and b's entries change."""
    K1 = T.shape[0]
    s = selfc[u]
    g = 0.0
    for j in range(K1):
        o = outc[u, j] - (s if j == a_old else 0.0)
        if j == b:
            i = inc[u, j] - (s if j == a_old else 0.0)
            x = T[b, b]
            g += _f(x + o + i + s) - _f(x)
        else:
            x = T[b, j]
            g += _f(x + o) - _f(x)
            i = inc[u, j] - (s if j == a_old else 0.0)
            y = T[j, b]
            g += _f(y + i) - _f(y)
    g -= _f(Trow[b] + nocc[u]) - _f(Trow[b])
    r = role[u]
    for p in range(4):
        n = rpc[u, p]
        if n > 0:
            g += _f(Rr[b, p, r] + n) - _f(Rr[b, p, r])
            g -= _f(Rrp[b, p] + n) - _f(Rrp[b, p])
    for d in range(E.shape[2]):
        n = nd[u, d]
        if n > 0:
            g -= _f(E[b, r, d] + n) - _f(E[b, r, d])
    return g


@njit(cache=True)
def _sweeps(cls, K, outc, inc, selfc, nocc, role, rpc, nd, T, Trow, Rr, Rrp, E,
            pred_ptr, pred_idx, pred_cnt, succ_ptr, succ_idx, succ_cnt, temps, max_greedy, seed, deadline_iters):
    np.random.seed(seed)
    U = cls.shape[0]
    deltas = np.zeros(K)
    ua0s = np.zeros(K)
    n_moves = 0
    n_temps = temps.shape[0]
    total = n_temps + max_greedy
    it = 0
    for sw in range(total):
        greedy = sw >= n_temps
        Tcur = temps[sw] if not greedy else 0.0
        order = np.random.permutation(U)
        changed = 0
        for q in range(U):
            u = order[q]
            if nocc[u] == 0:
                continue
            a = cls[u]
            _remove(u, a, cls, outc, inc, selfc, nocc, role, rpc, nd, T, Trow, Rr, Rrp, E)
            for b in range(K):
                deltas[b] = _gain(u, b, a, outc, inc, selfc, nocc, role, rpc, nd, T, Trow, Rr, Rrp, E)
            # choose
            if greedy:
                nb = a
                best = deltas[a] + 1e-9
                for b in range(K):
                    if deltas[b] > best:
                        best = deltas[b]
                        nb = b
            else:
                m = deltas.max()
                w = np.exp((deltas - m) / Tcur)
                w /= w.sum()
                x = np.random.random()
                acc = 0.0
                nb = K - 1
                for b in range(K):
                    acc += w[b]
                    if x < acc:
                        nb = b
                        break
            _add(u, nb, a, cls, outc, inc, selfc, nocc, role, rpc, nd, T, Trow, Rr, Rrp, E, 1.0)
            if nb != a:
                changed += 1
                n_moves += 1
                for k in range(pred_ptr[u], pred_ptr[u + 1]):
                    v = pred_idx[k]
                    outc[v, a] -= pred_cnt[k]
                    outc[v, nb] += pred_cnt[k]
                for k in range(succ_ptr[u], succ_ptr[u + 1]):
                    w2 = succ_idx[k]
                    inc[w2, a] -= succ_cnt[k]
                    inc[w2, nb] += succ_cnt[k]
                cls[u] = nb
            it += 1
        if greedy and changed == 0:
            break
        if it > deadline_iters:
            break
    return n_moves


# ------------------------------------------------------------------------------------------- data
@dataclass
class _Data:
    U: int
    D: int
    role: np.ndarray
    nocc: np.ndarray
    selfc: np.ndarray
    rpc: np.ndarray
    nd: np.ndarray
    bos: np.ndarray
    eos: np.ndarray
    pairs: dict
    n_lines: int


def _prep(unit_lines, roles, groups, U, D) -> _Data:
    role = np.asarray(roles, dtype=np.int64)
    nocc = np.zeros(U)
    selfc = np.zeros(U)
    rpc = np.zeros((U, 4))
    nd = np.zeros((U, D))
    bos = np.zeros(U)
    eos = np.zeros(U)
    pairs: Counter = Counter()
    for li, ln in enumerate(unit_lines):
        if not ln:
            continue
        d = 0 if groups is None else int(groups[li])
        prev = -1
        for x in ln:
            x = int(x)
            nocc[x] += 1
            nd[x, d] += 1
            rpc[x, BOS_ROLE if prev < 0 else role[prev]] += 1
            if prev < 0:
                bos[x] += 1
            else:
                pairs[(prev, x)] += 1
                if prev == x:
                    selfc[x] += 1
            prev = x
        eos[prev] += 1
    return _Data(U, D, role, nocc, selfc, rpc, nd, bos, eos, dict(pairs), sum(1 for ln in unit_lines if ln))


def _csr(U, items):
    ptr = np.zeros(U + 1, dtype=np.int64)
    rows = sorted(items)
    for r, _, _ in rows:
        ptr[r + 1] += 1
    ptr = np.cumsum(ptr)
    idx = np.array([c for _, c, _ in rows], dtype=np.int64)
    cnt = np.array([n for _, _, n in rows], dtype=np.float64)
    return ptr, idx, cnt


def _state(dat: _Data, cls: np.ndarray, K: int):
    U = dat.U
    B = K
    if not hasattr(dat, "_pa"):
        ks = list(dat.pairs.items())
        dat._pa = np.array([k[0] for k, _ in ks], dtype=np.int64)
        dat._pb = np.array([k[1] for k, _ in ks], dtype=np.int64)
        dat._pn = np.array([n for _, n in ks], dtype=np.float64)
    pa, pb, pn = dat._pa, dat._pb, dat._pn
    outc = np.zeros((U, K + 1))
    inc = np.zeros((U, K + 1))
    np.add.at(outc, (pa, cls[pb]), pn)
    np.add.at(inc, (pb, cls[pa]), pn)
    outc[:, B] += dat.eos
    inc[:, B] += dat.bos
    T = np.zeros((K + 1, K + 1))
    np.add.at(T, (cls[pa], cls[pb]), pn)
    np.add.at(T[B], cls, dat.bos)
    np.add.at(T[:, B], cls, dat.eos)
    Trow = T.sum(axis=1)
    Rr = np.zeros((K + 1, 4, 3))
    Rrp = np.zeros((K + 1, 4))
    E = np.zeros((K + 1, 3, dat.D))
    for p in range(4):
        np.add.at(Rr[:, p, :], (cls, dat.role), dat.rpc[:, p])
        np.add.at(Rrp[:, p], cls, dat.rpc[:, p])
    for d in range(dat.D):
        np.add.at(E[:, :, d], (cls, dat.role), dat.nd[:, d])
    return outc, inc, T, Trow, Rr, Rrp, E


@dataclass
class ClassModel:
    K: int
    order: int
    cls: np.ndarray                 # unit id -> class
    roles: np.ndarray
    n_units: int
    n_dialects: int
    train_loglik_nats: float
    restart_logliks: list = field(default_factory=list)
    restart_classes: list = field(default_factory=list)
    ils_accepted: list = field(default_factory=list)
    seconds: float = 0.0
    train_lines: list = field(default_factory=list)
    train_groups: list | None = None

    def class_lines(self, unit_lines, unk_class: int | None = None):
        V = self.n_units
        uc = self.K if unk_class is None else unk_class
        return [[int(self.cls[x]) if x < V else uc for x in ln] for ln in unit_lines]


def train_loglik(unit_lines, roles, cls, K, groups=None, n_dialects=1) -> float:
    """ML training log-likelihood (nats) up to the constant sum_u,d f(N(u,d)) (recomputed from scratch)."""
    U = len(roles)
    dat = _prep(unit_lines, roles, groups, U, n_dialects)
    st = _state(dat, np.asarray(cls, dtype=np.int64), K)
    return float(_objective(cls, st[2], st[3], st[4], st[5], st[6]))


def induce_classes(unit_lines: Sequence[Sequence[int]], roles: Sequence[int], K: int, order: int = 1,
                   restarts: int = 8, seed: int = 408, groups: Sequence[int] | None = None,
                   anneal_sweeps: int = 30, t0: float = 3.0, t1: float = 0.05, max_greedy: int = 30,
                   time_limit: float = 120.0, init: np.ndarray | None = None, ils_iters: int = 100,
                   ils_sweeps: int = 15, ils_t0: float = 1.0) -> ClassModel:
    """Exchange-algorithm class induction. ``unit_lines``: lines of unit ids 0..V-1 (V = len(roles));
    ``roles``: 0/1/2 (W/P/S) per unit id; ``groups``: optional dialect label (int) per line.
    Annealing temperatures are in nats of log-likelihood change."""
    t_start = time.perf_counter()
    U = len(roles)
    D = 1 if groups is None else int(max(groups)) + 1
    dat = _prep(unit_lines, roles, groups, U, D)
    pred = [(x, p, n) for (p, x), n in dat.pairs.items()]   # row x: its predecessors p
    succ = [(p, x, n) for (p, x), n in dat.pairs.items()]   # row p: its successors x
    pp, pi, pc = _csr(U, pred)
    sp, si, sc = _csr(U, succ)
    temps = np.geomspace(t0, t1, anneal_sweeps) if anneal_sweeps > 0 else np.zeros(0)
    rng = np.random.default_rng(seed)
    best = None
    lls, finals, ils_acc = [], [], []
    for r in range(restarts):
        if r > 0 and time.perf_counter() - t_start > time_limit:
            break
        cls = init.copy() if (init is not None and r == 0) else rng.integers(0, K, size=U).astype(np.int64)

        def run(c, tt):
            outc, inc, T, Trow, Rr, Rrp, E = _state(dat, c, K)
            _sweeps(c, K, outc, inc, dat.selfc, dat.nocc, dat.role, dat.rpc, dat.nd, T, Trow, Rr, Rrp, E,
                    pp, pi, pc, sp, si, sc, tt, max_greedy, int(rng.integers(0, 2 ** 31 - 1)), 10 ** 12)
            st = _state(dat, c, K)
            return float(_objective(c, st[2], st[3], st[4], st[5], st[6]))
        ll = run(cls, temps)
        # iterated local search: merge two classes and split a third at random, short low-T anneal
        low = np.geomspace(ils_t0, t1, ils_sweeps)
        n_acc = 0
        for it in range(ils_iters):
            if time.perf_counter() - t_start > time_limit:
                break
            c2 = cls.copy()
            x, y = rng.choice(K, size=2, replace=False)
            c2[c2 == y] = x
            z = int(rng.integers(K))
            mem = np.flatnonzero(c2 == z)
            if len(mem):
                c2[mem[rng.random(len(mem)) < 0.5]] = y
            l2 = run(c2, low)
            if l2 > ll + 1e-9:
                cls, ll = c2, l2
                n_acc += 1
        ils_acc.append(n_acc)
        lls.append(ll)
        finals.append(cls.copy())
        if best is None or ll > best[0]:
            best = (ll, cls.copy())
    return ClassModel(K=K, order=order, cls=best[1], roles=np.asarray(roles, dtype=np.int64), n_units=U,
                      n_dialects=D, train_loglik_nats=best[0], restart_logliks=lls, restart_classes=finals,
                      ils_accepted=ils_acc,
                      seconds=time.perf_counter() - t_start, train_lines=[list(map(int, l)) for l in unit_lines],
                      train_groups=None if groups is None else [int(g) for g in groups])


def with_classes(model: ClassModel, cls: np.ndarray, order: int | None = None) -> ClassModel:
    """Same training data, other class assignment (e.g. random classes of matched sizes, or truth)."""
    return ClassModel(K=int(max(model.K, int(np.max(cls)) + 1)), order=model.order if order is None else order,
                      cls=np.asarray(cls, dtype=np.int64), roles=model.roles, n_units=model.n_units,
                      n_dialects=model.n_dialects, train_loglik_nats=float("nan"), train_lines=model.train_lines,
                      train_groups=model.train_groups)


def random_matched(cls: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Random classes with the same class sizes (unit counts per class)."""
    return np.asarray(cls)[rng.permutation(len(cls))]


# ------------------------------------------------------------------------------------- held-out scoring
def _unk_bits(train_lines, V) -> float:
    """Bits for an UNK unit = the harness add-0.5 unigram's UNK probability (same for every model)."""
    N = sum(len(l) for l in train_lines) + len(train_lines)
    return -math.log2(0.5 / (N + 0.5 * (V + 2)))


def heldout_line_bits(model: ClassModel, dev_lines: Sequence[Sequence[int]], dev_groups=None,
                      order: int | None = None) -> np.ndarray:
    """Per dev line bits (incl. end of line). Units id >= V are UNK: fixed cost (see ``_unk_bits``), and the
    class context resets to the boundary."""
    order = model.order if order is None else order
    K, V, cls, role = model.K, model.n_units, model.cls, model.roles
    B = K
    D = model.n_dialects
    tr, tg = model.train_lines, model.train_groups
    # counts
    uni = np.zeros(K + 1)
    big = np.zeros((K + 1, K + 1))
    tri: dict = {}
    Rr = np.zeros((K + 1, 4, 3))
    Ncr = np.zeros((K + 1, 3))
    Ncrd = np.zeros((K + 1, 3, D))
    Nu = np.zeros(V)
    Nud = np.zeros((V, D))
    for li, ln in enumerate(tr):
        d = 0 if tg is None else tg[li]
        cs = [B, B] + [int(cls[x]) for x in ln] + [B]
        prevr = BOS_ROLE
        for x in ln:
            Rr[cls[x], prevr, role[x]] += 1
            Ncr[cls[x], role[x]] += 1
            Ncrd[cls[x], role[x], d] += 1
            Nu[x] += 1
            Nud[x, d] += 1
            prevr = role[x]
        for i in range(2, len(cs)):
            uni[cs[i]] += 1
            big[cs[i - 1], cs[i]] += 1
            k = (cs[i - 2], cs[i - 1])
            tri.setdefault(k, Counter())[cs[i]] += 1
    p_uni = (uni + 0.5) / (uni.sum() + 0.5 * (K + 1))
    brow = big.sum(1)
    btyp = (big > 0).sum(1)
    tri_tot = {k: (sum(c.values()), len(c)) for k, c in tri.items()}
    ntyp_cr = np.zeros((K + 1, 3))
    ntyp_crd = np.zeros((K + 1, 3, D))
    for u in range(V):
        if Nu[u] > 0:
            ntyp_cr[cls[u], role[u]] += 1
            for d in range(D):
                ntyp_crd[cls[u], role[u], d] += Nud[u, d] > 0
    unk = _unk_bits(tr, V)

    def p_trans(h2, h1, c):
        p = p_uni[c]
        if brow[h1] > 0:
            p = (big[h1, c] + btyp[h1] * p) / (brow[h1] + btyp[h1])
        if order >= 2:
            t = tri_tot.get((h2, h1))
            if t:
                p = (tri[(h2, h1)].get(c, 0) + t[1] * p) / (t[0] + t[1])
        return p

    out = []
    for li, ln in enumerate(dev_lines):
        d = 0 if (dev_groups is None or D == 1) else int(dev_groups[li])
        h2, h1, prevr = B, B, BOS_ROLE
        b = 0.0
        for x in ln:
            x = int(x)
            if x >= V or Nu[x] == 0:
                b += unk
                h2, h1, prevr = B, B, BOS_ROLE
                continue
            c, r = int(cls[x]), int(role[x])
            b -= math.log2(p_trans(h2, h1, c))
            b -= math.log2((Rr[c, prevr, r] + 0.5) / (Rr[c, prevr].sum() + 1.5))
            pe = (Nu[x] + 0.5) / (Ncr[c, r] + 0.5 * ntyp_cr[c, r])
            if D > 1:
                lam = ntyp_crd[c, r, d] + 1.0
                pe = (Nud[x, d] + lam * pe) / (Ncrd[c, r, d] + lam)
            b -= math.log2(pe)
            h2, h1, prevr = h1, c, r
        b -= math.log2(p_trans(h2, h1, B))
        out.append(b)
    return np.array(out)


def heldout_bits_per_unit(model: ClassModel, dev_lines, dev_groups=None, order: int | None = None) -> float:
    n = sum(len(l) for l in dev_lines)
    return float(heldout_line_bits(model, dev_lines, dev_groups, order).sum() / max(n, 1))


# ------------------------------------------------------------------------------------- evaluation helpers
def purity_stats(cls: np.ndarray, unit_truth: dict, weights: np.ndarray) -> dict:
    """Frequency-weighted purity (class -> majority letter), inverse purity (letter -> majority class) and
    adjusted Rand index over unit occurrences. ``unit_truth``: unit id -> letter (units without truth skipped)."""
    cont: Counter = Counter()
    for u, l in unit_truth.items():
        w = float(weights[u])
        if w > 0 and u < len(cls):
            cont[(int(cls[u]), l)] += w
    tot = sum(cont.values())
    if tot == 0:
        return {"purity": None, "inverse_purity": None, "ari": None}
    bycls: dict = {}
    bylet: dict = {}
    for (c, l), w in cont.items():
        bycls.setdefault(c, Counter())[l] += w
        bylet.setdefault(l, Counter())[c] += w
    pur = sum(max(v.values()) for v in bycls.values()) / tot
    inv = sum(max(v.values()) for v in bylet.values()) / tot

    def c2(x):
        return x * (x - 1) / 2
    sij = sum(c2(w) for w in cont.values())
    sa = sum(c2(sum(v.values())) for v in bycls.values())
    sb = sum(c2(sum(v.values())) for v in bylet.values())
    exp = sa * sb / c2(tot)
    mx = (sa + sb) / 2
    ari = (sij - exp) / (mx - exp) if mx != exp else 0.0
    return {"purity": pur, "inverse_purity": inv, "ari": ari, "n_classes_used": len(bycls),
            "n_letters": len(bylet)}
