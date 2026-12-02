"""Lean scoring harness for decoding attacks: one cell = (unit scheme, language model, solver config).

A cell fits a homophonic key on training unit lines and scores how well that key predicts held-out unit
lines, in bits per cipher unit, against controls. Exact definitions (also in experiments/W2-h1/README.md):

Inner split of FIT (``inner_split``)
    Pages are grouped by bifolio; a bifolio's stratum is the most common Currier language of its pages
    ("?" if none). Within each stratum (sorted by name) the bifolios (sorted) are permuted with
    ``np.random.default_rng(seed)`` (one generator, strata in order) and dealt round-robin into ``k`` folds,
    continuing the deal across strata. Fold ``fold`` is fit-dev (~1/k = 20% for k=5), the rest fit-train.

Unit inventory
    Units are integer-coded on the training stream (``units.to_ints`` order, ids 0..V-1). Held-out units
    never seen in training are mapped to one escape symbol UNK = V. Every model below codes UNK as one symbol
    (the identity of a novel unit is not spelled out; this omitted cost is identical for J, J_uni and
    J_ngram, so gains and gaps are unaffected). EOL = V+1 ends each line in every model.

Score J of a key (bits per held-out cipher unit; proper sequential code over lines of units)
    Generative reading: at each position a null flag is coded (p_null); a null position emits a unit from
    P(u | NULL); a non-null position codes the next plaintext symbol with the language model (letter, word
    space, or EOL which ends the line) and then emits a unit from P(u | class). Hence per line:
        bits = LM bits of the decoded line (non-null symbols + EOL, ``order-1`` boundary pads)
             + sum over non-null units  [-log2 P(u | key(u)) - log2(1 - p_null)]  + (-log2(1 - p_null)) for EOL
             + sum over null units      [-log2 p_null - log2 P(u | NULL)]
    J = sum of bits over held-out lines / number of held-out units (EOLs not counted in the denominator).
    Units the key maps to None and UNK units form the NULL class. Estimates come from the training stream
    decoded with the same key, add-0.5 smoothing:
        p_null = (n_null + 0.5) / (n_null + n_nonnull_flags + 1),  n_nonnull_flags = non-null units + lines
        P(u | c) = (n(c,u) + 0.5) / (n(c) + 0.5 * |U_c|)   over U_c = units the key maps to c
                   (U_NULL additionally contains UNK, so unseen held-out units get the smoothed NULL mass).
    Given the key (fixed before seeing held-out data) this is a normalised code: each step is a proper
    distribution. Approximations: the key itself is not coded here (it is in the flexibility term); the LM is
    the stored float32 KN tensor (normalised to float32 precision).

Baselines on the same held-out stream (same inventory incl. UNK and EOL)
    J_uni: unit unigram from training, P(x) = (c(x)+0.5) / (N + 0.5*(V+2)) over V units + UNK + EOL.
    J_ngram: order-3 unit n-gram, interpolated Witten-Bell, recursion bottoming out in J_uni's unigram,
    lines padded with order-1 BOS symbols. This is the "no language needed" ceiling.
    gain = J_uni - J;  gap_to_ngram = J - J_ngram.  95% CIs: bootstrap over held-out lines (1000 resamples).

Nativeness
    LM bits per predicted symbol (letters, spaces, EOL) of the decoded held-out lines, divided by the same
    model's bits per symbol on the 10% held-out part of its own corpus (``lm_dense.split_lines`` seed 408).

Controls (same code path, key refitted with the same seed and config)
    shuffle: units shuffled within each line, training and held-out alike.
    token_bag: each token (maximal run of non-space units) replaced by an i.i.d. draw from the token
    distribution of its own part (training tokens for training lines, held-out tokens for held-out lines);
    space runs and line lengths in tokens are kept. Needs a space unit; otherwise reported as unavailable.

Flexibility
    flex_bits = key_bits(key) + log2(n_cells); total_gain_bits = gain * n_heldout_units;
    net_bits = total_gain_bits - flex_bits.
"""

from __future__ import annotations

import hashlib
import json
import math
import time
from collections import Counter, defaultdict
from typing import Any, Sequence

import numpy as np

__all__ = ["inner_split", "encode_stream", "unigram_line_bits", "ngram_line_bits", "score_key",
           "shuffle_lines", "token_bag", "lm_reference_bits", "cell_job", "run_cell", "remote_lm_spec"]

SEED = 408
N_BOOT = 1000


# ----------------------------------------------------------------------------- split

