"""W2-s power curve: homophonic plants from real corpora, recovered blind by voynich.solvers.

Data design (stated in power_curve.md):
  * corpus lines -> deterministic 90/10 split (seed 408, lm_dense.split_lines);
  * the 90% training part is cut in two halves by line order: half A trains the solver's
    order-3 dense model, half B supplies the fit plaintext of every plant;
  * the 10% held-out part supplies the held-out plaintext, enciphered with the same true key;
    every key is scored on it (bits per decoded symbol under the half-A model).
No Voynich text is loaded.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from voynich.solvers import calib
from voynich.solvers.homophonic import Key, SolverConfig, decode, heldout_bits_per_symbol, solve
from voynich.solvers.lm_dense import (OUT_DIR, build_dense, closed_alphabet, load_dense, read_corpus,
                                      split_lines)

HERE = Path(__file__).resolve().parent
SEED = 408
ORDER = 3
LANGS = ["latin", "italian"]
MS = [30, 60, 120, 240]
LENGTHS = [10_000, 30_000, 100_000]
HELD_SYMBOLS = 10_000
RESTARTS = 2
IPU = 500


def half_model_path(lang: str, variant: str) -> Path:
    return OUT_DIR / f"{lang}.{variant}-halfA.o{ORDER}.npz"


def prepare(lang: str) -> dict:
    lines, sha = read_corpus(lang)
    train, held = split_lines(lines)
    A, B = train[: len(train) // 2], train[len(train) // 2:]
    alpha = closed_alphabet(train)
    for variant in ("spaced", "nospace"):
        p = half_model_path(lang, variant)
        if not p.exists():
            build_dense(A, alpha, ORDER, variant == "spaced",
                        {"lang": lang, "variant": variant, "corpus_sha256": sha, "part": "train half A",
                         "split_seed": SEED}).save(p)
    return {"lang": lang, "sha": sha, "B": B, "held": held, "alpha": alpha}


def take(lines, n_sym, rng, spaced, alpha):
    """A contiguous block of lines (random start) holding about n_sym symbols."""
    keep = set(alpha) | ({" "} if spaced else set())
    clean = ["".join(c for c in (ln if spaced else ln.replace(" ", "")) if c in keep) for ln in lines]
    lens = np.array([len(c) for c in clean])
    tot = lens.sum()
    if tot < n_sym:
        raise ValueError("corpus part too short")
    start = int(rng.integers(0, len(clean)))
    out, n, i = [], 0, start
    while n < n_sym:
        c = clean[i % len(clean)]
        if c:
            out.append(c[: n_sym - n])
            n += len(out[-1])
        i += 1
    return out


def run_cell(cell: dict) -> dict:
    lang, variant = cell["lang"], cell["spaces"]
    spaced = variant == "lm"
    lm = load_dense(half_model_path(lang, "spaced" if spaced else "nospace"))
    rng = np.random.default_rng(cell["seed"])
    data = cell["data"]
    symbols = lm.alphabet + (" " if spaced else "")
    plain = take(data["B"], cell["length"], rng, spaced, lm.alphabet)
    held = take(data["held"], HELD_SYMBOLS, rng, spaced, lm.alphabet)
    n_groups = 2 if cell.get("two_keys") else 1
    M = cell["M"]
    fit_ul, held_ul, fit_g, held_g, truths = [], [], [], [], []
    for g in range(n_groups):
        pf = plain[g::n_groups]
        ph = held[g::n_groups]
        k = calib.make_homophonic_key(pf, symbols, M, rng)
        nu = list(range(M, M + max(1, M // 10))) if cell.get("nulls") else []
        uf = calib.encipher(pf, k, rng)
        uh = calib.encipher(ph, k, rng)
        if nu:
            uf = calib.add_nulls(uf, nu, 0.10, rng)
            uh = calib.add_nulls(uh, nu, 0.10, rng)
        truths.append(calib.true_map(k, nu))
        fit_ul += uf
        held_ul += uh
        fit_g += [str(g)] * len(uf)
        held_g += [str(g)] * len(uh)
    groups = fit_g if n_groups > 1 else None
    hgroups = held_g if n_groups > 1 else None
    cfg = SolverConfig(spaces="lm" if spaced else "none", nulls=bool(cell.get("nulls")),
                       restarts=RESTARTS, iters_per_unit=IPU, groups=groups)
    t = time.perf_counter()
    key = solve(fit_ul, lm, cfg, np.random.default_rng(cell["seed"] + 1))
    secs = time.perf_counter() - t
    # shuffled-stream control: same pipeline on a within-line shuffled copy (1 restart)
    shuf = calib.shuffle_within_lines(fit_ul, np.random.default_rng(cell["seed"] + 2))
    cfg_s = SolverConfig(**{**cfg.__dict__, "restarts": 1})
    t = time.perf_counter()
    key_s = solve(shuf, lm, cfg_s, np.random.default_rng(cell["seed"] + 3))
    secs_s = time.perf_counter() - t
    tk = Key.from_json(key.to_json())
    tk.maps = {str(g): truths[g] for g in range(n_groups)}
    ua = float(np.mean([calib.unit_accuracy(key, truths[g], str(g)) for g in range(n_groups)]))
    ta_parts = [(calib.text_accuracy(key, [u for u, gg in zip(fit_ul, fit_g) if gg == str(g)], truths[g], str(g)),
                 sum(len(u) for u, gg in zip(fit_ul, fit_g) if gg == str(g))) for g in range(n_groups)]
    ta = sum(a * w for a, w in ta_parts) / sum(w for _, w in ta_parts)
    rec = {k: v for k, v in cell.items() if k != "data"}
    rec.update({
        "n_fit_units_in_stream": int(sum(len(u) for u in fit_ul)), "n_unit_types": key.n_units,
        "unit_accuracy": ua, "text_accuracy": float(ta),
        "heldout_bits_recovered": heldout_bits_per_symbol(key, held_ul, lm, hgroups),
        "heldout_bits_true": heldout_bits_per_symbol(tk, held_ul, lm, hgroups),
        "heldout_bits_shuffled_control": heldout_bits_per_symbol(key_s, held_ul, lm, hgroups),
        "seconds": round(secs, 2), "seconds_control": round(secs_s, 2), "restarts": RESTARTS,
        "restart_scores": key.restart_scores, "restart_seconds": key.restart_seconds,
        "moves_per_second": key.moves_per_second, "control_unit_accuracy":
            float(np.mean([calib.unit_accuracy(key_s, truths[g], str(g)) for g in range(n_groups)])),
    })
    print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in rec.items()
                      if k not in ("restart_scores", "restart_seconds")}), flush=True)
    return rec


def main() -> None:
    t0 = time.time()
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    except Exception:
        commit = ""
    langs = [l for l in LANGS if (OUT_DIR.parents[2] / "data" / "corpora" / l / "norm.txt").exists()] \
        if False else LANGS
    datas = {}
    for lang in langs:
        try:
            datas[lang] = prepare(lang)
        except FileNotFoundError:
            print("missing corpus", lang)
    cells = []
    s = SEED
    for lang, d in datas.items():
        for spaces in ("lm", "none"):
            for M in MS:
                for L in LENGTHS:
                    cells.append({"lang": lang, "spaces": spaces, "M": M, "length": L, "seed": s, "data": d})
                    s += 10
        for M in (60, 120):
            cells.append({"lang": lang, "spaces": "lm", "M": M, "length": 30_000, "nulls": True, "seed": s, "data": d})
            s += 10
        for M in (60, 120):
            cells.append({"lang": lang, "spaces": "lm", "M": M, "length": 30_000, "two_keys": True, "seed": s, "data": d})
            s += 10
    # big cells first for load balance
    cells.sort(key=lambda c: -c["length"] * (3 if c.get("nulls") else 1))
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 4) as pool:
        res = pool.map(run_cell, cells, chunksize=1)
    out = {"task": "W2-s", "seed": SEED, "git_commit": commit, "solver_order": ORDER, "restarts": RESTARTS,
           "iters_per_unit": IPU, "heldout_symbols": HELD_SYMBOLS,
           "corpora": {l: {"sha256": d["sha"], "alphabet": d["alpha"]} for l, d in datas.items()},
           "design": "model on train half A, plants from train half B, held-out cipher from the 10% held-out split",
           "wall_seconds": round(time.time() - t0, 1), "cells": res}
    (HERE / "power_curve.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("wall", out["wall_seconds"])


if __name__ == "__main__":
    main()
