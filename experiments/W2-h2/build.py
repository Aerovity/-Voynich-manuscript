"""W2-h2: matched plants and matched nulls. Stages (each writes its own output):

  uv run python experiments/W2-h2/build.py prep
  uv run python experiments/W2-h2/build.py search <group> <lang> [max_draws] [time_budget_s]
  uv run python experiments/W2-h2/build.py final <group> <lang>
  uv run python experiments/W2-h2/build.py nulls
  uv run python experiments/W2-h2/build.py manifest

groups: homophonic, verbose, nomenclator, slotted (numeral|fractionation); langs: latin, italian.
"""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
import time
import traceback
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from voynich.data import data_hashes, lines as page_lines, load_pages, pages_to_json  # noqa: E402
from voynich.harness import plants as P  # noqa: E402
from voynich.harness import nulls as N  # noqa: E402
from voynich.stats.fingerprint import COMPONENTS, fingerprint, fingerprint_distance  # noqa: E402

SEED = 408
EXP = ROOT / "experiments" / "W2-h2"
PLANT_DIR = ROOT / "data" / "processed" / "plants"
NULL_DIR = ROOT / "data" / "processed" / "nulls"
GROUPS = list(P.FAMILY_GROUPS)
LANGS = ["latin", "italian"]
SEARCH_TOKENS = 8000


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(ROOT), capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def wjson(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=float), encoding="utf-8", newline="")


