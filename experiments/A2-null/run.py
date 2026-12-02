"""A2 screen S2_nulls on the FIT split (prereg/A2.yaml). Never touches validation or locked pages.

Usage (each part is one run, one JSON in experiments/A2-null/parts/):
  uv run python experiments/A2-null/run.py part --corpus vms --view composite --scope all --draws 200 --chunk 0 --nchunks 3
  uv run python experiments/A2-null/run.py part --corpus plant_latin_05 --draws 50
  uv run python experiments/A2-null/run.py aggregate
Corpora: vms | plant_{latin,italian}_{05,15} (homophonic with 2 null glyphs) | mono_{latin,italian}.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from pathlib import Path

os.environ.setdefault("NUMBA_NUM_THREADS", "4")

import numpy as np  # noqa: E402

from voynich.data import data_hashes, filter_pages, lines, load_pages  # noqa: E402
from voynich.glyphs import to_glyphs  # noqa: E402
from voynich.screens.nulls import bh_reject, build_candidates, encode_corpus, evaluate, screen_candidate  # noqa: E402

SEED = 408
ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
PARTS = OUT / "parts"
# Cipher glyph inventory for plants: single characters that are not EVA letters, not composite
# outputs (C S T K P F N I E) and not atomic-regex specials.
PLANT_GLYPHS = list("ABDGHJLMOQRUVWXYZ0123456789#$%&")
NULL_FRAC = {"05": 0.05, "15": 0.15}


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception as e:  # pragma: no cover
        return f"unknown ({e})"


def fit_lines(scope: str) -> list[list[str]]:
    pages = load_pages("fit")
    if scope == "currier_A":
        pages = filter_pages(pages, currier="A")
    elif scope == "currier_B":
        pages = filter_pages(pages, currier="B")
    return lines(pages, kinds=["paragraph"])


def plant_lines(lang: str, mode: str) -> tuple[list[list[str]], dict]:
    """Cut the corpus text to the fit paragraph line/token counts and encipher it."""
    from voynich.ciphers import get_family

    shape = [len(l) for l in fit_lines("all")]
    text = (ROOT / "data" / "corpora" / lang / "norm.txt").read_text(encoding="utf-8")
    words = text.split()
    alphabet = sorted(set("".join(words)))
    need = sum(shape)
    words = words[:need]
    plain, k = [], 0
    for n in shape:
        plain.append(words[k:k + n])
        k += n
    rng = np.random.default_rng([SEED, 7])
    if mode == "mono":
        fam = get_family("mono")
        params = {"glyphs": PLANT_GLYPHS, "plain_alphabet": alphabet}
    else:
        f = NULL_FRAC[mode]
        fam = get_family("homophonic")
        params = {"glyphs": PLANT_GLYPHS, "plain_alphabet": alphabet, "n_nulls": 2,
                  "null_rate": f / (1 - f), "null_token_rate": 0.0}
    key = fam.random_key(rng, **params)
    cipher = fam.encode(plain, key, rng)
    info = {"family": fam.name, "params": {k: v for k, v in params.items() if k != "glyphs"},
            "glyphs": PLANT_GLYPHS, "n_plain_tokens": need}
    if mode != "mono":
        info["true_nulls"] = ["".join(u) if isinstance(u, (list, tuple)) else u for u in key.data["nulls"]]
    return cipher, info


def corpus_for(name: str, view: str, scope: str):
    info: dict = {}
    if name == "vms":
        L = fit_lines(scope)
    else:
        kind, lang, *rest = name.split("_")
        L, info = plant_lines(lang, "mono" if kind == "mono" else rest[0])
    return encode_corpus([[to_glyphs(t, view) for t in l] for l in L]), info


def run_part(a) -> None:
    t0 = time.time()
    c, info = corpus_for(a.corpus, a.view, a.scope)
    # candidate list: built on scope "all" of the same corpus and view (frequencies only)
    c_all = c if a.scope == "all" else corpus_for(a.corpus, a.view, "all")[0]
    cands = build_candidates(c_all)
    mine = [(i, x) for i, x in enumerate(cands) if i % a.nchunks == a.chunk]
    base = evaluate(c, None, 100, SEED)
    recs = []
    for i, cand in mine:
        rng = np.random.default_rng([SEED, i])
        recs.append(screen_candidate(c, cand, base, a.draws, rng, 100, SEED, stop_h=a.stop_h,
                                     time_budget_s=a.budget, cap_if_no_floor=a.cap))
        print(f"{cand.name}: {time.time() - t0:.0f}s", flush=True)
    out = {"task": "A2-null", "screen": "S2_nulls", "corpus": a.corpus, "view": a.view, "scope": a.scope,
           "chunk": a.chunk, "nchunks": a.nchunks, "n_candidates_total": len(cands),
           "candidates_all": [x.name for x in cands], "draws": a.draws, "stop_h": a.stop_h, "budget_s_per_candidate": a.budget, "cap_if_no_floor": a.cap, "n_shuffles": 100, "seed": SEED,
           "git_commit": git_commit(), "data_hashes": data_hashes(), "plant": info, "baseline": base,
           "records": recs, "runtime_s": time.time() - t0}
    PARTS.mkdir(exist_ok=True)
    fn = PARTS / f"{a.corpus}.{a.view}.{a.scope}.c{a.chunk}of{a.nchunks}.json"
    fn.write_text(json.dumps(out, indent=1), encoding="utf-8", newline="")
    print("wrote", fn, f"{time.time() - t0:.0f}s")


def decide(recs: list[dict], q: float = 0.10) -> None:
    """BH over all (candidate, statistic) tests of one corpus/view/scope; floor per statistic."""
    live = [r for r in recs if "skipped" not in r]
    for k in ("order_share", "lag_mi"):  # BH across candidates, separately per statistic
        rej = bh_reject([r[k]["p"] for r in live], q)
        for r, z in zip(live, rej):
            r[k]["bh_reject"] = bool(z)
            r[k]["z"] = (r[k]["excess_over_null"] / r[k]["null_sd"]) if r[k]["null_sd"] > 0 else 0.0
    for r in recs:
        if "skipped" in r:
            r["decision"] = "absent"
            continue
        sig = [k for k in ("order_share", "lag_mi") if r[k]["bh_reject"]]
        if any(r[k]["floor_met"] for k in sig):
            r["decision"] = "flag"
        elif sig:
            r["decision"] = "present, too small to act on"
        else:
            r["decision"] = "not significant"
        r["rank_key"] = max(r["order_share"]["z"], r["lag_mi"]["z"])


def _fmt(x: float) -> str:
    return f"{x:.4f}"


def write_summary(results: list[dict]) -> None:
    """summary.md: verdict line + ranked tables (generated; the verdict follows prereg decision rule)."""
    by = {(e["corpus"], e["view"], e["scope"]): e for e in results}
    plants = [e for e in results if e["corpus"].startswith("plant")]
    monos = [e for e in results if e["corpus"].startswith("mono")]
    plant_ok = bool(plants) and all(e["plant_check"]["all_flagged"] and e["plant_check"]["at_top"]
                                    for e in plants)
    mono_ok = bool(monos) and all(not e["flagged"] for e in monos)
    prim = by.get(("vms", "composite", "all"))
    if not (plant_ok and mono_ok):
        verdict = "NO POWER"
    elif prim and prim["flagged"]:
        verdict = "PASS"
    else:
        verdict = "FAIL"
    L = [f"# A2 S2_nulls (fit split) - verdict: {verdict}", "",
         f"Plant detected (all homophonic plants: both nulls ranked top and flagged): {plant_ok}; "
         f"mono controls flag nothing: {mono_ok}; manuscript (composite, all) flagged: "
         f"{prim['flagged'] if prim else 'not run'}.", "",
         "Deviations: Besag-Clifford sequential p (h=10, cap 1000 draws / time budget), BH per statistic; "
         "see worklog.md.", ""]
    for e in results:
        L += [f"## {e['corpus']} / {e['view']} / {e['scope']}  (draws made {e['draws_made_range']}, "
              f"max {e['max_draws']})", ""]
        if "plant_check" in e:
            L += [f"plant check: {e['plant_check']}", ""]
        L += ["| rank | candidate | share after | share null mean [95%] | p | lag MI after (before) | "
              "lag null mean [95%] | p | decision |", "|---|---|---|---|---|---|---|---|---|"]
        rk = {n: i + 1 for i, n in enumerate(e["ranking"])}
        for r in sorted([r for r in e["records"] if "skipped" not in r], key=lambda r: rk[r["candidate"]]):
            a, b = r["order_share"], r["lag_mi"]
            L.append(f"| {rk[r['candidate']]} | {r['candidate']} | {_fmt(a['after'])} | {_fmt(a['null_mean'])} "
                     f"[{_fmt(a['null_ci95'][0])}, {_fmt(a['null_ci95'][1])}] | {a['p']:.4f}"
                     f"{'*' if a['bh_reject'] else ''} | {_fmt(b['after'])} ({_fmt(b['before'])}) | "
                     f"{_fmt(b['null_mean'])} [{_fmt(b['null_ci95'][0])}, {_fmt(b['null_ci95'][1])}] | "
                     f"{b['p']:.4f}{'*' if b['bh_reject'] else ''} | {r['decision']} |")
        L.append("")
    (OUT / "summary.md").write_text("\n".join(L), encoding="utf-8", newline="")
    print("verdict", verdict)


def aggregate() -> None:
    groups: dict = {}
    meta = {}
    for fn in sorted(PARTS.glob("*.json")):
        d = json.loads(fn.read_text(encoding="utf-8"))
        key = (d["corpus"], d["view"], d["scope"])
        g = groups.setdefault(key, {"records": [], "draws": set(), "plant": d["plant"],
                                    "baseline": d["baseline"], "files": []})
        g["records"] += d["records"]
        g["draws"].add(d["draws"])
        g["files"].append(fn.name)
        meta = {k: d[k] for k in ("seed", "git_commit", "data_hashes", "n_shuffles")}
    results = []
    for (corpus, view, scope), g in sorted(groups.items()):
        decide(g["records"])
        ranked = sorted([r for r in g["records"] if "skipped" not in r], key=lambda r: -r["rank_key"])
        flagged = [r["candidate"] for r in ranked if r["decision"] == "flag"]
        entry = {"corpus": corpus, "view": view, "scope": scope, "max_draws": sorted(g["draws"]),
                 "draws_made_range": [min((r.get("draws_made", 0) for r in g["records"] if "skipped" not in r), default=0),
                                      max((r.get("draws_made", 0) for r in g["records"] if "skipped" not in r), default=0)],
                 "min_attainable_p": 1 / (min(g["draws"]) + 1), "baseline": g["baseline"],
                 "plant": g["plant"], "flagged": flagged, "ranking": [r["candidate"] for r in ranked],
                 "parts": g["files"], "records": g["records"]}
        if g["plant"].get("true_nulls"):
            tn = ["glyph:" + x for x in g["plant"]["true_nulls"]]
            pos = [entry["ranking"].index(x) + 1 if x in entry["ranking"] else None for x in tn]
            entry["plant_check"] = {"true_null_candidates": tn, "ranks": pos,
                                    "all_flagged": all(x in flagged for x in tn),
                                    "at_top": sorted(p for p in pos if p) == list(range(1, len(tn) + 1)),
                                    "false_flags": [x for x in flagged if x not in tn]}
        results.append(entry)
    out = {"task": "A2-null", "screen": "S2_nulls", "prereg": "prereg/A2.yaml", **meta, "results": results}
    (OUT / "result.json").write_text(json.dumps(out, indent=1), encoding="utf-8", newline="")
    print("wrote result.json")
    write_summary(results)
    for e in results:
        print(e["corpus"], e["view"], e["scope"], "draws", e["max_draws"], e["draws_made_range"], "flagged", e["flagged"],
              e.get("plant_check", ""))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["part", "aggregate"])
    ap.add_argument("--corpus", default="vms")
    ap.add_argument("--view", default="composite")
    ap.add_argument("--scope", default="all")
    ap.add_argument("--draws", type=int, default=50)
    ap.add_argument("--chunk", type=int, default=0)
    ap.add_argument("--nchunks", type=int, default=1)
    ap.add_argument("--stop-h", dest="stop_h", type=int, default=10)
    ap.add_argument("--cap", type=int, default=30, help="max draws if no floor is met")
    ap.add_argument("--budget", type=float, default=None, help="seconds per candidate")
    a = ap.parse_args()
    run_part(a) if a.mode == "part" else aggregate()
