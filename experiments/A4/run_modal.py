"""A4 screening on Modal (prereg/A4.yaml): run and collect. The screening rule is applied by apply_rule.py.

One Modal input = one (text, model, fold, solver seed) run of 8 restarts.
Remote function: voynich.modal_jobs.a4_twopart:run_one (repeats twopart.run_pipeline with split seed 408 fixed).

Sub-commands
  dry                       local run of run_one on null_token_bag, 1 restart, + equivalence check vs run_pipeline
  smoke                     Modal run (<= 2 min) with 2 probe inputs (1 restart)
  price --spi S             runner estimate for both batches from S seconds per 8-restart run
  run --batch controls|manuscript --spi S [--max-containers 50]
  collect                   results/runs/*.json -> results/table.jsonl (+ keys/), run_manifest.json
  status                    expected / done per batch, task cost
No decoded manuscript text is produced or printed anywhere.
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

A4 = ROOT / "experiments" / "A4"
RES = A4 / "results"
RUNS = RES / "runs"
KEYS = RES / "keys"
TABLE = RES / "table.jsonl"
LM_DIR = ROOT / "data" / "processed" / "lm_dense"
PLANTS = ROOT / "data" / "processed" / "plants"
NULLS = ROOT / "data" / "processed" / "nulls"
JOBS_DIR = ROOT / ".lab" / "modal_jobs"
FN = "voynich.modal_jobs.a4_twopart:run_one"
SEEDS = (408, 409, 410, 411)
TASK_STOP_USD = 9.0
TASK_CAP_USD = 10.0
JUSTIFICATION = "A4 screening, prereg/A4.yaml (79d42be), PI approval up to 10 USD logged in log.md 2026-12-02 04:09Z"
CORES, MEM_GIB = 1.0, 2.0
EXTRA_PIP = ("numba==0.68.1", "llvmlite==0.50.0")
MAX_CONTAINERS = 50

LANGS = ["latin", "italian", "occitan", "old_french", "german", "hebrew", "arabic", "greek"]
NOVOWEL = ["latin", "italian", "occitan", "old_french", "german"]
MODELS = {**{l: f"{l}.nospace.o3.npz" for l in LANGS}, **{f"{l}_nv": f"{l}.nospace-novowel.o3.npz" for l in NOVOWEL}}
PLANT_FULL = ["plant_naibbe_latin", "plant_naibbe_latin_s409", "plant_naibbe_italian", "plant_naibbe_italian_s409"]
NULL_TEXTS = ["null_line_shuffle", "null_line_shuffle_r1", "null_glyph_markov", "null_glyph_markov_r1", "null_token_bag"]


def _load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def _dump(p: Path, obj, indent=None) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=indent), encoding="utf-8", newline="")
    tmp.replace(p)


# ----------------------------------------------------------------------------- texts (pure page filtering)

def paragraph_only(pages, edges: str = "keep"):
    """Paragraph loci only (voynich.data locus kind "paragraph", as A3 "kinds:paragraph"); edges="drop"
    removes the first and last token of every locus (loci with < 3 tokens dropped). Pages left without
    loci are dropped."""
    from voynich.data import _locus_kind
    out = []
    for p in pages:
        loci = []
        for l in p.loci:
            if _locus_kind(l.locus_type) != "paragraph":
                continue
            toks = tuple(l.tokens)
            if edges == "drop":
                if len(toks) < 3:
                    continue
                toks = toks[1:-1]
                l = dataclasses.replace(l, tokens=toks, seps=tuple(l.seps[1:len(toks) + 1]) if l.seps else l.seps)
            if toks:
                loci.append(l)
        if loci:
            out.append(dataclasses.replace(p, loci=tuple(loci)))
    return out


def scope_pages(pages, scope: str):
    return pages if scope == "all" else [p for p in pages if p.currier == scope]


_TEXT_CACHE: dict = {}


def text_pages(text: str):
    """text ids: ms__<all|A|B>__<keep|drop>; plant/null names; <plant>__first<N> (scope-size plants)."""
    if text in _TEXT_CACHE:
        return _TEXT_CACHE[text]
    from voynich.data import load_pages, pages_from_json
    if text.startswith("ms__"):
        _, scope, edges = text.split("__")
        pages = paragraph_only(scope_pages(load_pages("fit"), scope), edges)
    else:
        allloci = text.endswith("__allloci")  # diag batch only (NOT prereg): A4-dev preprocessing, all loci
        base, _, cut = text.removesuffix("__allloci").partition("__first")
        d = NULLS if base.startswith("null_") else PLANTS
        pages = pages_from_json((d / f"{base}.pages.json").read_bytes())
        pages = pages if allloci else paragraph_only(pages)
        if cut:
            pages = pages[: int(cut)]
    _TEXT_CACHE[text] = pages
    return pages


def scope_sizes() -> dict:
    from voynich.data import load_pages
    fit = load_pages("fit")
    return {s: len(paragraph_only(scope_pages(fit, s))) for s in ("A", "B")}


def truth_for(text: str):
    base = text.removesuffix("__allloci").partition("__first")[0]
    if "naibbe" not in base:
        return None
    from voynich.solvers.twopart import naibbe_truth
    return naibbe_truth(_load(PLANTS / f"{base}.key.json"))


# ----------------------------------------------------------------------------- run list

def run_specs(batch: str) -> list[dict]:
    """One spec per (text, model, fold); each is run with the 4 solver seeds."""
    specs = []
    if batch == "controls":
        for t in PLANT_FULL:
            lang = "latin" if "latin" in t else "italian"
            for f in (0, 1):
                specs.append({"group": "plant_full", "text": t, "model": lang, "fold": f, "scope": "all", "edges": "keep"})
        n = scope_sizes()
        for t in ("plant_naibbe_latin", "plant_naibbe_italian"):
            lang = "latin" if "latin" in t else "italian"
            for s in ("A", "B"):
                for f in (0, 1):
                    specs.append({"group": f"plant_scope_{s}", "text": f"{t}__first{n[s]}", "model": lang, "fold": f,
                                  "scope": s, "edges": "keep"})
        for t in PLANT_FULL:
            other = "italian" if "latin" in t else "latin"
            for m in ("german", other):
                specs.append({"group": "wrong_language", "text": t, "model": m, "fold": 0, "scope": "all", "edges": "keep"})
        for t in NULL_TEXTS:
            for m in MODELS:
                specs.append({"group": "null", "text": t, "model": m, "fold": 0, "scope": "all", "edges": "keep"})
    elif batch == "diag":  # NOT pre-registered: full plants on ALL loci (A4-dev preprocessing), diagnostic only
        for t in PLANT_FULL:
            lang = "latin" if "latin" in t else "italian"
            for f in (0, 1):
                specs.append({"group": "diag_plant_allloci", "text": f"{t}__allloci", "model": lang, "fold": f,
                              "scope": "all", "edges": "keep"})
    elif batch == "manuscript":
        for scope in ("all", "A", "B"):
            for edges in ("keep", "drop"):
                for m in MODELS:
                    for f in (0, 1):
                        specs.append({"group": "manuscript", "text": f"ms__{scope}__{edges}", "model": m, "fold": f,
                                      "scope": scope, "edges": edges})
    else:
        raise SystemExit(f"unknown batch {batch}")
    for s in specs:
        s["cell"] = f"{s['model']}|{s['scope']}|{s['edges']}"
        s["spec_id"] = f"{s['text']}__{s['model']}__f{s['fold']}"
    return specs


def run_id(spec: dict, seed: int) -> str:
    return f"{spec['spec_id']}__s{seed}"


def make_input(spec: dict, seed: int, *, lm_dir: str = "/data", restarts: int = 8, deadline: float = 2400,
               probe: bool = False, max_pages: int | None = None) -> dict:
    from voynich.data import pages_to_json
    from voynich.modal_jobs.a4_twopart import encode_blob
    pages = text_pages(spec["text"])
    if max_pages:
        pages = pages[:max_pages]
    pj = pages_to_json(pages)
    tr = truth_for(spec["text"])
    if tr is not None:
        toks = {t for p in pages for l in p.loci for t in l.tokens}
        tr = {t: [v[0], v[1]] for t, v in tr.items() if t in toks}
    return {"run_id": ("PROBE__" if probe else "") + run_id(spec, seed), "text": spec["text"],
            "pages_b64": encode_blob(json.loads(pj)), "pages_sha256": hashlib.sha256(pj).hexdigest(),
            "truth_b64": encode_blob(tr) if tr is not None else None, "lm_dir": lm_dir,
            "lm_file": MODELS[spec["model"]], "fold": spec["fold"], "seed": seed, "restarts": restarts,
            "deadline_s": deadline, "probe": probe, "tag": dict(spec, seed=seed)}


def local_files() -> dict[str, str]:
    return {str(LM_DIR / f): f"/data/{f}" for f in sorted(set(MODELS.values()))}


def pending(batch: str) -> list[tuple[dict, int]]:
    return [(s, sd) for s in run_specs(batch) for sd in SEEDS if not (RUNS / f"{run_id(s, sd)}.json").exists()]


# ----------------------------------------------------------------------------- provenance / ingest

def git_head() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:
        return None


def ingest(res: dict, job_id: str, prov: dict) -> str:
    if res is None:
        return "failed"
    if res.get("probe"):
        return "probe"
    if res.get("truncated"):
        return "truncated"
    key = res.pop("key_unit_map")
    _dump(KEYS / f"{res['run_id']}.json", {"run_id": res["run_id"], "unit_to_letter": key})
    res.update({"job_id": job_id, **prov})
    _dump(RUNS / f"{res['run_id']}.json", res)
    return "ok"


def prov() -> dict:
    from voynich.data import data_hashes
    return {"git_commit": git_head(), "data_hashes": data_hashes(), "split_seed": 408, "seeds": list(SEEDS)}


# ----------------------------------------------------------------------------- cost

def task_jobs() -> list[dict]:
    out = []
    for p in sorted(JOBS_DIR.glob("A4-*.json")):
        j = _load(p)
        if j.get("hypothesis_id") == "A4":
            out.append({k: j.get(k) for k in ("job_id", "status", "n_inputs", "est_usd", "actual_usd",
                                               "actual_basis", "wall_clock_s", "containers_used", "error")})
    return out


def task_cost() -> float:
    return sum(float(j["actual_usd"] if j["actual_usd"] is not None else (j["est_usd"] or 0.0)) for j in task_jobs())


def plan_cost(n_inputs: int, spi: float, max_containers: int) -> dict:
    from voynich.modal_jobs import budget
    s_in = spi + 15
    planned = min(max_containers, n_inputs)
    secs = budget.job_seconds_per_container(n_inputs, planned, s_in, 5)
    return {"n_inputs": n_inputs, "est_seconds_per_input": round(s_in, 1), "containers": planned,
            "est_usd": round(budget.estimate(None, CORES, MEM_GIB, secs, planned), 3),
            "cpu_hours": round(n_inputs * s_in / 3600, 2)}


# ----------------------------------------------------------------------------- commands

def cmd_dry(_a) -> None:
    from voynich.modal_jobs.a4_twopart import run_one, pipeline
    from voynich.solvers import twopart as tp
    from voynich.solvers.lm_dense import load_dense
    spec = next(s for s in run_specs("controls") if s["text"] == "null_token_bag" and s["model"] == "latin")
    arg = make_input(spec, 408, lm_dir=str(LM_DIR), restarts=1, probe=True)
    t = time.time()
    r = run_one(arg)
    w1 = time.time() - t
    # equivalence: run_pipeline(seed=408) == pipeline(split 408, solver 408) on the same pages
    pages = text_pages(spec["text"])
    t = time.time()
    ref = tp.run_pipeline(pages, "latin", 3, seed=408, fold=0, join="page", controls=False,
                          solver_cfg={"restarts": 1})
    same = {k: ref[k] == r[k] for k in ("J", "J_ngram", "gap_to_ngram", "nativeness", "restart_scores", "n_units")}
    print(json.dumps({"run_id": r["run_id"], "wall_run_one_1restart": round(w1, 1),
                      "wall_run_pipeline_1restart": round(time.time() - t, 1), "seconds_solve": r["seconds_solve"],
                      "n_units": r["n_units"], "n_train_units": r["n_train_units"], "n_pages": len(pages),
                      "equal_to_run_pipeline": same, "arg_bytes": len(json.dumps(arg))}))


def cmd_smoke(_a) -> None:
    from voynich.modal_jobs import runner
    specs = run_specs("controls")
    s1 = next(s for s in specs if s["group"] == "null" and s["model"] == "latin_nv")
    s2 = next(s for s in specs if s["group"] == "plant_full")
    inputs = [make_input(s1, 408, restarts=1, deadline=60, probe=True, max_pages=40),
              make_input(s2, 408, restarts=1, deadline=60, probe=True, max_pages=40)]
    res = runner.run_map("A4-smoke-003", "A4", FN, inputs, cores=CORES, mem_gib=MEM_GIB, timeout_s=150,
                         max_containers=2, est_seconds_per_input=90, smoke_inputs=2, local_files=local_files(),
                         extra_pip=EXTRA_PIP, meta={"seed": 408, "purpose": "A4 smoke, 1 restart, 40 pages"},
                         allow_failures=True)
    for r in res:
        print("FAILED" if r is None else json.dumps({k: r.get(k) for k in (
            "run_id", "seconds_wall", "seconds_solve", "n_units", "n_train_units", "text_acc_dev")}))


def cmd_price(a) -> None:
    for b in ("controls", "manuscript"):
        n = len(pending(b))
        print(json.dumps({"batch": b, **plan_cost(n, a.spi, a.max_containers)}))


def cmd_run(a) -> None:
    from voynich.modal_jobs import runner
    spent = task_cost()
    if spent >= TASK_STOP_USD:
        raise SystemExit(f"task cost so far {spent:.2f} USD >= {TASK_STOP_USD}: no new batch")
    if a.batch == "manuscript" and not (RES / "power.json").exists():
        raise SystemExit("no power.json: run apply_rule.py on the controls first")
    if a.batch == "manuscript" and not _load(RES / "power.json")["full_scope_power"]:
        raise SystemExit("full-scope power condition failed: manuscript batch not allowed")
    pend = pending(a.batch)
    if a.limit:
        pend = pend[: a.limit]
    if not pend:
        print("nothing pending")
        return
    inputs = [make_input(s, sd, deadline=a.deadline) for s, sd in pend]
    probe = make_input(pend[0][0], pend[0][1], restarts=1, deadline=60, probe=True, max_pages=40)
    plan = plan_cost(len(inputs) + 1, a.spi, a.max_containers)
    job_id = f"A4-{a.batch}-{a.tag}"
    print(json.dumps({"job_id": job_id, **plan, "task_cost_before": round(spent, 4)}), flush=True)
    if spent + plan["est_usd"] > TASK_CAP_USD:
        raise SystemExit("planned batch would take the task above 10 USD: not launched")
    p = prov()
    res = runner.run_map(job_id, "A4", FN, [probe] + inputs, cores=CORES, mem_gib=MEM_GIB,
                         timeout_s=int(a.deadline + 600), max_containers=min(a.max_containers, len(inputs) + 1),
                         est_seconds_per_input=plan["est_seconds_per_input"], approved_by="PI",
                         justification=JUSTIFICATION, smoke_inputs=1, extra_pip=EXTRA_PIP,
                         local_files=local_files(), allow_failures=True,
                         meta={"seed": 408, "seeds": list(SEEDS), "batch": a.batch, "prereg": "prereg/A4.yaml",
                               "restarts": 8, "git_commit": p["git_commit"]})
    st = defaultdict(int)
    for r in res:
        st[ingest(r, job_id, p)] += 1
    print(json.dumps({"job_id": job_id, **st}), flush=True)


def cmd_collect(_a) -> None:
    rows = []
    for b in ("controls", "diag", "manuscript"):
        for s in run_specs(b):
            runs = [RUNS / f"{run_id(s, sd)}.json" for sd in SEEDS]
            have = [_load(p) for p in runs if p.exists()]
            if len(have) < len(SEEDS):
                continue
            best = max(have, key=lambda r: r["solver_objective_fit"])  # training objective only, higher = better
            row = {k: s[k] for k in ("group", "text", "model", "cell", "scope", "edges", "fold")}
            row.update({"chosen_seed": best["solver_seed"], "chosen_run": best["run_id"],
                        "D": best["gap_to_ngram"], "D_ci95": best["gap_to_ngram_ci95"],
                        "nativeness": best["nativeness"], "gain": best["gain"], "gain_ci95": best["gain_ci95"],
                        "J": best["J"], "J_ngram": best["J_ngram"], "key_bits": best["key_bits"],
                        "n_units": best["n_units"], "n_train_units": best["n_train_units"],
                        "n_heldout_units": best["n_heldout_units"], "n_heldout_unk": best["n_heldout_unk"],
                        "text_acc_dev": best.get("text_acc_dev"),
                        "runs": [{"seed": r["solver_seed"], "objective_fit": r["solver_objective_fit"],
                                  "D": r["gap_to_ngram"], "D_ci95": r["gap_to_ngram_ci95"],
                                  "nativeness": r["nativeness"], "text_acc_dev": r.get("text_acc_dev"),
                                  "seconds_solve": r["seconds_solve"]} for r in have],
                        "pages_sha256": best.get("pages_sha256"), "git_commit": best.get("git_commit"),
                        "data_hashes": best.get("data_hashes"), "split_seed": 408})
            rows.append(row)
    TABLE.parent.mkdir(parents=True, exist_ok=True)
    with open(TABLE, "w", encoding="utf-8", newline="") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    _dump(RES / "run_manifest.json", {"prereg": "prereg/A4.yaml", "git_commit": git_head(), "rows": len(rows),
                                      "jobs": task_jobs(), "task_cost_usd": round(task_cost(), 4),
                                      "collected": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, indent=1)
    print(json.dumps({"rows": len(rows), "by_group": {g: sum(r["group"] == g for r in rows)
                                                      for g in sorted({r["group"] for r in rows})}}))


def cmd_status(_a) -> None:
    out = {b: {"expected": len(run_specs(b)) * len(SEEDS), "pending": len(pending(b))} for b in ("controls", "manuscript")}
    print(json.dumps({**out, "task_cost_usd": round(task_cost(), 4),
                      "jobs": [(j["job_id"], j["status"], j["actual_usd"], j["est_usd"]) for j in task_jobs()]}))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("dry")
    sub.add_parser("smoke")
    p = sub.add_parser("price")
    p.add_argument("--spi", type=float, required=True)
    p.add_argument("--max-containers", type=int, default=MAX_CONTAINERS)
    r = sub.add_parser("run")
    r.add_argument("--batch", required=True, choices=["controls", "manuscript", "diag"])
    r.add_argument("--spi", type=float, required=True)
    r.add_argument("--tag", default="b01")
    r.add_argument("--limit", type=int, default=0)
    r.add_argument("--deadline", type=float, default=2400)
    r.add_argument("--max-containers", type=int, default=MAX_CONTAINERS)
    sub.add_parser("collect")
    sub.add_parser("status")
    a = ap.parse_args()
    {"dry": cmd_dry, "smoke": cmd_smoke, "price": cmd_price, "run": cmd_run, "collect": cmd_collect,
     "status": cmd_status}[a.cmd](a)


if __name__ == "__main__":
    main()
