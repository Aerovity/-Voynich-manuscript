"""A4-search shared helpers: build a PLANT/NULL problem exactly as a4_twopart.pipeline does (paragraph loci,
inner_split seed 408, fit_split2 defaults, page join, pool_rare, encode), plus truth-based diagnostics.
PLANTS AND NULLS ONLY. Never calls voynich.data.load_pages.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import pickle
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
LM_DIR = ROOT / "data" / "processed" / "lm_dense"
A_SIZE, B_SIZE = 56, 41   # paragraph-bearing Currier A / B fit pages, from experiments/A4 run ids (__first56/__first41)


def _a4():
    spec = importlib.util.spec_from_file_location("a4_run_modal", ROOT / "experiments" / "A4" / "run_modal.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def git_head():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(ROOT), capture_output=True, text=True).stdout.strip()
    except Exception:
        return None


def prov(seed=408):
    from voynich.solvers.twopart import provenance
    try:
        return provenance(seed)
    except Exception:
        return {"seed": seed, "git_commit": git_head()}


def load_lm(model: str):
    from voynich.solvers.lm_dense import load_dense
    a4 = _a4()
    return load_dense(str(LM_DIR / a4.MODELS[model])), a4.MODELS[model]


def problem(text: str, fold: int, split_seed: int = 408, seg: str = "train") -> dict:
    """text: plant/null name, optionally '__first<N>'. Cached on disk.
    seg: "train" = split2 fitted on the train pages (a4_twopart.pipeline, default);
         "wide"  = split2 fitted on ALL paragraph pages of the uncut text except this problem's dev pages
                   (ciphertext only; the analogue of fitting the segmentation on all manuscript fit pages and
                   solving one Currier scope). DIAGNOSTIC, not the A4 pipeline;
         "oracle" = true Naibbe segmentation (plants only). DIAGNOSTIC."""
    CACHE.mkdir(exist_ok=True)
    cp = CACHE / f"{text}__f{fold}{'' if seg == 'train' else '__seg' + seg}.pkl"
    if cp.exists():
        return pickle.loads(cp.read_bytes())
    a4 = _a4()
    from voynich.harness.cell import inner_split
    from voynich.solvers import twopart as tp
    from voynich.units.split2 import fit_split2, unit_lines
    pages = a4.text_pages(text)
    truth = a4.truth_for(text)
    tr_pages, dv_pages = inner_split(pages, seed=split_seed, fold=fold, k=5)
    tr_tok, dv_tok = tp.token_lines(tr_pages, "page"), tp.token_lines(dv_pages, "page")
    if seg == "oracle":
        model = tp.TruthSegmenter(truth)
    elif seg == "wide":
        dv_ids = {p.folio for p in dv_pages}
        full = a4.text_pages(text.partition("__first")[0])
        extra = [p for p in full if p.folio not in dv_ids]
        model, _ = fit_split2([t for ln in tp.token_lines(extra, "page") for t in ln], mode="eva", lam=1.0)
    else:
        model, _ = fit_split2([t for ln in tr_tok for t in ln], mode="eva", lam=1.0)
    tr_u, dv_u = unit_lines(model, tr_tok), unit_lines(model, dv_tok)
    pool_counts = Counter(u for ln in tr_u for u in ln)
    tr_p, (dv_p,) = tp.pool_rare(tr_u, [dv_u])
    vocab, tr_i, dv_i = tp.encode(tr_p, dv_p)
    P = {"text": text, "fold": fold, "vocab": vocab, "train": tr_i, "dev": dv_i, "model": model,
         "pool_counts": pool_counts, "tr_tok": tr_tok, "dv_tok": dv_tok, "truth": truth,
         "n_pages": len(pages), "seg": seg, "n_train_units": sum(map(len, tr_i)),
         "sha": hashlib.sha256(json.dumps(tr_i).encode()).hexdigest()}
    if truth is not None:
        ix = {u: i for i, u in enumerate(vocab)}
        votes = defaultdict(Counter)
        for t in [t for ln in tr_tok for t in ln]:
            us = model.segment(t)
            tl = truth[t][0]
            if len(us) == len(tl):
                for u, c in zip(us, tl):
                    votes[ix[u if pool_counts[u] >= 5 else u[:2] + "*"]][c] += 1
        P["true_map"] = {i: (votes[i].most_common(1)[0][0] if votes[i] else None) for i in range(len(vocab))}
    cp.write_bytes(pickle.dumps(P))
    return P


def umap_from_key(key) -> dict:
    m = next(iter(key.maps.values()))
    return {int(k): v for k, v in m.items()}


def evaluate(P: dict, umap: dict) -> dict:
    """Truth diagnostics of a unit->letter map (vocab index -> letter)."""
    out = {}
    if P.get("truth") is None:
        return out
    from voynich.solvers import twopart as tp
    V = len(P["vocab"])
    ix = {u: i for i, u in enumerate(P["vocab"])}
    dvf = [t for ln in P["dv_tok"] for t in ln]
    out["acc_dev"] = tp.text_accuracy(P["model"], dvf, P["truth"], ix, umap, V, P["pool_counts"])
    freq = Counter(u for ln in P["train"] for u in ln)
    tm = P["true_map"]
    N = sum(freq.values())
    out["unit_agree_train"] = sum(f for u, f in freq.items() if umap.get(u) == tm.get(u)) / N
    # relabelled agreement: best many-to-one relabelling found letter -> true letter (token weighted)
    grp = defaultdict(Counter)
    for u, f in freq.items():
        grp[umap.get(u)][tm.get(u)] += f
    out["relabel_agree_train"] = sum(c.most_common(1)[0][1] for c in grp.values()) / N
    # share of tokens whose found letter group is >= 80 % pure in true letters
    out["pure_group_share"] = sum(sum(c.values()) for c in grp.values()
                                  if c.most_common(1)[0][1] >= 0.8 * sum(c.values())) / N
    return out


def true_cls_objective(P, lm, cfg=None) -> float:
    from voynich.solvers.homophonic import Key, SolverConfig, full_score
    cfg = SolverConfig(**(cfg or {"spaces": "none", "channel_weight": 1.0}))
    tm = {str(u): (s if s is not None and s in lm.alphabet else lm.alphabet[0]) for u, s in P["true_map"].items()}
    k = Key(maps={"0": tm}, alphabet=lm.alphabet, spaced=False, config=cfg.to_json(), score=0.0,
            lm_bits_per_symbol=0.0, restart_scores=[], restart_seconds=[], n_units=len(tm), n_symbols=0,
            moves_per_second=0.0)
    return float(full_score(P["train"], lm, cfg, k))


def dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=1, default=str), encoding="utf-8", newline="")
    tmp.replace(path)
