"""P-hard: run the A5 and A4b pipelines UNCHANGED on the P-hard plants (planted ciphers only).

The A5 driver (experiments/A5/a5.py) and the A4b driver (experiments/A4b/run_modal.py, which imports
experiments/A4/run_modal.py) are imported, not edited. Only three things are redirected:
  - a5.CACHE / a5.RUNS -> experiments/P-hard/cache, runs/a5 (so nothing is written into experiments/A5)
  - voynich.solvers.twopart.naibbe_truth and a4.truth_for -> build.truth_dict (noise-aware truth; used for
    purity / accuracy scoring only, never seen by the solvers)
  - the run list (P-hard plants; A5: untied_keep, folds 0/1, K in {15,20,23,26,30}; A4b: true-language model,
    folds 0/1, seeds 408/409, ROBUST settings, deadline 780 s)
Commands: prep | smoke | run a5|a4b|both | collect
"""
from __future__ import annotations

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
from build import truth_dict  # noqa: E402
from plantlist import PLANTLIST  # noqa: E402

PLANTS = ROOT / "data" / "processed" / "plants"
RUN_A5, RUN_A4B = HERE / "runs" / "a5", HERE / "runs" / "a4b"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


a5 = _load("a5_driver", ROOT / "experiments" / "A5" / "a5.py")
a4b = _load("a4b_driver", ROOT / "experiments" / "A4b" / "run_modal.py")
a5.CACHE, a5.RUNS = HERE / "cache", RUN_A5
_TRUTH = {}


def my_truth(key: dict) -> dict:
    if key["name"] not in _TRUTH:
        _TRUTH[key["name"]] = truth_dict(key) if key.get("family") == "naibbe_hard" else _orig_nt(key)
    return _TRUTH[key["name"]]


from voynich.solvers import twopart as _tp  # noqa: E402
_orig_nt = _tp.naibbe_truth
_tp.naibbe_truth = my_truth


def a4_truth_for(text: str):
    base = text.partition("__")[0]
    return my_truth(json.loads((PLANTS / f"{base}.key.json").read_text(encoding="utf-8")))


a4b.a4.truth_for = a4_truth_for
NAMES = [n for n, _, _ in PLANTLIST]
LANG = {n: l for n, l, _ in PLANTLIST}


def a5_specs():
    S = []
    for t in NAMES:
        for f in (0, 1):
            S.append({"group": "phard", "text": t, "cell": "untied_keep", "fold": f, "pid": f"{t}__untied_keep__f{f}"})
    return S


def a4b_specs():
    S = []
    for t in NAMES:
        for f in (0, 1):
            s = {"group": "phard", "text": t, "model": LANG[t], "fold": f, "scope": "all", "edges": "keep"}
            s["cell"] = f"{s['model']}|all|keep"
            s["spec_id"] = f"{t}__{s['model']}__f{f}"
            S.append(s)
    return S


def prep():
    a5.CACHE.mkdir(exist_ok=True)
    for s in a5_specs():
        cp = a5.CACHE / f"{s['pid']}.json"
        if cp.exists():
            continue
        t = time.time()
        P = a5.build(s)
        cp.write_text(json.dumps(P), encoding="utf-8")
        print(s["pid"], P["V"], P["n_train_units"], round(P["bits_unit_ngram2"], 3), round(P["bits_unit_ngram3"], 3),
              "truth units", len(P.get("unit_truth", {})), round(time.time() - t, 1), "s", flush=True)


def a5_inputs(smoke=False):
    done = {p.stem for p in RUN_A5.glob("*.json")}
    if smoke:
        x = a5.make_input(a5_specs()[0]["pid"], 20, time_limit=60, restarts=1)
        x["run_id"] += "__SMOKE"
        return [x]
    return [a5.make_input(s["pid"], K) for s in a5_specs() for K in a5.KS if f"{s['pid']}__K{K}" not in done]


def a4b_inputs(smoke=False):
    if smoke:
        small = dict(a4b.ROBUST, starts=1, class_restarts=1, class_ils_iters=5, class_time_s=10, class_solve_restarts=1,
                     polish_iters_per_unit=50)
        return [a4b.make_input(a4b_specs()[-1], 408, deadline=60, robust=small, probe=True, max_pages=30)]
    return [a4b.make_input(s, sd) for s in a4b_specs() for sd in a4b.SEEDS
            if not (RUN_A4B / f"{a4b.run_id(s, sd)}.json").exists()]


