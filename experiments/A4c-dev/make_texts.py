"""A4c-dev control set (plants and nulls only; no manuscript page loaded).

- 4 new matched plants: m1/m2 x latin/italian with cipher seed 409 (glyph generation AND encryption rng) and the
  plaintext starting at the middle of the corpus: data/processed/plants/plant_naibbe_hard_<lang>_<m>_s409.*
- constructed nulls of plant_naibbe_hard_latin_m1 and plant_naibbe_hard_italian_m2: token-Markov (order-1 chain over
  whole tokens within lines, as reviews/A3/tokmarkov_null.py), within-line token shuffle, glyph-Markov
  (voynich.harness.nulls.glyph_markov) -> experiments/A4c-dev/nulls/
- one token-Markov null (rng [408, 301]) of EVERY text in the control set (for the excess-over-nulls statistic)
  -> experiments/A4c-dev/nulls/tm_<text>.pages.json
usage: uv run python experiments/A4c-dev/make_texts.py
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "experiments" / "P-hard"))
import build as PB  # noqa: E402
from plantlist import KNOBS  # noqa: E402

from voynich.data import pages_from_json, pages_to_json  # noqa: E402
from voynich.harness import naibbe as N  # noqa: E402
from voynich.harness.nulls import glyph_markov  # noqa: E402
from voynich.harness.plants import fill_skeleton, skeleton_counts  # noqa: E402

PLANTS = ROOT / "data" / "processed" / "plants"
NULLS = HERE / "nulls"
MATCHED = [f"plant_naibbe_hard_{l}_{m}{s}" for s in ("", "_s409") for l in ("latin", "italian") for m in ("m1", "m2")]
MS_NULLS = ["null_line_shuffle", "null_line_shuffle_r1", "null_glyph_markov", "null_glyph_markov_r1", "null_token_bag"]
A3_TM = ["null_tokmarkov", "null_tokmarkov_r1", "null_tokmarkov_r2"]
BUILT = [f"{k}_{b}" for b in ("plant_naibbe_hard_latin_m1", "plant_naibbe_hard_italian_m2") for k in ("ntm", "nshuf", "ngm")]
NULL_TEXTS = MS_NULLS + A3_TM + BUILT
TEXTS = MATCHED + NULL_TEXTS


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def text_path(t: str) -> Path:
    if t.startswith("plant_"):
        return PLANTS / f"{t}.pages.json"
    if t in A3_TM:
        return ROOT / "reviews" / "A3" / "nulls" / f"{t}.pages.json"
    if t in MS_NULLS:
        return ROOT / "data" / "processed" / "nulls" / f"{t}.pages.json"
    return NULLS / f"{t}.pages.json"   # ntm_/nshuf_/ngm_/tm_


def load(t):
    return pages_from_json(text_path(t).read_bytes())


def tokmarkov(pages, rng, prefix):
    big, uni = defaultdict(Counter), Counter()
    for p in pages:
        for l in p.loci:
            prev = "<s>"
            for t in l.tokens:
                big[prev][t] += 1
                uni[t] += 1
                prev = t
    tab = {k: (sorted(c), np.array([c[t] for t in sorted(c)], float)) for k, c in big.items()}
    us = sorted(uni)
    up = np.array([uni[t] for t in us], float)
    lines = []
    for p in pages:
        for l in p.loci:
            prev, out = "<s>", []
            for _ in l.tokens:
                ts, pr = tab.get(prev, (us, up))
                t = ts[int(rng.choice(len(ts), p=pr / pr.sum()))]
                out.append(t)
                prev = t
            lines.append(out)
    return fill_skeleton(pages, lines, prefix)


def shuffle_lines(pages, rng, prefix):
    lines = []
    for p in pages:
        for l in p.loci:
            t = list(l.tokens)
            rng.shuffle(t)
            lines.append(t)
    return fill_skeleton(pages, lines, prefix)


def build_s409(lang, m):
    name = f"plant_naibbe_hard_{lang}_{m}_s409"
    pp, kp = PLANTS / f"{name}.pages.json", PLANTS / f"{name}.key.json"
    if pp.exists():
        return
    cfg = KNOBS[m]
    skel = pages_from_json(PB.SKELETON.read_bytes())
    counts = skeleton_counts(skel)
    g, tables, rare = PB.build_glyph_map(cfg["n_tables"], 0, gen_seed=409)
    c = PB.HardNaibbe(g, tables, dict(cfg["deck"]), rare, 0.0)
    corpus = ROOT / "data" / "corpora" / lang / "norm.txt"
    with open(corpus, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    start = len(lines) // 2
    rng = random.Random(409)
    stream, i = [], start
    while len(stream) < sum(counts):
        cl = N.clean_text(lines[i % len(lines)])
        i += 1
        if cl:
            stream.extend(c.encrypt_line(cl, rng))
    stream = stream[:sum(counts)]
    rd = c.readings()
    rt = sum(rd.get(r["token"], set()) == {r["plain"]} for r in stream) / len(stream)
    clean, k = [], 0
    for n in counts:
        clean.append([r["token"] for r in stream[k:k + n]])
        k += n
    noisy = clean
    if cfg.get("noise"):
        from voynich.ciphers.base import miscopy
        noisy = miscopy(clean, cfg["noise"], np.random.default_rng(409))
    recs, k = [], 0
    for lc, ln in zip(clean, noisy):
        recs.append([[tn, stream[k + j]["plain"], stream[k + j]["tables"], tc] for j, (tc, tn) in enumerate(zip(lc, ln))])
        k += len(lc)
    pp.write_bytes(pages_to_json(fill_skeleton(skel, noisy, name)))
    key = {"name": name, "family": "naibbe_hard", "language": lang, "seed": 409, "cfg": cfg, "glyph_seed": 409,
           "tables": g, "table_names": tables, "deck": cfg["deck"],
           "plaintext_source": {"path": f"data/corpora/{lang}/norm.txt", "sha256": sha(corpus), "start_line_0based": start},
           "skeleton": {"file": PB.SKELETON.name, "sha256": sha(PB.SKELETON)},
           "truth_format": "[cipher token (after noise), intended plain letters, tables, token before noise]",
           "truth_lines": recs, "retries": c.retries, "fallbacks": c.fallbacks}
    kp.write_text(json.dumps(key, ensure_ascii=False), encoding="utf-8")
    back = [list(l.tokens) for p in pages_from_json(pp.read_bytes()) for l in p.loci]
    flat = [t for l in noisy for t in l][:15000]
    f = Counter(flat)
    print(name, "roundtrip", rt, "reparse", back == noisy, "fallbacks", c.fallbacks,
          "hapax15k", round(sum(v == 1 for v in f.values()) / len(f), 3), "types15k", len(f), flush=True)


def main():
    NULLS.mkdir(exist_ok=True)
    for lang in ("latin", "italian"):
        for m in ("m1", "m2"):
            build_s409(lang, m)
    for b in ("plant_naibbe_hard_latin_m1", "plant_naibbe_hard_italian_m2"):
        pg = load(b)
        for kind, fn, r in (("ntm", tokmarkov, 300), ("nshuf", shuffle_lines, 302), ("ngm", glyph_markov, 303)):
            out = NULLS / f"{kind}_{b}.pages.json"
            if not out.exists():
                out.write_bytes(pages_to_json(fn(pg, np.random.default_rng([408, r]), f"{kind}_{b}")))
    man = {}
    for t in TEXTS:
        out = NULLS / f"tm_{t}.pages.json"
        if not out.exists():
            out.write_bytes(pages_to_json(tokmarkov(load(t), np.random.default_rng([408, 301]), f"tm_{t}")))
        man[t] = {"sha256": sha(text_path(t)), "tm_sha256": sha(out)}
    (HERE / "runs").mkdir(exist_ok=True)
    (HERE / "runs" / "texts_manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    print("texts", len(TEXTS), "tm nulls", len(man))


if __name__ == "__main__":
    main()
