"""R-A3 check 4: absolute criterion table (G, gap_to_ngram, nativeness) from stored rows only.

(a) manuscript, three cells: validation (raw_val) and fold 0; (b) plant cells with real readings (A3-acc
accuracy >= 0.5, passing) at fold 0; (c) plant cells that passed with accuracy < 0.5 (empty passes) at fold 0;
(d) nulls at the manuscript cells (validation and fold 0). Writes reviews/A3/runs/table4.json.
"""
from __future__ import annotations

import json
import statistics as S

from common import HERE, MS_SCHEMES, ROOT, dump_json, load_json


def main():
    f0 = {}
    with open(ROOT / "experiments/A3/results/screen_fold0.jsonl", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            if "model" in d:
                f0[(d["text"], d["a3_scheme"], d["model"])] = d
    pick = lambda d: {k: d[k] for k in ("gain", "gap_to_ngram", "nativeness")}
    out = {"manuscript_val": {}, "manuscript_fold0": {}, "null_val": {}, "null_fold0": {}}
    for s, m in MS_SCHEMES.items():
        at = load_json(ROOT / "experiments/A3/validation/result.json")["schemes"][s]["NOT_PREREGISTERED_extra"]["at_L_star"]
        out["manuscript_val"][s] = pick(at["ms_fit"])
        out["null_val"][s] = {t: pick(v) for t, v in at.items() if t.startswith("null_")}
        out["manuscript_fold0"][s] = pick(f0[("ms_fit", s, m)])
        out["null_fold0"][s] = {t: pick(f0[(t, s2, mm)]) for (t, s2, mm) in f0 if s2 == s and mm == m and t.startswith("null_")}
    det = load_json(ROOT / "experiments/A3-acc/details.json")["plants"]
    real, empty = [], []
    for p, v in det.items():
        for c in v["cells"]:
            if not c.get("pass"):
                continue
            r = f0.get((p, c["a3_scheme"], c["L_star"]))
            if r is None:
                continue
            row = {"plant": p, "a3_scheme": c["a3_scheme"], "L_star": c["L_star"], "accuracy": c["accuracy"], **pick(r)}
            (real if c["accuracy"] >= 0.5 else empty).append(row)
    out["plant_real"], out["plant_empty"] = real, empty

    def summ(rows):
        return {k: {"min": min(r[k] for r in rows), "median": S.median(r[k] for r in rows),
                    "max": max(r[k] for r in rows), "n": len(rows)} for k in ("gain", "gap_to_ngram", "nativeness")}
    out["summary"] = {
        "plant_real": summ(real), "plant_empty": summ(empty),
        "plant_real_drop_lm_spaced": summ([r for r in real if "drop-lm-spaced" in r["a3_scheme"]]),
        "plant_empty_in_ms_schemes": summ([r for r in empty if r["a3_scheme"] in MS_SCHEMES]),
        "null_val": summ([v for s in out["null_val"].values() for v in s.values()]),
        "null_fold0": summ([v for s in out["null_fold0"].values() for v in s.values()]),
    }
    dump_json(HERE / "runs" / "table4.json", out)
    for s in MS_SCHEMES:
        print(s[:5], "val", {k: round(v, 3) for k, v in out["manuscript_val"][s].items()},
              "f0", {k: round(v, 3) for k, v in out["manuscript_fold0"][s].items()})
    for k, v in out["summary"].items():
        print(k, {a: (round(b["min"], 3), round(b["median"], 3), round(b["max"], 3), b["n"]) for a, b in v.items()})


if __name__ == "__main__":
    main()
