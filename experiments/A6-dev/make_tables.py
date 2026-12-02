"""A6-dev: tables from runs/*.json (markdown to stdout and tables.md)."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def f(x, n=3):
    return "-" if x is None else (f"{x:.{n}f}" if isinstance(x, float) else str(x))


def ci(c):
    return "-" if not c else f"[{c[0]:.2f}, {c[1]:.2f}]"


def main():
    rows = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((HERE / "runs").glob("*.json"))]
    out = ["| run | lm | acc | true-key acc | obj found - true (train) | restarts within 0.1% | gain | gap_to_ngram [95% CI] |"
           " nativeness | gain-shuffle | gain-token_bag | ctl shuffle gap/nat | ctl bag gap/nat |", "|" + "---|" * 13]
    halves = ["| run | lm | agree | chance | kappa | units | weight share |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        j = r["job"]
        lm = f"{j['lang']} o{j['order']}"
        if "split_half" in r:
            h = r["split_half"]
            halves.append(f"| {j['id']} | {lm} | {f(h['agree'])} | {f(h['chance'])} | {f(h['kappa'])} | {h['n_units']} | {f(h['weight_share'])} |")
            continue
        rs = r.get("restart_scores") or []
        best = max(rs) if rs else None
        nwin = sum(1 for s in rs if best and abs(s - best) <= 1e-3 * abs(best))
        d = None
        if r.get("true_key_objective_fit") is not None:
            d = r["found_key_objective_fit"] - r["true_key_objective_fit"]
        c = r.get("controls", {})
        cs = c.get("shuffle", {})
        cb = c.get("token_bag", {})
        out.append(f"| {j['id']} | {lm} | {f(r.get('letter_acc_dev'))} | {f(r.get('true_key_letter_acc_dev'))} | "
                   f"{f(d, 0)} | {nwin}/{len(rs)} | {f(r.get('gain'))} | {f(r.get('gap_to_ngram'))} {ci(r.get('gap_to_ngram_ci95'))} | "
                   f"{f(r.get('nativeness'))} | {f(r.get('gain_minus_shuffle'))} | {f(r.get('gain_minus_token_bag'))} | "
                   f"{f(cs.get('gap_to_ngram'), 2)}/{f(cs.get('nativeness'), 2)} | {f(cb.get('gap_to_ngram'), 2)}/{f(cb.get('nativeness'), 2)} |")
    txt = "## Runs\n\n" + "\n".join(out) + "\n\n## Split-half key agreement\n\n" + "\n".join(halves) + "\n"
    (HERE / "tables.md").write_text(txt, encoding="utf-8", newline="")
    print(txt)


if __name__ == "__main__":
    main()