def rjson(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def target():
    d = rjson(ROOT / "experiments" / "W2-a" / "fit_fingerprint.json")
    return d["target"], d["scale"]


def score(token_lines, shuffles: int) -> dict:
    t, s = target()
    fp = fingerprint(token_lines, view="composite", shuffles=shuffles, seed=SEED)
    d = fingerprint_distance(fp, t, s)
    return {"fingerprint": fp, "distance": d["distance"], "max_abs_z": d["max_abs_z"], "z": d["z"], "n": d["n"]}


# ---- prep -----------------------------------------------------------------------------------------------

def corpus(lang: str) -> dict:
    path = ROOT / "data" / "corpora" / lang / "norm.txt"
    with open(path, encoding="utf-8", newline="") as f:
        all_lines = f.read().splitlines()
    n = len(all_lines)
    lo = n // 2  # second half only: lines lo+1 .. n (1-based)
    words = [w for l in all_lines[lo:] for w in l.split()]
    c = Counter(words)
    letters = Counter(ch for w in words for ch in w)
    return {"path": str(path.relative_to(ROOT)), "sha256": sha256(path), "n_lines": n,
            "line_range_1based": [lo + 1, n], "words": words,
            "alphabet": sorted(letters), "letter_freqs": {a: letters[a] / sum(letters.values()) for a in letters},
            "vocab": [w for w, _ in sorted(c.items(), key=lambda x: (-x[1], x[0]))]}


def stage_prep():
    fit = load_pages("fit")
    inv = P.glyph_inventory(fit, 20)
    out = {"seed": SEED, "git_commit": git_commit(), "data_hashes": data_hashes(), "inventory": inv,
           "fit_tokens": sum(P.skeleton_counts(fit)), "fit_pages": len(fit),
           "search_pages": len(P.trim_pages(fit, SEARCH_TOKENS)),
           "search_tokens": sum(P.skeleton_counts(P.trim_pages(fit, SEARCH_TOKENS)))}
    for lang in LANGS:
        c = corpus(lang)
        out[lang] = {k: c[k] for k in ("path", "sha256", "n_lines", "line_range_1based", "alphabet")}
        out[lang]["n_words_second_half"] = len(c["words"])
        out[lang]["n_types_second_half"] = len(c["vocab"])
    wjson(EXP / "prep.json", out)
    print(json.dumps({k: v for k, v in out.items() if k != "data_hashes"}, default=str)[:2000])


# ---- search ---------------------------------------------------------------------------------------------

def run_draw(group, lang, gi, li, d, c, inv, counts, final=False):
    draw = P.sample_params(group, np.random.default_rng([SEED, gi, li, d, 0]), inv, c["alphabet"],
                           c["letter_freqs"], c["vocab"])
    fam, key = P.make_key(draw, np.random.default_rng([SEED, gi, li, d, 1]), inv, c["alphabet"], c["vocab"])
    enc = P.encode_on_skeleton(fam, key, c["words"], counts, np.random.default_rng([SEED, gi, li, d, 3 if final else 2]))
    return draw, fam, key, enc


def stage_search(group, lang, max_draws=200, budget=240.0):
    gi, li = GROUPS.index(group), LANGS.index(lang)
    c = corpus(lang)
    inv = [g for g, _ in P.glyph_inventory(load_pages("fit"), 20)]
    counts = P.skeleton_counts(P.trim_pages(load_pages("fit"), SEARCH_TOKENS))
    out_path = EXP / f"search_{group}_{lang}.json"
    recs, t0 = [], time.time()
    for d in range(max_draws):
        if time.time() - t0 > budget:
            break
        rec = {"draw": d}
        try:
            draw, fam, key, enc = run_draw(group, lang, gi, li, d, c, inv, counts)
            rec.update(family=draw["family"], n_glyphs=draw["n_glyphs"], params=draw["params"],
                       key_bits=float(fam.key_bits(key)), ratio=enc["ratio"],
                       tokens=sum(len(l) for l in enc["eva"]))
            rec.update({k: v for k, v in score(enc["eva"], 10).items()})
        except Exception as e:  # noqa: BLE001
            rec["error"] = f"{type(e).__name__}: {e}"[:300]
        recs.append(rec)
        if d % 10 == 0:
            wjson(out_path, {"group": group, "lang": lang, "seed": SEED, "records": recs})
    wjson(out_path, {"group": group, "lang": lang, "seed": SEED, "elapsed_s": time.time() - t0, "records": recs})
    ok = [r for r in recs if "distance" in r and math.isfinite(r["distance"])]
    ok.sort(key=lambda r: r["distance"])
    print(group, lang, "draws", len(recs), "ok", len(ok), "errors", len(recs) - len(ok), "elapsed",
          round(time.time() - t0, 1))
    for r in ok[:3]:
        print(round(r["distance"], 2), r["family"], r["n_glyphs"], json.dumps(r["params"])[:200])


# ---- final ----------------------------------------------------------------------------------------------

def stage_final(group, lang, top=3):
    gi, li = GROUPS.index(group), LANGS.index(lang)
    s = rjson(EXP / f"search_{group}_{lang}.json")
    ok = sorted([r for r in s["records"] if "distance" in r and math.isfinite(r["distance"])],
                key=lambda r: r["distance"])[:top]
    c = corpus(lang)
    fit = load_pages("fit")
    inv = [g for g, _ in P.glyph_inventory(fit, 20)]
    counts = P.skeleton_counts(fit)
    cands = []
    for r in ok:
        draw, fam, key, enc = run_draw(group, lang, gi, li, r["draw"], c, inv, counts, final=True)
        sc = score(enc["eva"], 10)
        cands.append((sc["distance"], r["draw"], draw, fam, key, enc))
        print("rerank draw", r["draw"], "search", round(r["distance"], 2), "full", round(sc["distance"], 2))
    cands.sort(key=lambda x: x[0])
    _, dnum, draw, fam, key, enc = cands[0]
    sc = score(enc["eva"], 50)
    name = f"plant_{group}_{lang}"
    pages = P.fill_skeleton(fit, enc["eva"], name)
    PLANT_DIR.mkdir(parents=True, exist_ok=True)
    pp = PLANT_DIR / f"{name}.pages.json"
    pp.write_bytes(pages_to_json(pages))
    # decode check (what a perfect solver with the true key gets from the written EVA)
    seen = [[P.eva_to_cipher_token(t) for t in l] for l in enc["eva"]]
    dec = fam.decode(seen, key)
    rec_target = fam.recoverable(enc["plain"], key)
    n_lines_ok = sum(a == b for a, b in zip(dec, rec_target))
    kp = PLANT_DIR / f"{name}.key.json"
    wjson(kp, {"name": name, "family": draw["family"], "language": lang, "key": key.to_dict(),
               "glyph_view": "composite", "composite_to_eva": P.COMPOSITE_TO_EVA,
               "plaintext_source": {k: c[k] for k in ("path", "sha256", "line_range_1based")},
               "plaintext_words_used": [0, enc["next"]],
               "plain_lines": enc["plain"], "cipher_lines": enc["cipher"]})
    rec = {"name": name, "group": group, "family": draw["family"], "language": lang, "draw": dnum,
           "n_glyphs": draw["n_glyphs"], "params": draw["params"], "key_bits": float(fam.key_bits(key)),
           "seed": [SEED, gi, li, dnum], "tokens": sum(len(l) for l in enc["eva"]),
           "fit_tokens": sum(counts), "plain_words": enc["next"], "ratio": enc["ratio"],
           "collision_share": P.collision_share(enc["cipher"], enc["eva"]),
           "true_key_line_recovery": n_lines_ok / max(1, len(dec)),
           "pages_path": str(pp.relative_to(ROOT)), "pages_sha256": sha256(pp),
           "key_path": str(kp.relative_to(ROOT)), "key_sha256": sha256(kp),
           "rerank": [{"draw": x[1], "distance_full_s10": x[0]} for x in cands],
           "git_commit": git_commit(), **sc}
    wjson(EXP / f"final_{group}_{lang}.json", rec)
    print(name, "distance", round(sc["distance"], 3), "tokens", rec["tokens"], "collisions",
          round(rec["collision_share"], 4), "line recovery", round(rec["true_key_line_recovery"], 4))


# ---- collision-free rebuild (follow-up) -------------------------------------------------------------------

def stage_refix(group, lang):
    """Rebuild the final plant with the already-chosen draw, using the collision-free inventory (no new search).
    Shaping parameters are re-drawn from the original inventory (same RNG stream, identical params); the key is
    drawn from the same key seed over the collision-free inventory, n_glyphs clamped to its size."""
    gi, li = GROUPS.index(group), LANGS.index(lang)
    fp = EXP / f"final_{group}_{lang}.json"
    old = rjson(fp)
    bp = EXP / f"before_fix_{group}_{lang}.json"
    if not bp.exists():
        wjson(bp, old)
    else:
        old = rjson(bp)
    c = corpus(lang)
    fit = load_pages("fit")
    inv = [g for g, _ in P.glyph_inventory(fit, 20)]
    cf, dropped = P.collision_free_inventory(inv)
    d = old["draw"]
    draw = P.sample_params(group, np.random.default_rng([SEED, gi, li, d, 0]), inv, c["alphabet"],
                           c["letter_freqs"], c["vocab"])
    assert draw["params"] == old["params"], "parameter re-draw mismatch"
    draw["n_glyphs"] = min(draw["n_glyphs"], len(cf))
    fam, key = P.make_key(draw, np.random.default_rng([SEED, gi, li, d, 1]), cf, c["alphabet"], c["vocab"])
    counts = P.skeleton_counts(fit)
    enc = P.encode_on_skeleton(fam, key, c["words"], counts, np.random.default_rng([SEED, gi, li, d, 3]))
    sc = score(enc["eva"], 50)
    name = f"plant_{group}_{lang}"
    pages = P.fill_skeleton(fit, enc["eva"], name)
    pp = PLANT_DIR / f"{name}.pages.json"
    pp.write_bytes(pages_to_json(pages))
    seen = [[P.eva_to_cipher_token(t) for t in l] for l in enc["eva"]]
    dec = fam.decode(seen, key)
    rt = fam.recoverable(enc["plain"], key)
    kp = PLANT_DIR / f"{name}.key.json"
    wjson(kp, {"name": name, "family": draw["family"], "language": lang, "key": key.to_dict(),
               "glyph_view": "composite", "composite_to_eva": P.COMPOSITE_TO_EVA, "inventory": cf,
               "inventory_dropped": dropped,
               "plaintext_source": {k: c[k] for k in ("path", "sha256", "line_range_1based")},
               "plaintext_words_used": [0, enc["next"]], "plain_lines": enc["plain"], "cipher_lines": enc["cipher"]})
    rec = {"name": name, "group": group, "family": draw["family"], "language": lang, "draw": d,
           "n_glyphs": draw["n_glyphs"], "inventory": "collision_free", "inventory_dropped": dropped,
           "params": draw["params"], "key_bits": float(fam.key_bits(key)), "seed": [SEED, gi, li, d],
           "tokens": sum(len(l) for l in enc["eva"]), "fit_tokens": sum(counts), "plain_words": enc["next"],
           "ratio": enc["ratio"], "collision_share": P.collision_share(enc["cipher"], enc["eva"]),
           "true_key_line_recovery": sum(a == b for a, b in zip(dec, rt)) / max(1, len(dec)),
           "decodable": bool(fam.decodable(key)), "lossy": bool(fam.lossy(key)),
           "pages_path": str(pp.relative_to(ROOT)), "pages_sha256": sha256(pp),
           "key_path": str(kp.relative_to(ROOT)), "key_sha256": sha256(kp), "git_commit": git_commit(),
           "before_fix": {k: old.get(k) for k in ("distance", "z", "collision_share", "true_key_line_recovery",
                                                   "n_glyphs", "key_bits", "tokens")}, **sc}
    wjson(fp, rec)
    print(name, "dist", round(sc["distance"], 2), "before", round(old["distance"], 2), "coll",
          rec["collision_share"], "rec", round(rec["true_key_line_recovery"], 4), "decodable", rec["decodable"])


# ---- nulls ----------------------------------------------------------------------------------------------

def stage_nulls():
    fit = load_pages("fit")
    for i, (kind, fn) in enumerate(N.NULL_KINDS.items()):
        pages = fn(fit, np.random.default_rng([SEED, 100 + i]), prefix=f"null_{kind}")
        NULL_DIR.mkdir(parents=True, exist_ok=True)
        pp = NULL_DIR / f"null_{kind}.pages.json"
        pp.write_bytes(pages_to_json(pages))
        sc = score(page_lines(pages), 50)
        rec = {"name": f"null_{kind}", "family": "null", "language": None, "kind": kind, "seed": [SEED, 100 + i],
               "tokens": sum(P.skeleton_counts(pages)), "pages_path": str(pp.relative_to(ROOT)),
               "pages_sha256": sha256(pp), "git_commit": git_commit(), "key_bits": None, "params": {}, **sc}
        wjson(EXP / f"final_null_{kind}.json", rec)
        print(kind, round(sc["distance"], 3), {k: round(v, 2) for k, v in sc["z"].items()})


# ---- manifest -------------------------------------------------------------------------------------------

def stage_manifest():
    prep = rjson(EXP / "prep.json")
    recs = [rjson(p) for p in sorted(EXP.glob("final_*.json"))]
    wjson(EXP / "manifest.json", {"seed": SEED, "git_commit": git_commit(), "data_hashes": prep["data_hashes"],
                                  "target": "experiments/W2-a/fit_fingerprint.json", "components": list(COMPONENTS),
                                  "inventory": prep["inventory"],
                                  "plaintext": {l: prep[l] for l in LANGS}, "sets": recs})
    rows = ["| set | family | tokens | key bits | distance (RMS z) | before fix | collision share | true-key line "
            "recovery | worst three components (z) |", "|---|---|---|---|---|---|---|---|---|"]
    for r in recs:
        worst = sorted(r["z"].items(), key=lambda kv: -abs(kv[1]))[:3]
        kb = "-" if r.get("key_bits") is None else f"{r['key_bits']:.0f}"
        bf = r.get("before_fix") or {}
        bfd = "-" if bf.get("distance") is None else f"{bf['distance']:.2f}"
        cs = r.get("collision_share")
        tr = r.get("true_key_line_recovery")
        extra = ("-" if cs is None else f"{cs:.3f}") + " | " + ("-" if tr is None else f"{tr:.3f}")
        rows.append(f"| {r['name']} | {r['family']} | {r['tokens']} | {kb} | {r['distance']:.2f} | {bfd} | {extra} | "
                    + ", ".join(f"{k} {v:+.1f}" for k, v in worst) + " |")
    (EXP / "summary.md").write_text("# W2-h2 matched plants and nulls\n\n" + "\n".join(rows) + "\n",
                                    encoding="utf-8", newline="")
    print("\n".join(rows))


if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        if a[0] == "prep":
            stage_prep()
        elif a[0] == "search":
            stage_search(a[1], a[2], int(a[3]) if len(a) > 3 else 200, float(a[4]) if len(a) > 4 else 240.0)
        elif a[0] == "final":
            stage_final(a[1], a[2], int(a[3]) if len(a) > 3 else 3)
        elif a[0] == "refix":
            stage_refix(a[1], a[2])
        elif a[0] == "nulls":
            stage_nulls()
        elif a[0] == "manifest":
            stage_manifest()
        else:
            raise SystemExit(__doc__)
    except Exception:
        traceback.print_exc()
        raise
