"""A7 rule (prereg/A7.yaml) on table.jsonl.
  uv run python experiments/A7/analyze.py power     -> power.json (references, nulls, plants only; ms NOT read)
  uv run python experiments/A7/analyze.py verdict   -> verdict.json, summary.md (needs power.json)
"""
from __future__ import annotations

import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAND = ["latin", "italian", "occitan", "old_french", "german", "hebrew", "arabic", "greek"]
REPORTED = ["english", "catalan"]


def load(include_ms: bool):
    rows = [json.loads(l) for l in (HERE / "table.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = [r for r in rows if include_ms or r["text"] != "ms"]
    meta = {k: rows[0].get(k) for k in ("git_commit", "seed", "transliteration_sha256")} if rows else {}
    T = defaultdict(dict)       # (cell, pool) -> text -> fold-mean T
    side = defaultdict(dict)
    by = defaultdict(list)
    for r in rows:
        if r.get("complete"):
            by[(r["cell"], r["pool_min"], r["text"])].append(r)
    for (c, p, t), rs in by.items():
        if sorted(r["fold"] for r in rs) == [0, 1]:
            T[(c, p)][t] = statistics.mean(r["T"] for r in rs)
            side[(c, p)][t] = {k: statistics.mean(r[k] for r in rs) for k in
                               ("types_train", "hapax_share_train", "hapax_token_share_train", "rare_share_dev",
                                "T_bigram_only")} | {"B_orig": statistics.mean(r["B"]["orig"] for r in rs),
                                                     "T_f0": next(r["T"] for r in rs if r["fold"] == 0),
                                                     "T_f1": next(r["T"] for r in rs if r["fold"] == 1)}
    return T, side, meta


def refs(Tc, lang):
    return [Tc[t] for t in sorted(Tc) if t.startswith(f"ref_{lang}_s")]


def power_cell(Tc):
    nulls = {t: v for t, v in Tc.items() if t.startswith("null_")}
    nmax = max((abs(v) for v in nulls.values()), default=None)
    langs = {}
    for L in CAND + REPORTED:
        s = refs(Tc, L)
        if not s:
            langs[L] = {"n_samples": 0, "testable": False, "reason": "no samples"}
            continue
        m = min(s)
        langs[L] = {"n_samples": len(s), "min_T": m, "median_T": statistics.median(s), "max_T": max(s),
                    "T_homophone": Tc.get(f"ref_{L}_hom"),
                    "testable": bool(nmax is not None and m >= 0.10 and m >= 5 * nmax)}
    plants = {}
    for L in ("latin", "italian"):
        t = Tc.get(f"plant_nomenclator_{L}")
        lo = langs[L].get("min_T")
        plants[f"plant_nomenclator_{L}"] = {"T": t, "threshold": None if lo is None else 0.5 * lo,
                                            "pass": None if (t is None or lo is None) else bool(t >= 0.5 * lo)}
    for L in ("latin", "italian"):
        plants[f"plant_naibbe_{L}"] = {"T": Tc.get(f"plant_naibbe_{L}"), "reported": True}
    has_power = all(v["pass"] for k, v in plants.items() if "nomenclator" in k)
    return {"nulls": nulls, "null_max_abs_T": nmax, "languages": langs, "plants": plants, "has_power": has_power}


def main():
    cmd = sys.argv[1]
    if cmd == "power":
        T, side, meta = load(include_ms=False)
        out = {"note": "computed before any manuscript number was read", **meta,
               "cells": {f"{c}_p{p}": power_cell(Tc) for (c, p), Tc in sorted(T.items())}}
        (HERE / "power.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
        d = out["cells"].get("drop_p5")
        print(json.dumps(d, indent=1) if d else "no drop_p5")
        return
    power = json.loads((HERE / "power.json").read_text(encoding="utf-8"))
    T, side, meta = load(include_ms=True)
    ver = {**meta, "rule": "r_L = T(ms)/min_i T(s_i) in cell drop, pool 5; excluded r<0.5, compatible r>=1",
           "cells": {}}
    for (c, p), Tc in sorted(T.items()):
        pw = power["cells"][f"{c}_p{p}"]
        tm = Tc.get("ms")
        langs = {}
        for L, info in pw["languages"].items():
            e = dict(info)
            if info.get("n_samples"):
                r = tm / info["min_T"] if (tm is not None and info["min_T"] > 0) else None
                e["r_L"] = r
                if not info["testable"] or not pw["has_power"]:
                    e["verdict"] = "not_testable" if not info["testable"] else "no_power"
                else:
                    e["verdict"] = "excluded" if r < 0.5 else ("compatible" if r >= 1 else "indeterminate")
                e["candidate"] = L in CAND
            else:
                e["verdict"] = "not_testable"
            langs[L] = e
        killed = [L for L in CAND if langs[L]["verdict"] == "excluded"]
        comp_any = [L for L in CAND if langs[L].get("r_L") is not None and langs[L]["r_L"] >= 1]
        comp = [L for L in comp_any if langs[L]["verdict"] == "compatible"]   # only testable languages count
        overall = ("no_power" if not pw["has_power"] else
                   "compatible" if comp else ("killed_for_L" if killed else "indeterminate"))
        ver["cells"][f"{c}_p{p}"] = {"T_ms": tm, "T_ms_folds": side[(c, p)].get("ms"), "languages": langs,
                                     "killed_for": killed, "compatible_with": comp,
                                     "r_ge_1_including_untestable": comp_any, "overall": overall,
                                     "has_power": pw["has_power"], "null_max_abs_T": pw["null_max_abs_T"],
                                     "decisive": c == "drop" and p == 5}
    (HERE / "verdict.json").write_text(json.dumps(ver, indent=1), encoding="utf-8")
    # summary
    L = ["# A7 summary (prereg/A7.yaml)", "", f"git {meta.get('git_commit')}, seed {meta.get('seed')}, "
         f"transliteration SHA-256 {meta.get('transliteration_sha256')}", ""]
    for key, v in ver["cells"].items():
        L += [f"## cell {key}{' (DECISIVE)' if v['decisive'] else ''}", "",
              f"T(manuscript) = {v['T_ms']:.4f} bits/token; overall: **{v['overall']}**; power (nomenclator plants): "
              f"{v['has_power']}; max |T| over nulls = {v['null_max_abs_T']:.4f}", "",
              "| language | n | min T | median T | max T | T homophone | r_L | testable | verdict |",
              "|---|---|---|---|---|---|---|---|---|"]
        for lang, e in v["languages"].items():
            if not e.get("n_samples"):
                L.append(f"| {lang} | 0 | | | | | | no | not_testable |")
                continue
            f = lambda x: "" if x is None else f"{x:.4f}"
            L.append(f"| {lang} | {e['n_samples']} | {f(e['min_T'])} | {f(e['median_T'])} | {f(e['max_T'])} | "
                     f"{f(e['T_homophone'])} | {f(e['r_L'])} | {e['testable']} | {e['verdict']} |")
        L.append("")
        pl = power["cells"][key]["plants"]
        L.append("Plants: " + "; ".join(f"{k} T={x['T']:.4f}" + (f" (need >= {x['threshold']:.4f}: {x['pass']})"
                                        if 'threshold' in x and x['threshold'] is not None else "")
                                        for k, x in pl.items() if x["T"] is not None))
        L.append("")
        sd = side[tuple([key.split("_p")[0], int(key.split("_p")[1])])]
        L += ["| text | types (train) | hapax share of types | RARE share (dev) | B orig | T bigram only |", "|---|---|---|---|---|---|"]
        for t in ["ms"] + [t for t in sorted(sd) if t.endswith("_s0") or t.startswith("plant_")] + ["null_token_bag", "null_line_shuffle"]:
            if t in sd:
                s = sd[t]
                L.append(f"| {t} | {s['types_train']:.0f} | {s['hapax_share_train']:.3f} | {s['rare_share_dev']:.3f} | "
                         f"{s['B_orig']:.3f} | {s['T_bigram_only']:.4f} |")
        L.append("")
    (HERE / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(json.dumps({k: {"T_ms": v["T_ms"], "overall": v["overall"],
                          "r": {l: (round(e["r_L"], 3) if e.get("r_L") is not None else None, e["verdict"])
                                for l, e in v["languages"].items()}} for k, v in ver["cells"].items()}, indent=1))


if __name__ == "__main__":
    main()
