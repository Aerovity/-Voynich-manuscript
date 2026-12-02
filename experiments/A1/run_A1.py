"""A1 run script. Stages (each writes experiments/A1/runs/<stage>_<view>.json):

  fitsolve   main (B_fit -> A_fit model) and reverse (A_fit -> B_fit model) keys; fit only
  plants     10 planted permutations of A half 2 solved onto a model of A half 1; fit only
  shuffles   10 within-line shuffles of B_fit solved onto the A model; fit only
  corpus     unrelated_source (relabelled Latin -> A model) and related_not_substituted
             (Italian -> Latin model); corpora + fit sizes only
  validate   THE validation call: loads the validation split once and scores every stored key

usage: uv run python experiments/A1/run_A1.py <stage> [--view composite|atomic] [--smoke]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

from voynich.data import data_hashes, filter_pages, lines, load_pages
from voynich.glyphs import to_glyphs
from voynich.leaves import A1

SEED = 408
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "experiments" / "A1"
RUNS = OUT / "runs"
RESTARTS, SWAPS, T0, T1 = 50, 20000, 1.0, 0.01


def meta() -> dict:
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return {"seed": SEED, "git_head": head, "data_hashes": data_hashes(),
            "time": dt.datetime.now().isoformat(timespec="seconds"),
            "solver": {"restarts": RESTARTS, "swaps": SWAPS, "t0": T0, "t1": T1}}


def save(name: str, obj: dict) -> None:
    RUNS.mkdir(parents=True, exist_ok=True)
    p = RUNS / f"{name}.json"
    with open(p, "w", encoding="utf-8", newline="") as f:
        json.dump(obj, f, indent=1)
    print("wrote", p)


def load(name: str) -> dict:
    with open(RUNS / f"{name}.json", encoding="utf-8", newline="") as f:
        return json.load(f)


def voy(pages, cur: str, view: str):
    """Paragraph lines of Currier `cur` as glyph lists, with each line's bifolio."""
    stream, bif = [], []
    for p in filter_pages(pages, currier=cur):
        for toks in lines([p], kinds=["paragraph"]):
            line = [to_glyphs(t, view) for t in toks if t]
            line = [t for t in line if t]
            if line:
                stream.append(line)
                bif.append(p.bifolio)
    return stream, bif


def counts(stream) -> Counter:
    return Counter(g for l in stream for t in l for g in t)


def fit_data(view: str):
    fit = load_pages("fit")
    A, Abif = voy(fit, "A", view)
    B, Bbif = voy(fit, "B", view)
    sp, pooled = A1.build_space([counts(A), counts(B)])
    return sp, pooled, A1.encode(A, sp), Abif, A1.encode(B, sp), Bbif


def key_json(key, sp) -> dict:
    return {"key": [int(k) for k in key], "map": {sp.labels[g]: sp.labels[int(key[g])] for g in range(sp.q)}}


def solve(T, src, sp, tgt, smoke, seed=SEED):
    r, s = (4, 1000) if smoke else (RESTARTS, SWAPS)
    t = time.time()
    res = A1.solve(T, src, sp, A1.glyph_counts(tgt, sp.S), restarts=r, n_swaps=s, t0=T0, t1=T1, seed=seed)
    res["seconds"] = round(time.time() - t, 1)
    return res


def model(stream, sp):
    return A1.dense_table(A1.fit_lm(stream, sp), sp)


def h(T, stream, sp, key=None):
    return A1.bits_per_symbol(T, A1.grams(stream, sp), sp.identity() if key is None else np.asarray(key))


# ------------------------------------------------------------------ stages


