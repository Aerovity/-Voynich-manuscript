"""A5-dev: new Naibbe plants (German, English, two-dialect Latin) on the skeleton of an EXISTING plant
(plant_naibbe_latin.pages.json, which already has the fit-page skeleton), so no manuscript page is loaded.

usage: uv run python experiments/A5-dev/make_plants.py
Writes data/processed/plants/plant_naibbe_{german,english,latin_2dialect}.{pages,key}.json (never overwrites).
"""
from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path

from voynich.data import pages_from_json, pages_to_json
from voynich.harness import naibbe as N
from voynich.harness.plants import fill_skeleton, skeleton_counts

ROOT = Path(__file__).resolve().parents[2]
PLANTS = ROOT / "data" / "processed" / "plants"
SKELETON = PLANTS / "plant_naibbe_latin.pages.json"
DIALECT_B = {"alpha": 7, "beta1": 7, "beta2": 7, "beta3": 7, "gamma1": 25, "gamma2": 25}  # vs 78-card default


class WeightedNaibbe(N.NaibbeCipher):
    """Same tables and rules; only the card deck (table-choice probabilities) differs."""

    def __init__(self, weights: dict, **kw):
        super().__init__(**kw)
        self.weights = weights

    def _deck(self, rng):
        deck = [t for t, n in self.weights.items() for _ in range(n)]
        rng.shuffle(deck)
        return deck


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build(name: str, lang: str, seed: int, second_half: bool, dialect_switch_page: int | None = None):
    pp, kp = PLANTS / f"{name}.pages.json", PLANTS / f"{name}.key.json"
    if pp.exists() or kp.exists():
        print("exists, skipped:", name)
        return
    skel = pages_from_json(SKELETON.read_bytes())
    counts = skeleton_counts(skel)
    # loci index where the dialect switches (first locus of page dialect_switch_page)
    switch_tok = None
    corpus = ROOT / "data" / "corpora" / lang / "norm.txt"
    with open(corpus, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    start = len(lines) // 2 if second_half else 0
    need = sum(counts)
    if dialect_switch_page is not None:
        switch_tok = sum(len(l.tokens) for p in skel[:dialect_switch_page] for l in p.loci)
    ca = N.NaibbeCipher()
    cb = WeightedNaibbe(DIALECT_B)
    rng = random.Random(seed)
    stream, plain_used, i = [], [], start
    while len(stream) < need:
        cl = N.clean_text(lines[i % len(lines)])
        i += 1
        if not cl:
            continue
        ciph = cb if (switch_tok is not None and len(stream) >= switch_tok) else ca
        recs = ciph.encrypt_line(cl, rng)
        plain_used.append({"line_1based": (i - 1) % len(lines) + 1, "clean_len": len(cl), "first_token": len(stream)})
        stream.extend(recs)
    stream = stream[:need]
    truth, k = [], 0
    for n in counts:
        truth.append([[r["token"], r["plain"], r["tables"]] for r in stream[k:k + n]])
        k += n
    pages = fill_skeleton(skel, [[r[0] for r in l] for l in truth], name)
    pp.write_bytes(pages_to_json(pages))
    key = {"name": name, "family": "naibbe", "language": lang, "seed": seed, "cipher": "naibbe_v2 (78 cards)"
           + (f"; pages >= {dialect_switch_page} use deck {DIALECT_B}" if dialect_switch_page is not None else ""),
           "tables": ca.glyph_map, "tables_csv_sha256": sha(N.TABLES_CSV),
           "plaintext_source": {"path": f"data/corpora/{lang}/norm.txt", "sha256": sha(corpus), "start_line_0based": start},
           "skeleton": {"file": SKELETON.name, "sha256": sha(SKELETON)},
           "dialect_switch_page": dialect_switch_page, "plain_lines": plain_used[:5],
           "truth_format": "[token, plain letters, tables]", "truth_lines": truth,
           "retries": ca.retries + cb.retries, "fallbacks": ca.fallbacks + cb.fallbacks}
    with open(kp, "w", encoding="utf-8", newline="") as f:
        json.dump(key, f, ensure_ascii=False)
    # round trip: every token decodes to its plaintext under the cipher's reading table
    rd = ca.readings()
    back = pages_from_json(pp.read_bytes())
    ok = tot = 0
    for bl, tl in zip([list(l.tokens) for p in back for l in p.loci], truth):
        for tok, (_, plain, _) in zip(bl, tl):
            tot += 1
            ok += rd.get(tok, set()) == {plain}
    print(name, "tokens", tot, "round-trip unambiguous", ok / tot, "pages", len(pages), "sha", sha(pp)[:12])


if __name__ == "__main__":
    build("plant_naibbe_german", "german", 408, True)
    build("plant_naibbe_english", "english", 408, True)
    n_pages = len(pages_from_json(SKELETON.read_bytes()))
    build("plant_naibbe_latin_2dialect", "latin", 410, True, dialect_switch_page=n_pages // 2)
