"""A7 inputs (prereg/A7.yaml): every text as integer token lines (one line per paragraph locus) on the fit
skeleton, cells keep/drop, folds 0/1 of inner_split(seed=408, k=5). Writes cache/<text>__<cell>__f<fold>.json
and inputs_manifest.json. Manuscript pages only through voynich.data.load_pages("fit").
  uv run python experiments/A7/make_inputs.py
"""
from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import json
import subprocess
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
SEED = 408
LANGS = ["latin", "italian", "occitan", "old_french", "german", "hebrew", "arabic", "greek", "english", "catalan"]
PLANTS = ["plant_nomenclator_latin", "plant_nomenclator_italian", "plant_naibbe_latin", "plant_naibbe_italian"]
NULLS = sorted(p.name.removesuffix(".pages.json") for p in (ROOT / "data/processed/nulls").glob("*.pages.json"))


def _a4():
    spec = importlib.util.spec_from_file_location("a4_run_modal", ROOT / "experiments" / "A4" / "run_modal.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def git_head():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(ROOT), capture_output=True, text=True).stdout.strip()
    except Exception:
        return None


def corpus_words(lang):
    p = ROOT / "data/corpora" / lang / "norm.txt"
    if not p.exists():
        return None, None
    b = p.read_bytes()
    return b.decode("utf-8").split(), hashlib.sha256(b).hexdigest()


def pour(skel_pages, words):
    """Replace tokens of every locus by the next words, in order (same count per locus)."""
    out, i = [], 0
    for p in skel_pages:
        loci = []
        for l in p.loci:
            n = len(l.tokens)
            loci.append(dataclasses.replace(l, tokens=tuple(words[i:i + n])))
            i += n
        out.append(dataclasses.replace(p, loci=tuple(loci)))
    assert i == len(words)
    return out


def homophones(words, seed=SEED):
    c = Counter(words)
    rng = np.random.default_rng(seed)
    coin = rng.integers(0, 2, size=len(words))
    return [w + ("#1" if k else "#0") if c[w] >= 10 else w for w, k in zip(words, coin)]


def main():
    from voynich.data import data_hashes, load_pages, pages_from_json
    from voynich.harness.cell import inner_split
    a4 = _a4()
    CACHE.mkdir(exist_ok=True)
    fit = load_pages("fit")
    skel = a4.paragraph_only(fit, "keep")
    N = sum(len(l.tokens) for p in skel for l in p.loci)
    texts, notes = {"ms": fit}, {}
    for lang in LANGS:
        W, sha = corpus_words(lang)
        if W is None:
            notes[lang] = "no data/corpora/<lang>/norm.txt: not computed"
            continue
        if len(W) >= 5 * N:
            offs = [len(W) * i // 5 for i in range(5)]
        else:
            m = len(W) // N
            offs = [i * N for i in range(m)]
            notes[lang] = f"corpus {len(W)} words < 5 x {N}: {m} non-overlapping samples at offsets k*N"
        for i, o in enumerate(offs):
            texts[f"ref_{lang}_s{i}"] = ("poured", W[o:o + N])
        if offs:
            texts[f"ref_{lang}_hom"] = ("poured", homophones(W[offs[0]:offs[0] + N]))
        notes[f"{lang}_corpus"] = {"words": len(W), "sha256": sha, "offsets": offs}
    for t in NULLS:
        texts[t] = pages_from_json((ROOT / "data/processed/nulls" / f"{t}.pages.json").read_bytes())
    for t in PLANTS:
        p = ROOT / "data/processed/plants" / f"{t}.pages.json"
        if p.exists():
            texts[t] = pages_from_json(p.read_bytes())
        else:
            notes[t] = "missing"
    man = {"n_tokens_keep_skeleton": N, "notes": notes, "seed": SEED, "git_commit": git_head(),
           "data_hashes": data_hashes(), "texts": {}}
    for name, src in texts.items():
        if isinstance(src, tuple):
            pages = pour(skel, src[1])
        else:
            pages = a4.paragraph_only(src, "keep")
        ix = {}
        for cell in ("keep", "drop"):
            cp = pages if cell == "keep" else a4.paragraph_only(pages, "drop")
            for fold in (0, 1):
                tr, dv = inner_split(cp, seed=SEED, fold=fold, k=5)
                enc = lambda ps: [[ix.setdefault(t, len(ix)) for t in l.tokens] for p in ps for l in p.loci if l.tokens]
                P = {"text": name, "cell": cell, "fold": fold, "train": enc(tr), "dev": enc(dv)}
                P["n_train"], P["n_dev"] = sum(map(len, P["train"])), sum(map(len, P["dev"]))
                (CACHE / f"{name}__{cell}__f{fold}.json").write_text(json.dumps(P), encoding="utf-8")
                man["texts"].setdefault(name, {})[f"{cell}_f{fold}"] = [P["n_train"], P["n_dev"], len(P["train"]), len(P["dev"])]
        print(name, man["texts"][name], flush=True)
    (HERE / "inputs_manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