def stage_fitsolve(view, smoke):
    sp, pooled, A, _, B, _ = fit_data(view)
    TA, TB = model(A, sp), model(B, sp)
    out = {"stage": "fitsolve", "view": view, "smoke": smoke, **meta(), "labels": sp.labels,
           "pooled_to_OTHER": pooled, "q": sp.q, "coding_table": sp.coding_table()}
    for name, src, T_tgt, T_self, tgt in (("main", B, TA, TB, A), ("reverse", A, TB, TA, B)):
        res = solve(T_tgt, src, sp, tgt, smoke)
        k = res["key"]
        out[name] = {**key_json(k, sp), "fit_score_bits": res["score"], "identity_score_bits": res["identity_score"],
                     "n_symbols": res["n_symbols"], "restart_scores": res["scores"],
                     "n_restarts_reaching_best_key": res["n_same_as_best"], "seconds": res["seconds"],
                     "H_id_fit": h(T_tgt, src, sp), "H_perm_fit": h(T_tgt, src, sp, k),
                     "H_self_fit_insample": h(T_self, src, sp),
                     "key_change_fit": A1.key_change(k, A1.glyph_counts(src, sp.S), sp)}
        o = out[name]
        o["closure_fit_insample"] = A1.closure(o["H_id_fit"], o["H_perm_fit"], o["H_self_fit_insample"])
        print(name, {x: o[x] for x in ("H_id_fit", "H_perm_fit", "H_self_fit_insample", "closure_fit_insample", "seconds")})
    save(f"fitsolve_{view}" + ("_smoke" if smoke else ""), out)


