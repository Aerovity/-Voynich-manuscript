"""A4c-dev round 2 texts (plants only; no manuscript page loaded).

New P-hard setting-m1 plants (48 tables, Zipf deck, cipher seed 408 for glyph generation and encryption, plaintext
from line 0 of the corpus) for german, old_french, occitan, hebrew, greek (norm.txt) and vowel-less latin_nv,
italian_nv (norm_novowel.txt).

Alphabet: the Naibbe builder has glyph tables for 23 letters (naibbe.ALPHABET). The plaintext is first restricted
to the letters of the language's nospace order-3 LM alphabet, then RELABELLED bijectively into the 23 builder
letters (letters already in the builder alphabet keep their name; the others take unused builder letters). If the
language has more than 23 letters, the rarest letters beyond 23 are DROPPED from the plaintext (share recorded).
Truth letters are mapped back to the LM alphabet with key["relabel_inv"]. arabic (30 letters, case-distinct) is
skipped: 7 letters would have to be dropped or merged.

Also builds the order-4 nospace-novowel LMs (latin, italian, german) with the A3 build rule (90/10 split,
closed alphabet) so that config o4 exists for vowel-less models.
usage: uv run python experiments/A4c-dev/make_texts2.py
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "experiments" / "P-hard"))
import build as PB  # noqa: E402
from plantlist import KNOBS  # noqa: E402

from voynich.data import pages_from_json, pages_to_json  # noqa: E402
from voynich.harness import naibbe as N  # noqa: E402
from voynich.harness.plants import fill_skeleton, skeleton_counts  # noqa: E402
from voynich.solvers.lm_dense import (SPLIT_SEED, HELDOUT_FRAC, build_dense, closed_alphabet, dense_path,  # noqa: E402
                                      load_dense, read_corpus, split_lines)

PLANTS = ROOT / "data" / "processed" / "plants"
LM_DIR = ROOT / "data" / "processed" / "lm_dense"
NEW = {"german": ("norm.txt", "german.nospace.o3.npz"), "old_french": ("norm.txt", "old_french.nospace.o3.npz"),
       "occitan": ("norm.txt", "occitan.nospace.o3.npz"), "hebrew": ("norm.txt", "hebrew.nospace.o3.npz"),
       "greek": ("norm.txt", "greek.nospace.o3.npz"),
       "latin_nv": ("norm_novowel.txt", "latin.nospace-novowel.o3.npz"),
       "italian_nv": ("norm_novowel.txt", "italian.nospace-novowel.o3.npz")}
SKIPPED = {"arabic": "30-letter case-distinct alphabet; builder has 23 letter tables (7 letters would be lost)"}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def relabel(alpha: str, freq: Counter):
    builder = list(N.ALPHABET)
    keep = sorted(alpha, key=lambda c: -freq[c])[:len(builder)]
    drop = [c for c in alpha if c not in keep]
    fwd = {c: c for c in keep if c in builder}
    free = [b for b in builder if b not in fwd.values()]
    for c in keep:
        if c not in fwd:
            fwd[c] = free.pop(0)
    return fwd, drop


def build(lang: str):
    name = f"plant_naibbe_hard_{lang}_m1"
    pp, kp = PLANTS / f"{name}.pages.json", PLANTS / f"{name}.key.json"
    if pp.exists() or kp.exists():
        print("exists", name)
        return None
    base = lang.replace("_nv", "")
    fn, lmf = NEW[lang]
    corpus = ROOT / "data" / "corpora" / base / fn
    with open(corpus, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    alpha = load_dense(LM_DIR / lmf).alphabet
    freq = Counter(c for ln in lines[:20000] for c in ln if c in alpha)
    fwd, drop = relabel(alpha, freq)
    inv = {v: k for k, v in fwd.items()}
    cfg = KNOBS["m1"]
    skel = pages_from_json(PB.SKELETON.read_bytes())
    counts = skeleton_counts(skel)
    g, tables, rare = PB.build_glyph_map(cfg["n_tables"], 0)          # gen_seed 408
    c = PB.HardNaibbe(g, tables, dict(cfg["deck"]), rare, 0.0)
    rng = random.Random(PB.SEED)
    need, stream, i, n_in, n_drop, orig = sum(counts), [], 0, 0, 0, []
    while len(stream) < need:
        src = [ch for ch in lines[i % len(lines)] if ch in alpha]
        i += 1
        n_in += len(src)
        n_drop += sum(ch in drop for ch in src)
        txt = "".join(fwd[ch] for ch in src if ch not in drop)
        if txt:
            stream.extend(c.encrypt_line(txt, rng))
            orig.append("".join(ch for ch in src if ch not in drop))
    stream = stream[:need]
    rd = c.readings()
    rt = sum(rd.get(r["token"], set()) == {r["plain"]} for r in stream) / len(stream)
    # exact decode check in the LM alphabet: decoded stream == original (filtered) plaintext prefix
    dec = "".join(inv[x] for r in stream for x in next(iter(rd[r["token"]])))
    rt_text = dec == "".join(orig)[:len(dec)]
    clean, k = [], 0
    for n in counts:
        clean.append([r["token"] for r in stream[k:k + n]])
        k += n
    recs, k = [], 0
    for ln in clean:
        recs.append([[t, stream[k + j]["plain"], stream[k + j]["tables"], t] for j, t in enumerate(ln)])
        k += len(ln)
    pp.write_bytes(pages_to_json(fill_skeleton(skel, clean, name)))
    key = {"name": name, "family": "naibbe_hard", "language": lang, "seed": PB.SEED, "cfg": cfg, "glyph_seed": PB.SEED,
           "tables": g, "table_names": tables, "deck": cfg["deck"],
           "plaintext_source": {"path": f"data/corpora/{base}/{fn}", "sha256": sha(corpus), "start_line_0based": 0},
           "lm_alphabet": alpha, "relabel_fwd": fwd, "relabel_inv": inv, "dropped_letters": drop,
           "dropped_share": n_drop / max(n_in, 1),
           "skeleton": {"file": PB.SKELETON.name, "sha256": sha(PB.SKELETON)},
           "truth_format": "[cipher token, plain letters in BUILDER alphabet (map with relabel_inv), tables, token]",
           "truth_lines": recs, "retries": c.retries, "fallbacks": c.fallbacks}
    kp.write_text(json.dumps(key, ensure_ascii=False), encoding="utf-8")
    back = [list(l.tokens) for p in pages_from_json(pp.read_bytes()) for l in p.loci]
    h, ty = PB.hapax_types(clean)
    rec = {"name": name, "roundtrip_tokens": rt, "roundtrip_text_exact": rt_text, "reparse_identical": back == clean,
           "fallbacks": c.fallbacks, "hapax_15k": h, "types_15k": ty, "dropped": drop, "dropped_share": key["dropped_share"],
           "relabelled": {a: b for a, b in fwd.items() if a != b}, "pages_sha256": sha(pp), "key_sha256": sha(kp)}
    print(json.dumps(rec), flush=True)
    return rec


def build_nv_o4(lang):
    path = dense_path(lang, "nospace-novowel", 4)
    if path.exists():
        return path.name + " exists"
    lines, s = read_corpus(lang, "norm_novowel.txt")
    train, held = split_lines(lines)
    alpha = closed_alphabet(train)
    meta = {"lang": lang, "variant": "nospace-novowel", "corpus": f"data/corpora/{lang}/norm_novowel.txt",
            "corpus_sha256": s, "split_seed": SPLIT_SEED, "heldout_frac": HELDOUT_FRAC,
            "n_train_lines": len(train), "n_heldout_lines": len(held), "built_by": "experiments/A4c-dev/make_texts2.py"}
    lm = build_dense(train, alpha, 4, False, meta)
    lm.meta["heldout_bits_per_symbol"] = lm.bits_per_symbol([h.replace(" ", "") for h in held])
    lm.save(path)
    o3 = load_dense(dense_path(lang, "nospace-novowel", 3))
    assert o3.alphabet == lm.alphabet, (o3.alphabet, lm.alphabet)
    return f"{path.name} heldout {lm.meta['heldout_bits_per_symbol']:.3f} (o3 {o3.meta.get('heldout_bits_per_symbol'):.3f})"


def main():
    t0 = time.time()
    out = {"skipped": SKIPPED, "plants": {}, "lms": {}}
    for lang in NEW:
        r = build(lang)
        if r:
            out["plants"][lang] = r
    for lang in ("latin", "italian", "german"):
        out["lms"][lang] = build_nv_o4(lang)
        print(out["lms"][lang], flush=True)
    (HERE / "runs2").mkdir(exist_ok=True)
    p = HERE / "runs2" / "texts2_manifest.json"
    if p.exists():
        old = json.loads(p.read_text(encoding="utf-8"))
        old["plants"].update(out["plants"])
        out["plants"] = old["plants"]
    out["seconds"] = round(time.time() - t0, 1)
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
