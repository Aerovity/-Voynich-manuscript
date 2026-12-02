"""A4 screening (prereg/A4.yaml): remote function for ``runner.run_map``.

One input = one run of the two-part pipeline (``voynich.solvers.twopart``) on ONE text that was filtered
locally (paragraph loci, scope, line edges), one language model, one fold, one SOLVER seed, 8 restarts.

Why a wrapper and not ``twopart.run_pipeline`` itself: ``run_pipeline`` uses its one ``seed`` argument both
for ``inner_split`` and for the solver, and it loads the model as ``load_dense(lang, "nospace", order)`` from
the repository path. The prereg needs inner_split(seed=408) in every run while the solver seed varies over
408..411, and needs the "nospace-novowel" models. ``pipeline`` below repeats run_pipeline's steps line for
line with the same functions (inner_split, token_lines, fit_split2 with default seeds, unit_lines, pool_rare,
encode, cell_job, unit_letter_map, text_accuracy ...) and differs only in (a) split seed fixed to 408 and
solver seed separate, (b) the model loaded from a file path. With solver seed 408 it reproduces
run_pipeline exactly (checked in experiments/A4/run_modal.py ``dry``). twopart.py is not modified.

No decoded text is produced; the key is returned as unit -> letter map only.
Written by the A4-run worker.
"""

from __future__ import annotations

import base64
import gzip
import json
import os
import time
from collections import Counter

SPLIT_SEED = 408


def _setup_numba() -> None:
    os.environ.setdefault("NUMBA_NUM_THREADS", "1")
    if not os.environ.get("NUMBA_CACHE_DIR"):
        d = "/tmp/numba_cache" if os.path.isdir("/tmp") else os.path.join(os.getcwd(), ".numba_cache")
        os.makedirs(d, exist_ok=True)
        os.environ["NUMBA_CACHE_DIR"] = d
    # On Modal the package is shipped alone (/root/voynich) and voynich.paths (imported via voynich.units
    # and voynich.data) needs a pyproject.toml above it. Write a container-local stub only if none exists;
    # a no-op in the repository. Nothing under data/ is read through these paths remotely.
    import voynich
    pkg = os.path.dirname(os.path.abspath(voynich.__file__))
    d, found = pkg, False
    while True:
        if os.path.isfile(os.path.join(d, "pyproject.toml")):
            found = True
            break
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd
    if not found:
        with open(os.path.join(os.path.dirname(pkg), "pyproject.toml"), "w", encoding="utf-8") as f:
            f.write("# container-local stub written by voynich.modal_jobs.a4_twopart\n")


def pipeline(pages, lm, lm_spec: dict, *, solver_seed: int, fold: int, truth: dict | None = None,
             solver_cfg: dict | None = None, join: str = "page", controls: bool = False,
             split_seed: int = SPLIT_SEED, mode: str = "eva", lam: float = 1.0) -> dict:
    """Same steps as ``twopart.run_pipeline`` (committed 2292aab) with split seed and solver seed separated."""
    from voynich.harness.cell import cell_job, inner_split
    from voynich.solvers import twopart as tp
    from voynich.units.split2 import fit_split2, unit_lines

    tr_pages, dv_pages = inner_split(pages, seed=split_seed, fold=fold, k=5)
    tr_tok, dv_tok = tp.token_lines(tr_pages, join), tp.token_lines(dv_pages, join)
    model, fit_rows = fit_split2([t for ln in tr_tok for t in ln], mode=mode, lam=lam)
    tr_u, dv_u = unit_lines(model, tr_tok), unit_lines(model, dv_tok)
    pool_counts = Counter(u for ln in tr_u for u in ln)
    tr_p, (dv_p,) = tp.pool_rare(tr_u, [dv_u])
    vocab, tr_i, dv_i = tp.encode(tr_p, dv_p)
    V = len(vocab)
    cfg = dict(tp.SOLVER_CFG, **(solver_cfg or {}))
    args = {"train_lines": tr_i, "dev_lines": dv_i, "n_units": V, "lm": lm_spec, "ref_bits": None,
            "config": cfg, "seeds": [int(solver_seed)], "controls": controls, "space_units": [], "tag": "A4"}
    res = cell_job(args, lm=lm)
    run = res["runs"][0]
    out = {k: res[k] for k in ("J_uni", "J_ngram", "n_units", "n_train_units", "n_heldout_units",
                               "n_heldout_unk", "seconds_total", "input_sha256", "lm_meta")}
    out.update({k: run.get(k) for k in ("J", "gain", "gain_ci95", "gap_to_ngram", "gap_to_ngram_ci95",
                                        "nativeness", "key_bits", "net_bits", "p_null", "restart_scores",
                                        "seconds_solve", "solver_objective_fit",
                                        "lm_bits_per_symbol_heldout")})
    out["segmentation"] = model.summary()
    out["segmentation_fits"] = fit_rows
    out["n_train_pages"], out["n_dev_pages"] = len(tr_pages), len(dv_pages)
    out["config"] = cfg
    out["join"] = join
    out["split_seed"], out["solver_seed"], out["fold"] = split_seed, int(solver_seed), fold
    umap = tp.unit_letter_map(run["key"], V)
    out["key_unit_map"] = {vocab[i]: s for i, s in umap.items()}
    if truth is not None:
        ix = {u: i for i, u in enumerate(vocab)}
        trf = [t for ln in tr_tok for t in ln]
        dvf = [t for ln in dv_tok for t in ln]
        out["text_acc_dev"] = tp.text_accuracy(model, dvf, truth, ix, umap, V, pool_counts)
        out["text_acc_train"] = tp.text_accuracy(model, trf, truth, ix, umap, V, pool_counts)
        out["seg_acc_dev"] = tp.seg_accuracy(model, dvf, truth)
    return out


def decode_blob(b64: str):
    return json.loads(gzip.decompress(base64.b64decode(b64)).decode("utf-8"))


def encode_blob(obj) -> str:
    return base64.b64encode(gzip.compress(json.dumps(obj).encode("utf-8"), mtime=0)).decode("ascii")


def run_one(arg: dict) -> dict:
    """arg: run_id, text, pages_b64 (gzip JSON page dicts), truth_b64 (plants) | None, lm_dir, lm_file,
    fold, seed, restarts, deadline_s, probe, tag (dict)."""
    t0 = time.perf_counter()
    _setup_numba()
    from voynich.data import pages_from_json
    from voynich.solvers.lm_dense import load_dense

    pages = pages_from_json(json.dumps(decode_blob(arg["pages_b64"])))
    truth = None
    if arg.get("truth_b64"):
        truth = {t: (v[0], int(v[1])) for t, v in decode_blob(arg["truth_b64"]).items()}
    path = os.path.join(arg["lm_dir"], arg["lm_file"])
    lm = load_dense(path)
    deadline = float(arg.get("deadline_s", 1e9))
    if time.perf_counter() - t0 > deadline:
        return {"run_id": arg["run_id"], "probe": bool(arg.get("probe")), "truncated": True}
    out = pipeline(pages, lm, {"path": path}, solver_seed=int(arg["seed"]), fold=int(arg["fold"]),
                   truth=truth, solver_cfg={"restarts": int(arg.get("restarts", 8))}, join="page",
                   controls=False)
    out.update({"run_id": arg["run_id"], "text": arg["text"], "lm_file": arg["lm_file"],
                "tag": arg.get("tag"), "probe": bool(arg.get("probe")), "truncated": False,
                "pages_sha256": arg.get("pages_sha256"),
                "seconds_wall": round(time.perf_counter() - t0, 3)})
    out["over_deadline"] = out["seconds_wall"] > deadline
    return out
