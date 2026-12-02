"""A2-line: run screens S1, S5, S6 (prereg/A2.yaml) on the FIT split + planted controls.

uv run python experiments/A2-line/run.py [n_perm]
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

from voynich.ciphers import get_family
from voynich.data import data_hashes, filter_pages, load_pages
from voynich.glyphs import to_glyphs
from voynich.screens.line import bh, line_index_labels, pool_labels, s1_screen, s5_screen, s6_screen

SEED = 408
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FLOOR = {"S1": 0.02, "S5": 0.10, "S6_sim": 0.02, "S6_mi": 0.05}


def build_doc(pages, view):
    """Physical lines of paragraph loci. Rules: locus kind paragraph (type P*); a '=' locus (same line,
    separated by white space) is merged into the preceding line; a new paragraph starts at the first
    paragraph locus of a page, at a locus whose raw text contains '<%>', and after a locus whose raw
    text contains '<$>'. Lines with no tokens are dropped."""
    bif = {}
    doc = []
    para = -1
    for pi, p in enumerate(pages):
        b = bif.setdefault(p.bifolio, len(bif))
        first, ended = True, False
        for l in p.loci:
            if not l.locus_type.startswith("P"):
                continue
            toks = [g for g in (to_glyphs(t, view) for t in l.tokens) if g]
            if l.unit_flag == "=" and not first and doc and doc[-1]["page"] == pi:
                doc[-1]["tokens"].extend(toks)
                ended = ended or "<$>" in l.raw
                continue
            if first or ended or "<%>" in l.raw:
                para += 1
            first, ended = False, "<$>" in l.raw
            doc.append({"page": pi, "para": para, "bifolio": b, "tokens": toks})
    return [ln for ln in doc if ln["tokens"]]


def s1_labels(doc, pool_counts=None):
    first = [ln["tokens"][0][0] for ln in doc]
    pfirst, cur = [], None
    for i, ln in enumerate(doc):
        if i == 0 or ln["para"] != doc[i - 1]["para"]:
            cur = first[i]
        pfirst.append(cur)
    idx = line_index_labels([ln["para"] for ln in doc])
    pc = pool_counts or {"line_first_glyph": Counter(first), "para_first_glyph": Counter(pfirst)}
    return {
        "line_first_glyph": pool_labels(first, pc["line_first_glyph"]),
        "para_first_glyph": pool_labels(pfirst, pc["para_first_glyph"]),
        "line_index": idx,
    }, pc


def plant_docs(template, lang):
    """Plain, mono, S1 two-key and S5 positional texts with the template's line/token counts."""
    words = (ROOT / "data" / "corpora" / lang / "norm.txt").read_text(encoding="utf-8").split()
    need = sum(len(ln["tokens"]) for ln in template)
    words = words[:need]
    plain, k = [], 0
    for ln in template:
        n = len(ln["tokens"])
        plain.append(words[k:k + n]); k += n
    alpha = sorted({c for w in words for c in w})
    rng = np.random.default_rng(SEED)
    mono = get_family("mono")
    mk = mono.random_key(rng, plain_alphabet=alpha)
    enc_mono = mono.encode(plain, mk, rng)
    k0, k1 = mono.random_key(rng, plain_alphabet=alpha), mono.random_key(rng, plain_alphabet=alpha)
    use1 = rng.integers(2, size=len(plain))
    enc0, enc1 = mono.encode(plain, k0, rng), mono.encode(plain, k1, rng)
    two = [(["!"] + list(e1) if u else ["?"] + list(e0)) for u, e0, e1 in zip(use1, enc0, enc1)]
    pos = get_family("positional")
    pk = pos.random_key(rng, inner="mono", inner_params={"plain_alphabet": alpha},
                        n_initial_variants=6, n_final_variants=0)
    enc_pos = pos.encode(plain, pk, rng)

    def mk_doc(text_lines, tokfn=list):
        return [{**{x: ln[x] for x in ("page", "para", "bifolio")}, "tokens": [tokfn(t) for t in tl]}
                for ln, tl in zip(template, text_lines)]

    return {
        "plain": mk_doc(plain), "mono": mk_doc(enc_mono),
        "two_key": mk_doc(two), "positional": mk_doc(enc_pos),
    }, {"alphabet": "".join(alpha), "n_words": len(words), "two_key_share_key1": float(use1.mean())}


def git_commit():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    except Exception as e:  # pragma: no cover
        return f"unavailable: {e}"


def save(res):
    (HERE / "result.json").write_text(json.dumps(res, indent=1), encoding="utf-8", newline="")


PARTS = tuple(f"{v}:{s}" for v in ("composite", "atomic") for s in ("all", "currier_A", "currier_B")) + (
    "latin", "italian")


def merge():
    """Combine the four part files (each its own <5 min run) into result.json and apply decisions."""
    res = None
    for part in PARTS:
        r = json.loads((HERE / f"part_{part.replace(':', '_')}.json").read_text(encoding="utf-8"))
        if res is None:
            res = {k: v for k, v in r.items() if k not in ("manuscript", "plants", "runtime_s", "part")}
            res.update(manuscript={}, plants={}, runtime_s={})
        assert r["data_hashes"] == res["data_hashes"]
        res.setdefault("n_perm_by_part", {})[part] = r["n_perm"]
        for v, blk in r["manuscript"].items():
            res["manuscript"].setdefault(v, {}).update(blk)
        res["plants"].update(r["plants"])
        res["runtime_s"][part] = r["runtime_s"]
    decide(res)
    save(res)


