"""W1-e: how word recovery of exact decoders degrades under the miscopy channel.

Synthetic plaintext only (seeded pseudo-language); no manuscript data. Writes one JSON per run next to this file.
Metric: word accuracy = matched words (difflib matching blocks per line) / plaintext words; 95% percentile
bootstrap CI over seeds. Usage: uv run python experiments/W1-e/miscopy_degradation.py
"""

from __future__ import annotations

import datetime as dt
import json
import subprocess
from pathlib import Path

import numpy as np

from voynich.ciphers import get_family, miscopy
from voynich.ciphers.nomenclator import word_accuracy
from voynich.ciphers.synth import make_lexicon, synthetic_text, vocab_by_freq

SEED = 408
RATES = [0.0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.3]
N_SEEDS = 20
N_LINES = 30


def git_commit() -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False)
        return r.stdout.strip() or "unavailable"
    except OSError:
        return "unavailable"


def main() -> None:
    root = np.random.default_rng(SEED)
    lex = make_lexicon(root, n_words=300)
    vocab = vocab_by_freq(synthetic_text(root, n_lines=200, lexicon=lex))
    configs = {
        "mono": ("mono", {}),
        "homophonic_nulls": ("homophonic", {"n_homophones": 27, "n_nulls": 3, "null_rate": 0.1}),
        "verbose_pattern": ("verbose", {"respace": "pattern"}),
        "nomenclator_mono": ("nomenclator", {"vocab": vocab, "n_codewords": 50}),
        "nomenclator_verbose_2key_marker": ("nomenclator", {"vocab": vocab, "n_codewords": 50,
                                                            "letter_family": "verbose", "n_keys": 2,
                                                            "switch": "marker", "switch_rate": 0.05}),
        "codebook_escape": ("codebook", {"vocab": vocab[:150]}),
        "fractionation_cube": ("fractionation", {}),
    }
    out = {"task": "W1-e", "what": "word accuracy vs miscopy rate (per-token edit probability)", "seed": SEED,
           "git_commit": git_commit(), "transliteration_sha256": "n/a (no manuscript data used)",
           "n_seeds": N_SEEDS, "n_lines": N_LINES, "rates": RATES, "results": {},
           "started": dt.datetime.now(dt.timezone.utc).isoformat()}
    boot = np.random.default_rng(SEED + 1)
    for name, (fam_name, params) in configs.items():
        fam = get_family(fam_name)
        rows = []
        for rate in RATES:
            accs = []
            for s in range(N_SEEDS):
                rng = np.random.default_rng([SEED, s])
                key = fam.random_key(rng, **params)
                pt = synthetic_text(rng, n_lines=N_LINES, lexicon=lex)
                ct = miscopy(fam.encode(pt, key, rng), rate, rng, glyphs=fam.glyphs(key))
                accs.append(word_accuracy(pt, fam.decode(ct, key)))
            a = np.array(accs)
            bs = a[boot.integers(len(a), size=(2000, len(a)))].mean(axis=1)
            rows.append({"rate": rate, "mean": float(a.mean()), "ci95": [float(np.quantile(bs, 0.025)),
                                                                         float(np.quantile(bs, 0.975))]})
        out["results"][name] = rows
        print(name, " ".join(f"{r['rate']}:{r['mean']:.3f}" for r in rows))
    out["finished"] = dt.datetime.now(dt.timezone.utc).isoformat()
    path = Path(__file__).with_name("miscopy_degradation.json")
    with open(path, "w", encoding="utf-8", newline="") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
