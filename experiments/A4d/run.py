"""A4d (prereg/A4d.yaml, f3aa350): per-Currier-scope screening; validation call 1 for leaf A4d.

Pipeline and statistic exactly as A4c (imported from experiments/A4c/run.py: pinned-hash check, 13 models,
config o4, A4b robust settings, deadline 780 s, split-half on, seeds 408/409, better training objective;
K = experiments/A4c-dev/foldpair.py:key_kappa). Scope pages: paragraph loci of load_pages("dev") with Currier
label B or A; cell drop removes the first and last token of every locus (A4 paragraph_only).
usage: uv run python experiments/A4d/run.py count | run controls | power | run ms | analyze
Never prints decoded text or manuscript keys (numbers only).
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

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
_s = importlib.util.spec_from_file_location("a4c_run", ROOT / "experiments" / "A4c" / "run.py")
A4C = importlib.util.module_from_spec(_s)
_s.loader.exec_module(A4C)
a4, a4b, key_kappa = A4C.a4, A4C.a4b, A4C.key_kappa

THR = 0.575
SEEDS = (408, 409)
SCOPES = ("B", "A")
CELLS = ("keep", "drop")
MODELS = A4C.MODELS                       # the 13 of A4c
WRONG = {"latin": "german", "italian": "german", "german": "latin"}
WITHIN_REACH = ["latin", "italian", "german", "greek", "old_french", "italian_nv"]
PROV0 = {"prereg": "prereg/A4d.yaml", "validation_call": 1, "leaf": "A4d", "seed": 408, "split_seed": 408}


def plants(scope):
    return {f"plant_naibbe_hard_{l}_m1_s{sd}_{scope}": l for l in ("latin", "italian", "german") for sd in (412, 413)}


def nulls(scope):
    return [f"a4d_{scope}_tokmarkov_r{r}" for r in range(3)] + [f"a4d_{scope}_glyphmarkov_r{r}" for r in range(2)]


def specs(batch):
    S = []
    for sc in SCOPES:
        if batch == "controls":
            for t, l in plants(sc).items():
                S += [(sc, "plant", t, m, "keep", "true" if m == l else "wrong") for m in (l, WRONG[l])]
            S += [(sc, "null", t, m, c, "null") for t in nulls(sc) for m in MODELS for c in CELLS]
        else:
            S += [(sc, "ms", f"ms_dev_{sc}", m, c, "ms") for m in MODELS for c in CELLS]
    return [{"scope": sc, "group": g, "text": t, "model": m, "cell": c, "kind": k, "fold": f, "seed": sd,
             "run_id": f"{t}__{m}__{c}__f{f}__s{sd}"} for sc, g, t, m, c, k in S for f in (0, 1) for sd in SEEDS]


_P = {}


def pages_of(text, cell, scope):
    if (text, cell) not in _P:
        from voynich.data import load_pages, pages_from_json
        if text.startswith("ms_dev_"):
            _P[(text, cell)] = [p for p in a4.paragraph_only(load_pages("dev"), cell) if p.currier == scope]
        else:
            d = ROOT / "data/processed/plants" if text.startswith("plant_") else HERE / "nulls"
            _P[(text, cell)] = a4.paragraph_only(pages_from_json((d / f"{text}.pages.json").read_bytes()), cell)
    return _P[(text, cell)]


def make_input(s, deadline=780.0, robust=None, max_pages=None):
    from voynich.data import pages_to_json
    from voynich.modal_jobs.a4_twopart import encode_blob
    pages = pages_of(s["text"], s["cell"], s["scope"])[: max_pages or None]
    pj = pages_to_json(pages)
    tr = None
    if s["group"] == "plant":
        td = A4C.truth_of(s["text"])
        toks = {t for p in pages for l in p.loci for t in l.tokens}
        tr = {t: [x[0], x[1]] for t, x in td.items() if t in toks}
    m3 = MODELS[s["model"]]
    return {"run_id": s["run_id"], "text": s["text"], "pages_b64": encode_blob(json.loads(pj)),
            "pages_sha256": hashlib.sha256(pj).hexdigest(), "truth_b64": encode_blob(tr) if tr else None,
            "lm_dir": "/data", "lm_file": A4C.o4(m3), "lm3_file": m3, "fold": s["fold"], "seed": s["seed"],
            "deadline_s": deadline, "robust": dict(robust or a4b.ROBUST, time_limit_s=deadline), "min_count": 5,
            "split_half": True, "tag": s}


def code():
    h = A4C.code_hashes()
    for f in ("experiments/A4d/run.py", "experiments/A4d/build_controls.py"):
        h[f] = hashlib.sha256((ROOT / f).read_bytes()).hexdigest()
    return h


def prov():
    from voynich.data import data_hashes
    return dict(PROV0, git_commit=a4.git_head(), data_hashes=data_hashes(), code_sha256=code())


def launch(batch):
    from voynich.modal_jobs import runner
    p = prov()                                         # checks pinned hashes (SystemExit on mismatch)
    if batch == "ms" and not (HERE / "power.json").exists():
        raise SystemExit("power.json must be written before the manuscript batch")
    RUNS.mkdir(exist_ok=True)
    small = dict(a4b.ROBUST, starts=1, class_restarts=1, class_ils_iters=5, class_time_s=10, class_solve_restarts=1,
                 polish_iters_per_unit=50, final_iters_per_unit=50)
    probe = make_input(next(s for s in specs("controls") if s["group"] == "null"), 60, small, 20)
    probe["run_id"] = "PROBE__" + probe["run_id"]
    inputs = [probe] + [make_input(s) for s in specs(batch) if not (RUNS / f"{s['run_id']}.json").exists()]
    job = f"A4d-{batch}-" + time.strftime("%H%M%S")
    print(json.dumps({"job": job, "n": len(inputs)}), flush=True)
    res = runner.run_map(job, "A4d", A4C.FN, inputs, cores=1.0, mem_gib=2.0, timeout_s=1800,
                         max_containers=min(80, len(inputs)), est_seconds_per_input=150, smoke_inputs=1,
                         local_files=A4C.local_files(), extra_pip=a4.EXTRA_PIP, allow_failures=True,
                         approved_by="PI", justification="A4d prereg/A4d.yaml, PI approval up to 6 USD (task message)",
                         meta={"seed": 408, "task": "A4d", "batch": batch, "validation_call": 1, "code_sha256": p["code_sha256"]})
    st = Counter()
    for r in res:
        if r is None:
            st["failed"] += 1
        elif str(r.get("run_id", "")).startswith("PROBE__"):
            st["probe"] += 1
        else:
            r.update(p, job_id=job)
            (RUNS / f"{r['run_id']}.json").write_text(json.dumps(r), encoding="utf-8")
            st["ok"] += 1
    print(dict(st), flush=True)


def grouped(batch):
    R = defaultdict(dict)
    for s in specs(batch):
        f = RUNS / f"{s['run_id']}.json"
        if f.exists():
            R[(s["scope"], s["text"], s["model"], s["cell"], s["kind"])][(s["fold"], s["seed"])] = (s, json.loads(f.read_text(encoding="utf-8")))
    return R


def passes(k):
    return k is not None and k > THR


def power():
    R = grouped("controls")
    out = dict(prov(), threshold=THR, scopes={})
    for sc in SCOPES:
        rows = [{"text": k[1], "model": k[2], "cell": k[3], "kind": k[4], **A4C.pair_stats(v)}
                for k, v in sorted(R.items()) if k[0] == sc]
        pl = [r for r in rows if r["kind"] == "true"]
        wr = [r for r in rows if r["kind"] == "wrong"]
        nu = [r for r in rows if r["kind"] == "null"]
        top = sorted(((r["K"] if r["K"] is not None else float("-inf")), r["text"], r["model"], r["cell"]) for r in nu)[::-1]
        cond = {"plants_passing": sum(passes(r["K"]) for r in pl), "wrong_passing": sum(passes(r["K"]) for r in wr),
                "null_passing": sum(passes(r["K"]) for r in nu)}
        complete = len(pl) == 6 and len(wr) == 6 and len(nu) == 130 and all(r["complete"] for r in rows)
        out["scopes"][sc] = {
            "testable": complete and cond["plants_passing"] >= 5 and cond["wrong_passing"] == 0 and cond["null_passing"] == 0,
            "complete": complete, "condition": cond,
            "plants": {r["text"]: {"K": r["K"], "n_shared": r["n_shared"], "acc": r["acc"]} for r in pl},
            "wrong": {r["text"]: {"model": r["model"], "K": r["K"], "acc": r["acc"]} for r in wr},
            "null_max": top[0][0] if top else None, "null_top5": [list(x) for x in top[:5]],
            "null_undefined": sum(r["K"] is None for r in nu), "rows": rows}
    (HERE / "power.json").write_text(json.dumps(out, indent=1), encoding="utf-8", newline="")
    for sc, d in out["scopes"].items():
        print(sc, "testable", d["testable"], d["condition"], "null max", d["null_max"], "undefined", d["null_undefined"])
        for t, v in d["plants"].items():
            print("   ", t[18:], v["K"] and round(v["K"], 3), v["n_shared"], [a and round(a, 2) for a in v["acc"]])
        print("    wrong", [round(v["K"], 3) if v["K"] is not None else None for v in d["wrong"].values()])
        print("    null top5", [(round(x[0], 3), x[1], x[2], x[3]) for x in d["null_top5"]])


def analyze():
    pw = json.loads((HERE / "power.json").read_text(encoding="utf-8"))
    R = grouped("ms")
    P = prov()
    rows = []
    for sc in SCOPES:
        for m in MODELS:
            for c in CELLS:
                runs = R.get((sc, f"ms_dev_{sc}", m, c, "ms"), {})
                st = A4C.pair_stats(runs) if runs else {"K": None, "complete": False}
                st.pop("acc", None)
                rows.append({"scope": sc, "model": m, "cell": c, **st, "pass": passes(st.get("K")),
                             "within_reach": m in WITHIN_REACH, "scope_testable": pw["scopes"][sc]["testable"], **P})
    with open(HERE / "table.jsonl", "w", encoding="utf-8", newline="") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    V = dict(P, threshold=THR, scopes={})
    for sc in SCOPES:
        rs = [r for r in rows if r["scope"] == sc]
        passing = [f"{r['model']}/{r['cell']}" for r in sorted(rs, key=lambda r: -(r["K"] or -9)) if r["pass"]]
        testable = pw["scopes"][sc]["testable"]
        if not all(r["complete"] for r in rs):
            verdict = "incomplete"
        elif passing:
            verdict = {"passing_cells": passing, "note": "goes to confirmation (not run here)"}
        else:
            verdict = "killed_for_scope" if testable else "not_testable"
        V["scopes"][sc] = {"testable": testable, "verdict": verdict,
                           "cells": {f"{r['model']}/{r['cell']}": {"K": r["K"], "pass": r["pass"], "n_shared": r.get("n_shared")} for r in rs}}
    V["within_reach"] = WITHIN_REACH
    (HERE / "verdict.json").write_text(json.dumps(V, indent=1), encoding="utf-8", newline="")
    for sc in SCOPES:
        rs = sorted([r for r in rows if r["scope"] == sc and r["K"] is not None], key=lambda r: -r["K"])
        print(sc, V["scopes"][sc]["verdict"], "testable", V["scopes"][sc]["testable"],
              [(f"{r['model']}/{r['cell']}", round(r["K"], 3)) for r in rs],
              "undefined", [f"{r['model']}/{r['cell']}" for r in rows if r["scope"] == sc and r["K"] is None])


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    cmd = sys.argv[1]
    if cmd == "count":
        A4C.check_hashes()
        for b in ("controls", "ms"):
            sp = specs(b)
            print(b, len(sp), Counter((s["scope"], s["kind"]) for s in sp))
    elif cmd == "run":
        launch(sys.argv[2])
    elif cmd == "power":
        power()
    elif cmd == "analyze":
        analyze()
