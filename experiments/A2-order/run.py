"""A2 screens S3 (lag structure) and S4 (space reliability) on the FIT split, prereg/A2.yaml.

Usage: uv run python experiments/A2-order/run.py --part {manuscript,plants,s4,merge} [--n-perm 1000]
Each part writes experiments/A2-order/result_<part>.json; ``merge`` writes result.json, summary.md
and space_classes.csv.
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from voynich.data import data_hashes, filter_pages, load_pages  # noqa: E402
from voynich.glyphs import to_glyphs  # noqa: E402
from voynich.screens.order import s3_screen, s4_screen  # noqa: E402

OUT = Path(__file__).resolve().parent
SEED = 408
SCOPES = {"all": None, "currier_A": "A", "currier_B": "B"}
VIEWS = ("composite", "atomic")


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(ROOT), capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception as e:  # pragma: no cover
        return f"unknown ({e})"


def para_loci(pages):
    for p in pages:
        for l in p.loci:
            if l.locus_type[:1] == "P":
                yield p, l


def ms_text(pages, view):
    """Paragraph lines as list[line][token][glyph]; empty tokens dropped."""
    text = []
    for _, l in para_loci(pages):
        line = [g for g in (to_glyphs(t, view) for t in l.tokens) if g]
        text.append(line)
    return text


def ms_seps_lines(pages, view):
    lines, units = [], []
    for p, l in para_loci(pages):
        row = []
        for i, t in enumerate(l.tokens):
            if i:
                row.append(l.seps[i - 1])
            row.append(to_glyphs(t, view))
        lines.append(row)
        units.append(p.bifolio)
    return lines, units


def scope_pages(pages, scope):
    c = SCOPES[scope]
    return pages if c is None else filter_pages(pages, currier=c)


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    return o


def meta(extra=None):
    m = {"prereg": "prereg/A2.yaml", "seed": SEED, "git_commit": git_commit(),
         "data_hashes": data_hashes(), "split": "fit", "loci": "paragraph (locus_type P*)"}
    m.update(extra or {})
    return m


# ---------------------------------------------------------------------------------------------


def part_manuscript(n_perm):
    pages = load_pages("fit")
    out = {"meta": meta({"n_perm": n_perm}), "s3": {}}
    for scope in SCOPES:
        sp = scope_pages(pages, scope)
        for view in VIEWS:
            t0 = time.time()
            r = s3_screen(ms_text(sp, view), n_perm=n_perm, seed=SEED, do_tokens=(view == "composite"))
            r["seconds"] = round(time.time() - t0, 1)
            r["n_pages"] = len(sp)
            out["s3"][f"{scope}/{view}"] = r
            print(scope, view, r["seconds"], "s, flags:", len(r["bh_flags"]), flush=True)
    return out


def corpus_words(lang):
    path = ROOT / "data" / "corpora" / lang / "norm.txt"
    with path.open("r", encoding="utf-8", newline="") as fh:
        return fh.read().split()


def cut(words, counts, start=0):
    out, i = [], start
    for n in counts:
        out.append(words[i:i + n])
        i += n
    return out


def part_plants(n_perm, only=None):
    from voynich.ciphers import get_family
    pages = load_pages("fit")
    counts = [len([t for t in l.tokens if to_glyphs(t, "composite")]) for _, l in para_loci(pages)]
    rng = np.random.default_rng(SEED)
    mono = get_family("mono")
    col = get_family("transpose_columnar")
    plants = {}
    words = {lang: corpus_words(lang) for lang in ("latin", "italian")}
    for lang in ("latin", "italian"):
        plain = cut(words[lang], counts)
        k = mono.random_key(rng)
        plants[f"mono_{lang}"] = mono.encode(plain, k, rng)
        for w in (5, 7):
            kc = col.random_key(rng, n_cols=w)
            plants[f"columnar{w}_{lang}"] = col.encode(plain, kc, rng)
    # two-stream interleave: latin + italian, different mono keys
    ka, kb = mono.random_key(rng), mono.random_key(rng)
    na = [(n + 1) // 2 for n in counts]
    nb = [n // 2 for n in counts]
    A = mono.encode(cut(words["latin"], na), ka, rng)
    B = mono.encode(cut(words["italian"], nb), kb, rng)
    tok_lines, gly_lines = [], []
    for a, b in zip(A, B):
        line = []
        for i in range(max(len(a), len(b))):
            if i < len(a):
                line.append(a[i])
            if i < len(b):
                line.append(b[i])
        tok_lines.append(line)
        ga, gb = list("".join(a)), list("".join(b))
        m = min(len(ga), len(gb))
        g = [x for pair in zip(ga[:m], gb[:m]) for x in pair] + ga[m:] + gb[m:]
        lens = [len(t) for t in line]
        pos, newline = 0, []
        for L in lens:
            newline.append("".join(g[pos:pos + L]))
            pos += L
        gly_lines.append(newline)
    plants["interleave_token"] = tok_lines
    plants["interleave_glyph"] = gly_lines
    out = {"meta": meta({"n_perm": n_perm, "plant_seed": SEED,
                         "plant_tokens": int(sum(counts)), "plant_lines": len(counts)}), "plants": {}}
    for name, lines_ in plants.items():
        if only and name not in only:
            continue
        t0 = time.time()
        text = [[list(t) for t in line if t] for line in lines_]
        r = s3_screen(text, n_perm=n_perm, seed=SEED)
        r["seconds"] = round(time.time() - t0, 1)
        out["plants"][name] = r
        print(name, r["seconds"], "s, flagged:", r["flagged"], r["flagged_above_floor"], flush=True)
    return out


def part_s4():
    pages = load_pages("fit")
    out = {"meta": meta({"n_boot": 200, "min_count": 50, "seps": [".", ","],
                         "excluded_seps": ["-", "~ (drawing breaks)"]}), "s4": {}}
    for scope in SCOPES:
        sp = scope_pages(pages, scope)
        for view in VIEWS:
            lines_, units = ms_seps_lines(sp, view)
            out["s4"][f"{scope}/{view}"] = s4_screen(lines_, units, min_count=50, n_boot=200, seed=SEED)
            print(scope, view, out["s4"][f"{scope}/{view}"]["n_classes"], flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", required=True, choices=["manuscript", "plants", "s4", "merge"])
    ap.add_argument("--n-perm", type=int, default=1000)
    ap.add_argument("--tag", default="")
    ap.add_argument("--only", default="", help="comma list of plant names")
    a = ap.parse_args()
    if a.part == "merge":
        from merge import merge  # experiments/A2-order/merge.py
        merge(OUT)
        sys.exit(0)
    t0 = time.time()
    res = {"manuscript": lambda: part_manuscript(a.n_perm), "plants": lambda: part_plants(a.n_perm, [x for x in a.only.split(",") if x]),
           "s4": part_s4}[a.part]()
    res["meta"]["seconds_total"] = round(time.time() - t0, 1)
    path = OUT / f"result_{a.part}{a.tag}.json"
    with path.open("w", encoding="utf-8", newline="") as fh:
        json.dump(jsonable(res), fh, indent=1)
    print("wrote", path)
