"""W2-a reference check, line-position effects and FIT fingerprint.

Run: uv run python "experiments/W2-a/run_reference_check.py"
Writes experiments/W2-a/{reference_check.json, line_position.json, fit_fingerprint.json}.
FIT pages only (voynich.data.load_pages("fit")).
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from voynich.data import data_hashes, load_pages
from voynich.stats import core, published as pb
from voynich.stats.fingerprint import COMPONENTS, fingerprint

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
SEED = 408
PART = "reference_check.part_misc.json"
N_BOOT_CHEAP, N_BOOT_SHUF, INNER_SHUF, N_BOOT_INT = 200, 50, 10, 150
PUBLISHED = {  # Rozanova & Temerev (arXiv 2608.17096); sizes from reference_profile.md §2-3
    "h1": 3.98, "h2": 2.69, "order_share": 0.0079, "edge_coupling_bits": 0.197, "hapax_share": 0.697,
    "internality_uncertain": 0.494, "internality_certain": 0.029,
}
PUB_SIZES = {"corpus_b_tokens": 34175, "corpus_c_tokens": 32747, "corpus_a_lines": 3880}


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception as e:  # noqa: BLE001
        return f"unavailable: {e}"


def dump(name: str, obj) -> None:
    (OUT / name).write_text(json.dumps(obj, indent=1, default=float), encoding="utf-8", newline="")


def group_pages(pages, key="bifolio"):
    g = defaultdict(list)
    for p in pages:
        g[getattr(p, key)].append(p)
    return dict(g)


def group_blines(blines, key="bifolio"):
    g = defaultdict(list)
    for b in blines:
        g[b[key]].append(b)
    return dict(g)


def ci(b, k):
    s = b["stats"][k]
    return {"point": s["point"], "lo": s["lo"], "hi": s["hi"], "sd": s["sd"]}


def corpus_tokens(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").split()


def wrap(tokens: list[str], lengths: list[int], n: int) -> list[list[str]]:
    """First n tokens wrapped to the Voynich line-length sequence (cycled)."""
    out, i, j = [], 0, 0
    while i < n:
        L = min(lengths[j % len(lengths)], n - i)
        out.append(tokens[i:i + L])
        i += L
        j += 1
    return out


def deep_merge(a: dict, b: dict) -> dict:
    out = dict(a)
    for k, v in b.items():
        out[k] = deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def merge_parts() -> None:
    res: dict = {}
    for f in sorted(OUT.glob("reference_check.part_*.json")):
        res = deep_merge(res, json.loads(f.read_text(encoding="utf-8")))
    res.pop("runtime_s_last_stage", None)
    dump("reference_check.json", res)


def main() -> None:
    global PART
    stages = set(sys.argv[1:]) or {"ref", "int", "size", "jk", "lp", "fp"}
    if stages == {"merge"}:
        return merge_parts()
    PART = "reference_check.part_" + "_".join(sorted(stages)) + ".json"
    t0 = time.time()
    pages = load_pages("fit")
    prov = {"split": "fit", "seed": SEED, "git_commit": git_commit(), "data_hashes": data_hashes(),
            "n_pages": len(pages), "n_tokens": sum(len(l.tokens) for p in pages for l in p.loci),
            "n_bifolios": len({p.bifolio for p in pages}), "n_quires": len({p.quire for p in pages})}
    gp = group_pages(pages)
    res: dict = {"provenance": prov, "published": PUBLISHED, "published_sizes": PUB_SIZES, "rows": {}}

    # ---- corpora under both conventions
    pubB = lambda ps: pb.corpus_b_tokens(ps)                                   # noqa: E731
    pubC = lambda ps: pb.corpus_c(ps)                                          # noqa: E731
    canAll = lambda ps: [list(l.tokens) for p in ps for l in p.loci if l.tokens]  # noqa: E731
    canP = lambda ps: [list(l.tokens) for p in ps for l in p.loci if l.tokens and l.locus_type.startswith("P")]  # noqa: E731
    sizes = {"pub_B_tokens": sum(map(len, pubB(pages))), "pub_C_tokens": sum(map(len, pubC(pages))),
             "pub_C_lines": len(pubC(pages)), "pub_A_lines": len(pb.corpus_a(pages)),
             "canon_all_tokens": sum(map(len, canAll(pages))), "canon_P_tokens": sum(map(len, canP(pages)))}
    res["sizes"] = sizes
    print(sizes, flush=True)

    variants = {"published": (pubB, pubC, "chars"), "canonical_paragraph": (canP, canP, "composite"),
                "canonical_all": (canAll, canAll, "composite")}
    for vname, (ent_c, line_c, view) in (variants.items() if "ref" in stages else []):
        row = {}
        b = core.bootstrap(gp, lambda ps: core.glyph_entropies(ent_c(ps), view, "published"), N_BOOT_CHEAP, SEED)
        row["h1"], row["h2"] = ci(b, "0"), ci(b, "1")
        b = core.bootstrap(gp, lambda ps: core.hapax_share(line_c(ps)), N_BOOT_CHEAP, SEED)
        row["hapax_share"] = ci(b, "")
        pt = core.token_order_share(line_c(pages), 2000, 100, SEED)
        b = core.bootstrap(gp, lambda ps: core.token_order_share(line_c(ps), 2000, INNER_SHUF, SEED)["share"],
                           N_BOOT_SHUF, SEED)
        row["order_share"] = {**ci(b, ""), "point": pt["share"], "detail": pt}
        pt = core.edge_coupling(line_c(pages), view, 100, SEED)
        b = core.bootstrap(gp, lambda ps: core.edge_coupling(line_c(ps), view, INNER_SHUF, SEED)["excess_bits"],
                           N_BOOT_SHUF, SEED)
        row["edge_coupling_bits"] = {**ci(b, ""), "point": pt["excess_bits"], "detail": pt}
        res["rows"][vname] = {**res["rows"].get(vname, {}), **row}
        dump(PART, res)
        print(vname, "done", round(time.time() - t0), "s", flush=True)

    # ---- internality: published corpus A and canonical (paragraph loci), bifolio and quire bootstrap
    A = pb.corpus_a(pages)
    canA = core.internality_lines_from_pages(pages, "composite")
    for vname, bl in ((("published", A), ("canonical_paragraph", canA)) if "int" in stages else ()):
        point = core.internality_index(bl)
        out = {"detail": point}
        for key in ("bifolio", "quire"):
            b = core.bootstrap(group_blines(bl, key), core.internality_index, N_BOOT_INT, SEED)
            out[key] = {k: ci(b, k) for k in ("uncertain", "certain", "break", "first", "mid", "linebreak")
                        if k in b["stats"]}
        res["rows"].setdefault(vname, {})["internality"] = out
    dump(PART, res)
    print("internality done", round(time.time() - t0), "s", flush=True)

    # ---- size check with language corpora (published statistic on equal-sized samples)
    lengths = [len(l) for l in pubC(pages)]
    n_fit, n_pub = sizes["pub_C_tokens"], PUB_SIZES["corpus_c_tokens"]
    size_check = {"n_fit": n_fit, "n_pub": n_pub, "line_lengths": "FIT corpus-C line lengths, cycled",
                  "corpora": {}}
    for lang in (("latin", "italian") if "size" in stages else ()):
        toks = corpus_tokens(ROOT / "data" / "corpora" / lang / "norm.txt")
        starts = np.linspace(0, len(toks) - n_pub, 5).astype(int)
        recs = []
        for s in starts:
            seg = toks[s:s + n_pub]
            r = {"start": int(s)}
            for tag, n in (("fit", n_fit), ("pub", n_pub)):
                L = wrap(seg, lengths, n)
                r[f"hapax_{tag}"] = core.hapax_share(L)
                r[f"order_{tag}"] = core.token_order_share(L, 2000, 50, SEED)["share"]
            recs.append(r)
        agg = {k: float(np.mean([r[k] for r in recs])) for k in recs[0] if k != "start"}
        agg["hapax_ratio_fit_over_pub"] = agg["hapax_fit"] / agg["hapax_pub"]
        agg["order_ratio_fit_over_pub"] = agg["order_fit"] / agg["order_pub"]
        size_check["corpora"][lang] = {"n_tokens_corpus": len(toks), "windows": recs, "mean": agg}
    if "size" in stages:
        res["size_check"] = size_check
        dump(PART, res)
        print("size check done", round(time.time() - t0), "s", flush=True)

    # ---- jackknife (delete-one bifolio) for statistics the with-replacement bootstrap biases
    if "jk" in stages:
        for vname, (ent_c, line_c, view) in variants.items():
            jk = core.jackknife(gp, lambda ps: {
                "hapax_share": core.hapax_share(line_c(ps)),
                "order_share": core.token_order_share(line_c(ps), 2000, 50, SEED)["share"],
                "edge_coupling_bits": core.edge_coupling(line_c(ps), view, 50, SEED)["excess_bits"],
                "h1": core.glyph_entropies(ent_c(ps), view, "published")[0],
                "h2": core.glyph_entropies(ent_c(ps), view, "published")[1]})
            res["rows"].setdefault(vname, {})["jackknife"] = {k: ci(jk, k) for k in jk["stats"]}
            dump(PART, res)
            print(vname, "jackknife done", round(time.time() - t0), "s", flush=True)

    # ---- line-position effects (canonical, composite, all loci and paragraph loci)
    if "lp" in stages:
        line_positions(pages, gp, prov)
    if "fp" in stages:
        fit_fp(pages, gp, prov, canAll)
    if stages & {"ref", "int", "size", "jk"}:
        res["runtime_s_" + "_".join(sorted(stages))] = round(time.time() - t0, 1)
        dump(PART, res)


def line_positions(pages, gp, prov):
    lp = {"provenance": prov}
    for tag, kinds in (("all_loci", None), ("paragraph_loci", ("P",))):
        lp[tag] = core.line_position_effects(pages, "composite", kinds, min_count=50)
    # strongest effects: |log2 enrichment vs the token-edge baseline|, >= 20 occurrences at the position
    cands = []
    for g, d in lp["paragraph_loci"]["glyphs"].items():
        for pos, base in (("line_initial", "enrich_token_initial"), ("line_final", "enrich_token_final"),
                          ("paragraph_initial", "enrich_line_initial")):
            e = d[pos][base]
            if d[pos]["count"] >= 20 and e > 0 and math.isfinite(e):
                cands.append((abs(math.log2(e)), g, pos, base, e, d[pos]["count"], d[pos]["enrich_overall"]))
    cands.sort(reverse=True)
    top = []
    for _, g, pos, base, e, c, eo in cands[:6]:
        b = core.bootstrap(gp, lambda ps, g=g, pos=pos, base=base: core.line_position_effects(
            ps, "composite", ("P",), min_count=1)["glyphs"].get(g, {}).get(pos, {}).get(base, float("nan")),
            200, SEED)
        top.append({"glyph": g, "position": pos, "baseline": base, "enrichment": e, "count": c,
                    "enrich_overall": eo, "ci": ci(b, "")})
    lp["strongest"] = top
    dump("line_position.json", lp)


def fit_fp(pages, gp, prov, canAll):
    # ---- FIT fingerprint (canonical, all loci, composite) and per-component scale
    target = fingerprint(canAll(pages), "composite", 100, SEED)
    b = core.bootstrap(gp, lambda ps: fingerprint(canAll(ps), "composite", INNER_SHUF, SEED), N_BOOT_SHUF, SEED)
    prefix = ("types_5k", "types_10k", "types_15k", "hapax_15k")

    def prefix_stats(ps):
        L = canAll(ps)
        flat = [t for l in L for t in l]
        t5, t10, t15 = core.type_token_curve(L, [5000, 10000, 15000])
        return {"types_5k": t5, "types_10k": t10, "types_15k": t15, "hapax_15k": core.hapax_share([flat[:15000]])}

    perm = core.permutation_subsample(gp, prefix_stats, 500, SEED)
    jk = core.jackknife(gp, lambda ps: {"order_share": core.token_order_share(canAll(ps), 2000, 50, SEED)["share"]})
    scale, source = {}, {}
    for k in COMPONENTS:
        if k in prefix:
            scale[k], source[k] = perm["stats"][k]["sd"], "bifolio permutation subsample (500 orders)"
        elif k == "order_share":
            scale[k], source[k] = jk["stats"][k]["sd"], "bifolio delete-one jackknife SE (50 shuffles)"
        else:
            scale[k], source[k] = b["stats"][k]["sd"], f"bifolio bootstrap SD ({N_BOOT_SHUF} reps, {INNER_SHUF} shuffles)"
    fp = {"provenance": prov, "lines": "canonical tokens, all locus kinds, FIT, reading order", "view": "composite",
          "target": target, "scale": scale, "scale_source": source,
          "bootstrap_with_replacement": {k: ci(b, k) for k in COMPONENTS},
          "permutation_subsample": {k: ci(perm, k) for k in prefix},
          "jackknife": {"order_share": ci(jk, "order_share")},
          "note": "With-replacement bifolio bootstrap biases type counts/hapax down and order share up "
                  "(duplicated bifolios create repeats); those components use the permutation subsample or "
                  "the jackknife instead. Plants should use the same page/line skeleton and reading order."}
    dump("fit_fingerprint.json", fp)


if __name__ == "__main__":
    sys.exit(main())
