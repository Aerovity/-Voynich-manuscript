"""A4c-dev round 2 driver (plants and nulls only; no manuscript page loaded). Remote fn voynich.solvers.hard2:run_one.

Configs: A (A4b: o3 robust solve) and o4 (o3 robust solve + polish under the nospace order-4 model; the split-half
keys use the same config). Split-half ON everywhere; folds 0, 1; solver seeds 408, 409.
  matched : 8 round-1 plants + 7 new plants (make_texts2.py) + 4 size cuts (latin_m1/italian_m1, first 56 / 40
            paragraph pages), true model, configs A and o4
  wrong   : every matched text x 2 models of other language groups (WRONG), configs A and o4
  nulls   : 14 round-1 nulls x 7 round-1 models, config o4 (config A exists in runs/)
usage: uv run python experiments/A4c-dev/run2.py count | smoke | run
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
sys.path.insert(0, str(HERE))
import run as R1  # noqa: E402
from make_texts import MATCHED, NULL_TEXTS  # noqa: E402

ROOT = R1.ROOT
RUNS2 = HERE / "runs2"
NEWP = [f"plant_naibbe_hard_{l}_m1" for l in ("german", "old_french", "occitan", "hebrew", "greek", "latin_nv", "italian_nv")]
CUTS = [f"plant_naibbe_hard_{l}_m1@p{n}" for l in ("latin", "italian") for n in (56, 40)]
MATCHED2 = MATCHED + NEWP + CUTS
NULL_MODELS = list(R1.MODELS)                          # the 7 round-1 models
MODELS2 = dict(R1.MODELS, occitan="occitan.nospace.o3.npz", greek="greek.nospace.o3.npz",
               german_nv="german.nospace-novowel.o3.npz")
GROUP2 = dict(R1.GROUP, occitan="occitan", greek="greek", german_nv="german")
WRONG = {"latin": ["german", "italian"], "italian": ["german", "latin"], "german": ["latin", "hebrew"],
         "old_french": ["italian", "german"], "occitan": ["latin", "german"], "hebrew": ["latin", "greek"],
         "greek": ["latin", "hebrew"], "latin_nv": ["italian_nv", "german_nv"], "italian_nv": ["latin_nv", "german_nv"]}
CONFIGS = ("A", "o4")
SEEDS = (408, 409)
CODE = {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in
        ("src/voynich/solvers/hard2.py", "src/voynich/solvers/robust.py", "src/voynich/solvers/twopart.py",
         "src/voynich/units/split2.py", "src/voynich/solvers/classes.py", "experiments/A4c-dev/run2.py",
         "experiments/A4c-dev/make_texts2.py")}


def base_of(t):
    return t.split("@")[0]


def lang_of(t):
    b = base_of(t)
    for l in ("latin_nv", "italian_nv", "old_french", "occitan", "hebrew", "greek", "german", "latin", "italian"):
        if f"_{l}_" in b:
            return l
    raise ValueError(t)


def lm_file(model, cfg):
    f = MODELS2[model]
    return f.replace(".o3.", ".o4.") if cfg == "o4" else f


def specs():
    S = []
    for t in MATCHED2:
        tl = lang_of(t)
        for m in [tl] + WRONG[tl]:
            S += [(t, m, f, sd, c) for c in CONFIGS for f in (0, 1) for sd in SEEDS]
    S += [(t, m, f, sd, "o4") for t in NULL_TEXTS for m in NULL_MODELS for f in (0, 1) for sd in SEEDS]
    return [{"text": t, "model": m, "fold": f, "seed": sd, "variant": c, "split_half": True,
             "kind": "null" if t in NULL_TEXTS else ("true" if m == lang_of(t) else "wrong"),
             "run_id": f"{t.replace('@', '-')}__{m}__f{f}__s{sd}__{c}"} for t, m, f, sd, c in S]


_TRUTH = {}


def truth_of(text):
    b = base_of(text)
    if b not in _TRUTH:
        key = json.loads((ROOT / "data/processed/plants" / f"{b}.key.json").read_text(encoding="utf-8"))
        td = R1.truth_dict(key)
        inv = key.get("relabel_inv")
        if inv:
            td = {t: ("".join(inv[c] for c in x[0]), x[1]) for t, x in td.items()}
        _TRUTH[b] = td
    return _TRUTH[b]


def pages_for(text):
    b = base_of(text)
    pg = R1.pages_of(b)
    return pg[:int(text.split("@p")[1])] if "@p" in text else pg


def make_input(s, deadline=R1.DEADLINE, robust=None, max_pages=None):
    from voynich.data import pages_to_json
    from voynich.modal_jobs.a4_twopart import encode_blob
    pages = pages_for(s["text"])
    if max_pages:
        pages = pages[:max_pages]
    pj = pages_to_json(pages)
    tr = None
    if s["text"].startswith("plant_"):
        td = truth_of(s["text"])
        toks = {t for p in pages for l in p.loci for t in l.tokens}
        tr = {t: [x[0], x[1]] for t, x in td.items() if t in toks}
    lf = lm_file(s["model"], s["variant"])
    return {"run_id": s["run_id"], "text": s["text"], "pages_b64": encode_blob(json.loads(pj)),
            "pages_sha256": hashlib.sha256(pj).hexdigest(), "truth_b64": encode_blob(tr) if tr else None,
            "lm_dir": "/data", "lm_file": lf, "fold": s["fold"], "seed": s["seed"], "deadline_s": deadline,
            "robust": dict(robust or R1.a4b.ROBUST, time_limit_s=deadline), "min_count": 5,
            "lm3_file": MODELS2[s["model"]] if lf != MODELS2[s["model"]] else None,
            "split_half": True, "tag": s}


def local_files():
    files = set(MODELS2.values()) | {lm_file(m, "o4") for m in MODELS2}
    for f in files:
        assert (R1.a4.LM_DIR / f).exists(), f
    return {str(R1.a4.LM_DIR / f): f"/data/{f}" for f in sorted(files)}


def launch(smoke):
    from voynich.modal_jobs import runner
    RUNS2.mkdir(exist_ok=True)
    if smoke:
        small = dict(R1.a4b.ROBUST, starts=1, class_restarts=1, class_ils_iters=5, class_time_s=10,
                     class_solve_restarts=1, polish_iters_per_unit=50, final_iters_per_unit=50)
        sp = [s for s in specs() if s["text"] == "plant_naibbe_hard_hebrew_m1" and s["variant"] == "o4"][0]
        sp2 = [s for s in specs() if s["text"] == "plant_naibbe_hard_latin_nv_m1" and s["variant"] == "o4"][0]
        inputs = [make_input(sp, 60, small, 30), make_input(sp2, 60, small, 30)]
        for x in inputs:
            x["run_id"] = "SMOKE__" + x["run_id"]
        job, to, spi = "A4c-dev-r2-smoke-" + time.strftime("%H%M%S"), 400, 150
    else:
        # the runner's smoke (<= 120 s) runs the first input: put the smallest (40-page cut, config A) first
        sp = sorted(specs(), key=lambda s: (int(s["text"].split("@p")[1]) if "@p" in s["text"] else 999,
                                            s["variant"] != "A"))
        inputs = [make_input(s) for s in sp if not (RUNS2 / f"{s['run_id']}.json").exists()]
        job, to, spi = "A4c-dev-r2-" + time.strftime("%H%M%S"), 1800, 200
    print(json.dumps({"job": job, "n": len(inputs)}), flush=True)
    if not inputs:
        return
    res = runner.run_map(job, "A4c-dev", R1.FN, inputs, cores=1.0, mem_gib=2.0, timeout_s=to,
                         max_containers=min(80, len(inputs)), est_seconds_per_input=spi, smoke_inputs=1,
                         local_files=local_files(), extra_pip=R1.a4.EXTRA_PIP, allow_failures=True,
                         approved_by="PI", justification="A4c-dev round 2, PI approval up to 6 USD (task message)",
                         meta={"seed": 408, "task": "A4c-dev-r2", "code_sha256": CODE})
    st = Counter()
    for r in res:
        if r is None:
            st["failed"] += 1
            continue
        if smoke:
            sh = r.get("split_half") or {}
            print(json.dumps({"run_id": r["run_id"], "wall": r.get("seconds_wall"), "acc": r.get("text_acc_dev"),
                              "kappa": sh.get("kappa"), "n_key_units": len(r.get("key_units") or {}),
                              "half_keys": [len(h) for h in sh.get("half_keys", [])], "lm": r.get("lm_file")}))
            st["smoke"] += 1
            continue
        r.update({"git_commit": R1.a4.git_head(), "code_sha256": CODE, "job_id": job})
        with open(RUNS2 / f"{r['run_id']}.json", "w", encoding="utf-8", newline="") as f:
            json.dump(r, f)
        st["ok"] += 1
    print(dict(st), flush=True)


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    if sys.argv[1] == "count":
        sp = specs()
        print(len(sp), Counter((s["kind"], s["variant"]) for s in sp))
        print(local_files())
        for t in MATCHED2:
            print(t, len(pages_for(t)), len(truth_of(t)))
    elif sys.argv[1] == "smoke":
        launch(True)
    elif sys.argv[1] == "run":
        launch(False)
