"""R-A3 check 2: key agreement (no text is read or decoded).

For each (text, a3_scheme, model): the unit scheme is fitted on ALL fit-skeleton pages of the text (shared unit
inventory, vocab by frequency as make_inputs). Four solves with the unchanged solver (cells.json config,
8 restarts): full stream seed 408 and 409; bifolio half A and half B (random halving of the bifolios, rng 408),
seed 408. Agreement = frequency-weighted share of units with the same assigned symbol (word space counted as a
symbol); for halves, only units with >= 5 occurrences in each half. Chance = sum_l q1(l) q2(l) (q = weighted
share of units given to symbol l by each key); kappa = (agree - chance) / (1 - chance).

Usage: uv run python keyagree.py solve   (runs missing solves, 4 workers, stops at 270 s; re-run to continue)
       uv run python keyagree.py summary
"""
from __future__ import annotations

import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

from common import HERE, SEED, cell, dump_json, encode, lm_for, load_json, text_pages, unit_scheme

LIMIT = 270
OUT = HERE / "runs" / "keyagree"
B64, B16, B32 = ("bpe64__drop-lm-spaced__edges-keep__as_written", "bpe16__drop-lm-spaced__edges-keep__as_written",
                 "bpe32__drop-lm-spaced__edges-keep__as_written")
NONE = "none__drop-lm-spaced__edges-keep__as_written"
CELLS = [  # (group, text, scheme, model)
    ("manuscript", "ms_fit", B64, "latin-novowel"), ("manuscript", "ms_fit", B16, "old_french-novowel"),
    ("manuscript", "ms_fit", B32, "old_french-novowel"),
    ("real_reading", "plant_verbose_latin", B64, "latin"), ("real_reading", "plant_verbose_italian", B64, "italian"),
    ("real_reading", "plant_homophonic_latin", NONE, "latin"),
    ("real_reading", "plant_nomenclator_italian", NONE, "italian"),
    ("empty_pass", "plant_naibbe_latin", B64, "latin-novowel"), ("empty_pass", "plant_naibbe_latin", B32, "latin-novowel"),
    ("empty_pass", "plant_naibbe_italian_s409", B32, "old_french-novowel"),
    ("empty_pass", "plant_nomenclator_latin", B64, "latin-novowel"),
    ("empty_pass", "plant_slotted_italian", B32, "old_french-novowel"),
    ("empty_pass", "plant_slotted_italian", B64, "old_french-novowel"),
    ("empty_pass", "plant_slotted_latin", B32, "latin-novowel"),
    ("null", "null_tokmarkov", B64, "latin-novowel"), ("null", "null_tokmarkov", B16, "old_french-novowel"),
    ("null", "null_tokmarkov", B32, "old_french-novowel"), ("null", "null_line_shuffle", B16, "old_french-novowel"),
    ("null", "null_glyph_markov", B64, "latin-novowel"),
]
VARIANTS = ["full_s408", "full_s409", "halfA_s408", "halfB_s408"]


