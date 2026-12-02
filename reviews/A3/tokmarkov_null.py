"""R-A3 check 3: a meaningless control with cross-token structure.

Token-level order-1 Markov chain (within lines, BOS-conditioned start) trained on the fit pages, sampled onto
the fit skeleton (same pages, loci, tokens per locus) with harness plants.fill_skeleton. 3 seeds:
rng [408 + r, 300]. Writes reviews/A3/nulls/null_tokmarkov[_r<r>].pages.json.
Limit: a Markov copy of a real cipher text keeps the part of any real reading that lives in token bigrams.
"""
from __future__ import annotations

import time
from collections import Counter, defaultdict

import numpy as np

from common import HERE, SEED, dump_json, text_pages

T0 = time.time()


def fit_chain(pages):
    big = defaultdict(Counter)
    uni = Counter()
    for p in pages:
        for l in p.loci:
            prev = "<s>"
            for t in l.tokens:
                big[prev][t] += 1
                uni[t] += 1
                prev = t
    tab = {}
    for k, c in big.items():
        ts = sorted(c)
        pr = np.array([c[t] for t in ts], float)
        tab[k] = (ts, pr / pr.sum())
    ts = sorted(uni)
    pr = np.array([uni[t] for t in ts], float)
    return tab, (ts, pr / pr.sum())


def sample(pages, tab, uni, rng):
    lines = []
    fallback = 0
    for p in pages:
        for l in p.loci:
            prev, out = "<s>", []
            for _ in l.tokens:
                ts, pr = tab.get(prev, uni)
                if prev not in tab:
                    fallback += 1
                t = ts[int(rng.choice(len(ts), p=pr))]
                out.append(t)
                prev = t
            lines.append(out)
    return lines, fallback


def main():
    from voynich.data import pages_to_json
    from voynich.harness.plants import fill_skeleton
    fit = text_pages("ms_fit")
    tab, uni = fit_chain(fit)
    meta = {"seed_base": SEED, "n_states": len(tab), "files": {}}
    for r in range(3):
        name = "null_tokmarkov" + (f"_r{r}" if r else "")
        rng = np.random.default_rng([SEED + r, 300])
        lines, fb = sample(fit, tab, uni, rng)
        pages = fill_skeleton(fit, lines, name)
        assert len(pages) == len(fit) and all(a.bifolio == b.bifolio and len(a.loci) == len(b.loci)
                                              for a, b in zip(pages, fit))
        out = HERE / "nulls" / f"{name}.pages.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(pages_to_json(pages))
        n_tok = sum(map(len, lines))
        big_real = Counter((a, b) for p in fit for l in p.loci for a, b in zip(l.tokens, l.tokens[1:]))
        big_new = Counter((a, b) for ln in lines for a, b in zip(ln, ln[1:]))
        shared = sum(min(big_real[k], big_new[k]) for k in big_new) / max(sum(big_new.values()), 1)
        meta["files"][name] = {"rng": [SEED + r, 300], "n_tokens": n_tok, "unigram_fallbacks": fb,
                               "bigram_mass_overlap_with_fit": shared}
        print(name, meta["files"][name])
    from voynich.data import data_hashes
    meta["data_hashes"] = data_hashes()
    meta["seconds"] = time.time() - T0
    dump_json(HERE / "runs" / "tokmarkov_null_build.json", meta)


if __name__ == "__main__":
    main()


def build_copy_of(text: str, r: int = 0):
    """Token-Markov copy of another text (calibration: how much of a real reading the copy keeps)."""
    from voynich.data import pages_to_json
    from voynich.harness.plants import fill_skeleton
    src = text_pages(text)
    tab, uni = fit_chain(src)
    rng = np.random.default_rng([SEED + r, 301])
    lines, fb = sample(src, tab, uni, rng)
    name = f"null_tokmarkov_of_{text}"
    pages = fill_skeleton(src, lines, name)
    (HERE / "nulls" / f"{name}.pages.json").write_bytes(pages_to_json(pages))
    return name, fb
