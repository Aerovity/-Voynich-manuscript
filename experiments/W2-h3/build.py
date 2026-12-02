"""W2-h3: Naibbe-cipher positive-control plants on the FIT skeleton.

Stages (run: uv run python experiments/W2-h3/build.py <stage>):
  vendor_check  -> vendor_check.json : our re-implementation vs vendored naibbe.py / naibbe_v2.py
                   (same random.seed, byte-identical ciphertext) and vendored decrypt_naibbe.py on our output
  build         -> data/processed/plants/plant_naibbe_{lang}[_s409].{pages,key}.json + run_{lang}_{seed}.json
  manifest      -> manifest.json
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import random
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from voynich.data import data_hashes, load_pages, pages_from_json, pages_to_json  # noqa: E402
from voynich.glyphs import COMPOSITE_RULES, to_glyphs  # noqa: E402
from voynich.harness import naibbe as N  # noqa: E402
from voynich.harness.plants import fill_skeleton, skeleton_counts  # noqa: E402
from voynich.stats.fingerprint import fingerprint, fingerprint_distance  # noqa: E402

EXP = ROOT / "experiments" / "W2-h3"
PLANT_DIR = ROOT / "data" / "processed" / "plants"
SEEDS = (408, 409)
RANGES = {"latin": (41616, 83230), "italian": (7471, 14941)}   # 1-based inclusive


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(ROOT), capture_output=True, text=True,
                              check=False).stdout.strip() or "unknown"
    except OSError:
        return "unknown"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def wjson(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)


# ---- vendor check ------------------------------------------------------------------------------------

def _load_vendor(name: str):
    cwd = os.getcwd()
    os.chdir(N.VENDOR_DIR)          # vendored modules read references/naibbe_tables.csv relative to cwd
    try:
        spec = importlib.util.spec_from_file_location(f"vendor_{name}", N.VENDOR_DIR / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        os.chdir(cwd)
    return mod


def stage_vendor_check(n_lines: int = 400) -> None:
    import pandas as pd
    out = {"seed": 408, "git_commit": git_commit(), "tables_sha256": sha256(N.TABLES_CSV), "checks": []}
    dec = _load_vendor("decrypt_naibbe")
    gdf = pd.read_csv(N.TABLES_CSV)
    um, pm, sm, allw = dec.build_reverse_mappings(gdf)
    for vname, kw in (("naibbe", dict(deck_size=52, cross_bigram_check=False, max_retries=None)),
                      ("naibbe_v2", dict(deck_size=78, cross_bigram_check=True, max_retries=10000))):
        v = _load_vendor(vname)
        use78 = kw["deck_size"] == 78
        for inp in ("divina_commedia.txt", "nathist_book16.txt"):
            with open(N.VENDOR_DIR / "input" / "examples" / inp, encoding="utf-8", newline="") as f:
                raw = [l for l in f.read().splitlines()]
            cleaned = [v.clean_line(l) for l in raw]
            cleaned = [c for c in cleaned if c][:n_lines]
            ours_clean = [N.clean_text(l) for l in raw]
            ours_clean = [c for c in ours_clean if c][:n_lines]
            for seed in (408, 409):
                random.seed(seed)
                vend = [v.encrypt_naibbe(c, v.naibbe_tables, v.placeholder_to_glyph, use_78=use78) for c in cleaned]
                ciph = N.NaibbeCipher(**kw)
                rng = random.Random(seed)
                ours = [ciph.encrypt_line(c, rng) for c in cleaned]
                same = sum(a == [r["token"] for r in b] for a, b in zip(vend, ours))
                # vendored decryptor on our tokens vs our truth
                ok = tot = 0
                for recs in ours:
                    for r in recs:
                        tot += 1
                        ok += dec.decrypt_naibbe_token(r["token"], um, pm, sm, allw, basic=True) == r["plain"]
                rec = {"vendor_module": vname, "input": inp, "seed": seed, "lines": len(cleaned),
                       "clean_text_equal_vendor_clean_line": ours_clean == cleaned,
                       "lines_identical_ciphertext": same, "tokens": tot,
                       "vendor_decrypt_exact_tokens": ok, "our_retries": ciph.retries, "our_fallbacks": ciph.fallbacks}
                out["checks"].append(rec)
                print(rec)
    wjson(EXP / "vendor_check.json", out)


# ---- build -------------------------------------------------------------------------------------------

COMP_INV = {dst: src for src, dst in COMPOSITE_RULES}


def comp_key(token: str) -> tuple[str, ...]:
    return tuple(to_glyphs(token, "composite"))


def corpus_lines(lang: str) -> tuple[list[str], dict]:
    path = ROOT / "data" / "corpora" / lang / "norm.txt"
    with open(path, encoding="utf-8", newline="") as f:
        all_lines = f.read().split("\n")
    a, b = RANGES[lang]
    return all_lines[a - 1:b], {"path": str(path.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256(path),
                                "line_range_1based": [a, b]}


def score(token_lines, shuffles: int = 50) -> dict:
    d = json.loads((ROOT / "experiments" / "W2-a" / "fit_fingerprint.json").read_text(encoding="utf-8"))
    fp = fingerprint(token_lines, view="composite", shuffles=shuffles, seed=408)
    dist = fingerprint_distance(fp, d["target"], d["scale"])
    return {"fingerprint": fp, "distance": dist["distance"], "max_abs_z": dist["max_abs_z"], "z": dist["z"]}


def key_stats(truth_lines, ciph: N.NaibbeCipher) -> dict:
    toks = [r[0] for l in truth_lines for r in l]
    c = Counter(toks)
    pairs = Counter((r[0], r[1]) for l in truth_lines for r in l)
    per_type = Counter(t for t, _ in pairs)
    gm = ciph.glyph_map
    eva_alpha = sorted({ch for v in gm.values() for ch in v})
    table_bits = sum((len(v) + 1) * math.log2(len(eva_alpha) + 1) for v in gm.values())
    pair_bits = sum(len(p) * math.log2(len(N.ALPHABET)) for _, p in pairs)
    readings = ciph.readings()
    return {"tokens": len(toks), "types": len(c), "hapax_types": sum(v == 1 for v in c.values()),
            "hapax_share_of_types": sum(v == 1 for v in c.values()) / len(c),
            "unigram_tokens": sum(len(r[1]) == 1 for l in truth_lines for r in l),
            "type_plain_pairs": len(pairs), "types_with_more_than_one_reading": sum(v > 1 for v in per_type.values()),
            "pair_bits_plaintext_side": pair_bits,
            "pair_bits_with_spelling": pair_bits + sum((len(t) + 1) * math.log2(len(eva_alpha) + 1) for t, _ in pairs),
            "generative_key_entries": len(gm), "generative_key_glyph_chars": sum(len(v) for v in gm.values()),
            "generative_key_bits": table_bits, "eva_alphabet": eva_alpha,
            "producible_types": len(readings), "producible_types_ambiguous": sum(len(v) > 1 for v in readings.values())}


def build_one(lang: str, seed: int, fit, counts) -> dict:
    t0 = time.time()
    lines, src = corpus_lines(lang)
    need = sum(counts)
    start = (seed - 408) * (len(lines) // 2)        # seed 408: start of range; 409: middle of range
    ciph = N.NaibbeCipher()                          # naibbe_v2 settings: 78 cards, cross-bigram check
    rng = random.Random(seed)
    stream, plain_used = [], []
    i = start
    while len(stream) < need:
        raw = lines[i % len(lines)]
        cl = N.clean_text(raw)
        i += 1
        if not cl:
            continue
        recs = ciph.encrypt_line(cl, rng)
        plain_used.append({"line_1based": src["line_range_1based"][0] + (i - 1) % len(lines), "clean": cl,
                           "first_token": len(stream)})
        stream.extend(recs)
    stream = stream[:need]
    truth, k = [], 0
    for n in counts:
        truth.append([[r["token"], r["plain"], r["tables"]] for r in stream[k:k + n]])
        k += n
    name = f"plant_naibbe_{lang}" + ("" if seed == 408 else f"_s{seed}")
    pages = fill_skeleton(fit, [[r[0] for r in l] for l in truth], name)
    pp = PLANT_DIR / f"{name}.pages.json"
    PLANT_DIR.mkdir(parents=True, exist_ok=True)
    pp.write_bytes(pages_to_json(pages))
    # (1) round trip from the written file after canonical re-parse
    back = pages_from_json(pp.read_bytes())
    lex: dict[tuple, set] = {}
    for tok, rd in ciph.readings().items():
        lex.setdefault(comp_key(tok), set()).update(rd)
    back_lines = [list(l.tokens) for p in back for l in p.loci]
    lines_ok = toks_ok = ntok = unparsed = ambiguous = 0
    for bl, tl in zip(back_lines, truth):
        good = len(bl) == len(tl)
        for tok, (_, plain, _) in zip(bl, tl):
            ntok += 1
            rd = lex.get(comp_key(tok), set())
            unparsed += not rd
            ambiguous += len(rd) > 1
            hit = rd == {plain}
            toks_ok += hit
            good = good and hit
        lines_ok += good
    # composite re-parse injectivity on producible types
    inj = Counter(comp_key(t) for t in ciph.readings())
    kp = PLANT_DIR / f"{name}.key.json"
    wjson(kp, {"name": name, "family": "naibbe", "language": lang, "seed": seed,
               "cipher": {"source": "vendor/naibbe-cipher (Greshko 2025, MIT-style licence)",
                          "variant": "naibbe_v2 settings", "deck_size": ciph.deck_size,
                          "card_weights": N.CARD_WEIGHTS[ciph.deck_size], "respacing_p_unigram": "17/36",
                          "unambiguous": True, "cross_bigram_check": True, "max_retries": 10000,
                          "space_removal_rate": 0.0, "clean_map": N.CLEAN_MAP, "alphabet": "".join(N.ALPHABET)},
               "tables": ciph.glyph_map, "tables_csv_sha256": sha256(N.TABLES_CSV),
               "plaintext_source": src, "plaintext_start_offset": start,
               "plain_lines": plain_used,
               "truth_format": "per skeleton line: [token, plaintext letters, tables used]",
               "truth_lines": truth})
    stats = key_stats(truth, ciph)
    sc = score([[r[0] for r in l] for l in truth], 50)
    rec = {"name": name, "language": lang, "seed": seed, "fit_tokens": need, "tokens": len(stream),
           "loci": len(counts), "pages": len(pages), "plain_lines_used": len(plain_used),
           "plain_letters_used": sum(len(r["plain"]) for r in stream),
           "retries": ciph.retries, "fallbacks": ciph.fallbacks,
           "roundtrip": {"line_recovery": lines_ok / len(truth), "token_recovery": toks_ok / ntok,
                         "unparsed_tokens": unparsed, "ambiguous_tokens": ambiguous,
                         "composite_reparse_collisions": sum(v > 1 for v in inj.values())},
           "key_stats": stats, **sc,
           "pages_path": str(pp.relative_to(ROOT)).replace("\\", "/"), "pages_sha256": sha256(pp),
           "key_path": str(kp.relative_to(ROOT)).replace("\\", "/"), "key_sha256": sha256(kp),
           "git_commit": git_commit(), "data_hashes": data_hashes(), "seconds": time.time() - t0}
    wjson(EXP / f"run_{lang}_{seed}.json", rec)
    print(name, "dist", round(sc["distance"], 2), "maxz", round(sc["max_abs_z"], 1),
          {k: round(v, 1) for k, v in sc["z"].items()}, "types", stats["types"],
          "hapax", round(stats["hapax_share_of_types"], 3), "pairs", stats["type_plain_pairs"],
          "lines_ok", round(rec["roundtrip"]["line_recovery"], 4), "secs", round(rec["seconds"], 1))
    return rec


def stage_build(langs=("latin", "italian"), seeds=SEEDS) -> None:
    fit = load_pages("fit")
    counts = skeleton_counts(fit)
    for lang in langs:
        for seed in seeds:
            build_one(lang, int(seed), fit, counts)


def stage_space_variant(lang: str = "latin", seed: int = 408, rate: float = 0.03) -> None:
    """Fingerprint only (nothing written to plants): vendored 3% space removal applied to the seed-408
    stream before pouring into the skeleton (merged tokens count as one)."""
    fit = load_pages("fit")
    counts = skeleton_counts(fit)
    lines, _ = corpus_lines(lang)
    ciph, rng, drop = N.NaibbeCipher(), random.Random(seed), random.Random(seed + 1000)
    stream, i = [], 0
    while len(stream) < sum(counts):
        cl = N.clean_text(lines[i])
        i += 1
        if not cl:
            continue
        toks = [r["token"] for r in ciph.encrypt_line(cl, rng)]
        merged = toks[:1]
        for t in toks[1:]:
            if drop.random() < rate:
                merged[-1] += t
            else:
                merged.append(t)
        stream.extend(merged)
    out, k = [], 0
    for n in counts:
        out.append(stream[k:k + n])
        k += n
    sc = score(out, 50)
    wjson(EXP / f"space_variant_{lang}_{seed}.json", {"rate": rate, "seed": seed, "git_commit": git_commit(), **sc})
    print("space variant", lang, round(sc["distance"], 2), {k: round(v, 1) for k, v in sc["z"].items()})


def stage_seed_spread(n: int = 10) -> None:
    """Distance / hapax / types over seeds 410..410+n-1 (nothing written to plants), start = range start."""
    fit = load_pages("fit")
    counts = skeleton_counts(fit)
    out = {"seeds": list(range(410, 410 + n)), "git_commit": git_commit(), "runs": {}}
    for lang in RANGES:
        lines, _ = corpus_lines(lang)
        res = []
        for seed in out["seeds"]:
            ciph, rng, stream, i = N.NaibbeCipher(), random.Random(seed), [], 0
            while len(stream) < sum(counts):
                cl = N.clean_text(lines[i])
                i += 1
                if cl:
                    stream.extend(r["token"] for r in ciph.encrypt_line(cl, rng))
            tl, k = [], 0
            for c in counts:
                tl.append(stream[k:k + c])
                k += c
            sc = score(tl, 50)
            res.append({"seed": seed, "distance": sc["distance"], "z": sc["z"],
                        "hapax_15k": sc["fingerprint"]["hapax_15k"], "types": len(set(stream[:sum(counts)]))})
            print(lang, seed, round(sc["distance"], 2))
        out["runs"][lang] = res
    wjson(EXP / "seed_spread.json", out)


def stage_manifest() -> None:
    runs = sorted(EXP.glob("run_*.json"))
    wjson(EXP / "manifest.json", {"task": "W2-h3", "seed_default": 408, "git_commit": git_commit(),
                                  "data_hashes": data_hashes(), "tables_csv_sha256": sha256(N.TABLES_CSV),
                                  "target": "experiments/W2-a/fit_fingerprint.json",
                                  "runs": [json.loads(p.read_text(encoding="utf-8")) | {"fingerprint": None}
                                           for p in runs]})


if __name__ == "__main__":
    st = sys.argv[1] if len(sys.argv) > 1 else "build"
    {"vendor_check": stage_vendor_check, "build": lambda: stage_build(*(
        [sys.argv[2].split(",")] if len(sys.argv) > 2 else [])),
     "space_variant": stage_space_variant, "seed_spread": stage_seed_spread, "manifest": stage_manifest}[st]()
