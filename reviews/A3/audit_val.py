"""R-A3 check 1: independent recomputation of the A3 validation decision from raw_val (no run_val aggregation).

Reads experiments/A3/validation/raw_val/*.json, inputs_val/*.json.gz, experiments/A3/cells.json,
experiments/A3/results/screen_fold0.jsonl (fold-0 L*). Writes reviews/A3/audit_val.json. Scores only.
"""
from __future__ import annotations

import gzip
import json
import statistics
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VAL = ROOT / "experiments" / "A3" / "validation"
SCHEMES = ["bpe64__drop-lm-spaced__edges-keep__as_written", "bpe16__drop-lm-spaced__edges-keep__as_written",
           "bpe32__drop-lm-spaced__edges-keep__as_written"]
T0 = time.time()
LIMIT = 240


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def main():
    cj = load(ROOT / "experiments/A3/cells.json")
    group = {m["model"]: m["group"] for m in cj["models"]}
    elig = {m["model"]: m["eligible"] for m in cj["models"]}
    order = [m["model"] for m in cj["models"]]
    model_of = {c["cell_id"]: c["model"] for c in cj["cells"]}
    # fold-0 rows
    f0 = {}
    with open(ROOT / "experiments/A3/results/screen_fold0.jsonl", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            if d.get("a3_scheme") in SCHEMES and "model" in d:
                f0.setdefault((d["text"], d["a3_scheme"]), {}).setdefault(d["model"], d)
    out = {"seed": 408, "schemes": {}}
    for s in SCHEMES:
        if time.time() - T0 > LIMIT:
            out["timeout"] = True
            break
        ms0 = f0[("ms_fit", s)]
        elig_g = [(ms0[m]["gain"], -order.index(m), m) for m in order if elig[m] and m in ms0]
        lstar0 = max(elig_g)[2]
        texts = sorted(p.name.split("__")[0] for p in VAL.glob(f"raw_val/*__{s}.json"))
        res = {}
        for t in texts:
            r = load(VAL / "raw_val" / f"{t}__{s}.json")
            rec = json.loads(gzip.decompress((VAL / "inputs_val" / f"{t}__{s}.json.gz").read_bytes()))
            g = {model_of[row["cell_id"]]: row for row in r["rows"]}
            unk = sum(x == rec["n_units"] for l in rec["dev_lines"] for x in l)
            ndev = sum(map(len, rec["dev_lines"]))
            res[t] = {"gain": {m: g[m]["gain"] for m in g}, "row_Lstar": g[lstar0], "V": rec["n_units"],
                      "n_train": sum(map(len, rec["train_lines"])), "n_dev": ndev, "unk_share": unk / ndev,
                      "pooled_types": rec.get("n_pooled_types"), "truncated": r["truncated"],
                      "n_done": r["n_cells_done"], "probe": r["probe"]}
        nulls = [t for t in texts if t.startswith("null_")]
        G = res["ms_fit"]["gain"][lstar0]
        nmax = max(res[n]["gain"][lstar0] for n in nulls)
        other = [res["ms_fit"]["gain"][m] for m in order if group[m] != group[lstar0]]
        spec = G - statistics.median(other)
        # what if L* had been re-chosen on validation (not the rule; sensitivity only)
        lval = max((res["ms_fit"]["gain"][m], -order.index(m), m) for m in order if elig[m])[2]
        # fold-0 null G at L* vs validation null G at L* (regenerated nulls easier or harder?)
        cmp_nulls = {}
        for n in nulls:
            g0 = f0.get((n, s), {}).get(lstar0, {}).get("gain")
            cmp_nulls[n] = {"fold0_G": g0, "val_G": res[n]["gain"][lstar0], "val_V": res[n]["V"],
                            "fold0_V": f0.get((n, s), {}).get(lstar0, {}).get("n_units"),
                            "val_unk_share": res[n]["unk_share"], "val_pooled_types": res[n]["pooled_types"]}
        out["schemes"][s] = {
            "L_star_fold0_recomputed": lstar0, "L_star_if_rechosen_on_val": lval,
            "fold0_ms_G_at_Lstar": ms0[lstar0]["gain"],
            "G_val": G, "null_max_val": nmax, "argmax_null": max(nulls, key=lambda n: res[n]["gain"][lstar0]),
            "null_excess_val": G - nmax, "other_group_median": statistics.median(other),
            "language_specificity_val": spec, "n_nulls": len(nulls), "n_other_models": len(other),
            "ms": {k: v for k, v in res["ms_fit"].items() if k != "gain"} | {
                "gains_all_models": res["ms_fit"]["gain"]},
            "nulls": cmp_nulls,
            "mean_null_G_fold0": statistics.mean(v["fold0_G"] for v in cmp_nulls.values() if v["fold0_G"] is not None),
            "mean_null_G_val": statistics.mean(v["val_G"] for v in cmp_nulls.values()),
            "all_complete": all(res[t]["n_done"] == 15 and not res[t]["truncated"] for t in texts),
            "seeds_kept": {t: res[t]["row_Lstar"]["seed"] for t in texts},
            "restart_agreement_at_Lstar": {t: res[t]["row_Lstar"]["restart_agreement"] for t in texts},
        }
    out["seconds"] = time.time() - T0
    (Path(__file__).parent / "audit_val.json").write_text(json.dumps(out, indent=1, default=str),
                                                         encoding="utf-8", newline="")
    for s, v in out["schemes"].items():
        print(s[:6], v["L_star_fold0_recomputed"], v["L_star_if_rechosen_on_val"], round(v["G_val"], 4),
              round(v["null_excess_val"], 4), v["argmax_null"], round(v["language_specificity_val"], 4),
              "nullG f0/val", round(v["mean_null_G_fold0"], 3), round(v["mean_null_G_val"], 3),
              "ms V", v["ms"]["V"], "unk", round(v["ms"]["unk_share"], 4), "f0 G", round(v["fold0_ms_G_at_Lstar"], 3))
        for n, c in v["nulls"].items():
            print("   ", n, {k: (round(x, 4) if isinstance(x, float) else x) for k, x in c.items()})


if __name__ == "__main__":
    main()
