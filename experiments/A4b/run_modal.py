"""A4b screening on Modal (prereg/A4b.yaml, 66f89b8): run and collect. Rule applied by apply_rule.py.

One Modal input = one (text, model, fold, solver seed) run of voynich.solvers.robust:run_one with the
pre-registered robust settings. Texts, paragraph/line-edge preprocessing, run list and plant truth are
reused unchanged from experiments/A4/run_modal.py (imported, not edited). New here: seg_pages for the
Currier scopes and scope-size plants, 2 seeds, the robust config, the code-hash check.

Sub-commands: smoke / run --batch controls|manuscript / collect / status. No decoded text anywhere.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
_spec = importlib.util.spec_from_file_location("a4run", ROOT / "experiments" / "A4" / "run_modal.py")
a4 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(a4)

A4B = ROOT / "experiments" / "A4b"
RES = A4B / "results"
RUNS = RES / "runs"
TABLE = RES / "table.jsonl"
JOBS_DIR = ROOT / ".lab" / "modal_jobs"
FN = "voynich.solvers.robust:run_one"
SEEDS = (408, 409)
ROBUST = {"init": "classes", "n_classes": 30, "starts": 3, "final_top": 1, "class_restarts": 2, "class_ils_iters": 30,
          "class_time_s": 40, "class_solve_restarts": 8, "class_solve_ipu": 3000, "polish_t0": 0.3,
          "polish_iters_per_unit": 600}
HASHES = {"src/voynich/solvers/robust.py": "1eb7388d3923b5197731bce83e86718ab769ed9e78be96f7c982c0fe57fdd0f4",
          "src/voynich/solvers/classes.py": "44447f552f1041237eff125d93b25a3c21fb1d8fcda82f460850114672927a4c"}
STOP_USD, CAP_USD = 4.5, 5.0
JUSTIFICATION = "A4b, prereg/A4b.yaml, PI approval logged in log.md 2026-12-02 04:51Z"
CORES, MEM_GIB, MAX_CONTAINERS = 1.0, 2.0, 50
DEADLINE_S, TIMEOUT_S = 780.0, 900   # robust time_limit_s; container timeout 15 min


def check_hashes() -> dict:
    got = {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in HASHES}
    bad = {f: h for f, h in got.items() if h != HASHES[f]}
    if bad:
        raise SystemExit(f"CODE HASH MISMATCH, stop: {bad}")
    return got


def run_specs(batch: str) -> list[dict]:
    return a4.run_specs(batch)


def run_id(spec, seed):
    return f"{spec['spec_id']}__s{seed}"


def seg_pages_for(spec: dict):
    """None for scope 'all'. Currier scope / scope-size plant: every preprocessed page of the full text
    (all fit pages, same edges; or the whole plant) whose folio is not in this run's dev fold."""
    if spec["scope"] == "all":
        return None
    from voynich.harness.cell import inner_split
    pages = a4.text_pages(spec["text"])
    _, dv = inner_split(pages, seed=408, fold=spec["fold"], k=5)
    dvf = {p.folio for p in dv}
    full_text = f"ms__all__{spec['edges']}" if spec["text"].startswith("ms__") else spec["text"].partition("__first")[0]
    return [p for p in a4.text_pages(full_text) if p.folio not in dvf]


def make_input(spec, seed, *, deadline=DEADLINE_S, robust=None, probe=False, max_pages=None) -> dict:
    from voynich.data import pages_to_json
    from voynich.modal_jobs.a4_twopart import encode_blob
    arg = a4.make_input(spec, seed, deadline=deadline, probe=probe, max_pages=max_pages)
    arg["run_id"] = ("PROBE__" if probe else "") + run_id(spec, seed)
    arg["robust"] = dict(robust or ROBUST, time_limit_s=deadline)
    seg = seg_pages_for(spec)
    if seg is not None:
        pj = pages_to_json(seg)
        arg["seg_pages_b64"] = encode_blob(json.loads(pj))
        arg["tag"]["seg_pages"] = len(seg)
        arg["tag"]["seg_pages_sha256"] = hashlib.sha256(pj).hexdigest()
    return arg


