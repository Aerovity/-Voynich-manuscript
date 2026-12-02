"""Two-part verbose homophonic pipeline (task A4-dev): segment tokens (``voynich.units.split2``), pool rare
units per role, solve a homophonic key with spaces="none" and score it with ``voynich.harness.cell.cell_job``.

Development code for PLANTS and NULLS only. Truth helpers read Naibbe plant key files
(``truth_lines``: per line [token, plaintext letters, tables]).
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Sequence

import numpy as np

from voynich.units.split2 import Split2Model, fit_split2, unit_lines

ROOT = Path(__file__).resolve().parents[3]
SOLVER_CFG = {"spaces": "none", "restarts": 8, "channel_weight": 1.0}


# ------------------------------------------------------------------------- data
def load_plant(path: Path):
    from voynich.data import pages_from_json
    return pages_from_json(Path(path).read_bytes())


def token_lines(pages, join: str = "line") -> list[list[str]]:
    """Token lines; ``join="page"`` concatenates all loci of a page into one line (running text across
    line ends, no EOL inside a page)."""
    if join == "page":
        return [[t for ln in pl for t in ln] for pl in page_lines(pages)]
    return [list(lc["tokens"]) if isinstance(lc, dict) else list(lc.tokens)
            for p in pages for lc in (p["loci"] if isinstance(p, dict) else p.loci)]


def page_lines(pages) -> list[list[list[str]]]:
    return [[list(lc["tokens"]) if isinstance(lc, dict) else list(lc.tokens)
             for lc in (p["loci"] if isinstance(p, dict) else p.loci)] for p in pages]


def naibbe_truth(key: dict) -> dict:
    """token string -> (letters, split char index or -1). Raises if a type has two readings."""
    tab = key["tables"]
    out: dict = {}
    for ln in key["truth_lines"]:
        for tok, letters, tables in ln:
            if len(tables) == 1:
                sp = -1
            else:
                sp = len(tab[f"prefix_{tables[0]}_{letters[0]}"])
                assert tok[:sp] + tab[f"suffix_{tables[1]}_{letters[1]}"] == tok
            prev = out.get(tok)
            if prev is not None and prev != (letters, sp):
                raise ValueError(f"ambiguous truth for {tok}: {prev} vs {(letters, sp)}")
            out[tok] = (letters, sp)
    return out


def true_inventories(truth: dict) -> dict:
    W, P, S = set(), set(), set()
    for tok, (letters, sp) in truth.items():
        if sp < 0:
            W.add(tok)
        else:
            P.add(tok[:sp]); S.add(tok[sp:])
    return {"W": len(W), "P": len(P), "S": len(S)}


def seg_accuracy(model: Split2Model, tokens: Sequence[str], truth: dict) -> dict:
    n = role_ok = full_ok = 0
    for t in tokens:
        sp_true = truth[t][1]
        sp = model.split_point_chars(t)
        n += 1
        role_ok += int((sp < 0) == (sp_true < 0))
        full_ok += int(sp == sp_true)
    return {"n_tokens": n, "role_acc": role_ok / n, "role_and_split_acc": full_ok / n}


# ------------------------------------------------------------------------- units
def pool_rare(train_units: list[list[str]], other: list[list[list[str]]], min_count: int = 5):
    c = Counter(u for ln in train_units for u in ln)

    def f(u):
        return u if c[u] >= min_count else u[:2] + "*"
    tr = [[f(u) for u in ln] for ln in train_units]
    return tr, [[[f(u) for u in ln] for ln in o] for o in other]


def encode(train_units, dev_units):
    vocab = sorted({u for ln in train_units for u in ln})
    ix = {u: i for i, u in enumerate(vocab)}
    V = len(vocab)
    tr = [[ix[u] for u in ln] for ln in train_units if ln]
    dv = [[ix.get(u, V) for u in ln] for ln in dev_units if ln]
    return vocab, tr, dv


def unit_letter_map(key_json: dict, V: int) -> dict:
    """unit id -> symbol (None = null / unmapped)."""
    m = next(iter(key_json["maps"].values()))
    return {i: m.get(str(i)) for i in range(V)}


# ------------------------------------------------------------------------- accuracy
def token_reading(model, tok, ix, umap, V, pool_counts=None):
    """Letters the key assigns to one token (unknown unit -> '?')."""
    out = []
    for u in model.segment(tok):
        if pool_counts is not None and pool_counts[u] < 5:
            u = u[:2] + "*"
        i = ix.get(u, V)
        s = umap.get(i)
        out.append(s if isinstance(s, str) else "?")
    return "".join(out)


def text_accuracy(model, tokens, truth, ix, umap, V, pool_counts) -> float:
    ok = tot = 0
    for t in tokens:
        tl = truth[t][0]
        r = token_reading(model, t, ix, umap, V, pool_counts)
        tot += len(tl)
        ok += sum(a == b for a, b in zip(r, tl))
    return ok / max(tot, 1)


def oracle_map_accuracy(model, train_tokens, dev_tokens, truth, pool_counts) -> dict:
    """Diagnostic (b): best possible unit->letter map on this segmentation (majority truth letter per unit,
    learned on train tokens whose unit count equals their letter count), scored on dev tokens."""
    votes: dict = defaultdict(Counter)
    for t in train_tokens:
        us = model.segment(t)
        tl = truth[t][0]
        if len(us) == len(tl):
            for u, l in zip(us, tl):
                votes[u if pool_counts[u] >= 5 else u[:2] + "*"][l] += 1
    mp = {u: c.most_common(1)[0][0] for u, c in votes.items()}
    ok = tot = 0
    for t in dev_tokens:
        tl = truth[t][0]
        r = "".join(mp.get(u if pool_counts[u] >= 5 else u[:2] + "*", "?") for u in model.segment(t))
        tot += len(tl)
        ok += sum(a == b for a, b in zip(r, tl))
    return {"oracle_map_text_acc_dev": ok / max(tot, 1), "n_units_mapped": len(mp)}


# ------------------------------------------------------------------------- pipeline
def run_pipeline(pages, lm_lang: str, lm_order: int = 3, seed: int = 408, truth: dict | None = None,
                 solver_cfg: dict | None = None, controls: bool = True, mode: str = "eva", lam: float = 1.0,
                 model: Split2Model | None = None, fold: int = 0, join: str = "line") -> dict:
    from voynich.harness.cell import cell_job, inner_split
    from voynich.solvers.lm_dense import load_dense
    tr_pages, dv_pages = inner_split(pages, seed=seed, fold=fold, k=5)
    tr_tok, dv_tok = token_lines(tr_pages, join), token_lines(dv_pages, join)
    fit_rows = None
    if model is None:
        model, fit_rows = fit_split2([t for ln in tr_tok for t in ln], mode=mode, lam=lam)
    tr_u, dv_u = unit_lines(model, tr_tok), unit_lines(model, dv_tok)
    pool_counts = Counter(u for ln in tr_u for u in ln)
    tr_p, (dv_p,) = pool_rare(tr_u, [dv_u])
    vocab, tr_i, dv_i = encode(tr_p, dv_p)
    V = len(vocab)
    lm = load_dense(lm_lang, "nospace", lm_order)
    cfg = dict(SOLVER_CFG, **(solver_cfg or {}))
    args = {"train_lines": tr_i, "dev_lines": dv_i, "n_units": V, "lm": {"lang": lm_lang, "variant": "nospace",
            "order": lm_order}, "ref_bits": None, "config": cfg, "seeds": [seed], "controls": controls,
            "space_units": [], "tag": "A4-dev"}
    res = cell_job(args, lm=lm)
    run = res["runs"][0]
    out = {k: res[k] for k in ("J_uni", "J_ngram", "n_units", "n_train_units", "n_heldout_units",
                               "n_heldout_unk", "seconds_total", "input_sha256", "lm_meta")}
    out.update({k: run.get(k) for k in ("J", "gain", "gain_ci95", "gap_to_ngram", "gap_to_ngram_ci95",
                                        "nativeness", "key_bits", "net_bits", "p_null", "restart_scores",
                                        "seconds_solve")})
    out["controls"] = {k: {kk: v.get(kk) for kk in ("gain", "gain_ci95", "J", "gap_to_ngram")}
                       for k, v in run["controls"].items() if isinstance(v, dict)}
    out["gain_minus_shuffle"] = run.get("gain_minus_shuffle")
    out["segmentation"] = model.summary()
    out["segmentation_fits"] = fit_rows
    out["n_train_pages"], out["n_dev_pages"] = len(tr_pages), len(dv_pages)
    out["config"] = cfg
    out["join"] = join
    umap = unit_letter_map(run["key"], V)
    out["key_unit_map"] = {vocab[i]: s for i, s in umap.items()}
    if truth is not None:
        ix = {u: i for i, u in enumerate(vocab)}
        trf = [t for ln in tr_tok for t in ln]
        dvf = [t for ln in dv_tok for t in ln]
        out["text_acc_dev"] = text_accuracy(model, dvf, truth, ix, umap, V, pool_counts)
        out["text_acc_train"] = text_accuracy(model, trf, truth, ix, umap, V, pool_counts)
        out["seg_acc_all"] = seg_accuracy(model, trf + dvf, truth)
        out["seg_acc_dev"] = seg_accuracy(model, dvf, truth)
        out["true_inventories"] = true_inventories(truth)
        out.update(oracle_map_accuracy(model, trf, dvf, truth, pool_counts))
    return out


class TruthSegmenter(Split2Model):
    """Oracle (a): the TRUE segmentation, as a Split2Model drop-in."""

    def __init__(self, truth: dict):
        super().__init__(mode="eva")
        self._truth = truth
        W, P, S = Counter(), Counter(), Counter()
        for t, (_, sp) in truth.items():
            if sp < 0:
                W[tuple(t)] += 1
            else:
                P[tuple(t[:sp])] += 1; S[tuple(t[sp:])] += 1
        self.cW, self.cP, self.cS = W, P, S

    def segment(self, token):
        sp = self._truth[token][1]
        return ("W:" + token,) if sp < 0 else ("P:" + token[:sp], "S:" + token[sp:])


def provenance(seed: int) -> dict:
    import hashlib
    import subprocess
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=str(ROOT),
                                timeout=10).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        commit = None
    try:
        from voynich.data import data_hashes
        dh = data_hashes()
    except Exception as e:  # noqa: BLE001
        dh = {"error": repr(e)}
    return {"seed": seed, "git_commit": commit, "data_hashes": dh}


def file_sha(path: Path) -> str:
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
