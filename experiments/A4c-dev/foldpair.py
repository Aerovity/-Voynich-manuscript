"""A4c-dev (PI, plants and nulls only): fold-pair key agreement from the keys stored by round 2.

For every (text, model) under config o4: the main key of fold 0 and the main key of fold 1 (each the run
with the better TRAINING objective of solver seeds 408 / 409) are compared on the unit types present in
both keys, pooled units (name ending in "*") excluded, every unit type counted once.
kappa = (agree - chance) / (1 - chance), chance = sum over letters of p0(letter) * p1(letter) with the
letter shares taken over the shared units. Fewer than 20 shared units: undefined.

Run from the repo root:  uv run python experiments/A4c-dev/foldpair.py
Writes experiments/A4c-dev/foldpair.json. No manuscript page is loaded.
"""
from __future__ import annotations

import collections
import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs2"
MIN_SHARED = 20


def key_kappa(a: dict, b: dict):
    shared = [u for u in a if u in b and not u.endswith("*")]
    if len(shared) < MIN_SHARED:
        return None
    x = [a[u] for u in shared]
    y = [b[u] for u in shared]
    n = len(shared)
    agree = sum(p == q for p, q in zip(x, y)) / n
    cx, cy = collections.Counter(x), collections.Counter(y)
    chance = sum(cx[l] * cy.get(l, 0) for l in cx) / n / n
    return {"kappa": (agree - chance) / (1 - chance), "agree": agree, "chance": chance, "n_shared": n}


def main():
    runs = collections.defaultdict(dict)
    for f in sorted(RUNS.glob("*__o4.json")):
        j = json.loads(f.read_text(encoding="utf-8"))
        if "key_units" not in j:
            continue
        runs[(j["text"], j["tag"]["model"])][(j["fold"], j["solver_seed"])] = j
    rows = []
    for (text, model), r in sorted(runs.items()):
        best = {}
        for fold in (0, 1):
            cands = [(r[(fold, s)]["solver_objective_fit"], s) for s in (408, 409) if (fold, s) in r]
            if cands:
                best[fold] = r[(fold, max(cands)[1])]
        if len(best) < 2:
            continue
        k = key_kappa(best[0]["key_units"], best[1]["key_units"])
        acc = [best[f].get("text_acc_dev") for f in (0, 1)]
        if acc[0] is None:
            kind = "null"
        else:
            lang = text.replace("plant_naibbe_hard_", "").split("_m")[0]
            kind = "true" if model == lang else "wrong"
        rows.append({"text": text, "model": model, "kind": kind, "fold_pair": k, "acc_dev": acc,
                     "split_half_kappa": [best[f]["split_half"]["kappa"] for f in (0, 1)],
                     "seeds": [best[f]["solver_seed"] for f in (0, 1)]})
    out = {"config": "o4", "rows": rows, "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    for kind in ("null", "wrong"):
        v = np.array([x["fold_pair"]["kappa"] for x in rows if x["kind"] == kind and x["fold_pair"]])
        out[f"{kind}_n"] = int(len(v))
        out[f"{kind}_q50_q90_max"] = [float(q) for q in np.quantile(v, [0.5, 0.9, 1.0])]
        print(kind, len(v), np.round(np.quantile(v, [0.5, 0.9, 1.0]), 3))
    for x in rows:
        if x["kind"] == "true":
            k = x["fold_pair"]["kappa"] if x["fold_pair"] else float("nan")
            print(f'{x["text"][19:]:22s} fold-pair {k:+.3f}  acc {x["acc_dev"][0]:.2f}/{x["acc_dev"][1]:.2f}  '
                  f'split-half {x["split_half_kappa"][0]:+.2f}/{x["split_half_kappa"][1]:+.2f}')
    (HERE / "foldpair.json").write_text(json.dumps(out, indent=1), encoding="utf-8", newline="")


if __name__ == "__main__":
    main()
