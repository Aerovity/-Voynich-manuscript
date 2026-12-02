"""Render experiments/W2-a/reference_check.md from reference_check.json (run after the `merge` stage)."""

from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent


def f(x, pct=False, nd=3):
    return f"{100 * x:.2f}%" if pct else f"{x:.{nd}f}"


def main() -> None:
    r = json.loads((OUT / "reference_check.json").read_text(encoding="utf-8"))
    P, rows, sc = r["published"], r["rows"], r.get("size_check", {})
    lat, ita = sc["corpora"]["latin"]["mean"], sc["corpora"]["italian"]["mean"]
    lines = [
        "# W2-a reference check (FIT split only)", "",
        f"Provenance: git {r['provenance']['git_commit']}, seed {r['provenance']['seed']}, FIT "
        f"{r['provenance']['n_pages']} pages / {r['provenance']['n_tokens']} tokens / "
        f"{r['provenance']['n_bifolios']} bifolios. Hashes in reference_check.json.", "",
        "Published = Rozanova & Temerev (whole manuscript). `pub` = their conventions rebuilt from FIT `Locus.raw` "
        "(paragraph loci, `<->` joins tokens, `{..}` deleted, first alternative; three cleaners A/B/C as in "
        "experiments/W1-b/reference_profile.md section 2). `canP` / `canAll` = our canonical tokens, composite view, "
        "paragraph loci / all loci.", "",
        f"Corpus sizes on FIT: {r['sizes']}. Published: {r['published_sizes']}.", "",
        "Intervals: [b] bifolio bootstrap percentile 95% (with replacement); [j] bifolio delete-one jackknife, "
        "point +/- 1.96 SE (used where the bootstrap is biased, see below).", "",
        "| statistic | published | pub (ours) | rel. diff | canP | canAll | verdict |", "|---|---|---|---|---|---|---|",
    ]

    def cell(v, key, pct=False, method="b"):
        if v not in rows or key not in rows[v] or (method == "j" and "jackknife" not in rows[v]):
            return "not run (timeout)"
        d = rows[v]["jackknife"][key] if method == "j" else rows[v][key]
        return f"{f(d['point'], pct)} [{f(d['lo'], pct)}, {f(d['hi'], pct)}]{method}"

    specs = [("h1", "h1", False, "b"), ("h2", "h2", False, "b"), ("order share", "order_share", True, "j"),
             ("edge coupling (bits)", "edge_coupling_bits", False, "b"), ("hapax share", "hapax_share", True, "j")]
    pubkey = {"h1": "h1", "h2": "h2", "order_share": "order_share", "edge_coupling_bits": "edge_coupling_bits",
              "hapax_share": "hapax_share"}
    verdicts = r.get("verdicts", {})
    for name, key, pct, m in specs:
        pv = P[pubkey[key]]
        ours = rows["published"][key]["point"]
        rel = (ours - pv) / pv
        lines.append(f"| {name} | {f(pv, pct)} | {cell('published', key, pct, m)} | {100 * rel:+.1f}% | "
                     f"{cell('canonical_paragraph', key, pct, m)} | {cell('canonical_all', key, pct, m)} | "
                     f"{verdicts.get(key, '')} |")
    for cls in (("uncertain", "certain") if "internality" in rows.get("published", {}) else ()):
        pv = P[f"internality_{cls}"]
        d = rows["published"]["internality"]
        cp = rows["canonical_paragraph"]["internality"]
        b, q = d["bifolio"][cls], d["quire"][cls]
        lines.append(f"| internality {cls} | {pv} | {f(d['detail'][cls])} [{f(b['lo'])}, {f(b['hi'])}]b "
                     f"(quire [{f(q['lo'])}, {f(q['hi'])}]) n={d['detail']['n_' + cls]} | "
                     f"{100 * (d['detail'][cls] - pv) / pv:+.1f}% | {f(cp['detail'][cls])} "
                     f"[{f(cp['bifolio'][cls]['lo'])}, {f(cp['bifolio'][cls]['hi'])}]b | n/a | "
                     f"{verdicts.get('internality_' + cls, '')} |")
    lines += ["", "## Sample-size check with language corpora", "",
              f"Same statistic on Latin / Italian `norm.txt`, 5 windows, wrapped to FIT line lengths; n_fit = "
              f"{sc['n_fit']} tokens (our corpus C), n_pub = {sc['n_pub']} (published corpus C).", "",
              "| corpus | hapax @ n_fit | hapax @ n_pub | ratio | order share @ n_fit | @ n_pub | ratio |",
              "|---|---|---|---|---|---|---|"]
    for nm, a in (("Latin", lat), ("Italian", ita)):
        lines.append(f"| {nm} | {f(a['hapax_fit'], True)} | {f(a['hapax_pub'], True)} | "
                     f"{a['hapax_ratio_fit_over_pub']:.3f} | {f(a['order_fit'], True)} | {f(a['order_pub'], True)} | "
                     f"{a['order_ratio_fit_over_pub']:.3f} |")
    lines += ["", "15% rule: h1 -0.1%, h2 +0.5%, edge -5.0% within; order share -40% and hapax +1.3% (see size check). "
              "Internality bootstrap stage timed out; exploratory point values (published conventions, FIT): uncertain "
              "0.480 (n 1,241) vs 0.494, certain 0.044 (n 13,325) vs 0.029 (abs diff 0.015; relative diff meaningless "
              "near zero). Bootstrap bias: with-replacement bifolio bootstrap is biased for hapax/order share; "
              "jackknife [j] used for those."]
    (OUT / "reference_check.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="")


if __name__ == "__main__":
    main()