def halves(pages):
    bifs = sorted({p.bifolio for p in pages})
    perm = np.random.default_rng(SEED).permutation(len(bifs))
    a = {bifs[i] for i in perm[: len(bifs) // 2]}
    return [p for p in pages if p.bifolio in a], [p for p in pages if p.bifolio not in a]


def fname(text, sch, model, var):
    return OUT / "solves" / f"{text}__{sch}__{model}__{var}.json"


def solve_one(text, sch, model, var):
    from voynich.solvers.homophonic import solve
    t0 = time.time()
    pages = text_pages(text)
    A, B = halves(pages)
    full, (la, lb), vocab, sp, _ = encode(unit_scheme(sch), pages, [A, B])
    lines = {"full": full, "halfA": la, "halfB": lb}[var.split("_")[0]]
    seed = int(var.split("_s")[1])
    c = cell(sch, model)
    V = len(vocab)
    lines = [[u for u in ln if u < V] for ln in lines]
    lines = [ln for ln in lines if ln]
    key = solve(lines, lm_for(c["lm_file"]), dict(c["config"]), np.random.default_rng(seed))
    m = next(iter(key.maps.values()))
    cnt = Counter(u for ln in lines for u in ln)
    cfull = Counter(u for ln in full for u in ln)
    out = {"text": text, "a3_scheme": sch, "model": model, "variant": var, "seed": seed, "V": V, "space_unit": sp,
           "map": {str(k): v for k, v in m.items()}, "count_here": {str(k): v for k, v in cnt.items()},
           "count_full": {str(k): v for k, v in cfull.items()}, "score": key.score,
           "restart_scores": key.restart_scores, "seconds": time.time() - t0}
    dump_json(fname(text, sch, model, var), out)
    return text, sch[:6], model, var, round(out["seconds"], 1)


def agree(k1, k2, w, mask=None):
    units = [u for u in w if u in k1["map"] and u in k2["map"] and (mask is None or mask(u))]
    W = sum(w[u] for u in units)
    if W == 0:
        return None
    a = sum(w[u] for u in units if k1["map"][u] == k2["map"][u]) / W
    q1, q2 = Counter(), Counter()
    for u in units:
        q1[str(k1["map"][u])] += w[u] / W
        q2[str(k2["map"][u])] += w[u] / W
    ch = sum(q1[l] * q2[l] for l in q1)
    # weighted agreement excluding the word-space symbol (letters only)
    ul = [u for u in units if k1["map"][u] != " " and k2["map"][u] != " "]
    Wl = sum(w[u] for u in ul)
    al = sum(w[u] for u in ul if k1["map"][u] == k2["map"][u]) / Wl if Wl else None
    return {"agree": a, "chance": ch, "kappa": (a - ch) / (1 - ch) if ch < 1 else None, "agree_letters_only": al,
            "n_units": len(units), "weight": W}


def summary():
    rows = []
    for grp, t, s, m in CELLS:
        ks = {v: load_json(fname(t, s, m, v)) for v in VARIANTS if fname(t, s, m, v).exists()}
        row = {"group": grp, "text": t, "a3_scheme": s, "model": m, "variants_done": sorted(ks)}
        if "full_s408" in ks and "full_s409" in ks:
            w = {u: c for u, c in ks["full_s408"]["count_full"].items()}
            row["seed"] = agree(ks["full_s408"], ks["full_s409"], w)
        if "halfA_s408" in ks and "halfB_s408" in ks:
            ka, kb = ks["halfA_s408"], ks["halfB_s408"]
            w = ka["count_full"]
            row["halves"] = agree(ka, kb, w, mask=lambda u: ka["count_here"].get(u, 0) >= 5
                                  and kb["count_here"].get(u, 0) >= 5)
        rows.append(row)
    dump_json(HERE / "runs" / "keyagree_summary.json", {"seed": SEED, "rows": rows,
                                                       "definition": __doc__.split("Usage")[0]})
    for r in rows:
        f = lambda d: "na" if not d else f"{d['agree']:.3f}/k{d['kappa']:.3f}/L{(d['agree_letters_only'] or 0):.3f}"
        print(f"{r['group']:12s} {r['text']:28s} {r['a3_scheme'][:5]} {r['model']:18s} seed {f(r.get('seed'))}  "
              f"halves {f(r.get('halves'))}")


def main():
    if sys.argv[1] == "summary":
        return summary()
    t0 = time.time()
    jobs = [(t, s, m, v) for _, t, s, m in CELLS for v in VARIANTS if not fname(t, s, m, v).exists()]
    print(len(jobs), "solves to do", flush=True)
    ex = ProcessPoolExecutor(max_workers=4)
    futs = [ex.submit(solve_one, *j) for j in jobs]
    try:
        for f in as_completed(futs, timeout=LIMIT):
            print(f.result(), flush=True)
    except Exception as e:
        print("stopped:", type(e).__name__, e, flush=True)
    for f in futs:
        f.cancel()
    ex.shutdown(wait=False, cancel_futures=True)
    print(f"done {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
