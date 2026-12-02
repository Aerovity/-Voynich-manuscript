"""A4c-dev analysis: per (text, model, fold, variant) pick the solver seed with the best TRAINING objective, then
statistics that do not need D < 0, then a rule search. Writes analysis.json; prints markdown tables.

Statistics for a (text, model, fold) under config A:
  D, D_hi (upper 95%), nativeness, acc (plants), kappa (split-half), spec = D(model) - median D over the models of
  OTHER language groups, excess = D(model) - D(token-Markov null of the text, same model, same fold).
Rule units: matched plant at its TRUE model (must pass, both folds); wrong language = matched plant at german and at
the other Romance model (must not pass); nulls at EVERY model (must not pass; stricter than "best model only").
"""
from __future__ import annotations

import json
import statistics
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from make_texts import MATCHED, NULL_TEXTS  # noqa: E402

GROUP = {"latin": "latin", "latin_nv": "latin", "italian": "italian", "italian_nv": "italian", "german": "german",
         "old_french": "old_french", "hebrew": "hebrew"}
MODELS = list(GROUP)


def lang(t):
    return "latin" if "latin" in t else "italian"


def load():
    best = {}
    for p in (HERE / "runs").glob("*.json"):
        if p.name.startswith(("SMOKE", "texts_")) or p.name == "analysis.json":
            continue
        r = json.loads(p.read_text(encoding="utf-8"))
        t = r["tag"]
        k = (t["text"], t["model"], t["fold"], t["variant"])
        if k not in best or r["solver_objective_fit"] > best[k]["solver_objective_fit"]:
            best[k] = r
    return best


def stats(best, variant="A"):
    S = {}
    for (text, m, f, v), r in best.items():
        if v != variant or text.startswith("tm_"):
            continue
        others = [best[(text, m2, f, v)]["gap_to_ngram"] for m2 in MODELS
                  if GROUP[m2] != GROUP[m] and (text, m2, f, v) in best]
        tm = best.get((f"tm_{text}", m, f, "A"))
        sh = r.get("split_half") or {}
        S[(text, m, f)] = {"D": r["gap_to_ngram"], "D_lo": r["gap_to_ngram_ci95"][0], "D_hi": r["gap_to_ngram_ci95"][1],
                           "nat": r["nativeness"], "acc": r.get("text_acc_dev"), "kappa": sh.get("kappa"),
                           "agree": sh.get("agree"), "chance": sh.get("chance"),
                           "spec": r["gap_to_ngram"] - statistics.median(others) if len(others) >= 3 else None,
                           "excess": r["gap_to_ngram"] - tm["gap_to_ngram"] if tm else None, "seed": r["solver_seed"]}
    return S


def units(S):
    U = {"pass": [], "wrong": [], "null": []}
    for (text, m, f), s in S.items():
        if text in MATCHED:
            if m == lang(text):
                U["pass"].append(((text, m, f), s))
            elif m in ("german", "italian" if lang(text) == "latin" else "latin"):
                U["wrong"].append(((text, m, f), s))
        elif text in NULL_TEXTS:
            U["null"].append(((text, m, f), s))
    return U


# statistic -> direction (+1: pass if value > thr; -1: pass if value < thr)
STATS = {"D": -1, "D_hi": -1, "nat": -1, "kappa": +1, "spec": -1, "excess": -1}


def ok(s, st, thr):
    v = s.get(st)
    return v is not None and (v > thr if STATS[st] > 0 else v < thr)


def search(U):
    """Single and two-statistic AND rules. For each statistic the threshold is set at the midpoint between the
    k-th best must-pass value and the nearest must-not-pass value; report how many must-pass (text) pass both folds."""
    out = []
    neg = U["wrong"] + U["null"]
    cands = {}
    for st, d in STATS.items():
        vals = sorted({s[st] for _, s in U["pass"] + neg if s.get(st) is not None})
        cands[st] = [(a + b) / 2 for a, b in zip(vals, vals[1:])]
    rules = [((st,),) for st in STATS] + [((a, b),) for a, b in combinations(STATS, 2)]
    for (sts,) in rules:
        grids = [cands[s] for s in sts]
        import itertools
        best = None
        for thrs in itertools.product(*grids):
            if any(all(ok(s, st, th) for st, th in zip(sts, thrs)) for _, s in neg):
                continue
            pt = defaultdict(int)
            for (t, m, f), s in U["pass"]:
                pt[t] += all(ok(s, st, th) for st, th in zip(sts, thrs))
            n2 = sum(v == 2 for v in pt.values())
            if best is None or n2 > best[0]:
                best = (n2, thrs)
        if best:
            out.append({"stats": sts, "thr": best[1], "n_plants_both_folds": best[0]})
    return sorted(out, key=lambda r: -r["n_plants_both_folds"])


def margins(U, sts, thrs):
    res = {}
    for st, th in zip(sts, thrs):
        d = STATS[st]
        pv = [s[st] for _, s in U["pass"] if s.get(st) is not None]
        nv = [s[st] for _, s in U["wrong"] + U["null"] if s.get(st) is not None]
        res[st] = {"thr": th, "worst_passing_plant": (min(pv) if d > 0 else max(pv)) if pv else None,
                   "best_null_or_wrong": (max(nv) if d > 0 else min(nv)) if nv else None}
    return res


def fmt(x, d=2):
    return "-" if x is None else f"{x:+.{d}f}" if isinstance(x, float) else str(x)


def main():
    best = load()
    S = stats(best)
    U = units(S)
    print("| unit | text | model | fold | D [95% CI] | nat | acc | kappa | spec | excess |\n|---|---|---|---|---|---|---|---|---|---|")
    for g in ("pass", "wrong", "null"):
        for (t, m, f), s in sorted(U[g]):
            print(f"| {g} | {t.replace('plant_naibbe_hard_', '')} | {m} | {f} | {fmt(s['D'])} [{fmt(s['D_lo'])}, {fmt(s['D_hi'])}] | "
                  f"{fmt(s['nat'])} | {fmt(s['acc'])} | {fmt(s['kappa'])} | {fmt(s['spec'])} | {fmt(s['excess'])} |")
    rules = search(U)
    print("\nrules (best first):")
    for r in rules[:8]:
        print(r["stats"], [round(x, 3) for x in r["thr"]], r["n_plants_both_folds"], margins(U, r["stats"], r["thr"]))
    print("\nvariants (true model, acc / D / nat, mean over 8 plants x 2 folds):")
    for v in ("A", "o4", "mc3", "long", "all"):
        rows = [r for (t, m, f, vv), r in best.items() if vv == v and t in MATCHED and m == lang(t)]
        if rows:
            print(v, len(rows), round(statistics.mean(r["text_acc_dev"] for r in rows), 3),
                  round(statistics.mean(r["gap_to_ngram"] for r in rows), 3), round(statistics.mean(r["nativeness"] for r in rows), 3),
                  "min acc", round(min(r["text_acc_dev"] for r in rows), 3))
    (HERE / "analysis.json").write_text(json.dumps({"stats_A": {"|".join(map(str, k)): v for k, v in S.items()},
                                                     "rules": rules}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
