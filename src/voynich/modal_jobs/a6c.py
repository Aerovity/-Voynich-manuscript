"""A6c-dev remote function (plants and nulls only): blind decoding of position-class word ciphers.

Unit schemes that do not know the code:
  "glyph":  single composite glyphs;
  "bpeN":   BPE units, N merges learned on the TRAINING tokens (within tokens, untagged);
every unit is tagged with its position class in the token: F (first unit), L (last unit, tokens of >= 2 units),
O (other). Word space = fixed unit "_" between tokens; lines joined per page; rare units (< 5) pooled per tag.
Solver: voynich.solvers.wordint.solve, method "anneal" (= homophonic annealer, spaces fixed).
Accuracy (plants): per held-out token, LCS(decoded letters, true word) / max(len decoded, len word), summed
over tokens (alignment-free, penalises insertions). Oracle: majority-vote key on training tokens whose unit
count equals the word length, scored the same way (the ceiling of the unit scheme).
"""
from __future__ import annotations

import json
import os
import time
from collections import Counter

from voynich.modal_jobs.a4_twopart import _setup_numba, decode_blob

SPLIT_SEED = 408


def learn_bpe(tokens: list[list[str]], n_merges: int) -> list[tuple[str, str]]:
    seqs = [list(t) for t in tokens]
    merges = []
    for _ in range(n_merges):
        c = Counter((a, b) for s in seqs for a, b in zip(s, s[1:]))
        if not c:
            break
        (a, b), n = max(c.items(), key=lambda x: (x[1], x[0]))
        if n < 2:
            break
        merges.append((a, b))
        seqs = [_merge(s, a, b) for s in seqs]
    return merges


def _merge(s, a, b):
    out, i = [], 0
    while i < len(s):
        if i + 1 < len(s) and s[i] == a and s[i + 1] == b:
            out.append(a + "+" + b)
            i += 2
        else:
            out.append(s[i])
            i += 1
    return out


def apply_bpe(glyphs: list[str], merges) -> list[str]:
    s = list(glyphs)
    for a, b in merges:
        s = _merge(s, a, b)
    return s


def tag_units(units: list[str]) -> list[str]:
    n = len(units)
    return [f"{'F' if k == 0 else ('L' if k == n - 1 else 'O')}:{u}" for k, u in enumerate(units)]


def lcs(a: str, b: str) -> int:
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0]
        for j, y in enumerate(b):
            cur.append(prev[j] + 1 if x == y else max(prev[j + 1], cur[j]))
        prev = cur
    return prev[-1]


def accuracy(tok_units, words, umap_named) -> float:
    num = den = 0
    for tu, w in zip(tok_units, words):
        dec = "".join(umap_named.get(u, "?") for u in tu)
        num += lcs(dec, w)
        den += max(len(dec), len(w))
    return num / max(den, 1)


def run_one(arg: dict) -> dict:
    """arg: run_id, pages_b64, truth_b64 | None (folio -> words), lm_dir, lm_file, fold, seed, scheme,
    restarts, iters_per_unit, tag."""
    t0 = time.perf_counter()
    _setup_numba()
    import numpy as np

    from voynich.data import pages_from_json
    from voynich.glyphs import to_glyphs
    from voynich.harness.cell import inner_split
    from voynich.solvers import wordint as W
    from voynich.solvers.lm_dense import load_dense

    pages = pages_from_json(json.dumps(decode_blob(arg["pages_b64"])))
    truth = decode_blob(arg["truth_b64"]) if arg.get("truth_b64") else None
    lm = load_dense(os.path.join(arg["lm_dir"], arg["lm_file"]))
    tr_p, dv_p = inner_split(pages, seed=SPLIT_SEED, fold=int(arg["fold"]), k=5)

    def toks(ps):
        return [[to_glyphs(t, "composite") for l in p.loci for t in l.tokens] for p in ps]
    tr_g, dv_g = toks(tr_p), toks(dv_p)
    scheme = arg["scheme"]
    merges = []
    if scheme.startswith("bpe"):
        merges = learn_bpe([t for pg in tr_g for t in pg], int(scheme[3:]))
    tr_tu = [[tag_units(apply_bpe(t, merges)) for t in pg] for pg in tr_g]
    dv_tu = [[tag_units(apply_bpe(t, merges)) for t in pg] for pg in dv_g]
    vocab, ix, tr_i, (dv_i,), pooled = W.pool_and_encode(W.flatten(tr_tu), [W.flatten(dv_tu)], 5)
    sp = ix[W.SPACE]
    cfg = {"spaces": "fixed", "space_unit": sp, "restarts": int(arg.get("restarts", 8)), "channel_weight": 1.0,
           "iters_per_unit": int(arg.get("iters_per_unit", 3000)), "wordint": {"method": "anneal"}}
    key = W.solve(tr_i, lm, cfg, np.random.default_rng(int(arg["seed"])))
    umap = {int(k): v for k, v in next(iter(key.maps.values())).items()}
    V = len(vocab)
    key_units = {vocab[k]: v for k, v in umap.items() if k < V and vocab[k] != W.SPACE}
    out = {"run_id": arg["run_id"], "tag": arg.get("tag"), "lm_file": arg["lm_file"], "scheme": scheme,
           "fold": int(arg["fold"]), "solver_seed": int(arg["seed"]), "n_units": V, "merges": merges,
           "n_train_pages": len(tr_p), "n_dev_pages": len(dv_p), "solver_objective_fit": float(key.score),
           "restart_scores": key.restart_scores, "lm_bits_per_symbol_fit": key.lm_bits_per_symbol,
           "key_units": key_units, "pages_sha256": arg.get("pages_sha256"), "restarts": cfg["restarts"],
           "iters_per_unit": cfg["iters_per_unit"]}
    if truth is not None:
        named = lambda tu: [pooled(u) for u in tu]  # noqa: E731
        dv_flat = [named(tu) for pg in dv_tu for tu in pg]
        dv_words = [w for p in dv_p for w in truth[p.folio]]
        out["acc_dev"] = accuracy(dv_flat, dv_words, key_units)
        votes: dict = {}
        for pg, p in zip(tr_tu, tr_p):
            for tu, w in zip(pg, truth[p.folio]):
                if len(tu) == len(w):
                    for u, c in zip(named(tu), w):
                        votes.setdefault(u, Counter())[c] += 1
        omap = {u: c.most_common(1)[0][0] for u, c in votes.items()}
        out["oracle_acc_dev"] = accuracy(dv_flat, dv_words, omap)
        out["oracle_coverage_train"] = (sum(len(tu) == len(w) for pg, p in zip(tr_tu, tr_p)
                                            for tu, w in zip(pg, truth[p.folio]))
                                        / max(sum(len(pg) for pg in tr_tu), 1))
        omap_id = {ix[u]: c for u, c in omap.items() if u in ix}
        out["oracle_objective_fit"] = float(W.objective(tr_i, lm, sp, omap_id))
    out["seconds_wall"] = round(time.perf_counter() - t0, 3)
    return out