def inner_split(pages: Sequence[Any], seed: int = SEED, fold: int = 0, k: int = 5) -> tuple[list, list]:
    """(train_pages, dev_pages): bifolio-grouped, Currier-stratified k-fold split; fold ``fold`` is dev."""
    if not 0 <= fold < k:
        raise ValueError("fold must be in [0, k)")
    bif: dict[str, list] = defaultdict(list)
    for p in pages:
        bif[p.bifolio].append(p)
    strata: dict[str, list[str]] = defaultdict(list)
    for b, ps in bif.items():
        c = Counter(p.currier or "?" for p in ps).most_common()
        top = sorted(x for x, n in c if n == c[0][1])[0]
        strata[top].append(b)
    rng = np.random.default_rng(seed)
    fold_of: dict[str, int] = {}
    deal = 0
    for s in sorted(strata):
        bs = sorted(strata[s])
        for i in rng.permutation(len(bs)):
            fold_of[bs[int(i)]] = deal % k
            deal += 1
    train = [p for p in pages if fold_of[p.bifolio] != fold]
    dev = [p for p in pages if fold_of[p.bifolio] == fold]
    return train, dev


# ----------------------------------------------------------------------------- streams

def encode_stream(lines: Sequence[Sequence[str]], vocab: Sequence[str]) -> list[list[int]]:
    """String unit lines -> ids by ``vocab``; units outside vocab -> UNK = len(vocab)."""
    idx = {u: i for i, u in enumerate(vocab)}
    V = len(vocab)
    return [[idx.get(u, V) for u in ln] for ln in lines]


def unigram_line_bits(train: Sequence[Sequence[int]], dev: Sequence[Sequence[int]], V: int) -> np.ndarray:
    """Per held-out line bits under the add-0.5 unit unigram (symbols 0..V-1, UNK=V, EOL=V+1)."""
    c = np.zeros(V + 2)
    for ln in train:
        np.add.at(c, np.asarray(ln, dtype=np.int64), 1)
    c[V + 1] += len(train)
    lp = -np.log2((c + 0.5) / (c.sum() + 0.5 * (V + 2)))
    return np.array([lp[np.asarray(list(ln) + [V + 1], dtype=np.int64)].sum() for ln in dev])


def ngram_line_bits(train: Sequence[Sequence[int]], dev: Sequence[Sequence[int]], V: int,
                    order: int = 3) -> np.ndarray:
    """Per held-out line bits under an interpolated Witten-Bell unit n-gram trained on ``train``."""
    EOL, BOS = V + 1, V + 2
    uni = np.zeros(V + 2)
    cnt = [defaultdict(Counter) for _ in range(order)]  # cnt[j][context of length j][w]
    for ln in train:
        s = [BOS] * (order - 1) + list(ln) + [EOL]
        for i in range(order - 1, len(s)):
            w = s[i]
            uni[w] += 1
            for j in range(1, order):
                cnt[j][tuple(s[i - j:i])][w] += 1
    p_uni = (uni + 0.5) / (uni.sum() + 0.5 * (V + 2))
    tot = [{h: (sum(c.values()), len(c)) for h, c in cnt[j].items()} for j in range(order)]
    out = []
    for ln in dev:
        s = [BOS] * (order - 1) + list(ln) + [EOL]
        b = 0.0
        for i in range(order - 1, len(s)):
            w = s[i]
            p = p_uni[w]
            for j in range(1, order):
                h = tuple(s[i - j:i])
                ct = tot[j].get(h)
                if ct:
                    n, t = ct
                    p = (cnt[j][h].get(w, 0) + t * p) / (n + t)
            b -= math.log2(p)
        out.append(b)
    return np.array(out)


def shuffle_lines(lines: Sequence[Sequence[int]], rng: np.random.Generator) -> list[list[int]]:
    return [[int(x) for x in rng.permutation(np.asarray(ln, dtype=np.int64))] for ln in lines]


def _segments(ln: Sequence[int], space: set) -> list[tuple[bool, list[int]]]:
    segs: list[tuple[bool, list[int]]] = []
    for x in ln:
        sp = int(x) in space
        if segs and segs[-1][0] == sp:
            segs[-1][1].append(int(x))
        else:
            segs.append((sp, [int(x)]))
    return segs