def plant_halves(A, Abif):
    bifs = sorted(set(Abif))
    rng = np.random.default_rng(SEED)
    perm = list(rng.permutation(len(bifs)))
    h1 = {bifs[i] for i in perm[: len(bifs) // 2]}
    H1 = [l for l, b in zip(A, Abif) if b in h1]
    H2 = [l for l, b in zip(A, Abif) if b not in h1]
    return sorted(h1), H1, H2


def stage_plants(view, smoke):
    sp, _, A, Abif, _, _ = fit_data(view)
    h1, H1, H2 = plant_halves(A, Abif)
    T1m = model(H1, sp)
    out = {"stage": "plants", "view": view, "smoke": smoke, **meta(), "half1_bifolios": h1,
           "labels": sp.labels, "plants": []}
    rng = np.random.default_rng(SEED + 1)
    sigmas = [A1.random_perm_key(sp, rng) for _ in range(10)]
    for i in RANGE if not smoke else range(2):
        sigma = sigmas[i]
        cipher = A1.apply_key(H2, sigma)
        res = solve(T1m, cipher, sp, H1, smoke, seed=SEED + 10 + i)
        k = res["key"]
        rec = A1.recovery_share(k, sigma, A1.glyph_counts(H2, sp.S), sp)
        p = {"sigma": [int(x) for x in sigma], "key": [int(x) for x in k], "recovery_half2": rec,
             "H_id_half2": h(T1m, cipher, sp), "H_perm_half2": h(T1m, cipher, sp, k), "seconds": res["seconds"]}
        p["index"] = i
        out["plants"].append(p)
        print("plant", i, {x: p[x] for x in ("recovery_half2", "H_id_half2", "H_perm_half2", "seconds")})
    out["n_recovery_ge_0.9_half2"] = sum(p["recovery_half2"] >= 0.9 for p in out["plants"])
    save(f"plants_{view}_{RANGE.start}-{RANGE.stop - 1}" + ("_smoke" if smoke else ""), out)


def stage_shuffles(view, smoke):
    sp, _, A, _, B, _ = fit_data(view)
    TA = model(A, sp)
    out = {"stage": "shuffles", "view": view, "smoke": smoke, **meta(), "labels": sp.labels, "shuffles": []}
    rng = np.random.default_rng(SEED + 2)
    shuffled = [A1.shuffle_within_lines(B, rng) for _ in range(10)]
    for i in RANGE if not smoke else range(2):
        Bs = shuffled[i]
        res = solve(TA, Bs, sp, A, smoke, seed=SEED + 100 + i)
        k = res["key"]
        s = {"key": [int(x) for x in k], "H_id_fit": h(TA, Bs, sp), "H_perm_fit": h(TA, Bs, sp, k),
             "key_change_fit": A1.key_change(k, A1.glyph_counts(B, sp.S), sp), "seconds": res["seconds"]}
        s["index"] = i
        out["shuffles"].append(s)
        print("shuffle", i, {x: s[x] for x in ("H_id_fit", "H_perm_fit", "seconds")})
    save(f"shuffles_{view}_{RANGE.start}-{RANGE.stop - 1}" + ("_smoke" if smoke else ""), out)


def read_corpus(lang: str) -> list[str]:
    p = ROOT / "data" / "corpora" / lang / "norm.txt"
    with open(p, encoding="utf-8", newline="") as f:
        return f.read().split()


def reline(tokens, struct, start):
    """Cut `tokens` from `start` into lines with the token counts of `struct` (a stream)."""
    out, i = [], start
    for line in struct:
        n = len(line)
        out.append([list(t) for t in tokens[i:i + n]])
        i += n
    return out, i


def stage_corpus(view, smoke):
    sp, _, A, _, B, _ = fit_data(view)
    TA = model(A, sp)
    out = {"stage": "corpus", "view": view, "smoke": smoke, **meta(),
           "note": "val chunks sized like B_fit (not B_val) so that no validation data is read before the plant gate"}
    # unrelated_source: Latin relabelled with random glyph labels
    lat = read_corpus("latin")
    lf, i = reline(lat, B, 0)
    lv, _ = reline(lat, B, i)
    lc = counts(lf)
    letters = sorted((c for c, n in lc.items() if n >= 5), key=lambda c: (-lc[c], c))
    rng = np.random.default_rng(SEED + 3)
    targets = rng.permutation(sp.q)[: len(letters)]
    lab = {c: sp.labels[int(t)] for c, t in zip(letters, targets)}
    to_lab = lambda st: [[[lab.get(ch, "\x00other") for ch in t] for t in l] for l in st]  # noqa: E731
    LF, LV = A1.encode(to_lab(lf), sp), A1.encode(to_lab(lv), sp)
    res = solve(TA, LF, sp, A, smoke, seed=SEED + 200)
    TL = model(LF, sp)
    u = {"letters": len(letters), "H_id": h(TA, LV, sp), "H_perm": h(TA, LV, sp, res["key"]),
         "H_self": h(TL, LV, sp), "H_id_fit": h(TA, LF, sp), "H_perm_fit": h(TA, LF, sp, res["key"]),
         "key": [int(x) for x in res["key"]], "seconds": res["seconds"]}
    u["closure"] = A1.closure(u["H_id"], u["H_perm"], u["H_self"])
    out["unrelated_source"] = u
    print("unrelated", {x: u[x] for x in ("H_id", "H_perm", "H_self", "closure", "seconds")})
    # related_not_substituted: Italian onto a Latin model of A_fit's training size
    ita = read_corpus("italian")
    lt, _ = reline(lat, A, 600000)
    itf, j = reline(ita, B, 0)
    itv, _ = reline(ita, B, j)
    sp2, pooled2 = A1.build_space([counts(lt), counts(itf)])
    LT, IF, IV = A1.encode(lt, sp2), A1.encode(itf, sp2), A1.encode(itv, sp2)
    TLat, TIt = model(LT, sp2), model(IF, sp2)
    res2 = solve(TLat, IF, sp2, LT, smoke, seed=SEED + 300)
    r = {"q": sp2.q, "pooled": pooled2, "H_id": h(TLat, IV, sp2), "H_perm": h(TLat, IV, sp2, res2["key"]),
         "H_self": h(TIt, IV, sp2), "key_change": A1.key_change(res2["key"], A1.glyph_counts(IF, sp2.S), sp2),
         "seconds": res2["seconds"]}
    r["closure"] = A1.closure(r["H_id"], r["H_perm"], r["H_self"])
    out["related_not_substituted"] = r
    print("related", {x: r[x] for x in ("H_id", "H_perm", "H_self", "closure", "seconds")})
    save(f"corpus_{view}" + ("_smoke" if smoke else ""), out)


def collect(prefix: str, field: str) -> list:
    items = []
    for p in sorted(RUNS.glob(f"{prefix}_*.json")):
        if "smoke" in p.name:
            continue
        with open(p, encoding="utf-8", newline="") as f:
            items += json.load(f)[field]
    return sorted(items, key=lambda d: d["index"])


def bits_lp(T, stream, sp, groups, key=None):
    G, g = A1.grams(stream, sp, groups)
    k = sp.identity() if key is None else np.asarray(key)
    return A1.pos_logp(T, G, k), g


def validate_view(view: str, val_pages) -> dict:
    fs = load(f"fitsolve_{view}")
    sp, pooled, A, Abif, B, Bbif = fit_data(view)
    assert sp.labels == fs["labels"]
    TA, TB = model(A, sp), model(B, sp)
    Av, Avbif = voy(val_pages, "A", view)
    Bv, Bvbif = voy(val_pages, "B", view)
    Av, Bv = A1.encode(Av, sp), A1.encode(Bv, sp)
    out = {"view": view, "q": sp.q, "pooled_to_OTHER": pooled,
           "sizes": {"A_fit_lines": len(A), "B_fit_lines": len(B), "A_val_lines": len(Av), "B_val_lines": len(Bv),
                     "B_val_glyphs": int(A1.glyph_counts(Bv, sp.S).sum()), "B_val_bifolios": len(set(Bvbif)),
                     "A_val_bifolios": len(set(Avbif))}}

    def direction(name, src_v, src_bif, T_tgt, T_self, key, src_fit):
        lid, g = bits_lp(T_tgt, src_v, sp, src_bif)
        lpm, _ = bits_lp(T_tgt, src_v, sp, src_bif, key)
        lse, _ = bits_lp(T_self, src_v, sp, src_bif)
        d = {"H_id": float(-lid.mean()), "H_perm": float(-lpm.mean()), "H_self": float(-lse.mean()),
             "n_predicted_symbols": int(len(lid))}
        d["closure"] = A1.closure(d["H_id"], d["H_perm"], d["H_self"])
        d["closure_ci95"], d["n_bifolios"] = A1.bootstrap_closure(lid, lpm, lse, g, 500, SEED)
        d["key_change_val"] = A1.key_change(np.asarray(key), A1.glyph_counts(src_v, sp.S), sp)
        d["key_change_fit"] = A1.key_change(np.asarray(key), A1.glyph_counts(src_fit, sp.S), sp)
        d["closure_fit_insample"] = fs[name]["closure_fit_insample"]
        d["H_fit"] = {x: fs[name][x] for x in ("H_id_fit", "H_perm_fit", "H_self_fit_insample")}
        d["gain_bits_total"] = (d["H_id"] - d["H_perm"]) * d["n_predicted_symbols"]
        d["flexibility_bits_log2_q_factorial"] = A1.log2_factorial(sp.q)
        d["gain_exceeds_flexibility"] = bool(d["gain_bits_total"] > d["flexibility_bits_log2_q_factorial"])
        return d

    out["main_B_onto_A"] = direction("main", Bv, Bvbif, TA, TB, fs["main"]["key"], B)
    out["reverse_A_onto_B"] = direction("reverse", Av, Avbif, TB, TA, fs["reverse"]["key"], A)
    m = out["main_B_onto_A"]
    sh = collect(f"shuffles_{view}", "shuffles")
    out["shuffled"] = [{"index": s["index"], "closure": A1.closure(m["H_id"], h(TA, Bv, sp, s["key"]), m["H_self"]),
                        "H_perm": h(TA, Bv, sp, s["key"])} for s in sh]
    pl = collect(f"plants_{view}", "plants")
    if pl:
        _, H1, H2 = plant_halves(A, Abif)
        T1m = model(H1, sp)
        pres = []
        for p in pl:
            sig, k = np.asarray(p["sigma"]), np.asarray(p["key"])
            Avs = A1.apply_key(Av, sig)
            Tself = model(A1.apply_key(H2, sig), sp)
            r = {"index": p["index"], "recovery_half2": p["recovery_half2"],
                 "recovery_A_val": A1.recovery_share(k, sig, A1.glyph_counts(Av, sp.S), sp),
                 "H_id": h(T1m, Avs, sp), "H_perm": h(T1m, Avs, sp, k), "H_self": h(Tself, Avs, sp)}
            r["closure"] = A1.closure(r["H_id"], r["H_perm"], r["H_self"])
            r["pass"] = bool(r["recovery_A_val"] >= 0.9 and r["closure"] >= 0.9)
            pres.append(r)
        out["plant"] = {"plants": pres, "n_pass": sum(r["pass"] for r in pres), "n": len(pres),
                        "passes": sum(r["pass"] for r in pres) >= 9 and len(pres) == 10}
    return out


def verdict(v: dict, corpus: dict) -> dict:
    m = v["main_B_onto_A"]
    if not v.get("plant", {}).get("passes", False):
        return {"verdict": "no power", "reason": "plant control failed or missing"}
    kc = m["key_change_val"]
    c, lo = m["closure"], m["closure_ci95"][0]
    ctrl = {"shuffled_max": max(s["closure"] for s in v["shuffled"]),
            "unrelated_source": corpus["unrelated_source"]["closure"],
            "related_not_substituted": corpus["related_not_substituted"]["closure"]}
    moved = kc["glyphs_moved"] >= 3 and kc["share_occurrences_moved"] >= 0.05
    if kc["share_occurrences_moved"] < 0.05 or c < 0.20:
        vd = "killed"
    elif moved and c >= 0.5 and lo > 0.3 and all(c - x >= 0.20 for x in ctrl.values()) and m["gain_exceeds_flexibility"]:
        vd = "shows_life"
    else:
        vd = "weakened_or_indeterminate"
    return {"verdict": vd, "controls_used": ctrl, "key_moves_enough": moved, "closure": c, "closure_lo": lo}


def stage_validate(view, smoke):
    pf = OUT / "result.json"
    calls = [json.load(open(p, encoding="utf-8")) for p in sorted(RUNS.glob("validation_call_*.json"))]
    if len(calls) >= 3:
        raise SystemExit("validation budget (3) exhausted")
    gate = collect("plants_composite", "plants")
    if len(gate) != 10 or sum(p["recovery_half2"] >= 0.9 for p in gate) < 9:
        raise SystemExit("plant gate on fit (half 2) not passed; validation not run")
    calls.append({"n": len(calls) + 1, "time": dt.datetime.now().isoformat(timespec="seconds"),
                  "what": "score stored keys (main, reverse, 10 shuffles, 10 plants) on validation; composite + atomic if present"})
    with open(RUNS / f"validation_call_{len(calls)}.json", "w", encoding="utf-8", newline="") as f:
        json.dump(calls[-1], f)
    val = load_pages("validation")
    corpus = load("corpus_composite")
    res = {"H_id_prereg": "A1", "prereg_commit": "ab31214", **meta(), "validation_calls": calls,
           "validation_calls_used": len(calls)}
    for vw in ("composite", "atomic"):
        if (RUNS / f"fitsolve_{vw}.json").exists():
            res[vw] = validate_view(vw, val)
    res["corpus_controls_composite"] = {k: corpus[k] for k in ("unrelated_source", "related_not_substituted", "note")}
    res["decision_composite"] = verdict(res["composite"], corpus)
    if "atomic" in res and (RUNS / "corpus_atomic.json").exists():
        res["decision_atomic_secondary"] = verdict(res["atomic"], load("corpus_atomic"))
    with open(pf, "w", encoding="utf-8", newline="") as f:
        json.dump(res, f, indent=1)
    fk = load("fitsolve_composite")
    with open(OUT / "key.json", "w", encoding="utf-8", newline="") as f:
        json.dump({"view": "composite", "direction": "B source glyph -> A label", "map": fk["main"]["map"],
                   "OTHER_pooled": fk["pooled_to_OTHER"], "coding_table": fk["coding_table"]}, f, indent=1)
    print(json.dumps(res["decision_composite"], indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage")
    ap.add_argument("--view", default="composite")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--stop", type=int, default=10)
    a = ap.parse_args()
    RANGE = range(a.start, a.stop)
    t = time.time()
    {"fitsolve": stage_fitsolve, "plants": stage_plants, "shuffles": stage_shuffles,
     "corpus": stage_corpus, "validate": stage_validate}[a.stage](a.view, a.smoke)
    print("total seconds", round(time.time() - t, 1))
    sys.exit(0)
