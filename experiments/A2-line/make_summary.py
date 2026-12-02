"""Render experiments/A2-line/summary.md from result.json (no new computation)."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def f(x, n=4):
    return f"{x:.{n}f}"


def row(screen, scope, view, test, r, dec):
    ci = r["null_ci95"]
    return (f"| {screen} | {scope} | {view} | {test} | {f(r['statistic'])} | {f(r['null_mean'])} "
            f"[{f(ci[0])}, {f(ci[1])}] | {f(r['excess'])} | {f(r['p'], 3)} | {dec['bh_sig']} | {dec['above_floor']} | {dec['status']} |")


def main():
    res = json.loads((HERE / "result.json").read_text(encoding="utf-8"))
    out = ["# A2-line summary (prereg/A2.yaml, fit split, seed 408)", "",
           f"git {res['git_commit']}; data {res['data_hashes']}; permutations per part {res.get('n_perm_by_part')}", "",
           "| screen | scope | view | test | statistic | null mean [95%] | excess | p | BH q=.10 | >= floor | status |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    for view, scopes in res["manuscript"].items():
        for s in ("S1", "S5", "S6"):
            decs = {(d["scope"], d["test"]): d for d in res["decisions"]["manuscript"][view][s]}
            for scope, blk in scopes.items():
                b = blk[s]
                if s == "S1":
                    items = [(v, b[v]) for v in b]
                elif s == "S5":
                    items = [(v, b[v]) for v in ("first_minus_medial", "last_minus_medial")]
                else:
                    items = [(f"{o}.{m}", b[o][m]) for o in ("offset_-1", "offset_+0", "offset_+1") for m in ("mi", "sim")]
                for t, r in items:
                    out.append(row(s, scope, view, t, r, decs[(scope, t)]))
    out += ["", "## Plants and controls (scope all, glyph = character)", "",
            "| screen | lang | text | test | statistic | null mean [95%] | excess | p | flagged |", "|---|---|---|---|---|---|---|---|---|"]
    for s in ("S1", "S5", "S6"):
        for d in res["decisions"]["plants"][s]:
            blk = res["plants"][d["lang"]][s][d["text"]]
            if s == "S1":
                r = blk[d["test"]]
            elif s == "S5":
                r = blk[d["test"]]
            else:
                o, m = d["test"].split(".")
                r = blk[o][m]
            ci = r["null_ci95"]
            out.append(f"| {s} | {d['lang']} | {d['text']} | {d['test']} | {f(r['statistic'])} | {f(r['null_mean'])} "
                       f"[{f(ci[0])}, {f(ci[1])}] | {f(r['excess'])} | {f(r['p'], 3)} | {d['flagged']} |")
    out += ["", "## Verdicts (decision rule of prereg/A2.yaml; composite view, scope all)", ""]
    for s, v in res["verdicts"].items():
        out.append(f"- {s}: **{v['verdict']}** (plant detected in both languages: {v['plant_detected_both_langs']}; "
                   f"mono control flagged: {v['mono_control_flagged']}; manuscript flagged: {v['manuscript_flagged_all_composite']})")
    (HERE / "summary.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="")


if __name__ == "__main__":
    main()
