"""A6c-dev driver (plants and nulls only; no manuscript page loaded). Remote fn voynich.modal_jobs.a6c:run_one.

Specs: 8 plants (d/e x latin/italian x s1/s2) x schemes (glyph, bpe16, bpe32) x {true model, 2 wrong models}
x folds 0,1 x solver seeds 408, 409; nulls (2 plant-derived glyph-Markov, 3 manuscript-derived glyph-Markov)
x 4 models (latin, italian, german spaced o4; latin vowel-less o4) x schemes x folds x seeds.
usage: uv run python experiments/A6c-dev/run.py count | local <run_id> | smoke | run
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = HERE / "runs"
PL = HERE / "plants"
FN = "voynich.modal_jobs.a6c:run_one"
EXTRA_PIP = ("numba==0.68.1", "llvmlite==0.50.0")
LMS = {"latin": "data/processed/lm_dense/latin.spaced.o4.npz",
       "italian": "data/processed/lm_dense/italian.spaced.o4.npz",
       "german": "data/processed/lm_dense/german.spaced.o4.npz",
       "latin_nv": "experiments/A6-dev/lm/latin.spaced-novowel.o4.npz",
       "italian_nv": "experiments/A6-dev/lm/italian.spaced-novowel.o4.npz",
       "german_nv": "experiments/A6-dev/lm/german.spaced-novowel.o4.npz"}
WRONG = {"latin": ["italian", "german"], "italian": ["latin", "german"],
         "latin_nv": ["italian_nv", "german_nv"], "italian_nv": ["latin_nv", "german_nv"]}
PLANTS = [f"pc_{v}_{l}_s{s}" for l in ("latin", "italian") for v in "de" for s in (1, 2)]
NULLS = {"null_gm_pc_d_latin_s1": PL, "null_gm_pc_e_latin_s1": PL,
         "null_glyph_markov": ROOT / "data/processed/nulls", "null_glyph_markov_r1": ROOT / "data/processed/nulls",
         "null_glyph_markov_r2": ROOT / "data/processed/nulls"}
NULL_MODELS = ["latin", "italian", "german", "latin_nv"]
SCHEMES = ["glyph", "bpe16", "bpe32"]
SEEDS = (408, 409)
RESTARTS, IPU = 6, 3000
CODE = {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in
        ("src/voynich/modal_jobs/a6c.py", "src/voynich/solvers/wordint.py", "src/voynich/solvers/homophonic.py",
         "src/voynich/ciphers/wordint2.py", "experiments/A6c-dev/run.py", "experiments/A6c-dev/make_plants.py")}


def true_model(p):
    lang = p.split("_")[2]
    return lang + ("_nv" if "_e_" in p else "")


def specs():
    S = []
    for p in PLANTS:
        tm = true_model(p)
        for m in [tm] + WRONG[tm]:
            S += [(p, m, "true" if m == tm else "wrong") for _ in [0]]
    S += [(n, m, "null") for n in NULLS for m in NULL_MODELS]
    out = []
    for t, m, kind in S:
        for sc in SCHEMES:
            for f in (0, 1):
                for sd in SEEDS:
                    out.append({"text": t, "model": m, "kind": kind, "scheme": sc, "fold": f, "seed": sd,
                                "run_id": f"{t}__{m}__{sc}__f{f}__s{sd}"})
    return out


def make_input(s, restarts=RESTARTS, ipu=IPU, max_pages=None):
    from voynich.data import pages_from_json, pages_to_json
    from voynich.modal_jobs.a4_twopart import encode_blob
    d = NULLS.get(s["text"], PL)
    pj = (d / f"{s['text']}.pages.json").read_bytes()
    pages = pages_from_json(pj)
    if max_pages:
        pages = pages[:max_pages]
        pj = pages_to_json(pages)
    tr = None
    if s["text"].startswith("pc_"):
        kj = json.loads((PL / f"{s['text']}.key.json").read_text(encoding="utf-8"))
        folios = {p.folio for p in pages}
        tr = {k: v for k, v in kj["truth"].items() if k in folios}
    return {"run_id": s["run_id"], "pages_b64": encode_blob(json.loads(pj)),
            "pages_sha256": hashlib.sha256(pj).hexdigest(), "truth_b64": encode_blob(tr) if tr else None,
            "lm_dir": "/data", "lm_file": Path(LMS[s["model"]]).name, "fold": s["fold"], "seed": s["seed"],
            "scheme": s["scheme"], "restarts": restarts, "iters_per_unit": ipu, "tag": s}


def local_files():
    return {str(ROOT / f): f"/data/{Path(f).name}" for f in LMS.values()}


def save(r):
    r.update({"code_sha256": CODE, "seed": 408})
    with open(RUNS / f"{r['run_id']}.json", "w", encoding="utf-8", newline="") as f:
        json.dump(r, f)


def launch(smoke):
    from voynich.modal_jobs import runner
    RUNS.mkdir(exist_ok=True)
    sp = specs()
    if smoke:
        a = [s for s in sp if s["text"] == "pc_d_latin_s1" and s["scheme"] == "bpe16"][0]
        b = [s for s in sp if s["text"] == "pc_e_italian_s1" and s["scheme"] == "glyph"][0]
        inputs = [make_input(a, 1, 300, 30), make_input(b, 1, 300, 30)]
        for x in inputs:
            x["run_id"] = "SMOKE__" + x["run_id"]
        job, to, spi = "A6c-dev-smoke-" + time.strftime("%H%M%S"), 400, 60
    else:
        # the runner's smoke (<= 120 s) runs the first input: a small one first
        first = [s for s in sp if s["scheme"] == "glyph" and s["kind"] == "null"][0]
        small = make_input(first, 1, 300, 30)
        small["run_id"] = "SMOKE__" + small["run_id"]
        inputs = [small] + [make_input(s) for s in sp if not (RUNS / f"{s['run_id']}.json").exists()]
        job, to, spi = "A6c-dev-" + time.strftime("%H%M%S"), 1800, 240
    print(json.dumps({"job": job, "n": len(inputs)}), flush=True)
    res = runner.run_map(job, "A6c-dev", FN, inputs, cores=1.0, mem_gib=2.0, timeout_s=to,
                         max_containers=min(100, len(inputs)), est_seconds_per_input=spi, smoke_inputs=1,
                         local_files=local_files(), extra_pip=EXTRA_PIP, allow_failures=True,
                         approved_by="PI", justification="A6c-dev, PI approval up to 5 USD (task message)",
                         meta={"seed": 408, "task": "A6c-dev", "code_sha256": CODE})
    st = Counter()
    for r in res:
        if r is None:
            st["failed"] += 1
        elif r["run_id"].startswith("SMOKE__"):
            print(json.dumps({k: r.get(k) for k in ("run_id", "seconds_wall", "acc_dev", "oracle_acc_dev",
                                                    "n_units", "solver_objective_fit")}))
            st["smoke"] += 1
        else:
            save(r)
            st["ok"] += 1
    print(dict(st), flush=True)


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    if sys.argv[1] == "count":
        sp = specs()
        print(len(sp), Counter(s["kind"] for s in sp))
    elif sys.argv[1] == "local":
        from voynich.modal_jobs.a6c import run_one
        s = [x for x in specs() if x["run_id"] == sys.argv[2]][0]
        x = make_input(s, int(sys.argv[3]), int(sys.argv[4]))
        x["lm_dir"] = str(ROOT / Path(LMS[s["model"]]).parent)
        r = run_one(x)
        print(json.dumps({k: v for k, v in r.items() if k not in ("key_units", "merges")}))
    elif sys.argv[1] == "smoke":
        launch(True)
    elif sys.argv[1] == "run":
        launch(False)
