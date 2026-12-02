"""A4d (prereg/A4d.yaml, f3aa350) fresh controls per scope (validation call 1 for leaf A4d).

Scope skeleton: paragraph loci (edges keep) of voynich.data.load_pages("dev"), pages with Currier label B (57) or
A (82). Only the skeleton (pages, bifolio ids, loci, tokens per locus) is taken from the manuscript for plants.
Plants (per scope): latin, italian, german x cipher seeds 412, 413 (glyph tables AND encryption rng), setting m1,
  plaintext from a fresh start line START[scope][seed] (fractions of the corpus not used before: earlier plants
  started at line 0, len//2 and 2*len//3); exact round trip (token readings and decoded text) asserted BEFORE the
  stream is poured into the skeleton. Letters relabelled into the builder alphabet as in A4c-dev round 2.
  -> data/processed/plants/plant_naibbe_hard_<lang>_m1_s41{2,3}_<scope>.*
Nulls (per scope, from the scope's own pages): 3 token-Markov order 1 within lines (reviews/A3/tokmarkov_null.py
  fit_chain/sample), rng [408, 420 + s, r]; 2 glyph-Markov (harness.nulls.glyph_markov), rng [408, 422 + s, r];
  s = 0 for B, 1 for A. -> experiments/A4d/nulls/a4d_<scope>_{tokmarkov,glyphmarkov}_r<r>.pages.json
No decoded manuscript text is produced or printed (counts only).
usage: uv run python experiments/A4d/build_controls.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "experiments" / "P-hard"))
sys.path.insert(0, str(ROOT / "experiments" / "A4c-dev"))
sys.path.insert(0, str(ROOT / "reviews" / "A3"))
import build as PB  # noqa: E402
from make_texts2 import relabel  # noqa: E402
from plantlist import KNOBS  # noqa: E402

from voynich.data import data_hashes, load_pages, pages_from_json, pages_to_json  # noqa: E402
from voynich.harness.nulls import glyph_markov  # noqa: E402
from voynich.harness.plants import fill_skeleton, skeleton_counts  # noqa: E402
from voynich.solvers.lm_dense import load_dense  # noqa: E402

_s = importlib.util.spec_from_file_location("a4run", ROOT / "experiments" / "A4" / "run_modal.py")
a4 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(a4)
_t = importlib.util.spec_from_file_location("tokmarkov_null", ROOT / "reviews" / "A3" / "tokmarkov_null.py")
tm = importlib.util.module_from_spec(_t)
_t.loader.exec_module(tm)

PLANTS = ROOT / "data" / "processed" / "plants"
NULLS = HERE / "nulls"
SCOPES = ("B", "A")
START = {("B", 412): 0.15, ("B", 413): 0.30, ("A", 412): 0.40, ("A", 413): 0.80}   # fraction of corpus lines
USED = (0.0, 0.5, 2 / 3)                                                           # earlier plant starts


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def scope_pages(scope, edges="keep"):
    return [p for p in a4.paragraph_only(load_pages("dev"), edges) if p.currier == scope]


def build_plant(lang, seed, scope, skel):
    name = f"plant_naibbe_hard_{lang}_m1_s{seed}_{scope}"
    pp, kp = PLANTS / f"{name}.pages.json", PLANTS / f"{name}.key.json"
    if pp.exists() or kp.exists():
        return {"name": name, "exists": True}
    corpus = ROOT / "data" / "corpora" / lang / "norm.txt"
    with open(corpus, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    start = int(START[(scope, seed)] * len(lines))
    alpha = load_dense(ROOT / "data/processed/lm_dense" / f"{lang}.nospace.o3.npz").alphabet
    freq = Counter(c for ln in lines[:20000] for c in ln if c in alpha)
    fwd, drop = relabel(alpha, freq)
    inv = {v: k for k, v in fwd.items()}
    cfg = KNOBS["m1"]
    counts = skeleton_counts(skel)
    g, tables, rare = PB.build_glyph_map(cfg["n_tables"], 0, gen_seed=seed)
    c = PB.HardNaibbe(g, tables, dict(cfg["deck"]), rare, 0.0)
    rng = random.Random(seed)
    need, stream, i, orig = sum(counts), [], start, []
    while len(stream) < need:
        src = [ch for ch in lines[i % len(lines)] if ch in alpha and ch not in drop]
        i += 1
        if src:
            stream.extend(c.encrypt_line("".join(fwd[ch] for ch in src), rng))
            orig.append("".join(src))
    end = i
    # stretch must not reach an earlier plant's start nor wrap
    for u in USED:
        assert not (start <= int(u * len(lines)) < end), (name, start, end, u)
    assert end < len(lines)
    stream = stream[:need]
    rd = c.readings()
    rt = sum(rd.get(r["token"], set()) == {r["plain"]} for r in stream) / len(stream)
    dec = "".join(inv[x] for r in stream for x in next(iter(rd[r["token"]])))
    assert rt == 1.0 and dec == "".join(orig)[:len(dec)], (name, rt)      # round trip BEFORE pouring
    clean, k = [], 0
    for n in counts:
        clean.append([r["token"] for r in stream[k:k + n]])
        k += n
    recs, k = [], 0
    for ln in clean:
        recs.append([[t, stream[k + j]["plain"], stream[k + j]["tables"], t] for j, t in enumerate(ln)])
        k += len(ln)
    pp.write_bytes(pages_to_json(fill_skeleton(skel, clean, name)))
    key = {"name": name, "family": "naibbe_hard", "language": lang, "seed": seed, "cfg": cfg, "glyph_seed": seed,
           "scope_skeleton": f"dev Currier {scope}, paragraph loci", "tables": g, "table_names": tables,
           "deck": cfg["deck"], "plaintext_source": {"path": f"data/corpora/{lang}/norm.txt", "sha256": sha(corpus),
                                                     "start_line_0based": start, "end_line_exclusive": end},
           "lm_alphabet": alpha, "relabel_fwd": fwd, "relabel_inv": inv, "dropped_letters": drop,
           "truth_format": "[cipher token, plain letters in BUILDER alphabet (map with relabel_inv), tables, token]",
           "truth_lines": recs, "fallbacks": c.fallbacks}
    kp.write_text(json.dumps(key, ensure_ascii=False), encoding="utf-8")
    back = [list(l.tokens) for p in pages_from_json(pp.read_bytes()) for l in p.loci]
    assert back == clean
    sk_b = [p.bifolio for p in skel]
    assert [p.bifolio for p in pages_from_json(pp.read_bytes())] == sk_b
    f = Counter(t for l in clean for t in l)
    return {"name": name, "roundtrip": rt, "reparse_identical": True, "fallbacks": c.fallbacks,
            "tokens": need, "types": len(f), "hapax_share": sum(v == 1 for v in f.values()) / len(f),
            "start_line": start, "end_line": end, "n_lines_corpus": len(lines), "pages_sha256": sha(pp)}


def build_nulls(scope, s, skel):
    out = {}
    tab, uni = tm.fit_chain(skel)
    for r in range(3):
        name = f"a4d_{scope}_tokmarkov_r{r}"
        lines, fb = tm.sample(skel, tab, uni, np.random.default_rng([408, 420 + s, r]))
        p = NULLS / f"{name}.pages.json"
        p.write_bytes(pages_to_json(fill_skeleton(skel, lines, name)))
        out[name] = {"rng": [408, 420 + s, r], "unigram_fallbacks": fb, "sha256": sha(p)}
    for r in range(2):
        name = f"a4d_{scope}_glyphmarkov_r{r}"
        p = NULLS / f"{name}.pages.json"
        p.write_bytes(pages_to_json(glyph_markov(skel, np.random.default_rng([408, 422 + s, r]), name)))
        out[name] = {"rng": [408, 422 + s, r], "sha256": sha(p)}
    return out


def main():
    NULLS.mkdir(parents=True, exist_ok=True)
    man = {"prereg": "prereg/A4d.yaml", "validation_call": 1, "data_hashes": data_hashes(), "scopes": {}}
    for s, scope in enumerate(SCOPES):
        skel = scope_pages(scope)
        f = Counter(t for p in skel for l in p.loci for t in l.tokens)
        d = {"pages": len(skel), "tokens": sum(f.values()), "loci": sum(len(p.loci) for p in skel),
             "bifolios": len({p.bifolio for p in skel}),
             "hapax_share": sum(v == 1 for v in f.values()) / len(f), "types": len(f), "plants": {}, "nulls": {}}
        for lang in ("latin", "italian", "german"):
            for seed in (412, 413):
                d["plants"][f"{lang}_{seed}"] = build_plant(lang, seed, scope, skel)
        d["nulls"] = build_nulls(scope, s, skel)
        man["scopes"][scope] = d
    (HERE / "controls_manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    for scope, d in man["scopes"].items():
        print(scope, {k: d[k] for k in ("pages", "tokens", "loci", "bifolios", "types", "hapax_share")})
        for k, v in d["plants"].items():
            print("  ", k, {x: v.get(x) for x in ("roundtrip", "types", "hapax_share", "start_line", "end_line")})


if __name__ == "__main__":
    main()