def pending(batch):
    return [(s, sd) for s in run_specs(batch) for sd in SEEDS if not (RUNS / f"{run_id(s, sd)}.json").exists()]


def task_jobs():
    out = []
    for p in sorted(JOBS_DIR.glob("A4b-*.json")):
        j = a4._load(p)
        if j.get("hypothesis_id") == "A4b":
            out.append({k: j.get(k) for k in ("job_id", "status", "n_inputs", "est_usd", "actual_usd", "wall_clock_s", "error")})
    return out


def task_cost():
    return sum(float(j["actual_usd"] if j["actual_usd"] is not None else (j["est_usd"] or 0.0)) for j in task_jobs())


def prov():
    from voynich.data import data_hashes
    return {"git_commit": a4.git_head(), "data_hashes": data_hashes(), "split_seed": 408, "seeds": list(SEEDS),
            "code_sha256": check_hashes(), "robust": ROBUST}


def ingest(res, job_id, p) -> str:
    if res is None:
        return "failed"
    if str(res.get("run_id", "")).startswith("PROBE__"):
        return "probe"
    res.update({"job_id": job_id, **p})
    a4._dump(RUNS / f"{res['run_id']}.json", res)
    return "ok"


def cmd_smoke(_a):
    from voynich.modal_jobs import runner
    check_hashes()
    s = next(x for x in run_specs("controls") if x["group"] == "null" and x["model"] == "latin")
    small = dict(ROBUST, starts=1, class_restarts=1, class_ils_iters=5, class_time_s=10, class_solve_restarts=1,
                 polish_iters_per_unit=50)
    inputs = [make_input(s, 408, deadline=90, robust=small, probe=True, max_pages=30)]
    res = runner.run_map("A4b-smoke-001", "A4b", FN, inputs, cores=CORES, mem_gib=MEM_GIB, timeout_s=150,
                         max_containers=1, est_seconds_per_input=90, smoke_inputs=1, local_files=a4.local_files(),
                         extra_pip=a4.EXTRA_PIP, meta={"seed": 408, "purpose": "A4b smoke, 1 null, small robust cfg"},
                         allow_failures=True)
    for r in res:
        print("FAILED" if r is None else json.dumps({k: r.get(k) for k in ("run_id", "seconds_wall", "seconds_solve", "n_units")}))


def cmd_run(a):
    from voynich.modal_jobs import runner
    check_hashes()
    spent = task_cost()
    if spent >= STOP_USD:
        raise SystemExit(f"task cost {spent:.2f} >= {STOP_USD}: no new batch")
    if a.batch == "manuscript":
        pw = RES / "power.json"
        if not pw.exists() or not a4._load(pw)["full_scope_power"]:
            raise SystemExit("full-scope power not established: manuscript batch not allowed")
    pend = pending(a.batch)
    if not pend:
        print("nothing pending"); return
    s0 = next((x for x in pend if x[0]["scope"] == "all"), pend[0])
    small = dict(ROBUST, starts=1, class_restarts=1, class_ils_iters=5, class_time_s=10, class_solve_restarts=1,
                 polish_iters_per_unit=50)
    probe = make_input(s0[0], s0[1], deadline=60, robust=small, probe=True, max_pages=30)
    inputs = [make_input(s, sd) for s, sd in pend]
    plan = a4.plan_cost(len(inputs) + 1, a.spi, MAX_CONTAINERS)
    job_id = f"A4b-{a.batch}-{a.tag}"
    print(json.dumps({"job_id": job_id, **plan, "task_cost_before": round(spent, 4)}), flush=True)
    if spent + plan["est_usd"] > CAP_USD:
        raise SystemExit("planned batch would exceed 5 USD: not launched")
    p = prov()
    res = runner.run_map(job_id, "A4b", FN, [probe] + inputs, cores=CORES, mem_gib=MEM_GIB, timeout_s=TIMEOUT_S,
                         max_containers=min(MAX_CONTAINERS, len(inputs) + 1), est_seconds_per_input=plan["est_seconds_per_input"],
                         approved_by="PI", justification=JUSTIFICATION, smoke_inputs=1, extra_pip=a4.EXTRA_PIP,
                         local_files=a4.local_files(), allow_failures=True,
                         meta={"seed": 408, "seeds": list(SEEDS), "batch": a.batch, "prereg": "prereg/A4b.yaml",
                               "robust": ROBUST, "git_commit": p["git_commit"]})
    st = defaultdict(int)
    for r in res:
        st[ingest(r, job_id, p)] += 1
    print(json.dumps({"job_id": job_id, **st}), flush=True)


