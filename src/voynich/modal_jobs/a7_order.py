"""A7 (prereg/A7.yaml): token-order statistic T on integer token lines, plus the remote function for
``runner.run_map``.

T(X) = mean over within-line shuffles (seeds 408, 409; applied to training AND held-out lines) of
B(shuffle) - B(X), where B = min over [Witten-Bell token bigram (harness ngram_line_bits, order 2),
class model of voynich.solvers.classes with K in K_list (order-1 induction, 4 restarts, one role)]
in held-out bits per token. Types with fewer than ``pool_min`` training occurrences are pooled into RARE;
held-out types unseen (or rare) in training count as RARE.

Pure functions on integer ids; no text of any kind is decoded. Written by the A7 worker.
"""
from __future__ import annotations

import time
from collections import Counter
from typing import Sequence

import numpy as np

SEED = 408


def pool_lines(train_lines, dev_lines, pool_min: int = 5):
    """Re-encode to 0..V-1 with RARE = V-1. Returns (train, dev, V, stats)."""
    c = Counter(x for ln in train_lines for x in ln)
    keep = sorted(t for t, n in c.items() if n >= pool_min)
    ix = {t: i for i, t in enumerate(keep)}
    R = len(keep)
    tr = [[ix.get(x, R) for x in ln] for ln in train_lines]
    dv = [[ix.get(x, R) for x in ln] for ln in dev_lines]
    ntr = sum(c.values())
    nd = sum(map(len, dv))
    stats = {"types_train": len(c), "hapax_share_train": (sum(1 for n in c.values() if n == 1) / len(c)) if c else 0.0,
             "hapax_token_share_train": (sum(1 for n in c.values() if n == 1) / ntr) if ntr else 0.0,
             "rare_share_train": sum(x == R for ln in tr for x in ln) / max(ntr, 1),
             "rare_share_dev": sum(x == R for ln in dv for x in ln) / max(nd, 1),
             "V_pooled": R + 1, "n_train_tokens": ntr, "n_dev_tokens": nd}
    return tr, dv, R + 1, stats


def shuffle_within(lines, seed: int):
    rng = np.random.default_rng(seed)
    return [[int(x) for x in rng.permutation(np.asarray(ln, dtype=np.int64))] for ln in lines]


def model_bits(tr, dv, V: int, K_list=(10, 20, 40), restarts: int = 4, seed: int = SEED,
               time_limit: float = 600.0) -> dict:
    """Held-out bits per token of the WB token bigram and the class models (pooled ids 0..V-1)."""
    from voynich.harness.cell import ngram_line_bits
    from voynich.solvers import classes as C
    tr = [ln for ln in tr if ln]
    dv = [ln for ln in dv if ln]
    nd = sum(map(len, dv))
    out = {"bigram": float(ngram_line_bits(tr, dv, V, 2).sum() / nd)}
    roles = np.zeros(V, dtype=np.int64)
    for K in K_list:
        t0 = time.perf_counter()
        m = C.induce_classes(tr, roles, int(K), order=1, restarts=restarts, seed=seed, time_limit=time_limit)
        out[f"cls{K}"] = C.heldout_bits_per_unit(m, dv)
        out[f"cls{K}_o2"] = C.heldout_bits_per_unit(m, dv, None, 2)   # reported only, not part of B
        out[f"cls{K}_restarts"] = len(m.restart_logliks)
        out[f"cls{K}_seconds"] = round(time.perf_counter() - t0, 2)
    return out


def b_of(bits: dict, K_list=(10, 20, 40)) -> float:
    return min([bits["bigram"]] + [bits[f"cls{K}"] for K in K_list])


def version_lines(train_lines, dev_lines, version: str):
    """version 'orig' or 'shuf<seed>' (within-line shuffle of both training and held-out lines)."""
    if version == "orig":
        return train_lines, dev_lines
    s = int(version[4:])
    # distinct streams for train and dev, both fixed by the shuffle seed
    return shuffle_within(train_lines, s), shuffle_within(dev_lines, s + 100000)


def combine(bits_by_version: dict, K_list=(10, 20, 40), shuffle_seeds=(408, 409)) -> dict:
    B = {v: b_of(b, K_list) for v, b in bits_by_version.items()}
    T = float(np.mean([B[f"shuf{s}"] for s in shuffle_seeds]) - B["orig"])
    return {"B": B, "T": T}


def t_stat(train_lines: Sequence[Sequence[int]], dev_lines: Sequence[Sequence[int]], K_list=(10, 20, 40),
           pool_min: int = 5, shuffle_seeds=(408, 409), restarts: int = 4, time_limit: float = 600.0) -> dict:
    """The A7 statistic on one (text, cell, fold). Returns all model numbers, B, T and type statistics."""
    tr, dv, V, stats = pool_lines(train_lines, dev_lines, pool_min)
    bits = {}
    for v in ["orig"] + [f"shuf{s}" for s in shuffle_seeds]:
        a, b = version_lines(tr, dv, v)
        bits[v] = model_bits(a, b, V, K_list, restarts=restarts, time_limit=time_limit)
    out = {"bits": bits, **combine(bits, K_list, shuffle_seeds), **stats, "pool_min": pool_min}
    return out


def run_one(arg: dict) -> dict:
    """arg: run_id, version, pool_min, K_list, restarts, time_limit_s, blob (gzip/base64 JSON: train, dev
    as raw integer token lines). Pooling is done here, then the version (orig / shuf<seed>) is built."""
    t0 = time.perf_counter()
    from voynich.modal_jobs.a4_twopart import _setup_numba, decode_blob
    _setup_numba()
    P = decode_blob(arg["blob"])
    tr, dv, V, stats = pool_lines(P["train"], P["dev"], int(arg.get("pool_min", 5)))
    a, b = version_lines(tr, dv, arg["version"])
    bits = model_bits(a, b, V, tuple(arg.get("K_list", (10, 20, 40))), restarts=int(arg.get("restarts", 4)),
                      time_limit=float(arg.get("time_limit_s", 600)))
    return {"run_id": arg["run_id"], "tag": arg.get("tag"), "version": arg["version"], "bits": bits,
            **stats, "pool_min": int(arg.get("pool_min", 5)), "seconds_wall": round(time.perf_counter() - t0, 2)}
