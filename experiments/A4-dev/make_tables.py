"""Collect runs/solve_*.json into markdown tables (printed; pasted into results.md)."""
import json
from pathlib import Path
R = Path(__file__).parent / "runs"

def f(x, n=3):
    return "-" if x is None else f"{x:.{n}f}"

def ci(c):
    return "-" if not c else f"[{c[0]:.2f}, {c[1]:.2f}]"

rows = []
for p in sorted(R.glob("solve_*.json")):
    r = json.loads(p.read_text(encoding="utf-8"))
    sh = r["controls"].get("shuffle", {}).get("gain")
    rows.append((r["text"], r["lm"] + str(r["order"]), r.get("join", "line"), "oracle" if r.get("oracle_seg") else "split2",
                 r["n_units"], r["n_heldout_units"], f(r["J_uni"]), f(r["J"]), f(r["J_ngram"]),
                 f"{f(r['gain'])} {ci(r['gain_ci95'])}", f"{f(r['gap_to_ngram'])} {ci(r['gap_to_ngram_ci95'])}",
                 f(r["nativeness"]), f(sh), f(r.get("gain_minus_shuffle")), f(r.get("text_acc_dev")),
                 f(r.get("oracle_map_text_acc_dev")), f(r["net_bits"], 0), max(r["restart_scores"]) if r["restart_scores"] else None,
                 sum(s > 0.5 * max(r["restart_scores"]) for s in r["restart_scores"]) if max(r["restart_scores"]) > 0 else 0, p.name))
print("| text | LM | join | seg | V | dev units | J_uni | J | J_ngram | gain [95% CI] | gap_to_ngram [95% CI] | nativeness | shuffle gain | gain - shuffle | text acc dev | seg ceiling acc | net bits | file |")
print("|" + "---|" * 18)
for r in rows:
    print("| " + " | ".join(str(x) for x in r[:17]) + f" | {r[19]} |")
