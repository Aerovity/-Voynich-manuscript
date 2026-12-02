"""A4d-dev driver (plants and nulls only; no manuscript page loaded).

Pinned A4c pipeline: voynich.solvers.hard2:run_one config o4 (solve under nospace o3, polish under o4),
min_count 5, A4b robust settings, deadline 780 s, split-half on, folds 0/1, seeds 408/409. Statistic K =
experiments/A4c-dev/foldpair.py:key_kappa on the fold-0 / fold-1 main keys (better training objective).

Q1 size: random page subsets (np.random.default_rng([408, n]).permutation(105)[:n], page order kept) of sizes
SIZES; the pipeline fits the segmentation on the subset's training pages only (hard2 does so by construction).
  plants latin_m1, italian_m1, german_m1, *_m1_s410: true model + one wrong model (WRONG)
  nulls a4c_tokmarkov_r0, a4c_tokmarkov_r1, a4c_glyphmarkov_r0 (A4c fresh nulls, keep cell) through NULL_MODELS
Q2 two keys: plant_naibbe_hard_{latin,italian}_m1_2key, full size, true model + one wrong model.
usage: uv run python experiments/A4d-dev/run.py count | run | analyze
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
sys.path.insert(0, str(ROOT / "experiments" / "A4c-dev"))
sys.path.insert(0, str(ROOT / "experiments" / "P-hard"))
sys.path.insert(0, str(HERE))
from foldpair import key_kappa  # noqa: E402
from build import truth_dict  # noqa: E402
from make_plants import truth_dict_2key  # noqa: E402

_s = importlib.util.spec_from_file_location("a4c_run", ROOT / "experiments" / "A4c" / "run.py")
A4C = importlib.util.module_from_spec(_s)
_s.loader.exec_module(A4C)
a4, a4b = A4C.a4, A4C.a4b

SIZES = (57, 70, 82, 90)
PLANTS = {"plant_naibbe_hard_latin_m1": "latin", "plant_naibbe_hard_italian_m1": "italian",
          "plant_naibbe_hard_german_m1": "german", "plant_naibbe_hard_latin_m1_s410": "latin",
          "plant_naibbe_hard_italian_m1_s410": "italian", "plant_naibbe_hard_german_m1_s410": "german"}
TWOKEY = {"plant_naibbe_hard_latin_m1_2key": "latin", "plant_naibbe_hard_italian_m1_2key": "italian"}
WRONG = {"latin": "german", "italian": "german", "german": "latin"}
NULLS = ["a4c_tokmarkov_r0", "a4c_tokmarkov_r1", "a4c_glyphmarkov_r0"]
NULL_MODELS = ["latin", "italian", "german", "old_french_nv", "occitan_nv"]
SEEDS = (408, 409)
THR = 0.575


def specs():
    S = []
    for t, l in PLANTS.items():
        for n in SIZES:
            S += [("plant", t, m, n, "true" if m == l else "wrong") for m in (l, WRONG[l])]
    for t in NULLS:
        for n in SIZES:
            S += [("null", t, m, n, "null") for m in NULL_MODELS]
    for t, l in TWOKEY.items():
        S += [("twokey", t, m, 105, "true" if m == l else "wrong") for m in (l, WRONG[l])]
    return [{"group": g, "text": t, "model": m, "size": n, "kind": k, "fold": f, "seed": sd,
             "run_id": f"{t}__p{n}__{m}__f{f}__s{sd}"} for g, t, m, n, k in S for f in (0, 1) for sd in SEEDS]


_P = {}


def pages_for(text, n):
    if (text, n) not in _P:
        from voynich.data import pages_from_json
        d = ROOT / "data/processed/plants" if text.startswith("plant_") else ROOT / "experiments/A4c/nulls"
        pg = a4.paragraph_only(pages_from_json((d / f"{text}.pages.json").read_bytes()))
        if n < len(pg):
            idx = sorted(np.random.default_rng([408, n]).permutation(len(pg))[:n].tolist())
            pg = [pg[i] for i in idx]
        _P[(text, n)] = pg
    return _P[(text, n)]


_T = {}


def truth_of(text):
    if text not in _T:
        key = json.loads((ROOT / "data/processed/plants" / f"{text}.key.json").read_text(encoding="utf-8"))
        if text in TWOKEY:
            _T[text] = truth_dict_2key(key)
        else:
            td = truth_dict(key)
            inv = key.get("relabel_inv")
            _T[text] = {t: ("".join(inv[c] for c in x[0]), x[1]) for t, x in td.items()} if inv else td
    return _T[text]


def make_input(s, deadline=780.0, robust=None, max_pages=None):
    from voynich.data import pages_to_json
    from voynich.modal_jobs.a4_twopart import encode_blob
    pages = pages_for(s["text"], s["size"])[: max_pages or None]
    pj = pages_to_json(pages)
    tr = None
    if s["group"] != "null":
        td = truth_of(s["text"])
        toks = {t for p in pages for l in p.loci for t in l.tokens}
        tr = {t: [x[0], x[1]] for t, x in td.items() if t in toks}
    m3 = A4C.MODELS[s["model"]]
    return {"run_id": s["run_id"], "text": s["text"], "pages_b64": encode_blob(json.loads(pj)),
            "pages_sha256": hashlib.sha256(pj).hexdigest(), "truth_b64": encode_blob(tr) if tr else None,
            "lm_dir": "/data", "lm_file": A4C.o4(m3), "lm3_file": m3, "fold": s["fold"], "seed": s["seed"],
            "deadline_s": deadline, "robust": dict(robust or a4b.ROBUST, time_limit_s=deadline), "min_count": 5,
            "split_half": True, "tag": s}


def launch():
    from voynich.modal_jobs import runner
    code = A4C.check_hashes()
    for f in ("experiments/A4d-dev/run.py", "experiments/A4d-dev/make_plants.py", "experiments/A4c-dev/foldpair.py"):
        code[f] = hashlib.sha256((ROOT / f).read_bytes()).hexdigest()
    RUNS.mkdir(exist_ok=True)
    small = dict(a4b.ROBUST, starts=1, class_restarts=1, class_ils_iters=5, class_time_s=10, class_solve_restarts=1,
                 polish_iters_per_unit=50, final_iters_per_unit=50)
    sp = specs()
    probe = make_input(sp[0], 60, small, 30)
    probe["run_id"] = "PROBE__" + probe["run_id"]
    inputs = [probe] + [make_input(s) for s in sp if not (RUNS / f"{s['run_id']}.json").exists()]
    models = sorted({A4C.MODELS[s["model"]] for s in sp})
    lf = {str(a4.LM_DIR / f): f"/data/{f}" for m in models for f in (m, A4C.o4(m))}
    job = "A4d-dev-" + time.strftime("%H%M%S")
    print(json.dumps({"job": job, "n": len(inputs)}), flush=True)
    res = runner.run_map(job, "A4d-dev", A4C.FN, inputs, cores=1.0, mem_gib=2.0, timeout_s=1800,
                         max_containers=min(80, len(inputs)), est_seconds_per_input=220, smoke_inputs=1,
                         local_files=lf, extra_pip=a4.EXTRA_PIP, allow_failures=True, approved_by="PI",
                         justification="A4d-dev, PI approval up to 4 USD (task message)",
                         meta={"seed": 408, "task": "A4d-dev", "code_sha256": code})
    st = Counter()
    for r in res:
        if r is None:
            st["failed"] += 1
        elif str(r.get("run_id", "")).startswith("PROBE__"):
            st["probe"] += 1
        else:
            r.update({"git_commit": a4.git_head(), "code_sha256": code, "job_id": job, "split_seed": 408})
            (RUNS / f"{r['run_id']}.json").write_text(json.dumps(r), encoding="utf-8")
            st["ok"] += 1
    print(dict(st), flush=True)


def analyze():
    G = defaultdict(dict)
    for s in specs():
        p = RUNS / f"{s['run_id']}.json"
        if p.exists():
            G[(s["group"], s["text"], s["size"], s["model"], s["kind"])][(s["fold"], s["seed"])] = json.loads(p.read_text(encoding="utf-8"))
    rows = []
    for k, runs in sorted(G.items()):
        best = {}
        for f in (0, 1):
            c = [(runs[(f, sd)]["solver_objective_fit"], sd) for sd in SEEDS if (f, sd) in runs]
            if c:
                best[f] = runs[(f, max(c)[1])]
        K = key_kappa(best[0]["key_units"], best[1]["key_units"]) if len(best) == 2 else None
        rows.append({"group": k[0], "text": k[1], "size": k[2], "model": k[3], "kind": k[4],
                     "K": K and K["kappa"], "n_shared": K and K["n_shared"], "complete": len(runs) == 4,
                     "acc": [best[f].get("text_acc_dev") for f in (0, 1) if f in best],
                     "n_train_pages": [best[f]["n_train_pages"] for f in (0, 1) if f in best]})
    per_size = {}
    for n in SIZES:
        R = [r for r in rows if r["group"] in ("plant", "null") and r["size"] == n]
        bad = [r["K"] for r in R if r["kind"] in ("null", "wrong") and r["K"] is not None]
        tru = [r["K"] if r["K"] is not None else float("-inf") for r in R if r["kind"] == "true"]
        H = max(bad) if bad else None
        sep = [k for k in tru if H is not None and k > H]
        d = {"max_null": max([r["K"] for r in R if r["kind"] == "null" and r["K"] is not None], default=None),
             "max_wrong": max([r["K"] for r in R if r["kind"] == "wrong" and r["K"] is not None], default=None),
             "true_K": sorted(tru), "n_true_above_H": len(sep), "n_true": len(tru),
             "n_true_above_0575": sum(k > THR for k in tru), "n_bad_above_0575": sum(k > THR for k in bad)}
        if tru and H is not None and min(tru) > H:
            d["threshold_mid"] = (H + min(tru)) / 2
            d["margin"] = (min(tru) - H) / 2
        else:
            d["threshold_mid"] = None
            d["verdict"] = "no power at this size" if not sep else f"partial: {len(sep)}/{len(tru)} true plants above max null/wrong"
        per_size[n] = d
    out = {"rows": rows, "per_size": per_size, "twokey": [r for r in rows if r["group"] == "twokey"], "threshold_A4c": THR}
    (HERE / "analysis.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(per_size, indent=1))
    for r in rows:
        if r["group"] != "null":
            print(r["text"][18:], r["size"], r["model"], r["kind"], None if r["K"] is None else round(r["K"], 3),
                  r["n_shared"], [round(a, 2) for a in r["acc"] if a is not None])


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    if sys.argv[1] == "count":
        sp = specs()
        print(len(sp), Counter((s["group"], s["size"]) for s in sp))
        for t in list(PLANTS) + NULLS:
            print(t, [len(pages_for(t, n)) for n in SIZES], [sum(len(l.tokens) for p in pages_for(t, n) for l in p.loci) for n in SIZES])
    elif sys.argv[1] == "run":
        launch()
    elif sys.argv[1] == "analyze":
        analyze()