def token_bag(lines: Sequence[Sequence[int]], space_units: Sequence[int], rng: np.random.Generator) -> list[list[int]]:
    """Replace each token by an i.i.d. draw from this stream's token distribution; keep space runs."""
    space = {int(s) for s in space_units}
    segs = [_segments(ln, space) for ln in lines]
    toks = [tuple(s) for sg in segs for sp, s in sg if not sp]
    if not toks:
        return [list(ln) for ln in lines]
    draw = iter(rng.integers(0, len(toks), size=len(toks)))
    out = []
    for sg in segs:
        row: list[int] = []
        for sp, s in sg:
            row.extend(s if sp else toks[int(next(draw))])
        out.append(row)
    return out


# ----------------------------------------------------------------------------- key score

def _lm_line(lm, ids: list[int]) -> float:
    b = lm.bnd_idx
    s = np.array([b] * (lm.order - 1) + ids + [b], dtype=np.int64)
    w = np.lib.stride_tricks.sliding_window_view(s, lm.order)
    code = np.zeros(len(w), dtype=np.int64)
    for j in range(lm.order):
        code = code * lm.S + w[:, j]
    return float(-lm.logp[code].astype(np.float64).sum())


def score_key(key, train: Sequence[Sequence[int]], dev: Sequence[Sequence[int]], V: int, lm) -> dict:
    """Per-line code lengths of ``dev`` under the key (see module docstring). ``key.maps`` must have one group."""
    if len(key.maps) != 1:
        raise ValueError("score_key supports single-group keys only")
    m = next(iter(key.maps.values()))
    inv = {lm.symbol(i): i for i in range(lm.S - 1)}
    NULL = -1
    cls = np.full(V + 1, NULL, dtype=np.int64)  # UNK (=V) and unmapped units -> NULL
    for u, s in m.items():
        if s is not None and int(u) < V:
            cls[int(u)] = inv[s]
    # training estimates
    n_cu = Counter()
    for ln in train:
        n_cu.update(int(x) for x in ln)
    n_null = sum(n for u, n in n_cu.items() if cls[u] == NULL)
    n_flags = sum(n_cu.values()) - n_null + len(train)
    p_null = (n_null + 0.5) / (n_null + n_flags + 1.0)
    members: dict[int, list[int]] = defaultdict(list)
    for u in range(V + 1):
        members[int(cls[u])].append(u)
    ch = np.zeros(V + 1)
    for c, us in members.items():
        nc = sum(n_cu.get(u, 0) for u in us)
        for u in us:
            ch[u] = -math.log2((n_cu.get(u, 0) + 0.5) / (nc + 0.5 * len(us)))
    b_nonnull, b_null = -math.log2(1 - p_null), -math.log2(p_null)
    lm_bits, other, n_pred = [], [], 0
    for ln in dev:
        a = np.asarray(ln, dtype=np.int64)
        c = cls[a] if len(a) else a
        keep = c != NULL
        ids = [int(x) for x in c[keep]]
        lm_bits.append(_lm_line(lm, ids))
        n_pred += len(ids) + 1
        o = ch[a].sum() if len(a) else 0.0
        o += b_nonnull * (int(keep.sum()) + 1) + b_null * int((~keep).sum())
        other.append(float(o))
    lm_bits_a = np.array(lm_bits)
    return {"line_bits": lm_bits_a + np.array(other), "lm_bits": float(lm_bits_a.sum()),
            "lm_bits_per_symbol": float(lm_bits_a.sum() / max(n_pred, 1)), "p_null": p_null,
            "null_share_heldout": float(np.mean([cls[int(x)] == NULL for ln in dev for x in ln]))}


def _boot(num: np.ndarray, den: np.ndarray, seed: int) -> list[float]:
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(num), size=(N_BOOT, len(num)))
    r = num[idx].sum(1) / np.maximum(den[idx].sum(1), 1)
    return [float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))]


# ----------------------------------------------------------------------------- language models

def _load_lm(spec: dict):
    from voynich.solvers.lm_dense import load_dense
    if "path" in spec:
        return load_dense(spec["path"])
    return load_dense(spec["lang"], spec.get("variant", "spaced"), int(spec.get("order", 3)))


def lm_reference_bits(spec: dict, lm=None) -> float | None:
    """Bits per symbol of the model on the 10% held-out lines of its own corpus (local data needed unless
    the model meta stores it)."""
    lm = lm if lm is not None else _load_lm(spec)
    if "heldout_bits_per_symbol" in lm.meta:
        return float(lm.meta["heldout_bits_per_symbol"])
    try:
        from voynich.solvers.lm_dense import read_corpus, split_lines
        lines, sha = read_corpus(lm.meta.get("lang", spec.get("lang")))
    except (OSError, KeyError, TypeError):
        return None
    if lm.meta.get("corpus_sha256") not in (None, sha):
        return None
    _, held = split_lines(lines, int(lm.meta.get("split_seed", 408)))
    return float(lm.bits_per_symbol(held))


