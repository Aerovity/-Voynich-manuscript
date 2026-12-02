"""A6c-dev analysis: per (text, model, scheme) the main key of each fold = solver seed with the better TRAINING
objective; accuracy (plants); K = key_kappa(fold-0 key, fold-1 key) as in experiments/A4c-dev/foldpair.py
(shared non-pooled units, each unit type once, chance-corrected; < 20 shared units -> undefined).
Writes experiments/A6c-dev/analysis.json and tables.md. usage: uv run python experiments/A6c-dev/analyse.py
"""
from __future__ import annotations

import collections
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
_s = importlib.util.spec_from_file_location("foldpair", ROOT / "experiments/A4c-dev/foldpair.py")
FP = importlib.util.module_from_spec(_s)
_s.loader.exec_module(FP)
key_kappa = FP.key_kappa


def main():
    runs = collections.defaultdict(dict)
    for f in sorted((HERE / "runs").glob("*.json")):
        j = json.loads(f.read_text(encoding="utf-8"))
        t = j["tag"]
        runs[(t["text"], t["model"], t["kind"], t["scheme"])][(t["fold"], t["seed"])] = j
    rows = []
    for (text, model, kind, scheme), r in sorted(runs.items()):
        best = {}
        for fold in (0, 1):
            c = [(r[(fold, s)]["solver_objective_fit"], s) for s in (408, 409) if (fold, s) in r]
            if c:
                best[fold] = r[(fold, max(c)[1])]
        if len(best) < 2:
            continue
        k = key_kappa(best[0]["key_units"], best[1]["key_units"])
        row = {"text": text, "model": model, "kind": kind, "scheme": scheme,
               "K": None if k is None else k["kappa"], "n_shared": None if k is None else k["n_shared"],
               "acc": [best[f].get("acc_dev") for f in (0, 1)],
               "oracle_acc": [best[f].get("oracle_acc_dev") for f in (0, 1)],
               "obj_found_minus_oracle": [None if best[f].get("oracle_objective_fit") is None else
                                          best[f]["solver_objective_fit"] - best[f]["oracle_objective_fit"]
                                          for f in (0, 1)],
               "seeds": [best[f]["solver_seed"] for f in (0, 1)]}
        rows.append(row)
    lines = ["| text | model | kind | scheme | K | n_shared | acc f0/f1 | oracle acc f0/f1 | obj found-oracle f0/f1 |",
             "|---|---|---|---|---|---|---|---|---|"]
    fmt = lambda v: "-" if v is None else f"{v:.2f}"  # noqa: E731
    fmt0 = lambda v: "-" if v is None else f"{v:+.0f}"  # noqa: E731
    for x in rows:
        lines.append(f"| {x['text']} | {x['model']} | {x['kind']} | {x['scheme']} | {fmt(x['K'])} | {x['n_shared']} | "
                     f"{'/'.join(fmt(a) for a in x['acc'])} | {'/'.join(fmt(a) for a in x['oracle_acc'])} | "
                     f"{'/'.join(fmt0(a) for a in x['obj_found_minus_oracle'])} |")
    summ = {}
    for scheme in sorted({x["scheme"] for x in rows}):
        for grp in ("d", "e"):
            tr = [x for x in rows if x["scheme"] == scheme and x["kind"] == "true" and f"_{grp}_" in x["text"]]
            if not tr:
                continue
            summ[f"{scheme}/{grp}/true"] = {
                "acc_min": min(min(a for a in x["acc"]) for x in tr),
                "acc_mean": sum(sum(x["acc"]) / 2 for x in tr) / len(tr),
                "K": sorted(x["K"] for x in tr if x["K"] is not None)}
        neg = [x for x in rows if x["scheme"] == scheme and x["kind"] != "true"]
        ks = sorted(x["K"] for x in neg if x["K"] is not None)
        summ[f"{scheme}/negatives"] = {"n": len(neg), "n_defined": len(ks), "K_max": max(ks) if ks else None,
                                       "K_top3": ks[-3:],
                                       "argmax": max(neg, key=lambda x: -9 if x["K"] is None else x["K"])["text"]
                                       + " / " + max(neg, key=lambda x: -9 if x["K"] is None else x["K"])["model"]
                                       if neg else None}
        for kind in ("wrong", "null"):
            kk = [x["K"] for x in neg if x["kind"] == kind and x["K"] is not None]
            summ[f"{scheme}/{kind}_K_max"] = max(kk) if kk else None
    out = {"rows": rows, "summary": summ,
           "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (HERE / "analysis.json").write_text(json.dumps(out, indent=1), encoding="utf-8", newline="")
    (HERE / "tables.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="")
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
