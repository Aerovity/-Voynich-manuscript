"""A4c (prereg/A4c.yaml, committed 16c4042): driver, power gate, manuscript screening.

Remote fn voynich.solvers.hard2:run_one, config o4 (robust.solve under <model> nospace o3, polish under o4),
min_count 5, A4b robust settings, deadline 780 s, split-half on, folds 0/1 (inner split seed 408, k 5),
solver seeds 408/409. Statistic: K = experiments/A4c-dev/foldpair.py:key_kappa (imported).

usage: uv run python experiments/A4c/run.py run controls   # batch 1 (fresh plants + fresh nulls)
       uv run python experiments/A4c/run.py power          # -> power.json (gate)
       uv run python experiments/A4c/run.py run ms          # batch 2, refused unless power.json holds
       uv run python experiments/A4c/run.py analyze         # -> table.jsonl, verdict.json, summary.md
Never prints decoded text or keys of the manuscript.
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
sys.path.insert(0, str(ROOT / "experiments" / "A4c-dev"))
sys.path.insert(0, str(ROOT / "experiments" / "P-hard"))
from foldpair import key_kappa  # noqa: E402  (the prereg's statistic, imported)
from build import truth_dict  # noqa: E402

_s = importlib.util.spec_from_file_location("a4b_driver", ROOT / "experiments" / "A4b" / "run_modal.py")
a4b = importlib.util.module_from_spec(_s)
_s.loader.exec_module(a4b)
a4 = a4b.a4

PREREG_HASHES = {"src/voynich/solvers/hard2.py": "48a411fd7e96a1a9d2fbec396bd1e9d895343f7968757045d2a64ddc026789dc",
                 "src/voynich/solvers/robust.py": "1eb7388d3923b5197731bce83e86718ab769ed9e78be96f7c982c0fe57fdd0f4",
                 "src/voynich/solvers/classes.py": "44447f552f1041237eff125d93b25a3c21fb1d8fcda82f460850114672927a4c"}
FN = "voynich.solvers.hard2:run_one"
THR = 0.575
SEEDS = (408, 409)
DEADLINE = 780.0
LANGS = ["latin", "italian", "occitan", "old_french", "german", "hebrew", "arabic", "greek"]
NV = ["latin", "italian", "occitan", "old_french", "german"]
MODELS = {l: f"{l}.nospace.o3.npz" for l in LANGS}
MODELS.update({f"{l}_nv": f"{l}.nospace-novowel.o3.npz" for l in NV})
WITHIN_REACH = ["latin", "italian", "german", "greek", "old_french", "italian_nv"]
PLANTS = {l: f"plant_naibbe_hard_{l}_m1_s410" for l in ("latin", "italian", "german")}
WRONG = {"latin": ["german", "italian"], "italian": ["german", "latin"], "german": ["latin", "hebrew"]}
NULLS = [f"a4c_tokmarkov_r{r}" for r in range(3)] + [f"a4c_glyphmarkov_r{r}" for r in range(2)]
CELLS = ("keep", "drop")


def check_hashes():
    got = {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in PREREG_HASHES}
    bad = {f: h for f, h in got.items() if h != PREREG_HASHES[f]}
    if bad:
        raise SystemExit(f"PINNED CODE HASH MISMATCH, stop: {bad}")
    return got


def code_hashes():
    h = check_hashes()
    for f in ("experiments/A4c/run.py", "experiments/A4c/build_controls.py", "experiments/A4c-dev/foldpair.py",
              "src/voynich/solvers/twopart.py", "src/voynich/units/split2.py"):
        h[f] = hashlib.sha256((ROOT / f).read_bytes()).hexdigest()
    return h


def o4(f):
    return f.replace(".o3.", ".o4.")


def specs(batch):
    S = []
    if batch == "controls":
        for l, t in PLANTS.items():
            S += [("plant", t, m, "keep") for m in [l] + WRONG[l]]
        S += [("null", t, m, c) for t in NULLS for m in MODELS for c in CELLS]
    elif batch == "ms":
        S += [("ms", "ms_fit", m, c) for m in MODELS for c in CELLS]
    out = []
    for g, t, m, c in S:
        kind = g if g != "plant" else ("true" if m == t.split("_hard_")[1].split("_m1")[0] else "wrong")
        for f in (0, 1):
            for sd in SEEDS:
                out.append({"group": g, "kind": kind, "text": t, "model": m, "cell": c, "fold": f, "seed": sd,
                            "run_id": f"{t}__{m}__{c}__f{f}__s{sd}"})
    return out


_PAGES = {}


def pages_of(text, cell):
    k = (text, cell)
    if k not in _PAGES:
        from voynich.data import load_pages, pages_from_json
        if text == "ms_fit":
            raw = load_pages("fit")
        elif text.startswith("plant_"):
            raw = pages_from_json((ROOT / "data/processed/plants" / f"{text}.pages.json").read_bytes())
        else:
            raw = pages_from_json((HERE / "nulls" / f"{text}.pages.json").read_bytes())
        _PAGES[k] = a4.paragraph_only(raw, cell)
    return _PAGES[k]


_TRUTH = {}


def truth_of(text):
    if text not in _TRUTH:
        key = json.loads((ROOT / "data/processed/plants" / f"{text}.key.json").read_text(encoding="utf-8"))
        td = truth_dict(key)
        inv = key["relabel_inv"]
        _TRUTH[text] = {t: ("".join(inv[c] for c in x[0]), x[1]) for t, x in td.items()}
    return _TRUTH[text]


def make_input(s, deadline=DEADLINE, robust=None, max_pages=None):
    from voynich.data import pages_to_json
    from voynich.modal_jobs.a4_twopart import encode_blob
    pages = pages_of(s["text"], s["cell"])
    if max_pages:
        pages = pages[:max_pages]
    pj = pages_to_json(pages)
    tr = None
    if s["group"] == "plant":
        td = truth_of(s["text"])
        toks = {t for p in pages for l in p.loci for t in l.tokens}
        tr = {t: [x[0], x[1]] for t, x in td.items() if t in toks}
    return {"run_id": s["run_id"], "text": s["text"], "pages_b64": encode_blob(json.loads(pj)),
            "pages_sha256": hashlib.sha256(pj).hexdigest(), "truth_b64": encode_blob(tr) if tr else None,
            "lm_dir": "/data", "lm_file": o4(MODELS[s["model"]]), "lm3_file": MODELS[s["model"]],
            "fold": s["fold"], "seed": s["seed"], "deadline_s": deadline,
            "robust": dict(robust or a4b.ROBUST, time_limit_s=deadline), "min_count": 5, "split_half": True, "tag": s}


def local_files():
    fs = sorted(set(MODELS.values()) | {o4(f) for f in MODELS.values()})
    for f in fs:
        assert (a4.LM_DIR / f).exists(), f
    return {str(a4.LM_DIR / f): f"/data/{f}" for f in fs}


def power_ok():
    p = HERE / "power.json"
    return p.exists() and json.loads(p.read_text(encoding="utf-8")).get("condition_holds") is True


def launch(batch):
    from voynich.data import data_hashes
    from voynich.modal_jobs import runner
    code = code_hashes()
    if batch == "ms" and not power_ok():
        raise SystemExit("power.json missing or condition does not hold: manuscript batch NOT run (no_power)")
    RUNS.mkdir(exist_ok=True)
    todo = [s for s in specs(batch) if not (RUNS / f"{s['run_id']}.json").exists()]
    # the runner's smoke (<= 120 s) runs the first input: a small PROBE (30 pages, short config), discarded
    small = dict(a4b.ROBUST, starts=1, class_restarts=1, class_ils_iters=5, class_time_s=10, class_solve_restarts=1,
                 polish_iters_per_unit=50, final_iters_per_unit=50)
    probe = make_input(next(s for s in specs("controls") if s["group"] == "null"), 60, small, 30)
    probe["run_id"] = "PROBE__" + probe["run_id"]
    inputs = [probe] + [make_input(s) for s in todo]
    job = f"A4c-{batch}-" + time.strftime("%H%M%S")
    prov = {"git_commit": a4.git_head(), "data_hashes": data_hashes(), "split_seed": 408, "seeds": list(SEEDS),
            "code_sha256": code, "prereg": "prereg/A4c.yaml", "config": "o4"}
    print(json.dumps({"job": job, "n": len(inputs)}), flush=True)
    res = runner.run_map(job, "A4c", FN, inputs, cores=1.0, mem_gib=2.0, timeout_s=1800,
                         max_containers=min(80, len(inputs)), est_seconds_per_input=250, smoke_inputs=1,
                         local_files=local_files(), extra_pip=a4.EXTRA_PIP, allow_failures=True,
                         approved_by="PI", justification="A4c prereg/A4c.yaml, PI approval up to 6 USD (task message)",
                         meta={"seed": 408, "task": "A4c", "batch": batch, "code_sha256": code})
    st = Counter()
    for r in res:
        if r is None:
            st["failed"] += 1
            continue
        if str(r.get("run_id", "")).startswith("PROBE__"):
            st["probe"] += 1
            continue
        r.update(prov, job_id=job)
        with open(RUNS / f"{r['run_id']}.json", "w", encoding="utf-8", newline="") as f:
            json.dump(r, f)
        st["ok"] += 1
    print(dict(st), flush=True)


def load_runs(batch):
    R = defaultdict(dict)
    for s in specs(batch):
        p = RUNS / f"{s['run_id']}.json"
        if p.exists():
            R[(s["text"], s["model"], s["cell"])][(s["fold"], s["seed"])] = (s, json.loads(p.read_text(encoding="utf-8")))
    return R


def pair_stats(runs):
    best = {}
    for f in (0, 1):
        c = [(runs[(f, sd)][1]["solver_objective_fit"], sd) for sd in SEEDS if (f, sd) in runs]
        if c:
            best[f] = runs[(f, max(c)[1])][1]
    K = key_kappa(best[0]["key_units"], best[1]["key_units"]) if len(best) == 2 else None
    seedpair = []
    for f in (0, 1):
        if all((f, sd) in runs for sd in SEEDS):
            seedpair.append(key_kappa(runs[(f, 408)][1]["key_units"], runs[(f, 409)][1]["key_units"]))
        else:
            seedpair.append(None)
    return {"K": K["kappa"] if K else None, "agree": K and K["agree"], "chance": K and K["chance"],
            "n_shared": K and K["n_shared"], "complete": len(runs) == 4,
            "split_half_kappa": [(best[f].get("split_half") or {}).get("kappa") if f in best else None for f in (0, 1)],
            "seed_pair_kappa": [x["kappa"] if x else None for x in seedpair],
            "D": [best[f].get("gap_to_ngram") if f in best else None for f in (0, 1)],
            "nativeness": [best[f].get("nativeness") if f in best else None for f in (0, 1)],
            "acc": [best[f].get("text_acc_dev") if f in best else None for f in (0, 1)],
            "seeds_chosen": [best[f]["solver_seed"] if f in best else None for f in (0, 1)]}


def passes(k):
    return k is not None and k > THR


def power():
    from voynich.data import data_hashes
    R = load_runs("controls")
    rows = []
    for (t, m, c), runs in sorted(R.items()):
        s = next(iter(runs.values()))[0]
        rows.append({"text": t, "model": m, "cell": c, "kind": s["kind"], **pair_stats(runs)})
    pl = [r for r in rows if r["kind"] == "true"]
    wr = [r for r in rows if r["kind"] == "wrong"]
    nu = [r for r in rows if r["kind"] == "null"]
    nk = sorted(((r["K"] if r["K"] is not None else float("-inf")), r["text"], r["model"], r["cell"]) for r in nu)[::-1]
    cond = {"plants_passing": sum(passes(r["K"]) for r in pl), "wrong_passing": sum(passes(r["K"]) for r in wr),
            "null_passing": sum(passes(r["K"]) for r in nu)}
    holds = (cond["plants_passing"] >= 2 and cond["wrong_passing"] == 0 and cond["null_passing"] == 0
             and len(pl) == 3 and len(wr) == 6 and len(nu) == 130 and all(r["complete"] for r in rows))
    out = {"prereg": "prereg/A4c.yaml", "threshold": THR, "condition": cond, "condition_holds": holds,
           "n_pairs": {"true": len(pl), "wrong": len(wr), "null": len(nu)},
           "incomplete_pairs": [(r["text"], r["model"], r["cell"]) for r in rows if not r["complete"]],
           "fresh_plants": {r["text"]: {"K": r["K"], "n_shared": r["n_shared"], "acc": r["acc"],
                                         "split_half_kappa": r["split_half_kappa"]} for r in pl},
           "wrong": [{"text": r["text"], "model": r["model"], "K": r["K"], "acc": r["acc"]} for r in wr],
           "null_max": nk[0][0] if nk else None, "null_top5": [list(x) for x in nk[:5]],
           "null_undefined": sum(r["K"] is None for r in nu), "rows": rows,
           "git_commit": a4.git_head(), "data_hashes": data_hashes(), "seed": 408, "code_sha256": code_hashes()}
    (HERE / "power.json").write_text(json.dumps(out, indent=1), encoding="utf-8", newline="")
    print(json.dumps({k: out[k] for k in ("condition", "condition_holds", "n_pairs", "fresh_plants", "wrong",
                                          "null_max", "null_top5", "null_undefined")}, indent=1))


def analyze():
    """Manuscript cells: numbers only (K and companions); no key or decoded text is printed or written in clear."""
    from voynich.data import data_hashes
    if not power_ok():
        raise SystemExit("power condition does not hold")
    R = load_runs("ms")
    prov = {"git_commit": a4.git_head(), "data_hashes": data_hashes(), "seed": 408, "code_sha256": code_hashes()}
    rows = []
    for m in MODELS:
        for c in CELLS:
            runs = R.get(("ms_fit", m, c), {})
            st = pair_stats(runs) if runs else {"K": None, "complete": False}
            st.pop("acc", None)
            rows.append({"text": "ms_fit", "model": m, "cell": c, **st, "pass": passes(st.get("K")),
                         "within_reach": m in WITHIN_REACH, **prov})
    with open(HERE / "table.jsonl", "w", encoding="utf-8", newline="") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    passing = sorted([r for r in rows if r["pass"]], key=lambda r: -r["K"])
    complete = all(r["complete"] for r in rows)
    if not complete:
        verdict = "incomplete"
    elif passing:
        verdict = [f"{r['model']}/{r['cell']}" for r in passing]
    else:
        verdict = "killed"
    v = {"prereg": "prereg/A4c.yaml", "threshold": THR,
         "cells": {f"{r['model']}/{r['cell']}": {"K": r["K"], "pass": r["pass"], "n_shared": r.get("n_shared")} for r in rows},
         "within_reach": WITHIN_REACH, "not_within_reach": [m for m in MODELS if m not in WITHIN_REACH],
         "verdict": verdict,
         "verdict_scope": ("killed applies only to the languages within reach, the whole text as one system, ciphers no "
                           "harder than the matched plants" if verdict == "killed" else
                           "passing cells await the prereg's confirmation step (dev split), not run here"),
         "confirmation_run": False, **prov}
    (HERE / "verdict.json").write_text(json.dumps(v, indent=1), encoding="utf-8", newline="")
    top = sorted([r for r in rows if r["K"] is not None], key=lambda r: -r["K"])
    print(json.dumps({"verdict": verdict, "complete": complete,
                      "K": {f"{r['model']}/{r['cell']}": round(r["K"], 3) for r in top},
                      "undefined": [f"{r['model']}/{r['cell']}" for r in rows if r.get("K") is None]}, indent=1))


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    cmd = sys.argv[1]
    if cmd == "run":
        launch(sys.argv[2])
    elif cmd == "power":
        power()
    elif cmd == "analyze":
        analyze()
    elif cmd == "count":
        check_hashes()
        for b in ("controls", "ms"):
            sp = specs(b)
            print(b, len(sp), Counter((s["kind"], s["cell"]) for s in sp))
        print(len(local_files()))
