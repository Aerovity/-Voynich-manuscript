"""A6-dev batch: word-internal solver on plants, wrong-language LMs, nulls, out-of-family plants, split-half
key agreement, 56-page cut. Plants and nulls only: no manuscript page is loaded. One JSON per run in runs/.

usage: uv run python experiments/A6-dev/run_batch.py [--only substr] [--procs 4] [--list]
Each run is bounded by fixed restart counts (no unbounded loops); runs that already have a JSON are skipped.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing as mp
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = HERE / "runs"
LMDIR = HERE / "lm"
SEED = 408
OTHER = {"latin": ["german", "italian"], "italian": ["german", "latin"]}
NULLS = {"null_line_shuffle": "data/processed/nulls", "null_line_shuffle_r1": "data/processed/nulls",
         "null_glyph_markov": "data/processed/nulls", "null_glyph_markov_r1": "data/processed/nulls",
         "null_token_bag": "data/processed/nulls", "null_tokmarkov": "reviews/A3/nulls",
         "null_tokmarkov_r1": "reviews/A3/nulls"}
OOF = {"plant_naibbe_latin": "latin", "plant_verbose_latin": "latin", "plant_homophonic_latin": "latin"}
RESTARTS = 10


def lm_for(lang: str, novowel: bool, order: int = 4):
    from voynich.solvers.lm_dense import load_dense
    if not novowel:
        return load_dense(lang, "spaced", order), {"lang": lang, "variant": "spaced", "order": order}
    if order == 3:
        return load_dense(lang, "spaced-novowel", 3), {"lang": lang, "variant": "spaced-novowel", "order": 3}
    # order-4 vowel-less model is not in data/processed/lm_dense: built here, same split and alphabet rule
    p = LMDIR / f"{lang}.spaced-novowel.o4.npz"
    if p.exists():
        return load_dense(p), {"path": str(p.relative_to(ROOT))}
    from voynich.ciphers.wordint import strip_vowels
    from voynich.solvers.lm_dense import build_dense, read_corpus, split_lines
    lines, sha = read_corpus(lang)
    lines = [" ".join(w for w in (strip_vowels(x) for x in ln.split()) if w) for ln in lines]
    lines = [ln for ln in lines if ln]
    train, held = split_lines(lines)
    alpha = load_dense(lang, "spaced-novowel", 3).alphabet
    al = set(alpha) | {" "}
    train = ["".join(c for c in ln if c in al) for ln in train]
    held = ["".join(c for c in ln if c in al) for ln in held]
    lm = build_dense(train, alpha, 4, True, {"lang": lang, "variant": "spaced-novowel", "corpus_sha256": sha,
                                             "built_by": "experiments/A6-dev/run_batch.py"})
    lm.meta["heldout_bits_per_symbol"] = lm.bits_per_symbol(held)
    LMDIR.mkdir(exist_ok=True)
    lm.save(p)
    return lm, {"path": str(p.relative_to(ROOT))}


def text(name: str):
    from voynich.data import pages_from_json
    if name.startswith("wordint_"):
        pp, kp = HERE / "plants" / f"{name}.pages.json", HERE / "plants" / f"{name}.key.json"
        kj = json.loads(kp.read_text(encoding="utf-8"))
        return pages_from_json(pp.read_bytes()), kj, pp
    d = ROOT / (NULLS.get(name) or "data/processed/plants")
    pp = d / f"{name}.pages.json"
    return pages_from_json(pp.read_bytes()), None, pp


def jobs() -> list[dict]:
    J = []
    plants = [f"wordint_{v}_{l}_s{s}" for l in ("latin", "italian") for v in "abc" for s in (1, 2)]
    for p in plants:
        lang = p.split("_")[2]
        for fold in (0, 1):
            J.append({"id": f"main__{p}__f{fold}", "text": p, "lang": lang, "fold": fold, "method": "anneal",
                      "order": 4, "controls": True})
    for p in [x for x in plants if x.endswith("_s1")]:
        lang = p.split("_")[2]
        for o in OTHER[lang]:
            J.append({"id": f"wrong__{p}__{o}", "text": p, "lang": o, "fold": 0, "method": "anneal", "order": 4})
        J.append({"id": f"cut56__{p}", "text": p, "lang": lang, "fold": 0, "method": "anneal", "order": 4,
                  "cut": 56, "controls": True})
        J.append({"id": f"half__{p}", "text": p, "lang": lang, "kind": "half", "method": "anneal", "order": 4})
        if "_c_" not in p:
            J.append({"id": f"plain_o3__{p}", "text": p, "lang": lang, "fold": 0, "method": "anneal", "order": 3})
            J.append({"id": f"classes_o4__{p}", "text": p, "lang": lang, "fold": 0, "method": "classes", "order": 4})
    J.append({"id": "half__wordint_a_latin_s1__german", "text": "wordint_a_latin_s1", "lang": "german",
              "kind": "half", "method": "anneal", "order": 4})
    J.append({"id": "half__wordint_b_italian_s1__latin", "text": "wordint_b_italian_s1", "lang": "latin",
              "kind": "half", "method": "anneal", "order": 4})
    J.append({"id": "endtag__wordint_a_latin_s1", "text": "wordint_a_latin_s1", "lang": "latin", "fold": 0,
              "method": "anneal", "order": 4, "tag": "end"})
    for n in NULLS:
        J.append({"id": f"null__{n}__latin", "text": n, "lang": "latin", "fold": 0, "method": "anneal", "order": 4,
                  "controls": n == "null_tokmarkov"})
    for n in ("null_tokmarkov", "null_line_shuffle"):
        J.append({"id": f"null__{n}__italian", "text": n, "lang": "italian", "fold": 0, "method": "anneal",
                  "order": 4})
    for n in ("null_line_shuffle", "null_glyph_markov", "null_tokmarkov"):
        J.append({"id": f"half__{n}__latin", "text": n, "lang": "latin", "kind": "half", "method": "anneal",
                  "order": 4})
    for n, l in OOF.items():
        J.append({"id": f"oof__{n}", "text": n, "lang": l, "fold": 0, "method": "anneal", "order": 4})
    return J


def run(job: dict) -> str:
    out_p = RUNS / f"{job['id']}.json"
    if out_p.exists():
        return f"skip {job['id']}"
    t0 = time.time()
    try:
        from voynich.solvers import twopart as tp
        from voynich.solvers import wordint as W
        pages, kj, pp = text(job["text"])
        if job.get("cut"):
            pages = pages[: job["cut"]]
        novowel = bool(kj and kj.get("novowel"))
        lm, spec = lm_for(job["lang"], novowel, job["order"])
        res = {"job": job, "pages_sha256": hashlib.sha256(pp.read_bytes()).hexdigest(), "n_pages": len(pages),
               "lm_spec": spec, "lm_ref_bits": lm.meta.get("heldout_bits_per_symbol"), **tp.provenance(SEED)}
        wc = {"em_starts": 6}
        if job.get("kind") == "half":
            res["split_half"] = W.split_half_agreement(pages, lm, method=job["method"], seed=SEED, wcfg=wc)
        else:
            res.update(W.run_text(pages, lm, spec, fold=job["fold"], method=job["method"],
                                  truth=kj["truth"] if kj else None, tag=job.get("tag", "start"),
                                  controls=bool(job.get("controls", False)), seed=SEED, wcfg=wc,
                                  anneal_restarts=RESTARTS))
        res["wall_seconds"] = time.time() - t0
        with open(out_p, "w", encoding="utf-8", newline="") as f:
            json.dump(res, f, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
        return f"done {job['id']} {res['wall_seconds']:.0f}s acc={res.get('letter_acc_dev')}"
    except Exception:
        return f"FAIL {job['id']}\n{traceback.format_exc()}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    RUNS.mkdir(exist_ok=True)
    pri = ["main__", "null__", "wrong__", "half__", "oof__", "cut56__", "plain_o3__", "classes_o4__", "endtag__"]
    J = [j for j in jobs() if a.only in j["id"]]
    order = ["main0", "null__", "wrong__", "main1", "cut56__", "half__", "oof__", "plain_o3__", "classes_o4__",
             "endtag__"]

    def rank(j):
        k = j["id"].split("__")[0] + "__"
        return order.index(f"main{j['fold']}" if k == "main__" else k)
    J.sort(key=rank)
    if a.list:
        print(len(J), [j["id"] for j in J])
        return
    for lang in ("latin", "italian", "german"):   # build the o4 vowel-less models once, before the pool
        lm_for(lang, True, 4)
    with mp.Pool(min(a.procs, 4), maxtasksperchild=1) as pool:
        for msg in pool.imap_unordered(run, J):
            print(time.strftime("%H:%M:%S"), msg, flush=True)


if __name__ == "__main__":
    main()
