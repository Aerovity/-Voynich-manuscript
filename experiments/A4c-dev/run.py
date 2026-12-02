"""A4c-dev driver: plants and nulls only. Remote fn voynich.solvers.hard2:run_one (= A4b robust pipeline with
knobs; config "A" reproduces A4b exactly: o3 nospace LM, min_count 5, A4b ROBUST, deadline 780 s).
Commands: smoke | run main|tm|var | collect
Batches: main = TEXTS x 7 models x folds 0,1 x seeds 408,409 (config A, split-half on)
         tm   = token-Markov null of each text x 7 models x folds 0,1 x seed 408 (config A, split-half off)
         var  = 8 matched plants x true model x folds x seeds x variants (o4, mc3, long, all)
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "experiments" / "P-hard"))
from make_texts import MATCHED, NULL_TEXTS, TEXTS, load  # noqa: E402
from build import truth_dict  # noqa: E402

_s = importlib.util.spec_from_file_location("a4b_driver", ROOT / "experiments" / "A4b" / "run_modal.py")
a4b = importlib.util.module_from_spec(_s)
_s.loader.exec_module(a4b)
a4 = a4b.a4
FN = "voynich.solvers.hard2:run_one"
RUNS = HERE / "runs"
SEEDS = (408, 409)
MODELS = {l: f"{l}.nospace.o3.npz" for l in ("latin", "italian", "german", "old_french", "hebrew")}
MODELS.update({f"{l}_nv": f"{l}.nospace-novowel.o3.npz" for l in ("latin", "italian")})
GROUP = {"latin": "latin", "latin_nv": "latin", "italian": "italian", "italian_nv": "italian", "german": "german",
         "old_french": "old_french", "hebrew": "hebrew"}
LONG = dict(a4b.ROBUST, starts=6, class_solve_restarts=16, polish_iters_per_unit=1500)
VARIANTS = {"A": {"lm": "o3", "min_count": 5, "robust": a4b.ROBUST},
            "o4": {"lm": "o4", "min_count": 5, "robust": a4b.ROBUST},
            "mc3": {"lm": "o3", "min_count": 3, "robust": a4b.ROBUST},
            "long": {"lm": "o3", "min_count": 5, "robust": LONG},
            "all": {"lm": "o4", "min_count": 3, "robust": LONG}}
DEADLINE = 780.0
CODE = {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in
        ("src/voynich/solvers/hard2.py", "src/voynich/solvers/robust.py", "src/voynich/solvers/twopart.py",
         "src/voynich/units/split2.py", "src/voynich/solvers/classes.py")}


def lang_of(t):
    return "latin" if "latin" in t else "italian"


def lm_file(model, lmv):
    f = MODELS[model]
    return f.replace(".o3.", ".o4.") if lmv == "o4" and "novowel" not in f else f


def specs(batch):
    S = []
    if batch == "main":
        S = [(t, m, f, sd, "A", True) for t in TEXTS for m in MODELS for f in (0, 1) for sd in SEEDS]
    elif batch == "tm":
        S = [(f"tm_{t}", m, f, 408, "A", False) for t in TEXTS for m in MODELS for f in (0, 1)]
    elif batch == "var":
        S = [(t, lang_of(t), f, sd, v, False) for t in MATCHED for v in ("o4", "mc3", "long", "all")
             for f in (0, 1) for sd in SEEDS]
    return [{"text": t, "model": m, "fold": f, "seed": sd, "variant": v, "split_half": sh,
             "run_id": f"{t}__{m}__f{f}__s{sd}__{v}"} for t, m, f, sd, v, sh in S]


_PAGES = {}


def pages_of(text):
    if text not in _PAGES:
        _PAGES[text] = a4.paragraph_only(load(text))
    return _PAGES[text]


def make_input(s, deadline=DEADLINE, robust=None, max_pages=None):
    from voynich.data import pages_to_json
    from voynich.modal_jobs.a4_twopart import encode_blob
    v = VARIANTS[s["variant"]]
    pages = pages_of(s["text"])[:max_pages] if max_pages else pages_of(s["text"])
    pj = pages_to_json(pages)
    tr = None
    if s["text"].startswith("plant_"):
        td = truth_dict(json.loads((ROOT / "data/processed/plants" / f"{s['text']}.key.json").read_text(encoding="utf-8")))
        toks = {t for p in pages for l in p.loci for t in l.tokens}
        tr = {t: [x[0], x[1]] for t, x in td.items() if t in toks}
    return {"run_id": s["run_id"], "text": s["text"], "pages_b64": encode_blob(json.loads(pj)),
            "pages_sha256": hashlib.sha256(pj).hexdigest(), "truth_b64": encode_blob(tr) if tr else None,
            "lm_dir": "/data", "lm_file": lm_file(s["model"], v["lm"]), "fold": s["fold"], "seed": s["seed"],
            "deadline_s": deadline, "robust": dict(robust or v["robust"], time_limit_s=deadline),
            "min_count": v["min_count"],
            "lm3_file": MODELS[s["model"]] if lm_file(s["model"], v["lm"]) != MODELS[s["model"]] else None, "split_half": s["split_half"], "tag": s}


def local_files():
    files = set(MODELS.values()) | {lm_file(m, "o4") for m in MODELS}
    return {str(a4.LM_DIR / f): f"/data/{f}" for f in sorted(files)}


def launch(batches, smoke):
    from voynich.modal_jobs import runner
    RUNS.mkdir(exist_ok=True)
    if smoke:
        small = dict(a4b.ROBUST, starts=1, class_restarts=1, class_ils_iters=5, class_time_s=10,
                     class_solve_restarts=1, polish_iters_per_unit=50)
        s = specs("main")[0]
        s2 = specs("var")[-1]
        inputs = [make_input(s, 60, small, 30), make_input(s2, 60, small, 30)]
        for x in inputs:
            x["run_id"] = "SMOKE__" + x["run_id"]
        job, to, spi = "A4c-dev-smoke-" + time.strftime("%H%M%S"), 300, 120
    else:
        inputs = [make_input(s) for b in batches for s in specs(b) if not (RUNS / f"{s['run_id']}.json").exists()]
        job, to, spi = f"A4c-dev-{'-'.join(batches)}-" + time.strftime("%H%M%S"), 1500, 150
    print(json.dumps({"job": job, "n": len(inputs)}), flush=True)
    if not inputs:
        return
    res = runner.run_map(job, "A4c-dev", FN, inputs, cores=1.0, mem_gib=2.0, timeout_s=to,
                         max_containers=min(60, len(inputs)), est_seconds_per_input=spi, smoke_inputs=1,
                         local_files=local_files(), extra_pip=a4.EXTRA_PIP, allow_failures=True,
                         approved_by="PI", justification="A4c-dev, PI approval up to 8 USD (task message)",
                         meta={"seed": 408, "task": "A4c-dev", "code_sha256": CODE})
    st = Counter()
    for r in res:
        if r is None:
            st["failed"] += 1
            continue
        if smoke:
            print(json.dumps({k: r.get(k) for k in ("run_id", "seconds_wall", "gap_to_ngram", "text_acc_dev", "split_half")}))
            st["smoke"] += 1
            continue
        r.update({"git_commit": a4.git_head(), "code_sha256": CODE, "job_id": job})
        with open(RUNS / f"{r['run_id']}.json", "w", encoding="utf-8", newline="") as f:
            json.dump(r, f)
        st["ok"] += 1
    print(dict(st), flush=True)


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    if sys.argv[1] == "smoke":
        launch([], True)
    elif sys.argv[1] == "run":
        launch(sys.argv[2:], False)
