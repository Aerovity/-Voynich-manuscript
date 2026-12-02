"""Merge A2-order part results into result.json, summary.md and space_classes.csv."""
from __future__ import annotations

import csv
import json
from pathlib import Path


def _load(p: Path):
    with p.open("r", encoding="utf-8", newline="") as fh:
        return json.load(fh)


def _flagdesc(r):
    if not r["bh_flags"]:
        return "none"
    fl = sorted(r["bh_flags"], key=lambda f: f["p"])
    return "; ".join(f'{f["stream"]} {f["kind"]}@{f["at"]} p={f["p"]:.3f} eff={f["effect_bits"]:.4f}'
                     f'{"" if f["above_floor"] else " (below floor)"}' for f in fl[:6]) + \
        (f" (+{len(fl) - 6} more)" if len(fl) > 6 else "")


def merge(out: Path):
    ms = _load(out / "result_manuscript.json")
    plants = {}
    for f in sorted(out.glob("result_plants_*.json")):
        plants.update(_load(f)["plants"])
    s4 = _load(out / "result_s4.json")
    # plant verdicts
    def detected(name):
        return plants[name]["flagged_above_floor"]
    groups = {
        "columnar": [k for k in plants if k.startswith("columnar")],
        "interleave": [k for k in plants if k.startswith("interleave")],
        "mono (must NOT flag)": [k for k in plants if k.startswith("mono")],
    }
    plant_summary = {g: {k: {"flagged_bh": plants[k]["flagged"], "flagged_above_floor": detected(k)}
                         for k in ks} for g, ks in groups.items()}
    power_col = all(detected(k) for k in groups["columnar"])
    power_int = all(detected(k) for k in groups["interleave"])
    mono_clean = not any(detected(k) for k in groups["mono (must NOT flag)"])
    main = ms["s3"]["all/composite"]
    sig = main["flagged"]
    above = main["flagged_above_floor"]
    if not (power_col and power_int and mono_clean):
        verdict = "NO POWER"
    elif above:
        verdict = "PASS"
    else:
        verdict = "FAIL" + (" (present, too small to act on)" if sig else "")
    # by-product: token MI lag-1 excess share
    def share(r):
        return r["token"]["excess"][0] / r["token"]["entropy"]
    byprod = {"manuscript_all": share(main),
              **{f"manuscript_{s}": share(ms["s3"][f"{s}/composite"]) for s in ("currier_A", "currier_B")},
              **{k: share(plants[k]) for k in groups["mono (must NOT flag)"]}}
    result = {
        "meta": ms["meta"], "meta_s4": s4["meta"],
        "S3_lag_structure": {"manuscript": ms["s3"], "plants": plants, "plant_summary": plant_summary,
                             "power": {"columnar": power_col, "interleave": power_int,
                                       "mono_not_flagged": mono_clean},
                             "verdict": verdict,
                             "byproduct_token_mi_lag1_excess_share_of_token_entropy": byprod},
        "S4_space_reliability": s4["s4"],
    }
    with (out / "result.json").open("w", encoding="utf-8", newline="") as fh:
        json.dump(result, fh, indent=1)
    # CSV of S4 classes
    with (out / "space_classes.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["scope_view", "rank", "left_last", "right_first", "n_across", "n_across_dot",
                    "n_across_comma", "n_inside", "logodds", "ci_lo", "ci_hi", "logodds_dot", "logodds_comma"])
        for sv, r in s4["s4"].items():
            for c in r["classes"]:
                w.writerow([sv, c["rank"], c["left_last"], c["right_first"], c["n_across"],
                            c["n_across_."], c["n_across_,"], c["n_inside"], f'{c["logodds"]:.4f}',
                            f'{c["ci_lo"]:.4f}', f'{c["ci_hi"]:.4f}',
                            "" if c["logodds_."] is None else f'{c["logodds_."]:.4f}',
                            "" if c["logodds_,"] is None else f'{c["logodds_,"]:.4f}'])
    # summary
    L = ["# A2-order summary (fit split, paragraph loci, seed 408, 1000 permutations)", "",
         f"git {ms['meta']['git_commit']}; data {ms['meta']['data_hashes']}", "",
         "## S3 lag structure", "",
         "| scope/view | glyph excess d=1..5 (bits) | token excess d=1..3 | BH flags (q=0.10) |",
         "|---|---|---|---|"]
    for sv, r in ms["s3"].items():
        ge = ", ".join(f"{v:.4f}" for v in r["glyph"]["excess"][:5])
        te = ", ".join(f"{v:.4f}" for v in r["token"]["excess"][:3]) if "token" in r else "-"
        L.append(f"| {sv} | {ge} | {te} | {_flagdesc(r)} |")
    L += ["", "Plants (scope all-sized, composite = single cipher glyphs):", "",
          "| plant | glyph excess d=1..5 | token excess d=1..3 | BH flags |", "|---|---|---|---|"]
    for k, r in plants.items():
        ge = ", ".join(f"{v:.4f}" for v in r["glyph"]["excess"][:5])
        te = ", ".join(f"{v:.4f}" for v in r["token"]["excess"][:3])
        L.append(f"| {k} | {ge} | {te} | {_flagdesc(r)} |")
    L += ["", "Token MI lag-1 excess as share of token entropy (descriptive): " +
          ", ".join(f"{k} {100 * v:.2f}%" for k, v in byprod.items()), "",
          f"**S3_lag_structure: {verdict}** (columnar detected: {power_col}; interleave detected: {power_int}; "
          f"mono not flagged: {mono_clean}; manuscript all/composite BH flags: {len(main['bh_flags'])}, above floor: {above})",
          "", "## S4 space reliability (descriptive)", ""]
    for sv, r in s4["s4"].items():
        L.append(f"### {sv}: {r['n_classes']} classes with >= 50 across-space occurrences; spaces counted "
                 f"{r['n_spaces']}; rank Spearman (bifolio bootstrap) {r['rank_spearman_boot_mean']}")
        L.append("")
        if sv in ("all/composite", "all/atomic"):
            L.append("| rank | class (left last, right first) | n across | n inside | log-odds [95% CI] |")
            L.append("|---|---|---|---|---|")
            for c in r["classes"][:15]:
                L.append(f"| {c['rank']} | {c['left_last']} / {c['right_first']} | {c['n_across']} | "
                         f"{c['n_inside']} | {c['logodds']:.2f} [{c['ci_lo']:.2f}, {c['ci_hi']:.2f}] |")
            L.append("")
        for o in r["options"]:
            L.append(f"- option p{o['percentile']}: drop spaces at {o['n_classes']} classes with log-odds > "
                     f"{o['threshold_logodds']:.2f}: removes {o['spaces_removed']} of {r['total_spaces']} spaces "
                     f"({100 * o['share_removed']:.1f}%; by sep {o['spaces_removed_by_sep']}); bootstrap Jaccard "
                     f"{o['bootstrap_jaccard_mean']:.2f} [{o['bootstrap_jaccard_ci'][0]:.2f}, "
                     f"{o['bootstrap_jaccard_ci'][1]:.2f}]")
        L.append("")
    L.append("**S4_space_reliability: DESCRIPTIVE** (options above; primary = all/composite)")
    (out / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="")
