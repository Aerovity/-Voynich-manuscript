"""A3-prep: dense order-3 models for A3 (prereg/A3.yaml).

* vowel-less variants "spaced-novowel" / "nospace-novowel" from data/corpora/<lang>/norm_novowel.txt
  (same 90/10 split rule, alphabet rule and metadata as lm_dense.build_all);
* the order-3 "spaced" / "nospace" models from norm.txt are built only if missing (lm_dense.build_all);
* writes experiments/A3/models.json: the 30 models with held-out bits per symbol.

Usage: uv run python experiments/A3/build_models.py [--only LANG] [--list]
Re-runnable: an existing file with matching corpus SHA-256 is kept.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from voynich.solvers.lm_dense import (  # noqa: E402
    SPLIT_SEED, HELDOUT_FRAC, build_all, build_dense, closed_alphabet, dense_path, load_dense, read_corpus,
    split_lines,
)

ORDER = 3
NORM_LANGS = ["latin", "italian", "occitan", "old_french", "german", "hebrew", "arabic", "greek", "english"]
NOVOWEL_LANGS = ["latin", "italian", "occitan", "old_french", "german", "english"]
OUT = ROOT / "experiments" / "A3" / "models.json"


def build_novowel(lang: str) -> None:
    lines, sha = read_corpus(lang, "norm_novowel.txt")
    train, held = split_lines(lines)
    alpha = closed_alphabet(train)
    for variant in ("spaced-novowel", "nospace-novowel"):
        path = dense_path(lang, variant, ORDER)
        if path.exists():
            try:
                if load_dense(path).meta.get("corpus_sha256") == sha:
                    continue
            except Exception:
                pass
        t0 = time.time()
        spaced = variant.startswith("spaced")
        meta = {"lang": lang, "variant": variant, "corpus": f"data/corpora/{lang}/norm_novowel.txt",
                "corpus_sha256": sha, "split_seed": SPLIT_SEED, "heldout_frac": HELDOUT_FRAC,
                "n_train_lines": len(train), "n_heldout_lines": len(held)}
        lm = build_dense(train, alpha, ORDER, spaced, meta)
        lm.meta["heldout_bits_per_symbol"] = lm.bits_per_symbol(
            held if spaced else [h.replace(" ", "") for h in held])
        lm.save(path)
        print(f"{path.name}: S={lm.S} heldout={lm.meta['heldout_bits_per_symbol']:.3f} ({time.time() - t0:.1f}s)",
              flush=True)


def model_list() -> list[dict]:
    rows = []
    for lang in NORM_LANGS:
        for v in ("spaced", "nospace"):
            rows.append((lang, v))
    for lang in NOVOWEL_LANGS:
        for v in ("spaced-novowel", "nospace-novowel"):
            rows.append((lang, v))
    out = []
    for lang, v in rows:
        p = dense_path(lang, v, ORDER)
        rec = {"lang": lang, "variant": v, "order": ORDER, "file": p.name, "exists": p.exists()}
        if p.exists():
            lm = load_dense(p)
            rec.update({"alphabet_size": len(lm.alphabet), "S": lm.S,
                        "heldout_bits_per_symbol": lm.meta.get("heldout_bits_per_symbol"),
                        "corpus": lm.meta.get("corpus"), "corpus_sha256": lm.meta.get("corpus_sha256"),
                        "n_train_lines": lm.meta.get("n_train_lines")})
        out.append(rec)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None, help="one language (norm.txt models and novowel models)")
    ap.add_argument("--list", action="store_true", help="only write models.json")
    a = ap.parse_args()
    if not a.list:
        langs = [a.only] if a.only else NORM_LANGS
        for lang in langs:
            missing = [v for v in ("spaced", "nospace") if not dense_path(lang, v, ORDER).exists()]
            if missing:
                print(f"{lang}: building missing order-{ORDER} norm.txt models {missing}", flush=True)
                build_all([lang], orders=(ORDER,))
            if lang in NOVOWEL_LANGS:
                build_novowel(lang)
    ms = model_list()
    OUT.write_text(json.dumps({"order": ORDER, "n_models": len(ms), "models": ms}, indent=1),
                   encoding="utf-8", newline="")
    print(f"{sum(m['exists'] for m in ms)}/{len(ms)} models present -> {OUT}")
