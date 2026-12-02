"""A6-dev: word-internal position-table plants on the skeleton of an EXISTING plant (no manuscript page loaded).

Variants: a = one code per letter and table; b = 2-4 homophones per letter and table; c = b on plaintext with
vowels removed (words that become empty are dropped). Latin and Italian, cipher seeds 1 and 2 (seed 2 also
starts the plaintext at the middle of the corpus). Optional cut to the first 56 pages.

usage: uv run python experiments/A6-dev/make_plants.py
Writes experiments/A6-dev/plants/<name>.{pages,key}.json and plants/fingerprints.json.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from voynich.ciphers.wordint import decrypt_token, encrypt_word, make_key, strip_vowels
from voynich.data import pages_from_json, pages_to_json
from voynich.glyphs import to_glyphs
from voynich.harness.plants import (cipher_token_to_eva, eva_to_cipher_token, fill_skeleton, reparse_failures,
                                    skeleton_counts)
from voynich.solvers.lm_dense import load_dense
from voynich.stats.fingerprint import fingerprint, fingerprint_distance

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).parent / "plants"
SKELETON = ROOT / "data/processed/plants/plant_naibbe_latin.pages.json"
INV_SOURCE = ROOT / "data/processed/plants/plant_homophonic_latin.pages.json"   # W2-h2 collision-free glyphs
VARIANTS = {"a": ((1, 1), False), "b": ((2, 4), False), "c": ((2, 4), True)}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def inventory() -> list[str]:
    pages = pages_from_json(INV_SOURCE.read_bytes())
    gl = sorted({g for p in pages for l in p.loci for t in l.tokens for g in to_glyphs(t, "composite")})
    assert not reparse_failures(gl, 3), "inventory not collision-free"
    return gl


def words_for(lang: str, alphabet: str, novowel: bool, start_frac: float) -> list[str]:
    p = ROOT / "data/corpora" / lang / "norm.txt"
    with open(p, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    lines = lines[int(len(lines) * start_frac):] + lines[: int(len(lines) * start_frac)]
    al = set(alphabet)
    out = []
    for ln in lines:
        for w in ln.split():
            if novowel:
                w = strip_vowels(w)
            if w and set(w) <= al:
                out.append(w)
    return out


def build(lang: str, var: str, seed: int, fp_target: dict) -> dict:
    name = f"wordint_{var}_{lang}_s{seed}"
    hom, novowel = VARIANTS[var]
    lm = load_dense(lang, "spaced-novowel" if novowel else "spaced", 3)
    glyphs = inventory()
    rng = np.random.default_rng([408, seed, ord(var)])
    key = make_key(lm.alphabet, glyphs, rng, n_tables=4, homophones=hom, code_len=2)
    skel = pages_from_json(SKELETON.read_bytes())
    counts = skeleton_counts(skel)
    words = words_for(lang, lm.alphabet, novowel, 0.0 if seed == 1 else 0.5)
    need = sum(counts)
    assert len(words) >= need
    cipher, plain, k = [], [], 0
    for n in counts:
        ws = words[k:k + n]
        k += n
        plain.append(ws)
        cipher.append([cipher_token_to_eva(encrypt_word(key, w, rng)) for w in ws])
    pages = fill_skeleton(skel, cipher, name)
    blob = pages_to_json(pages)
    # round trip through the EVA re-parse with the true key
    back = pages_from_json(blob)
    rd = key.reading()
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
    kj = {"name": name, "family": "wordint", "variant": var, "language": lang, "seed": seed,
          "lm_alphabet": lm.alphabet, "novowel": novowel, "key": key.to_json(),
          "plaintext_source": {"path": f"data/corpora/{lang}/norm.txt",
                               "sha256": sha((ROOT / f"data/corpora/{lang}/norm.txt").read_bytes()),
                               "start_frac": 0.0 if seed == 1 else 0.5},
          "skeleton": {"file": SKELETON.name, "sha256": sha(SKELETON.read_bytes())},
          "pages_sha256": sha(blob), "truth_format": "folio -> plaintext words in reading order", "truth": truth}
    with open(OUT / f"{name}.key.json", "w", encoding="utf-8", newline="") as f:
        json.dump(kj, f, ensure_ascii=False)
    fp = fingerprint([list(l.tokens) for p in back for l in p.loci])
    d = fingerprint_distance(fp, fp_target["target"], fp_target["scale"])
    worst = sorted(d["z"].items(), key=lambda x: -abs(x[1]))[:3]
    row = {"name": name, "tokens": tot, "round_trip": ok / tot, "distance": d["distance"],
           "worst3": [[k_, round(v, 1)] for k_, v in worst], "len_mean": fp.get("len_mean"),
           "n_codes": sum(len(c) for t in key.tables for c in t.values())}
    print(row, flush=True)
    return row


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    fpt = json.loads((ROOT / "experiments/W2-a/fit_fingerprint.json").read_text(encoding="utf-8"))
    rows = [build(lang, var, seed, fpt) for lang in ("latin", "italian") for var in "abc" for seed in (1, 2)]
    with open(OUT / "fingerprints.json", "w", encoding="utf-8", newline="") as f:
        json.dump(rows, f, indent=1)