def cmd_collect(_a):
    code = check_hashes()
    rows = []
    for b in ("controls", "manuscript"):
        for s in run_specs(b):
            have = [a4._load(RUNS / f"{run_id(s, sd)}.json") for sd in SEEDS if (RUNS / f"{run_id(s, sd)}.json").exists()]
            if len(have) < len(SEEDS):
                continue
            best = max(have, key=lambda r: r["solver_objective_fit"])  # training objective, higher = better
            row = {k: s[k] for k in ("group", "text", "model", "cell", "scope", "edges", "fold")}
            row.update({"chosen_seed": best["solver_seed"], "chosen_run": best["run_id"], "D": best["gap_to_ngram"],
                        "D_ci95": best["gap_to_ngram_ci95"], "nativeness": best["nativeness"], "gain": best["gain"],
                        "gain_ci95": best["gain_ci95"], "J": best["J"], "J_ngram": best["J_ngram"],
                        "key_bits": best["key_bits"], "n_units": best["n_units"], "n_train_units": best["n_train_units"],
                        "n_heldout_units": best["n_heldout_units"], "n_heldout_unk": best["n_heldout_unk"],
                        "seg_fit": best.get("seg_fit"), "text_acc_dev": best.get("text_acc_dev"),
                        "runs": [{"seed": r["solver_seed"], "objective_fit": r["solver_objective_fit"], "D": r["gap_to_ngram"],
                                  "D_ci95": r["gap_to_ngram_ci95"], "nativeness": r["nativeness"],
                                  "text_acc_dev": r.get("text_acc_dev"), "seconds_wall": r.get("seconds_wall")} for r in have],
                        "pages_sha256": best.get("pages_sha256"), "git_commit": best.get("git_commit"),
                        "data_hashes": best.get("data_hashes"), "code_sha256": best.get("code_sha256"), "split_seed": 408})
            rows.append(row)
    RES.mkdir(parents=True, exist_ok=True)
    with open(TABLE, "w", encoding="utf-8", newline="") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    a4._dump(RES / "run_manifest.json", {"prereg": "prereg/A4b.yaml", "git_commit": a4.git_head(), "code_sha256": code,
                                         "robust": ROBUST, "rows": len(rows), "jobs": task_jobs(),
                                         "task_cost_usd": round(task_cost(), 4),
                                         "keys_note": "robust.run_one returns no key map; keys/ not produced",
                                         "collected": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, indent=1)
    print(json.dumps({"rows": len(rows), "by_group": {g: sum(r["group"] == g for r in rows) for g in sorted({r["group"] for r in rows})}}))


def cmd_status(_a):
    print(json.dumps({b: {"expected": len(run_specs(b)) * len(SEEDS), "pending": len(pending(b))} for b in ("controls", "manuscript")}
                     | {"task_cost_usd": round(task_cost(), 4), "jobs": task_jobs()}))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("smoke")
    r = sub.add_parser("run")
    r.add_argument("--batch", required=True, choices=["controls", "manuscript"])
    r.add_argument("--spi", type=float, default=90)
    r.add_argument("--tag", default="b01")
    sub.add_parser("collect")
    sub.add_parser("status")
    a = ap.parse_args()
    {"smoke": cmd_smoke, "run": cmd_run, "collect": cmd_collect, "status": cmd_status}[a.cmd](a)


if __name__ == "__main__":
    main()
