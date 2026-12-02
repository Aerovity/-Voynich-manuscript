"""A4d-dev question 2: two-key plants (plants only; no manuscript page loaded).

plant_naibbe_hard_<lang>_m1_2key (latin, italian): setting m1 (48 tables, Zipf deck), plaintext from corpus
line 0. A random half of the 105 skeleton pages (np rng 408) is enciphered with key A, the rest with key B.
  key A = P-hard build_glyph_map(48, gen_seed 408) (t00..t05 = vendored Naibbe tables, t06.. generated);
  key B = ALL 48 tables generated afresh (same glyph-bigram generator, trained on the vendored strings,
          random.Random(411)), because a seed-411 build_glyph_map would share t00..t05 with key A, and those
          six carry about 84 percent of the Zipf deck. Strings of B may coincide with strings of A (not
          forbidden), as in a real second key drawn from the same glyph inventory.
Plaintext is continuous: each locus takes its tokens from the cipher of its page; when that cipher's buffer
runs out the next corpus line is enciphered with it (encryption rngs Random(408) for A, Random(411) for B).
Truth per token is recorded; round trip checked per key.
usage: uv run python experiments/A4d-dev/make_plants.py
"""
from __future__ import annotations

import hashlib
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
from make_texts2 import relabel  # noqa: E402
from plantlist import KNOBS  # noqa: E402

from voynich.data import pages_from_json, pages_to_json  # noqa: E402
from voynich.harness import naibbe as N  # noqa: E402
from voynich.harness.plants import fill_skeleton  # noqa: E402
from voynich.solvers.lm_dense import load_dense  # noqa: E402

PLANTS = ROOT / "data" / "processed" / "plants"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def key_b(seed=411):
    base = N.load_glyph_map()
    tables = [f"t{i:02d}" for i in range(48)]
    g, rng = {}, random.Random(seed)
    for st in N.STATES:
        train = sorted({v for k, v in base.items() if k.startswith(st + "_")})
        need = [(t, l) for t in tables for l in N.ALPHABET]
        for (t, l), s in zip(need, PB.markov_strings(train, len(need), set(), rng)):
            g[f"{st}_{t}_{l}"] = s
    return g, tables


def build(lang):
    name = f"plant_naibbe_hard_{lang}_m1_2key"
    pp, kp = PLANTS / f"{name}.pages.json", PLANTS / f"{name}.key.json"
    if pp.exists():
        return {"name": name, "exists": True}
    cfg = KNOBS["m1"]
    gA, tabs, _ = PB.build_glyph_map(48, 0, gen_seed=408)
    gB, _ = key_b(411)
    cA = PB.HardNaibbe(gA, tabs, dict(cfg["deck"]), [], 0.0)
    cB = PB.HardNaibbe(gB, tabs, dict(cfg["deck"]), [], 0.0)
    corpus = ROOT / "data" / "corpora" / lang / "norm.txt"
    with open(corpus, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    alpha = load_dense(ROOT / "data/processed/lm_dense" / f"{lang}.nospace.o3.npz").alphabet
    freq = Counter(c for ln in lines[:20000] for c in ln if c in alpha)
    fwd, drop = relabel(alpha, freq)
    inv = {v: k for k, v in fwd.items()}
    skel = pages_from_json(PB.SKELETON.read_bytes())
    pageB = set(np.random.default_rng(408).permutation(len(skel))[: len(skel) // 2].tolist())
    ciph = {"A": (cA, random.Random(408)), "B": (cB, random.Random(411))}
    buf, li = {"A": [], "B": []}, [0]

    def take(which, n):
        c, rng = ciph[which]
        while len(buf[which]) < n:
            txt = "".join(fwd[ch] for ch in lines[li[0] % len(lines)] if ch in alpha and ch not in drop)
            li[0] += 1
            if txt:
                buf[which].extend(c.encrypt_line(txt, rng))
        out, buf[which] = buf[which][:n], buf[which][n:]
        return out

    lines_out, recs, rt = [], [], Counter()
    RD = {w: ciph[w][0].readings() for w in ciph}
    for pi, p in enumerate(skel):
        w = "B" if pi in pageB else "A"
        rd = RD[w]
        for l in p.loci:
            rr = take(w, len(l.tokens))
            lines_out.append([r["token"] for r in rr])
            recs.append([[r["token"], r["plain"], r["tables"], r["token"], w] for r in rr])
            rt["ok"] += sum(rd.get(r["token"], set()) == {r["plain"]} for r in rr)
            rt["n"] += len(rr)
    pp.write_bytes(pages_to_json(fill_skeleton(skel, lines_out, name)))
    sA = {v for k, v in gA.items()}
    coll = sum(v in sA for v in gB.values()) / len(gB)
    # type-level ambiguity: tokens whose plain reading differs between the keys' occurrences
    rd_type = {}
    for ln in recs:
        for t, pl, _, _, w in ln:
            rd_type.setdefault(t, set()).add(pl)
    amb = sum(len(v) > 1 for v in rd_type.values()) / len(rd_type)
    key = {"name": name, "family": "naibbe_hard_2key", "language": lang, "cfg": cfg,
           "keyA": {"glyph_seed": 408, "enc_rng": 408}, "keyB": {"glyph_seed": 411, "enc_rng": 411, "all_generated": True},
           "tables": gA, "tablesB": gB, "pages_keyB": sorted(pageB), "page_rng": 408,
           "plaintext_source": {"path": f"data/corpora/{lang}/norm.txt", "sha256": sha(corpus), "start_line_0based": 0},
           "relabel_fwd": fwd, "relabel_inv": inv, "dropped_letters": drop,
           "truth_format": "[cipher token, plain (builder alphabet), tables, token, key A|B]", "truth_lines": recs}
    kp.write_text(json.dumps(key, ensure_ascii=False), encoding="utf-8")
    back = [list(l.tokens) for p in pages_from_json(pp.read_bytes()) for l in p.loci]
    h, ty = PB.hapax_types(lines_out)
    rec = {"name": name, "roundtrip_per_key": rt["ok"] / rt["n"], "reparse_identical": back == lines_out,
           "fallbacks": [cA.fallbacks, cB.fallbacks], "hapax_15k": h, "types_15k": ty,
           "keyB_strings_also_in_keyA": coll, "types_with_two_readings": amb, "pages_keyB": len(pageB),
           "pages_sha256": sha(pp), "key_sha256": sha(kp)}
    assert rec["roundtrip_per_key"] == 1.0 and rec["reparse_identical"], rec
    return rec


def truth_dict_2key(key):
    """type -> (letters in LM alphabet, split): majority reading over both keys."""
    from collections import defaultdict
    votes = defaultdict(Counter)
    for ln in key["truth_lines"]:
        for t, pl, tables, _, w in ln:
            g = key["tables"] if w == "A" else key["tablesB"]
            sp = -1 if len(tables) == 1 else len(g[f"prefix_{tables[0]}_{pl[0]}"])
            votes[t][(pl, sp)] += 1
    inv = key["relabel_inv"]
    return {t: ("".join(inv[c] for c in c_.most_common(1)[0][0][0]), c_.most_common(1)[0][0][1]) for t, c_ in votes.items()}


if __name__ == "__main__":
    out = {l: build(l) for l in ("latin", "italian")}
    (HERE / "plants_manifest.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))