def launch(which, smoke):
    from voynich.modal_jobs import runner
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    a5.check_classes_sha()
    a4b.check_hashes()
    RUN_A5.mkdir(parents=True, exist_ok=True)
    RUN_A4B.mkdir(parents=True, exist_ok=True)
    tag = time.strftime("%H%M%S")
    if which in ("a5", "both"):
        inp = a5_inputs(smoke)
        print("A5 inputs", len(inp), flush=True)
        if inp:
            res = runner.run_map(f"P-hard-a5-{'smoke-' if smoke else ''}{tag}", "P-hard", a5.FN, inp, cores=1.0, mem_gib=2.0,
                                 timeout_s=300 if smoke else 1200, max_containers=min(40, len(inp)),
                                 est_seconds_per_input=90 if smoke else 240, smoke_inputs=1,
                                 extra_pip=("numba==0.68.1", "llvmlite==0.50.0"), allow_failures=True,
                                 meta={"seed": 408, "task": "P-hard", "pipeline": "A5 unchanged"})
            st = Counter()
            for r in res:
                if r is None:
                    st["failed"] += 1
                    continue
                if smoke:
                    print(json.dumps({k: r.get(k) for k in ("run_id", "bits_o2", "seconds_wall", "purity")}))
                    st["smoke"] += 1
                    continue
                r.update({"git_commit": a5.git_head(), "seed": 408, "classes_sha256": a5.CLASSES_SHA})
                with open(RUN_A5 / f"{r['run_id']}.json", "w", encoding="utf-8", newline="") as f:
                    json.dump(r, f)
                st["ok"] += 1
            print("A5", dict(st), flush=True)
    if which in ("a4b", "both"):
        inp = a4b_inputs(smoke)
        print("A4b inputs", len(inp), flush=True)
        if inp:
            p = a4b.prov()
            res = runner.run_map(f"P-hard-a4b-{'smoke-' if smoke else ''}{tag}", "P-hard", a4b.FN, inp, cores=1.0,
                                 mem_gib=2.0, timeout_s=150 if smoke else a4b.TIMEOUT_S, max_containers=min(40, len(inp)),
                                 est_seconds_per_input=90 if smoke else 800, smoke_inputs=1,
                                 local_files=a4b.a4.local_files(), extra_pip=a4b.a4.EXTRA_PIP, allow_failures=True,
                                 meta={"seed": 408, "task": "P-hard", "pipeline": "A4b unchanged", "robust": a4b.ROBUST})
            st = Counter()
            for r in res:
                if r is None:
                    st["failed"] += 1
                    continue
                if smoke:
                    print(json.dumps({k: r.get(k) for k in ("run_id", "seconds_wall", "n_units", "text_acc_dev")}))
                    st["smoke"] += 1
                    continue
                r.update({k: p[k] for k in ("git_commit", "data_hashes", "code_sha256")})
                with open(RUN_A4B / f"{r['run_id']}.json", "w", encoding="utf-8", newline="") as f:
                    json.dump(r, f)
                st["ok"] += 1
            print("A4b", dict(st), flush=True)


def collect():
    rows = {}
    for s in a5_specs():
        curve = []
        for K in a5.KS:
            p = RUN_A5 / f"{s['pid']}__K{K}.json"
            if p.exists():
                curve.append(json.loads(p.read_text(encoding="utf-8")))
        cp = a5.CACHE / f"{s['pid']}.json"
        if not curve or not cp.exists():
            continue
        P = json.loads(cp.read_text(encoding="utf-8"))
        ng = min(P["bits_unit_ngram2"], P["bits_unit_ngram3"])
        b = min(curve, key=lambda c: c["bits_o2"])
        rows.setdefault(s["text"], {})[f"a5_f{s['fold']}"] = {
            "D_cls": b["bits_o2"] - ng, "best_K": b["K"], "purity": b.get("purity"), "inverse_purity": b.get("inverse_purity"),
            "n_K": len(curve), "pass": (b["bits_o2"] - ng) < -0.70}
    for s in a4b_specs():
        have = [json.loads((RUN_A4B / f"{a4b.run_id(s, sd)}.json").read_text(encoding="utf-8")) for sd in a4b.SEEDS
                if (RUN_A4B / f"{a4b.run_id(s, sd)}.json").exists()]
        if not have:
            continue
        best = max(have, key=lambda r: r["solver_objective_fit"])
        hi = best["gap_to_ngram_ci95"][1]
        rows.setdefault(s["text"], {})[f"a4b_f{s['fold']}"] = {
            "D": best["gap_to_ngram"], "D_ci95": best["gap_to_ngram_ci95"], "nativeness": best["nativeness"],
            "text_acc_dev": best.get("text_acc_dev"), "chosen_seed": best["solver_seed"], "n_seeds": len(have),
            "pass": hi < -0.15 and best["nativeness"] <= 1.15,
            "runs": [{"seed": r["solver_seed"], "obj": r["solver_objective_fit"], "D": r["gap_to_ngram"],
                      "acc": r.get("text_acc_dev")} for r in have]}
    with open(HERE / "collected.json", "w", encoding="utf-8", newline="") as f:
        json.dump(rows, f, indent=1)
    print(json.dumps({k: {kk: (vv.get("D_cls"), vv.get("D"), vv.get("pass")) for kk, vv in v.items()} for k, v in rows.items()}, indent=0))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "prep":
        prep()
    elif cmd == "smoke":
        launch(sys.argv[2] if len(sys.argv) > 2 else "both", True)
    elif cmd == "run":
        launch(sys.argv[2], False)
    elif cmd == "collect":
        collect()