def remote_lm_spec(spec: dict) -> tuple[dict, dict]:
    """(spec for the container, local_files entry for runner.run_map): bakes the .npz at /data/<name>."""
    from voynich.solvers.lm_dense import dense_path
    p = dense_path(spec["lang"], spec.get("variant", "spaced"), int(spec.get("order", 3)))
    out = {k: v for k, v in spec.items() if k not in ("lang", "variant", "order")}
    out["path"] = f"/data/{p.name}"
    out.setdefault("ref_bits", lm_reference_bits(spec))
    return out, {str(p): out["path"]}


# ----------------------------------------------------------------------------- one cell

def _sha(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode("utf-8")).hexdigest()


def _evaluate(train, dev, V, lm, cfg, seed, bl, boot_seed) -> dict:
    from voynich.solvers.homophonic import key_bits, solve
    t = time.perf_counter()
    key = solve(train, lm, cfg, np.random.default_rng(int(seed)))
    t_solve = time.perf_counter() - t
    sc = score_key(key, train, dev, V, lm)
    n_units = np.array([len(ln) for ln in dev], dtype=float)
    N = float(n_units.sum())
    J = float(sc["line_bits"].sum() / N)
    gain = bl["J_uni"] - J
    return {"key": key, "J": J, "gain": gain, "gain_ci95": _boot(bl["uni"] - sc["line_bits"], n_units, boot_seed),
            "gap_to_ngram": J - bl["J_ngram"],
            "gap_to_ngram_ci95": _boot(sc["line_bits"] - bl["ngram"], n_units, boot_seed),
            "lm_bits_per_symbol_heldout": sc["lm_bits_per_symbol"], "p_null": sc["p_null"],
            "null_share_heldout": sc["null_share_heldout"], "key_bits": key_bits(key),
            "solver_objective_fit": key.score, "restart_scores": key.restart_scores,
            "seconds_solve": round(t_solve, 3)}


def _baselines(train, dev, V) -> dict:
    uni = unigram_line_bits(train, dev, V)
    ng = ngram_line_bits(train, dev, V)
    N = float(sum(len(ln) for ln in dev))
    return {"uni": uni, "ngram": ng, "J_uni": float(uni.sum() / N), "J_ngram": float(ng.sum() / N)}


def cell_job(args: dict, lm=None) -> dict:
    """JSON-in / JSON-out cell for ``runner.run_map`` (fn "voynich.harness.cell:cell_job").

    args = {"train_lines": [[int]], "dev_lines": [[int]] (UNK = n_units), "n_units": V,
            "lm": {"path": "/data/x.npz"} | {"lang", "variant", "order"}, "ref_bits": float | None,
            "config": {...SolverConfig...}, "seeds": [408], "n_cells": 1, "controls": true,
            "space_units": [int], "tag": any}
    Only the dense model is loaded on the remote side. ``lm`` (a DenseLM) may be passed directly locally.
    """
    t0 = time.perf_counter()
    lm = lm if lm is not None else _load_lm(args["lm"])
    ref = args.get("ref_bits")
    if ref is None:
        ref = lm.meta.get("heldout_bits_per_symbol")
    train = [[int(x) for x in ln] for ln in args["train_lines"]]
    dev = [[int(x) for x in ln] for ln in args["dev_lines"]]
    V = int(args["n_units"])
    cfg = dict(args.get("config", {}))
    n_cells = int(args.get("n_cells", 1))
    space_units = [int(s) for s in args.get("space_units", [])]
    N = sum(len(ln) for ln in dev)
    bl = _baselines(train, dev, V)
    runs = []
    for seed in args.get("seeds", [SEED]):
        seed = int(seed)
        r = _evaluate(train, dev, V, lm, cfg, seed, bl, seed)
        key = r.pop("key")
        r["key"] = json.loads(key.to_json())
        r["nativeness"] = (r["lm_bits_per_symbol_heldout"] / ref) if ref else None
        r["flex_bits"] = r["key_bits"] + math.log2(max(n_cells, 1))
        r["total_gain_bits"] = r["gain"] * N
        r["net_bits"] = r["total_gain_bits"] - r["flex_bits"]
        r["seed"] = seed
        ctl: dict = {}
        if args.get("controls", True):
            rng = np.random.default_rng([seed, 1])
            tr_s, dv_s = shuffle_lines(train, rng), shuffle_lines(dev, rng)
            c = _evaluate(tr_s, dv_s, V, lm, cfg, seed, _baselines(tr_s, dv_s, V), seed)
            c.pop("key")
            ctl["shuffle"] = c
            if space_units:
                rng = np.random.default_rng([seed, 2])
                tr_b, dv_b = token_bag(train, space_units, rng), token_bag(dev, space_units, rng)
                c = _evaluate(tr_b, dv_b, V, lm, cfg, seed, _baselines(tr_b, dv_b, V), seed)
                c.pop("key")
                ctl["token_bag"] = c
            else:
                ctl["token_bag"] = {"unavailable": "no space unit in this scheme"}
            for name, c in ctl.items():
                if "gain" in c:
                    r[f"gain_minus_{name}"] = r["gain"] - c["gain"]
        r["controls"] = ctl
        runs.append(r)
    best = max(runs, key=lambda r: r["solver_objective_fit"])
    return {"tag": args.get("tag"), "lm_spec": args.get("lm"), "lm_meta": lm.meta, "ref_bits": ref,
            "config": cfg, "n_units": V, "n_train_units": sum(len(ln) for ln in train),
            "n_train_lines": len(train), "n_heldout_units": N, "n_heldout_lines": len(dev),
            "n_heldout_unk": sum(int(x == V) for ln in dev for x in ln),
            "J_uni": bl["J_uni"], "J_ngram": bl["J_ngram"], "n_cells": n_cells,
            "best_seed": best["seed"], "runs": runs,
            "input_sha256": {"train": _sha(train), "dev": _sha(dev)},
            "seconds_total": round(time.perf_counter() - t0, 3)}


