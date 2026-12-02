"""A4c (prereg/A4c.yaml) fresh controls and missing models.

1. order-4 nospace-novowel models for occitan and old_french (A3 rule, as make_texts2.build_nv_o4).
2. 3 fresh matched plants, setting m1, cipher seed 410 (glyph tables AND encryption rng), plaintext from the
   start of the last third of the corpus (line 2*len//3): latin, italian, german ->
   data/processed/plants/plant_naibbe_hard_<lang>_m1_s410.* (relabel into the 23 builder letters as round 2).
3. 5 fresh nulls from the FIT pages, paragraph loci (keep edges) as skeleton and as training text:
   3 token-Markov order 1 within lines (reviews/A3/tokmarkov_null.py fit_chain/sample), rng [408, 410, r];
   2 glyph-Markov (voynich.harness.nulls.glyph_markov), rng [408, 411, r]. Seeds never used before.
   -> experiments/A4c/nulls/a4c_tokmarkov_r<r>.pages.json, a4c_glyphmarkov_r<r>.pages.json
No decoded text is produced; the nulls are meaningless by construction.
usage: uv run python experiments/A4c/build_controls.py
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
import build as PB  # noqa: E402
from make_texts2 import build_nv_o4, relabel  # noqa: E402
from plantlist import KNOBS  # noqa: E402

from voynich.data import data_hashes, load_pages, pages_from_json, pages_to_json  # noqa: E402
from voynich.harness.nulls import glyph_markov  # noqa: E402
from voynich.harness.plants import fill_skeleton, skeleton_counts  # noqa: E402
from voynich.solvers.lm_dense import load_dense  # noqa: E402

PLANTS = ROOT / "data" / "processed" / "plants"
LM_DIR = ROOT / "data" / "processed" / "lm_dense"
NULLS = HERE / "nulls"
SEED = 410


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def build_plant(lang):
    name = f"plant_naibbe_hard_{lang}_m1_s410"
    pp, kp = PLANTS / f"{name}.pages.json", PLANTS / f"{name}.key.json"
    if pp.exists() or kp.exists():
        return {"name": name, "exists": True}
    corpus = ROOT / "data" / "corpora" / lang / "norm.txt"
    with open(corpus, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    start = 2 * len(lines) // 3
    alpha = load_dense(LM_DIR / f"{lang}.nospace.o3.npz").alphabet
    freq = Counter(c for ln in lines[:20000] for c in ln if c in alpha)    # same rule as round 2
    fwd, drop = relabel(alpha, freq)
    inv = {v: k for k, v in fwd.items()}
    cfg = KNOBS["m1"]
    skel = pages_from_json(PB.SKELETON.read_bytes())
    counts = skeleton_counts(skel)
    g, tables, rare = PB.build_glyph_map(cfg["n_tables"], 0, gen_seed=SEED)
    c = PB.HardNaibbe(g, tables, dict(cfg["deck"]), rare, 0.0)
    rng = random.Random(SEED)
    need, stream, i, n_in, n_drop, orig = sum(counts), [], start, 0, 0, []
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
    key = {"name": name, "family": "naibbe_hard", "language": lang, "seed": SEED, "cfg": cfg, "glyph_seed": SEED,
           "tables": g, "table_names": tables, "deck": cfg["deck"],
           "plaintext_source": {"path": f"data/corpora/{lang}/norm.txt", "sha256": sha(corpus), "start_line_0based": start},
           "lm_alphabet": alpha, "relabel_fwd": fwd, "relabel_inv": inv, "dropped_letters": drop,
           "dropped_share": n_drop / max(n_in, 1),
           "skeleton": {"file": PB.SKELETON.name, "sha256": sha(PB.SKELETON)},
           "truth_format": "[cipher token, plain letters in BUILDER alphabet (map with relabel_inv), tables, token]",
           "truth_lines": recs, "retries": c.retries, "fallbacks": c.fallbacks}
    kp.write_text(json.dumps(key, ensure_ascii=False), encoding="utf-8")
    back = [list(l.tokens) for p in pages_from_json(pp.read_bytes()) for l in p.loci]
    h, ty = PB.hapax_types(clean)
    rec = {"name": name, "roundtrip_tokens": rt, "roundtrip_text_exact": rt_text, "reparse_identical": back == clean,
           "fallbacks": c.fallbacks, "hapax_15k": h, "types_15k": ty, "dropped": drop,
           "dropped_share": key["dropped_share"], "relabelled": {a: b for a, b in fwd.items() if a != b},
           "start_line": start, "pages_sha256": sha(pp), "key_sha256": sha(kp)}
    assert rt == 1.0 and rt_text and back == clean, rec
    return rec


def build_nulls():
    spec = importlib.util.spec_from_file_location("tokmarkov_null", ROOT / "reviews" / "A3" / "tokmarkov_null.py")
    sys.path.insert(0, str(ROOT / "reviews" / "A3"))
    tm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tm)
    sys.path.insert(0, str(ROOT / "experiments" / "A4"))
    spec2 = importlib.util.spec_from_file_location("a4run", ROOT / "experiments" / "A4" / "run_modal.py")
    a4 = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(a4)
    fit = a4.paragraph_only(load_pages("fit"), "keep")
    NULLS.mkdir(parents=True, exist_ok=True)
    out = {}
    tab, uni = tm.fit_chain(fit)
    for r in range(3):
        name = f"a4c_tokmarkov_r{r}"
        p = NULLS / f"{name}.pages.json"
        lines, fb = tm.sample(fit, tab, uni, np.random.default_rng([408, 410, r]))
        p.write_bytes(pages_to_json(fill_skeleton(fit, lines, name)))
        out[name] = {"rng": [408, 410, r], "unigram_fallbacks": fb, "sha256": sha(p)}
    for r in range(2):
        name = f"a4c_glyphmarkov_r{r}"
        p = NULLS / f"{name}.pages.json"
        p.write_bytes(pages_to_json(glyph_markov(fit, np.random.default_rng([408, 411, r]), name)))
        out[name] = {"rng": [408, 411, r], "sha256": sha(p)}
    for name in out:
        pg = pages_from_json((NULLS / f"{name}.pages.json").read_bytes())
        out[name]["n_pages"] = len(pg)
        out[name]["n_tokens"] = sum(len(l.tokens) for p in pg for l in p.loci)
        out[name]["paragraph_pages"] = len(a4.paragraph_only(pg))
    out["_fit_paragraph"] = {"n_pages": len(fit), "n_tokens": sum(len(l.tokens) for p in fit for l in p.loci)}
    return out


def main():
    man = {"seed": SEED, "data_hashes": data_hashes(), "lms": {}, "plants": {}, "nulls": {}}
    for lang in ("occitan", "old_french"):
        man["lms"][lang] = build_nv_o4(lang)
    for lang in ("latin", "italian", "german"):
        man["plants"][lang] = build_plant(lang)
    man["nulls"] = build_nulls()
    (HERE / "controls_manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: man[k] for k in ("lms", "plants")}, indent=1, ensure_ascii=False))
    print(json.dumps({k: {kk: v.get(kk) for kk in ("n_pages", "n_tokens", "paragraph_pages")} for k, v in man["nulls"].items()}))


if __name__ == "__main__":
    main()
