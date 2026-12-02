"""A6c-dev: position-class word-cipher plants (variants d, e) on the skeleton of plant_naibbe_latin, plus
glyph-Markov nulls built from two plants. Plants and nulls only: no manuscript page is loaded.

d: plaintext norm.txt, one glyph per letter, 3 class tables (first/other/last), spare glyphs = 2nd homophones.
e: plaintext norm_novowel.txt, 1-or-2-glyph codes, number of 1-glyph codes chosen so the plant's mean token
   length is closest to the manuscript reference (experiments/W2-a/fit_fingerprint.json, len_mean).
Latin and Italian, cipher seeds 1 and 2 (seed 2 starts the plaintext at the middle of the corpus).

usage: uv run python experiments/A6c-dev/make_plants.py
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np

from voynich.ciphers.wordint2 import decrypt_token, encrypt_word, make_key_d, make_key_e, pos_class
from voynich.data import pages_from_json, pages_to_json
from voynich.glyphs import to_glyphs
from voynich.harness.nulls import glyph_markov
from voynich.harness.plants import (cipher_token_to_eva, eva_to_cipher_token, fill_skeleton, reparse_failures,
                                    skeleton_counts)
from voynich.solvers.lm_dense import load_dense
from voynich.stats.fingerprint import fingerprint, fingerprint_distance

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "plants"
SKELETON = ROOT / "data/processed/plants/plant_naibbe_latin.pages.json"
INV_SOURCE = ROOT / "data/processed/plants/plant_homophonic_latin.pages.json"
NULL_FROM = ["pc_d_latin_s1", "pc_e_latin_s1"]


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def inventory() -> list[str]:
    pages = pages_from_json(INV_SOURCE.read_bytes())
    gl = sorted({g for p in pages for l in p.loci for t in l.tokens for g in to_glyphs(t, "composite")})
    assert not reparse_failures(gl, 3), "inventory not collision-free"
    return gl


def words_for(lang: str, alphabet: str, novowel: bool, start_frac: float) -> list[str]:
    p = ROOT / "data/corpora" / lang / ("norm_novowel.txt" if novowel else "norm.txt")
    with open(p, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    cut = int(len(lines) * start_frac)
    lines = lines[cut:] + lines[:cut]
    al = set(alphabet)
    return [w for ln in lines for w in ln.split() if w and set(w) <= al]


def fp_row(pages, fpt):
    fp = fingerprint([list(l.tokens) for p in pages for l in p.loci])
    d = fingerprint_distance(fp, fpt["target"], fpt["scale"])
    worst = sorted(d["z"].items(), key=lambda x: -abs(x[1]))[:3]
    return {"distance": d["distance"], "worst3": [[k, round(v, 1)] for k, v in worst],
            "len_mean": fp.get("len_mean")}


def build(lang: str, var: str, seed: int, fpt: dict) -> dict:
    name = f"pc_{var}_{lang}_s{seed}"
    novowel = var == "e"
    lm = load_dense(lang, "spaced-novowel" if novowel else "spaced", 3)
    glyphs = inventory()
    skel = pages_from_json(SKELETON.read_bytes())
    counts = skeleton_counts(skel)
    words = words_for(lang, lm.alphabet, novowel, 0.0 if seed == 1 else 0.5)
    need = sum(counts)
    assert len(words) >= need
    words = words[:need]
    rng = np.random.default_rng([408, seed, ord(var), len(lang)])
    if var == "d":
        fo = "".join(c for c, _ in Counter("".join(words)).most_common())
        fo += "".join(a for a in lm.alphabet if a not in fo)
        key = make_key_d(lm.alphabet, glyphs, fo, rng)
        ns = None
    else:
        cf = [Counter(), Counter(), Counter()]
        for w in words:
            for k, ch in enumerate(w):
                cf[pos_class(k, len(w))][ch] += 1
        class_freq = ["".join(c for c, _ in x.most_common()) for x in cf]
        best = None
        for ns in range(4, 23):
            k = make_key_e(lm.alphabet, glyphs, class_freq, ns, np.random.default_rng([408, seed, ns]))
            ml = float(np.mean([len(encrypt_word(k, w, rng)) for w in words[:20000]]))
            if best is None or abs(ml - fpt["target"]["len_mean"]) < abs(best[1] - fpt["target"]["len_mean"]):
                best = (ns, ml)
        ns = best[0]
        key = make_key_e(lm.alphabet, glyphs, class_freq, ns, rng)
    cipher, plain, k = [], [], 0
    for n in counts:
        ws = words[k:k + n]
        k += n
        plain.append(ws)
        cipher.append([cipher_token_to_eva(encrypt_word(key, w, rng)) for w in ws])
    pages = fill_skeleton(skel, cipher, name)
    blob = pages_to_json(pages)
    back = pages_from_json(blob)
    rd = key.readings()
    ok = tot = 0
    truth, li = {}, 0
    for p in back:
        tw = []
        for l in p.loci:
            for tok, w in zip(l.tokens, plain[li]):
                tot += 1
                ok += decrypt_token(key, eva_to_cipher_token(tok), rd) == w
                tw.append(w)
            li += 1
        truth[p.folio] = tw
    (OUT / f"{name}.pages.json").write_bytes(blob)
    src = ROOT / "data/corpora" / lang / ("norm_novowel.txt" if novowel else "norm.txt")
    kj = {"name": name, "family": "wordint_posclass", "variant": var, "language": lang, "seed": seed,
          "lm_alphabet": lm.alphabet, "novowel": novowel, "n_singles": ns, "key": key.to_json(),
          "plaintext_source": {"path": str(src.relative_to(ROOT)), "sha256": sha(src.read_bytes()),
                               "start_frac": 0.0 if seed == 1 else 0.5},
          "skeleton": {"file": SKELETON.name, "sha256": sha(SKELETON.read_bytes())},
          "pages_sha256": sha(blob), "truth": truth}
    with open(OUT / f"{name}.key.json", "w", encoding="utf-8", newline="") as f:
        json.dump(kj, f, ensure_ascii=False)
    row = {"name": name, "tokens": tot, "round_trip": ok / tot, "n_singles": ns,
           "n_codes_per_class": [sum(len(c) for c in t.values()) for t in key.tables], **fp_row(back, fpt)}
    print(row, flush=True)
    return row


def make_null(src: str, fpt: dict) -> dict:
    pages = pages_from_json((OUT / f"{src}.pages.json").read_bytes())
    name = f"null_gm_{src}"
    nulls = glyph_markov(pages, np.random.default_rng(408), prefix=name)
    blob = pages_to_json(nulls)
    (OUT / f"{name}.pages.json").write_bytes(blob)
    row = {"name": name, "from": src, "pages_sha256": sha(blob), **fp_row(pages_from_json(blob), fpt)}
    print(row, flush=True)
    return row


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    fpt = json.loads((ROOT / "experiments/W2-a/fit_fingerprint.json").read_text(encoding="utf-8"))
    rows = [build(lang, var, seed, fpt) for lang in ("latin", "italian") for var in "de" for seed in (1, 2)]
    rows += [make_null(s, fpt) for s in NULL_FROM]
    with open(OUT / "fingerprints.json", "w", encoding="utf-8", newline="") as f:
        json.dump(rows, f, indent=1)