def _git_commit() -> str | None:
    import subprocess
    from pathlib import Path
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10,
                              cwd=str(Path(__file__).resolve().parents[3])).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def prepare_cell(scheme, lm_spec: dict, solver_cfg: dict, train_pages, dev_pages, seeds=(SEED,),
                 n_cells: int = 1, controls: bool = True) -> tuple[dict, dict]:
    """Fit the unit scheme on ``train_pages`` and build (cell_job args, local context incl. vocab)."""
    from voynich.units import scheme as us
    state = us.fit(scheme, train_pages)
    tr_ul = us.apply(scheme, state, train_pages)
    dv_ul = us.apply(scheme, state, dev_pages)
    train, vocab = us.to_ints(tr_ul)
    dev = encode_stream([ul.units for ul in dv_ul], vocab)
    cfg = dict(solver_cfg)
    if isinstance(cfg.get("space_unit"), str):
        cfg["space_unit"] = vocab.index(cfg["space_unit"])
    spaces = [vocab.index(s) for s in sorted(us.SPACE_UNITS) if s in vocab]
    args = {"train_lines": train, "dev_lines": dev, "n_units": len(vocab), "lm": dict(lm_spec),
            "ref_bits": lm_reference_bits(lm_spec), "config": cfg, "seeds": [int(s) for s in seeds],
            "n_cells": int(n_cells), "controls": bool(controls), "space_units": spaces,
            "tag": f"{scheme.scheme_id}|{lm_spec.get('lang')}.{lm_spec.get('variant')}.o{lm_spec.get('order')}"}
    ctx = {"scheme_id": scheme.scheme_id, "scheme": scheme.to_dict(), "vocab": vocab,
           "train_folios": sorted({p.folio for p in train_pages}),
           "dev_folios": sorted({p.folio for p in dev_pages})}
    return args, ctx


def run_cell(scheme, lm_spec: dict, solver_cfg: dict, train_pages, dev_pages, seeds=(SEED,),
             n_cells: int = 1, controls: bool = True) -> dict:
    """Fit scheme + key on ``train_pages``, score on ``dev_pages`` (all definitions: module docstring).

    ``solver_cfg`` holds SolverConfig fields; ``space_unit`` may be given as a unit string (e.g. "_").
    Returns a JSON-serialisable dict: cell_job output + scheme id, vocab, folios, data hashes, git commit."""
    t = time.perf_counter()
    args, ctx = prepare_cell(scheme, lm_spec, solver_cfg, train_pages, dev_pages, seeds, n_cells, controls)
    t_prep = time.perf_counter() - t
    out = cell_job(args)
    out.update(ctx)
    try:
        from voynich.data import data_hashes
        out["data_hashes"] = data_hashes()
    except Exception as e:  # noqa: BLE001 - record, do not fail the cell
        out["data_hashes"] = {"error": repr(e)}
    out["git_commit"] = _git_commit()
    out["seconds_prepare"] = round(t_prep, 3)
    return out