def main(n_perm: int, part: str):
    t0 = time.time()
    pages = load_pages("fit")
    scopes = {"all": pages, "currier_A": filter_pages(pages, currier="A"), "currier_B": filter_pages(pages, currier="B")}
    res = {"task": "A2-line", "prereg": "prereg/A2.yaml@d76f551", "seed": SEED, "n_perm": n_perm,
           "git_commit": git_commit(), "data_hashes": data_hashes(), "floors": FLOOR, "part": part,
           "manuscript": {}, "plants": {}}
    out = HERE / f"part_{part.replace(':', '_')}.json"

    def save(r):
        out.write_text(json.dumps(r, indent=1), encoding="utf-8", newline="")

    for view in [v for v in ("composite", "atomic") if part.startswith(v + ":")]:
        # classes with < 20 lines in fit (scope all, same view) pooled as 'other', also for A and B
        _, pool = s1_labels(build_doc(pages, view))
        for scope, pg in [(s, p) for s, p in scopes.items() if part == f"{view}:{s}"]:
            doc = build_doc(pg, view)
            labs, _ = s1_labels(doc, pool)
            r = {"n_lines": len(doc), "n_tokens": sum(len(l["tokens"]) for l in doc),
                 "n_paragraphs": len({l["para"] for l in doc})}
            r["S1"] = {v: s1_screen(doc, labs[v], n_perm, SEED) for v in labs}
            r["S5"] = s5_screen(doc, n_perm, SEED)
            r["S6"] = s6_screen(doc, n_perm, SEED)
            res["manuscript"].setdefault(view, {})[scope] = r
            print(view, scope, f"{time.time() - t0:.0f}s", flush=True)
            save(res)
    template = build_doc(pages, "composite")
    for lang in [l for l in ("latin", "italian") if l == part]:
        docs, meta = plant_docs(template, lang)
        pr = {"meta": meta, "S1": {}, "S5": {}, "S6": {}}
        for name in ("two_key", "mono", "plain"):
            d = docs[name]
            labs, _ = s1_labels(d)
            pr["S1"][name] = {"line_first_glyph": s1_screen(d, labs["line_first_glyph"], n_perm, SEED)}
        for name in ("positional", "mono", "plain"):
            pr["S5"][name] = s5_screen(docs[name], n_perm, SEED)
        for name in ("mono", "plain"):
            pr["S6"][name] = s6_screen(docs[name], n_perm, SEED)
        res["plants"][lang] = pr
        print("plants", lang, f"{time.time() - t0:.0f}s", flush=True)
        save(res)
    res["runtime_s"] = time.time() - t0
    save(res)


def _tests(screen_block, screen):
    """(name, p, above_floor) for every test of one screen block."""
    out = []
    if screen == "S1":
        for v, r in screen_block.items():
            out.append((v, r["p"], r["excess"] >= FLOOR["S1"]))
    elif screen == "S5":
        for v in ("first_minus_medial", "last_minus_medial"):
            r = screen_block[v]
            out.append((v, r["p"], abs(r["statistic"]) >= FLOOR["S5"]))
    else:
        for off in ("offset_-1", "offset_+0", "offset_+1"):
            out.append((off + ".mi", screen_block[off]["mi"]["p"], screen_block[off]["mi"]["excess"] >= FLOOR["S6_mi"]))
            out.append((off + ".sim", screen_block[off]["sim"]["p"], screen_block[off]["sim"]["excess"] >= FLOOR["S6_sim"]))
    return out


def decide(res):
    """BH q=0.10 within each screen (per view, across scopes x variants); plants BH within each screen."""
    dec = {}
    for view, scopes in res["manuscript"].items():
        for s in ("S1", "S5", "S6"):
            rows = [(sc, *t) for sc, blk in scopes.items() for t in _tests(blk[s], s)]
            d = bh([r[2] for r in rows], 0.10)
            dec.setdefault(view, {})[s] = [
                {"scope": r[0], "test": r[1], "p": r[2], "bh_sig": bool(k), "above_floor": bool(r[3]),
                 "status": ("flagged" if k and r[3] else "present, too small to act on" if k else "not significant")}
                for r, k in zip(rows, d)]
    pdec = {}
    for s in ("S1", "S5", "S6"):
        rows = [(lang, name, *t) for lang, pr in res["plants"].items() for name, blk in pr[s].items()
                for t in _tests(blk, s)]
        d = bh([r[3] for r in rows], 0.10)
        pdec[s] = [{"lang": r[0], "text": r[1], "test": r[2], "p": r[3], "bh_sig": bool(k),
                    "above_floor": bool(r[4]), "flagged": bool(k and r[4])} for r, k in zip(rows, d)]
    res["decisions"] = {"manuscript": dec, "plants": pdec}
    target = {"S1": ("two_key", "line_first_glyph"), "S5": ("positional", None), "S6": (None, None)}
    verdict = {}
    for s in ("S1", "S5", "S6"):
        tt, tv = target[s]
        if tt is None:
            power = None
        else:
            power = all(any(r["flagged"] for r in pdec[s] if r["lang"] == lg and r["text"] == tt
                            and (tv is None or r["test"] == tv)) for lg in res["plants"])
        mono_flag = any(r["flagged"] for r in pdec[s] if r["text"] == "mono")
        ms = any(r["status"] == "flagged" for r in dec["composite"][s] if r["scope"] == "all")
        if power is False:
            v = "NO POWER"
        else:
            v = ("CONTROL FAILED (unplanted mono flagged)" if mono_flag else "PASS") if ms else "FAIL"
        verdict[s] = {"verdict": v, "plant_detected_both_langs": power, "mono_control_flagged": mono_flag,
                      "manuscript_flagged_all_composite": ms}
    res["verdicts"] = verdict


if __name__ == "__main__":
    if sys.argv[1] == "merge":
        merge()
    else:
        main(int(sys.argv[2]) if len(sys.argv) > 2 else 1000, sys.argv[1])
