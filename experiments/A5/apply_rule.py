"""A5 step 1 decision (prereg/A5.yaml). Reads table.jsonl (from `a5.py collect`), writes power.json and, if
manuscript rows exist and power holds, verdict.json.  usage: uv run python experiments/A5/apply_rule.py"""
import json
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
THR, NULL_MARGIN = -0.70, 0.30


def dump(p, o):
    with open(p, "w", encoding="utf-8", newline="") as f:
        json.dump(o, f, indent=1)


def main():
    rows = [json.loads(l) for l in (HERE / "table.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    by = {r["pid"]: r for r in rows}
    passes = lambda r: r.get("D_cls") is not None and r["complete"] and r["D_cls"] < THR
    mp = [r for r in rows if r["group"] == "must_pass"]
    mnp = [r for r in rows if r["group"] == "must_not_pass"]
    dia = [r for r in rows if r["group"] == "must_pass_dialect"]
    n_mp, n_mnp = sum(map(passes, mp)), sum(map(passes, mnp))
    complete = len(mp) == 12 and len(mnp) == 9 and all(r["complete"] for r in mp + mnp)
    power = {"must_pass_n": len(mp), "must_pass_passing": n_mp, "must_not_pass_n": len(mnp),
             "must_not_pass_passing": n_mnp, "controls_complete": complete,
             "power_holds": bool(complete and n_mp >= 11 and n_mnp == 0),
             "must_pass": {r["pid"]: r.get("D_cls") for r in mp},
             "must_pass_dialect_tied": {r["pid"]: r.get("D_cls") for r in dia},
             "must_not_pass": {r["pid"]: r.get("D_cls") for r in mnp},
             "reported_tokshuf": {r["pid"]: r.get("D_cls") for r in rows if r["group"] == "reported"},
             "threshold": THR}
    nulls = {}
    for r in rows:
        if r["group"] == "null":
            nulls.setdefault((r["cell"], r["fold"]), []).append(r.get("D_cls"))
    power["null_ranges"] = {f"{c}__f{f}": {"n": len(v), "min": min(v), "median": statistics.median(v), "max": max(v)}
                            for (c, f), v in sorted(nulls.items()) if None not in v}
    dump(HERE / "power.json", power)
    print(json.dumps({k: power[k] for k in ("must_pass_passing", "must_not_pass_passing", "controls_complete", "power_holds")}))
    ms = [r for r in rows if r["group"] == "manuscript"]
    if not ms:
        return
    if not power["power_holds"]:
        raise SystemExit("power fails: manuscript rows must not exist")
    cells = {}
    for r in ms:
        nv = nulls[(r["cell"], r["fold"])]
        sh = by.get(f"ms__tokshuf__{r['cell']}__f{r['fold']}")
        ok = bool(passes(r) and len(nv) == 10 and r["D_cls"] <= min(nv) - NULL_MARGIN)
        cells.setdefault(r["cell"], {})[r["fold"]] = {
            "D_cls": r["D_cls"], "best_K": r["best_K"], "K_curve": [(c["K"], c["bits_o2"]) for c in r["K_curve"]],
            "unit_ngram2": r["bits_unit_ngram2"], "unit_ngram3": r["bits_unit_ngram3"],
            "null_min": min(nv), "null_median": statistics.median(nv), "null_max": max(nv), "n_nulls": len(nv),
            "restarts_at_best": [c["n_restarts_at_best"] for c in r["K_curve"]],
            "D_tokshuf": sh.get("D_cls") if sh else None,
            "D_minus_tokshuf": (r["D_cls"] - sh["D_cls"]) if sh and sh.get("D_cls") is not None else None,
            "fold_pass": ok}
    for c in cells.values():
        c["cell_pass"] = all(c.get(f, {}).get("fold_pass") for f in (0, 1))
    plants = {}
    for t in ("plant_naibbe_latin", "plant_naibbe_italian"):
        a, b = by.get(f"{t}__untied_keep__f0"), by.get(f"{t}__tokshuf__untied_keep__f0")
        if a and b:
            plants[t] = {"D_cls": a["D_cls"], "D_tokshuf": b["D_cls"], "D_minus_tokshuf": a["D_cls"] - b["D_cls"]}
    any_pass = any(c["cell_pass"] for c in cells.values())
    verdict = {"prereg": "prereg/A5.yaml", "step": 1, "power_holds": True,
               "verdict": "candidate_structure" if any_pass else "killed",
               "verdict_text": ("a cell passes step 1" if any_pass else
                                "power holds and no cell passes step 1 (limited to homophonic ciphers of the Naibbe type, "
                                "i.e. many strings per letter with one or two letters per token; says nothing about plain "
                                "homophonic or nomenclator ciphers, which score above zero on this statistic)"),
               "cells": cells, "tokshuf_plants_fold0": plants, "rule": f"D_cls < {THR} on folds 0 and 1 AND D_cls <= min(10 nulls) - {NULL_MARGIN}"}
    dump(HERE / "verdict.json", verdict)
    print(verdict["verdict"], json.dumps({c: {f: round(v[f]["D_cls"], 3) for f in (0, 1) if f in v} for c, v in cells.items()}))


if __name__ == "__main__":
    main()
