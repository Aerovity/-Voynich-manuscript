"""A3 screening grid on Modal (prereg/A3.yaml): run and collect only (no screening rule, no ranking).

One Modal input = one (text, unit-stream file) with every cell that uses that file (15 or 30 cells).
Remote function: voynich.modal_jobs.a3_screen:screen_input (calls voynich.harness.cell.cell_job per cell).

Sub-commands
  dry                         local run of the remote function on one input, 1 cell, 1 restart
  smoke                       Modal run (<= 2 min) with 2 small inputs (2 cells, 1 restart each)
  price  --spi S              runner estimate for the remaining grid from S seconds per solve (8 restarts)
  run    --texts a,b,c --batch LABEL [--max-containers N] [--spi S]
                              one runner.run_map over the missing (text, file) inputs of those texts;
                              the first input is a 1-cell, 1-restart probe (the runner's 120 s smoke)
  collect                     ingest every experiments/A3/modal/A3-*/results.json into results/raw/,
                              write results/screen_fold0.jsonl, results/keys/<text>.jsonl, run_manifest.json
  status                      counts expected / done / truncated / missing, cost so far

Inputs whose cells are all in results/raw/ are skipped by `run`; truncated inputs are re-sent with only the
missing cells. Seeds: 408. No decoded text is printed anywhere.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import json
import math
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

A3 = ROOT / "experiments" / "A3"
RES = A3 / "results"
RAW = RES / "raw"
KEYS = RES / "keys"
TABLE = RES / "screen_fold0.jsonl"
MANIFEST = RES / "run_manifest.json"
LM_DIR = ROOT / "data" / "processed" / "lm_dense"
JOBS_DIR = ROOT / ".lab" / "modal_jobs"
FN = "voynich.modal_jobs.a3_screen:screen_input"
FOLD = 0
SEED = 408
TASK_CAP_USD = 22.0
JUSTIFICATION = ("A3 screening grid, prereg/A3.yaml, PI approval up to 25 USD logged in log.md 2026-12-02 03:59Z")
CORES, MEM_GIB = 1.0, 1.5
EXTRA_PIP = ("numba==0.68.1", "llvmlite==0.50.0")
DEADLINE_S, TIMEOUT_S = 3000, 3600
# --fold k (k > 0): stability re-run (prereg/A3.yaml) on the 20 schemes of results/stability_schemes.json,
# separate raw dir / table / keys / job ids / cost cap; fold-0 files are never touched.
JOB_PREFIX = "A3-screen-"
COST_CAP, COST_HARD = TASK_CAP_USD, 25.0
STAB_SCHEMES = RES / "stability_schemes.json"
STAB_JUSTIFICATION = "A3 stability re-run, prereg/A3.yaml, PI approval logged in log.md 2026-12-02 04:40Z"


def configure(fold: int) -> None:
    global FOLD, RAW, KEYS, TABLE, MANIFEST, JOB_PREFIX, COST_CAP, COST_HARD, JUSTIFICATION
    FOLD = int(fold)
    if FOLD == 0:
        return
    RAW = RES / f"raw_fold{FOLD}"
    KEYS = RES / f"keys_fold{FOLD}"
    TABLE = RES / f"screen_fold{FOLD}.jsonl"
    MANIFEST = RES / f"run_manifest_fold{FOLD}.json"
    JOB_PREFIX = f"A3-stab-f{FOLD}-"
    COST_CAP, COST_HARD = 4.5, 5.0
    JUSTIFICATION = STAB_JUSTIFICATION


_IDX_CACHE: dict = {}


def _load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def _dump(p: Path, obj, indent=None) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=indent), encoding="utf-8", newline="")
    tmp.replace(p)


def cells_by_scheme() -> dict[str, list[dict]]:
    cells = _load(A3 / "cells.json")["cells"]
    assert len(cells) == 1080
    if FOLD != 0:
        want = {x["a3_scheme"] for x in _load(STAB_SCHEMES)["schemes"]}
        assert len(want) == 20
        cells = [c for c in cells if c["a3_scheme"] in want]
        assert len(cells) == 300
    out = defaultdict(list)
    for c in cells:
        out[c["scheme_id"]].append(c)
    return out


def index_entries() -> dict[tuple[str, str], dict]:
    if FOLD not in _IDX_CACHE:
        idx = _load(A3 / "inputs_index.json")
        _IDX_CACHE[FOLD] = {(e["text"], e["scheme_id"]): e for e in idx["entries"] if e["fold"] == FOLD}
    return _IDX_CACHE[FOLD]


def all_texts() -> list[str]:
    return sorted({t for t, _ in index_entries()})


def ref_bits() -> dict[str, float]:
    return {m["file"]: m["heldout_bits_per_symbol"] for m in _load(A3 / "models.json")["models"]}


def raw_path(text: str, scheme_id: str) -> Path:
    return RAW / text / f"{scheme_id}.json"


def done_cells(text: str, scheme_id: str) -> set[str]:
    p = raw_path(text, scheme_id)
    return set(_load(p)["rows"]) if p.exists() else set()


def make_input(text: str, scheme_id: str, cells: list[dict], refs: dict, *, lm_dir: str = "/data",
               restarts=None, deadline=DEADLINE_S, probe=False) -> dict:
    e = index_entries()[(text, scheme_id)]
    data = (ROOT / e["path"]).read_bytes()
    out_cells = []
    for c in cells:
        cfg = dict(c["config"])
        if cfg["spaces"] == "fixed":
            if e["space_unit"] is None:
                raise ValueError(f"{text}/{scheme_id}: fixed spaces but no space unit")
            cfg["space_unit"] = int(e["space_unit"])
        out_cells.append({"cell_id": c["cell_id"], "lm_file": c["lm_file"], "ref_bits": refs[c["lm_file"]],
                          "config": cfg, "space_units": [] if e["space_unit"] is None else [int(e["space_unit"])]})
    return {"text": text, "scheme_id": scheme_id, "file_sha256": e["sha256"],
            "data_b64": base64.b64encode(data).decode("ascii"), "lm_dir": lm_dir, "cells": out_cells,
            "seeds": [SEED], "n_cells": 1080, "controls": False, "restarts": restarts,
            "deadline_s": deadline, "probe": probe}


def local_files() -> dict[str, str]:
    files = sorted({c["lm_file"] for cs in cells_by_scheme().values() for c in cs})
    return {str(LM_DIR / f): f"/data/{f}" for f in files}


def pending(texts: list[str]) -> list[tuple[str, str, list[dict]]]:
    cbs = cells_by_scheme()
    ents = index_entries()
    out = []
    for t in texts:
        for sid in sorted(cbs):
            if (t, sid) not in ents:
                raise SystemExit(f"no input file for {t} / {sid}")
            have = done_cells(t, sid)
            miss = [c for c in cbs[sid] if c["cell_id"] not in have]
            if miss:
                out.append((t, sid, miss))
    return out


# ----------------------------------------------------------------------------- ingest

def ingest_result(res: dict, job_id: str) -> str:
    if res is None or res.get("probe"):
        return "skip"
    p = raw_path(res["text"], res["scheme_id"])
    old = _load(p) if p.exists() else {"text": res["text"], "scheme_id": res["scheme_id"], "fold": res["fold"],
                                       "rows": {}, "keys": {}, "jobs": []}
    for r in res["rows"]:
        if r["cell_id"] not in old["rows"]:
            r = dict(r, job_id=job_id)
            old["rows"][r["cell_id"]] = r
            old["keys"][r["cell_id"]] = res["keys"][r["cell_id"]]
    old["jobs"] = sorted(set(old["jobs"]) | {job_id})
    old["truncated_events"] = old.get("truncated_events", 0) + int(bool(res.get("truncated")))
    old["data_hashes"] = res.get("data_hashes")
    old["input_file_sha256"] = res.get("input_file_sha256")
    _dump(p, old)
    return "truncated" if res.get("truncated") else "ok"


def ingest_all() -> dict:
    stats = defaultdict(int)
    for rp in sorted((A3 / "modal").glob(f"{JOB_PREFIX}*/results.json")):
        job_id = rp.parent.name
        marker = RAW / "_ingested" / f"{job_id}.done"
        if marker.exists():
            continue
        d = _load(rp)
        for o in d["outputs"]:
            if not o.get("ok"):
                stats["failed"] += 1
                continue
            stats[ingest_result(o["result"], job_id)] += 1
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), encoding="utf-8")
    return dict(stats)


# ----------------------------------------------------------------------------- cost

def task_jobs() -> list[dict]:
    out = []
    for p in sorted(JOBS_DIR.glob("A3-*.json")):
        j = _load(p)
        if j.get("hypothesis_id") == "A3" and (j["job_id"].startswith(JOB_PREFIX) or
                                                 (FOLD == 0 and j["job_id"].startswith("A3-smoke"))):
            out.append({k: j.get(k) for k in ("job_id", "status", "n_inputs", "est_usd", "est_usd_initial",
                                               "actual_usd", "actual_basis", "upper_bound_usd", "wall_clock_s",
                                               "containers_used", "modal_app_id", "error", "start", "end")})
    return out


def task_cost() -> float:
    tot = 0.0
    for j in task_jobs():
        tot += float(j["actual_usd"] if j["actual_usd"] is not None else (j["est_usd"] or 0.0))
    return tot


# ----------------------------------------------------------------------------- commands

def cmd_dry(_a) -> None:
    from voynich.modal_jobs.a3_screen import screen_input
    cbs = cells_by_scheme()
    sid = sorted(cbs)[0]
    arg = make_input("null_token_bag", sid, cbs[sid][:1], ref_bits(), lm_dir=str(LM_DIR), restarts=1)
    json.loads(json.dumps(arg))
    t = time.time()
    r = screen_input(arg)
    row = r["rows"][0]
    print(json.dumps({"text": r["text"], "cell": row["cell_id"], "n_cells_done": r["n_cells_done"],
                      "truncated": r["truncated"], "seconds_solve_1restart": row["seconds_solve"],
                      "seconds_total": r["seconds_total"], "wall": round(time.time() - t, 1),
                      "n_train_units": row["n_train_units"], "restart_agreement": row["restart_agreement"],
                      "arg_bytes": len(json.dumps(arg))}))


def cmd_smoke(_a) -> None:
    from voynich.modal_jobs import runner
    cbs = cells_by_scheme()
    refs = ref_bits()
    sids = sorted(cbs)
    inputs = [make_input("null_token_bag", sids[0], cbs[sids[0]][:2], refs, restarts=1, deadline=80),
              make_input("plant_homophonic_latin", sids[1], cbs[sids[1]][:2], refs, restarts=1, deadline=80)]
    res = runner.run_map("A3-smoke-002", "A3", FN, inputs, cores=CORES, mem_gib=MEM_GIB, timeout_s=150,
                         max_containers=2, est_seconds_per_input=90, smoke_inputs=2, local_files=local_files(),
                         extra_pip=EXTRA_PIP,
                         meta={"seed": SEED, "purpose": "A3 smoke, 1 restart, 2 cells per input"},
                         allow_failures=True)
    for r in res:
        if r is None:
            print("FAILED input")
            continue
        print(json.dumps({"text": r["text"], "n_done": r["n_cells_done"], "truncated": r["truncated"],
                          "seconds_total": r["seconds_total"],
                          "solve_s": [x["seconds_solve"] for x in r["rows"]],
                          "n_train_units": [x["n_train_units"] for x in r["rows"]]}))


def _plan_cost(n_inputs: int, cells_per_input: float, spi: float, max_containers: int) -> dict:
    from voynich.modal_jobs import budget
    s_in = cells_per_input * spi + 20
    planned = min(max_containers, n_inputs)
    secs = budget.job_seconds_per_container(n_inputs, planned, s_in, 5)
    return {"n_inputs": n_inputs, "est_seconds_per_input": round(s_in, 1), "containers": planned,
            "est_usd": round(budget.estimate(None, CORES, MEM_GIB, secs, planned), 3),
            "cpu_hours": round(n_inputs * s_in / 3600, 1)}


def cmd_price(a) -> None:
    pend = pending(all_texts())
    n_cells = sum(len(m) for _, _, m in pend)
    print(json.dumps({"pending_solves": n_cells, **_plan_cost(len(pend), n_cells / max(len(pend), 1), a.spi,
                                                              a.max_containers)}))


def cmd_run(a) -> None:
    from voynich.modal_jobs import runner
    spent = task_cost()
    if spent > COST_CAP:
        raise SystemExit(f"task cost so far {spent:.2f} USD > {COST_CAP}: no new batch")
    texts = [t.strip() for t in a.texts.split(",") if t.strip()]
    known = set(all_texts())
    bad = [t for t in texts if t not in known]
    if bad:
        raise SystemExit(f"unknown texts {bad}")
    ingest_all()
    pend = pending(texts)
    if not pend:
        print("nothing pending for", texts)
        return
    refs = ref_bits()
    # biggest inputs first so stragglers start early
    pend.sort(key=lambda x: -len(x[2]) * index_entries()[(x[0], x[1])]["n_train_units"])
    inputs = [make_input(t, s, m, refs) for t, s, m in pend]
    probe = make_input(pend[0][0], pend[0][1], pend[0][2][:1], refs, restarts=1, deadline=60, probe=True)
    n_cells = sum(len(m) for _, _, m in pend)
    plan = _plan_cost(len(inputs) + 1, n_cells / len(inputs), a.spi, a.max_containers)
    job_id = f"{JOB_PREFIX}{a.batch}"
    print(json.dumps({"job_id": job_id, "texts": texts, "solves": n_cells, **plan,
                      "task_cost_before": round(spent, 4)}), flush=True)
    if spent + plan["est_usd"] > COST_HARD:
        raise SystemExit(f"planned batch would take the task above {COST_HARD} USD: not launched")
    res = runner.run_map(job_id, "A3", FN, [probe] + inputs, cores=CORES, mem_gib=MEM_GIB, timeout_s=TIMEOUT_S,
                         max_containers=min(a.max_containers, len(inputs) + 1),
                         est_seconds_per_input=plan["est_seconds_per_input"],
                         approved_by="PI", justification=JUSTIFICATION, smoke_inputs=1, extra_pip=EXTRA_PIP,
                         local_files=local_files(), allow_failures=True,
                         meta={"seed": SEED, "fold": FOLD, "texts": texts, "prereg": "prereg/A3.yaml",
                               "restarts": 8, "controls": False})
    print(json.dumps({"job_id": job_id, "returned": len(res), "none": sum(r is None for r in res)}), flush=True)
    print(json.dumps(ingest_all()), flush=True)


def _git_head() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:
        return None


def cmd_collect(_a) -> None:
    st = ingest_all()
    cbs = cells_by_scheme()
    cell_of = {c["cell_id"]: c for cs in cbs.values() for c in cs}
    texts = all_texts()
    n_rows = n_trunc_files = 0
    secs = []
    hashes = None
    TABLE.parent.mkdir(parents=True, exist_ok=True)
    KEYS.mkdir(parents=True, exist_ok=True)
    with open(TABLE.with_suffix(".tmp"), "w", encoding="utf-8", newline="") as ft:
        for t in texts:
            keys_out = []
            for sid in sorted(cbs):
                p = raw_path(t, sid)
                if not p.exists():
                    continue
                d = _load(p)
                hashes = hashes or d.get("data_hashes")
                n_trunc_files += int(d.get("truncated_events", 0) > 0)
                for cid in sorted(d["rows"]):
                    r, c = d["rows"][cid], cell_of[cid]
                    row = {"text": t, "cell_id": cid, "a3_scheme": c["a3_scheme"], "model": c["model"],
                           "group": c["group"], "eligible": c["eligible"], "spacing": c["spacing"],
                           "scheme_id": sid, "n_units": r["n_units"], "n_train_units": r["n_train_units"],
                           "n_heldout_units": r["n_heldout_units"], "n_heldout_unk": r["n_heldout_unk"],
                           "J": r["J"], "J_uni": r["J_uni"], "J_ngram": r["J_ngram"], "gain": r["gain"],
                           "gain_ci95": r["gain_ci95"], "gap_to_ngram": r["gap_to_ngram"],
                           "nativeness": r["nativeness"], "key_bits": r["key_bits"],
                           "restart_agreement": r["restart_agreement"], "n_restarts": r["n_restarts"],
                           "solver_objective_fit": r["solver_objective_fit"], "seconds": r["seconds"],
                           "seconds_solve": r["seconds_solve"], "seed": r["seed"], "fold": FOLD,
                           "job_id": r.get("job_id"), "key_ref": f"keys/{t}.jsonl#{cid}"}
                    ft.write(json.dumps(row) + "\n")
                    keys_out.append({"cell_id": cid, "key": d["keys"][cid]})
                    n_rows += 1
                    secs.append(r["seconds_solve"])
            if keys_out:
                with open(KEYS / f"{t}.jsonl", "w", encoding="utf-8", newline="") as fk:
                    for k in keys_out:
                        fk.write(json.dumps(k) + "\n")
    TABLE.with_suffix(".tmp").replace(TABLE)
    jobs = task_jobs()
    failed = sum(int(j["status"] == "failed") for j in jobs if j["job_id"].startswith(JOB_PREFIX))
    n_cells_grid = sum(len(v) for v in cbs.values())
    man = {"prereg": "prereg/A3.yaml", "fold": FOLD, "seed": SEED, "restarts": 8, "controls": False,
           "git_commit": _git_head(), "data_hashes": hashes,
           "inputs_index": "experiments/A3/inputs_index.json", "cells": "experiments/A3/cells.json",
           "expected_solves": n_cells_grid * len(texts), "expected_texts": len(texts), "done_solves": n_rows,
           "missing_solves": n_cells_grid * len(texts) - n_rows, "texts": texts, "input_files_with_truncation": n_trunc_files,
           "failed_inputs_last_ingest": st.get("failed", 0), "jobs_failed_status": failed,
           "mean_seconds_per_solve": (sum(secs) / len(secs)) if secs else None,
           "jobs": jobs, "task_cost_usd": round(task_cost(), 4),
           "collected": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    _dump(MANIFEST, man, indent=1)
    print(json.dumps({k: v for k, v in man.items() if k != "jobs"}))


def cmd_status(_a) -> None:
    texts = all_texts()
    per = {}
    for t in texts:
        n = sum(len(_load(p)["rows"]) for p in (RAW / t).glob("*.json")) if (RAW / t).exists() else 0
        per[t] = n
    print(json.dumps({"done_by_text": per, "done": sum(per.values()), "expected": sum(len(v) for v in cells_by_scheme().values()) * len(texts),
                      "task_cost_usd": round(task_cost(), 4),
                      "jobs": [(j["job_id"], j["status"], j["actual_usd"], j["est_usd"]) for j in task_jobs()]}))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fold", type=int, default=0, help="0 = grid; 1-4 = stability re-run (20 schemes)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("dry")
    sub.add_parser("smoke")
    p = sub.add_parser("price")
    p.add_argument("--spi", type=float, required=True)
    p.add_argument("--max-containers", type=int, default=100)
    r = sub.add_parser("run")
    r.add_argument("--texts", required=True)
    r.add_argument("--batch", required=True)
    r.add_argument("--spi", type=float, required=True, help="seconds per 8-restart solve (measured)")
    r.add_argument("--max-containers", type=int, default=100)
    sub.add_parser("collect")
    sub.add_parser("status")
    a = ap.parse_args()
    configure(a.fold)
    {"dry": cmd_dry, "smoke": cmd_smoke, "price": cmd_price, "run": cmd_run, "collect": cmd_collect,
     "status": cmd_status}[a.cmd](a)


if __name__ == "__main__":
    main()
