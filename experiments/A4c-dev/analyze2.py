"""A4c-dev round 2 analysis (plants and nulls only).

Per (text, model, fold, config) the solver seed with the higher TRAINING objective (solver_objective_fit) is kept
(as round 1). Statistic: split-half kappa of that run. Sources: runs2/ (all round-2 runs) and, for config A
nulls only, round-1 runs/ (*__A.json of the 14 null texts at the 7 round-1 models).

Rule (fixed in the task, nothing else tuned): for each config,
  H = highest kappa among all null runs and all wrong-language runs (any model, either fold);
  separating texts = matched texts whose kappa is > H on BOTH folds; L = lowest kappa among them (both folds);
  threshold = (H + L) / 2; margins = L - thr = thr - H.
Config choice: more separating texts; tie -> larger margin. A language / size "has power" if every matched text
of that language / size passes on both folds.
Unit-bootstrap 95% CI of kappa (1,000 resamples of the units compared, rng 408) for runs that stored half keys.
usage: uv run python experiments/A4c-dev/analyze2.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from make_texts import NULL_TEXTS  # noqa: E402
from run2 import CONFIGS, MATCHED2, lang_of  # noqa: E402


def size_of(t):
    return int(t.split("@p")[1]) if "@p" in t else 105


def kappa_ci(r, B=1000):
    sh = r.get("split_half") or {}
    if "half_keys" not in sh:
        return None
    ka, kb = sh["half_keys"]
    ca, cb = sh["half_counts"]
    common = [u for u in ca if u in cb and ka.get(u) is not None and kb.get(u) is not None]
    if len(common) < 2:
        return None
    w = np.array([ca[u] + cb[u] for u in common], float)
    letters = sorted({ka[u] for u in common} | {kb[u] for u in common})
    li = {l: i for i, l in enumerate(letters)}
    a = np.array([li[ka[u]] for u in common])
    b = np.array([li[kb[u]] for u in common])
    rng = np.random.default_rng(408)
    out = []
    for _ in range(B):
        idx = rng.integers(0, len(common), len(common))
        ww, aa, bb = w[idx], a[idx], b[idx]
        agree = (ww * (aa == bb)).sum() / ww.sum()
        qa = np.bincount(aa, ww, len(letters)) / ww.sum()
        qb = np.bincount(bb, ww, len(letters)) / ww.sum()
        ch = float((qa * qb).sum())
        out.append((agree - ch) / (1 - ch))
    return [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))]


def load():
    best = {}

    def put(r, kind, cfg):
        tg = r["tag"]
        k = (tg["text"], tg["model"], tg["fold"], cfg, kind)
        if k not in best or r["solver_objective_fit"] > best[k]["solver_objective_fit"]:
            best[k] = r
    for p in sorted((HERE / "runs2").glob("*.json")):
        if p.name.startswith("texts2"):
            continue
        r = json.loads(p.read_text(encoding="utf-8"))
        put(r, r["tag"]["kind"], r["tag"]["variant"])
    for t in NULL_TEXTS:
        for p in sorted((HERE / "runs").glob(f"{t}__*__A.json")):
            r = json.loads(p.read_text(encoding="utf-8"))
            if r.get("split_half"):
                put(r, "null", "A")
    return best


def row(k, r):
    sh = r.get("split_half") or {}
    return {"text": k[0], "model": k[1], "fold": k[2], "config": k[3], "kind": k[4], "kappa": sh.get("kappa"),
            "chance": sh.get("chance"), "agree": sh.get("agree"), "n_units_compared": sh.get("n_units"),
            "share_units_compared": (sh.get("n_units") or 0) / max(r.get("n_units") or 1, 1),
            "kappa_ci95": kappa_ci(r), "acc": r.get("text_acc_dev"), "seed": r.get("solver_seed"),
            "run_id": r.get("run_id")}


def rule(rows, cfg):
    R = [x for x in rows if x["config"] == cfg and x["kappa"] is not None]
    bad = [x for x in R if x["kind"] in ("null", "wrong")]
    H = max(x["kappa"] for x in bad)
    hx = max(bad, key=lambda x: x["kappa"])
    hn = max((x for x in bad if x["kind"] == "null"), key=lambda x: x["kappa"])
    hw = max((x for x in bad if x["kind"] == "wrong"), key=lambda x: x["kappa"])
    per = defaultdict(dict)
    for x in R:
        if x["kind"] == "true":
            per[x["text"]][x["fold"]] = x["kappa"]
    sep = [t for t, d in per.items() if len(d) == 2 and min(d.values()) > H]
    L = min(min(per[t].values()) for t in sep) if sep else None
    thr = (H + L) / 2 if sep else None
    texts = {t: {"lang": lang_of(t), "size": size_of(t), "k_f0": per[t].get(0), "k_f1": per[t].get(1),
                 "pass_both": t in sep, "margin_min_fold": (min(per[t].values()) - thr) if thr is not None and len(per[t]) == 2 else None}
             for t in MATCHED2 if t in per}
    groups = defaultdict(list)
    for t, d in texts.items():
        groups[f"lang={d['lang']} size={d['size']}"].append(d["pass_both"])
    power = {g: {"n": len(v), "pass": sum(v), "has_power": all(v)} for g, v in sorted(groups.items())}
    return {"config": cfg, "H_max_null_or_wrong": H, "H_run": hx["run_id"], "max_null": hn["kappa"],
            "max_null_run": hn["run_id"], "max_wrong": hw["kappa"], "max_wrong_run": hw["run_id"],
            "n_null": sum(x["kind"] == "null" for x in R), "n_wrong": sum(x["kind"] == "wrong" for x in R),
            "L_min_separating_plant": L, "threshold": thr, "margin_each_side": (L - thr) if sep else None,
            "n_separating_texts": len(sep), "n_matched_texts": len(per), "separating": sep, "texts": texts,
            "power": power}


def f(x, d=2):
    return "NA" if x is None else (f"{x:+.{d}f}" if isinstance(x, float) else str(x))


def main():
    best = load()
    rows = [row(k, r) for k, r in sorted(best.items(), key=lambda kv: tuple(map(str, kv[0])))]
    rules = {c: rule(rows, c) for c in CONFIGS}
    chosen = max(CONFIGS, key=lambda c: (rules[c]["n_separating_texts"], rules[c]["margin_each_side"] or -9))
    out = {"chosen_config": chosen, "rules": rules, "rows": rows,
           "code_sha256": {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in
                           ("experiments/A4c-dev/analyze2.py", "experiments/A4c-dev/run2.py",
                            "experiments/A4c-dev/make_texts2.py", "src/voynich/solvers/hard2.py")}}
    (HERE / "analysis2.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    L = [f"# A4c-dev round 2 analysis (generated by analyze2.py)\n\nchosen config: **{chosen}**\n"]
    for c in CONFIGS:
        u = rules[c]
        L.append(f"\n## config {c}\nH (max null/wrong kappa) {f(u['H_max_null_or_wrong'])} ({u['H_run']}); "
                 f"max null {f(u['max_null'])} ({u['n_null']} null rows), max wrong {f(u['max_wrong'])} "
                 f"({u['n_wrong']} wrong rows); L {f(u['L_min_separating_plant'])}; threshold {f(u['threshold'], 3)}; "
                 f"margin each side {f(u['margin_each_side'], 3)}; separating texts {u['n_separating_texts']}/{u['n_matched_texts']}\n")
        L.append("\n| group | texts | pass both folds | power |\n|---|---|---|---|")
        for g, d in u["power"].items():
            L.append(f"| {g} | {d['n']} | {d['pass']} | {'yes' if d['has_power'] else 'no'} |")
        L.append("\n| text | kind | model | fold | kappa [95% CI] | chance | units compared (share) | acc |\n|---|---|---|---|---|---|---|---|")
        for x in rows:
            if x["config"] != c:
                continue
            ci = x["kappa_ci95"]
            cs = f" [{ci[0]:+.2f}, {ci[1]:+.2f}]" if ci else ""
            L.append(f"| {x['text']} | {x['kind']} | {x['model']} | {x['fold']} | {f(x['kappa'])}{cs} | "
                     f"{f(x['chance'])} | {x['n_units_compared']} ({x['share_units_compared']:.2f}) | {f(x['acc'])} |")
    (HERE / "analysis2.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    for c in CONFIGS:
        u = rules[c]
        print(c, {k: u[k] for k in ("H_max_null_or_wrong", "max_null", "max_wrong", "L_min_separating_plant",
                                    "threshold", "margin_each_side", "n_separating_texts", "n_matched_texts")})
        for t, d in u["texts"].items():
            print("   ", t, f(d["k_f0"]), f(d["k_f1"]), d["pass_both"])
    print("chosen", chosen)


if __name__ == "__main__":
    main()
