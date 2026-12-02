"""Write experiments/A1/summary.md (one table + one-sentence verdict) from result.json."""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent


def f(x, n=3):
    return f"{x:.{n}f}"


if __name__ == "__main__":
    with open(OUT / "result.json", encoding="utf-8", newline="") as fh:
        r = json.load(fh)
    c = r["composite"]
    m, rv = c["main_B_onto_A"], c["reverse_A_onto_B"]
    sh = [s["closure"] for s in c["shuffled"]]
    pl = c["plant"]
    cc = r["corpus_controls_composite"]
    d = r["decision_composite"]
    rows = [
        ("B onto A (main), B_val", f(m["H_id"]), f(m["H_perm"]), f(m["H_self"]),
         f"{f(m['closure'])} [{f(m['closure_ci95'][0])}, {f(m['closure_ci95'][1])}]",
         f"{m['key_change_val']['glyphs_moved']} / {100 * m['key_change_val']['share_occurrences_moved']:.2f}%"),
        ("A onto B (reverse), A_val", f(rv["H_id"]), f(rv["H_perm"]), f(rv["H_self"]),
         f"{f(rv['closure'])} [{f(rv['closure_ci95'][0])}, {f(rv['closure_ci95'][1])}]",
         f"{rv['key_change_val']['glyphs_moved']} / {100 * rv['key_change_val']['share_occurrences_moved']:.2f}%"),
        ("main, B_fit (in-sample H_self)", f(m["H_fit"]["H_id_fit"]), f(m["H_fit"]["H_perm_fit"]),
         f(m["H_fit"]["H_self_fit_insample"]), f(m["closure_fit_insample"]), ""),
        ("shuffled B_fit keys (10), B_val", "", "", "", f"mean {f(sum(sh) / len(sh))}, max {f(max(sh))}", ""),
        ("unrelated_source (Latin relabelled -> A)", f(cc["unrelated_source"]["H_id"]), f(cc["unrelated_source"]["H_perm"]),
         f(cc["unrelated_source"]["H_self"]), f(cc["unrelated_source"]["closure"]), ""),
        ("related_not_substituted (Italian -> Latin)", f(cc["related_not_substituted"]["H_id"]),
         f(cc["related_not_substituted"]["H_perm"]), f(cc["related_not_substituted"]["H_self"]),
         f(cc["related_not_substituted"]["closure"]), ""),
        ("plants (10), relabelled A_val", "", "", "",
         f"min {f(min(p['closure'] for p in pl['plants']))}; recovery min "
         f"{f(min(p['recovery_A_val'] for p in pl['plants']))}; pass {pl['n_pass']}/10", ""),
    ]
    lines = ["# A1 summary (composite glyph view, prereg/A1.yaml)", "",
             "| condition | H_id | H_perm | H_self | closure [95% CI] | glyphs moved / share |",
             "|---|---|---|---|---|---|"]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    lines += ["", f"Flexibility log2(q!) = {f(m['flexibility_bits_log2_q_factorial'], 1)} bits (q = {c['q']}); "
              f"total gain on B_val = {f(m['gain_bits_total'], 1)} bits. Validation calls used: {r['validation_calls_used']}.", ""]
    if "atomic" in r:
        a = r["atomic"]["main_B_onto_A"]
        lines += [f"Atomic view (secondary): closure {f(a['closure'])} [{f(a['closure_ci95'][0])}, {f(a['closure_ci95'][1])}], "
                  f"{a['key_change_val']['glyphs_moved']} glyphs moved carrying "
                  f"{100 * a['key_change_val']['share_occurrences_moved']:.2f}% of B_val occurrences.", ""]
    lines += [f"**Verdict: {d['verdict']}** - pre-registered rule applied to closure {f(d['closure'])} "
              f"(lower CI {f(d['closure_lo'])}) and the key's moved share; plant passed {pl['n_pass']}/10."]
    with open(OUT / "summary.md", "w", encoding="utf-8", newline="") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
