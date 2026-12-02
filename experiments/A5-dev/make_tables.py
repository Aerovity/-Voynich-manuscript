"""Summarise experiments/A5-dev/runs/*.json into markdown tables (printed). usage: uv run python experiments/A5-dev/make_tables.py"""
import json
from pathlib import Path

RUNS = Path(__file__).parent / "runs"


def f(x, n=3):
    return "-" if x is None else (f"{x:.{n}f}" if isinstance(x, float) else str(x))


def stat(r, Kmax=30):
    """Decision statistics: best (min over K <= Kmax) of class-o2 bits minus unit-trigram bits, etc."""
    rows = [k for k in r["K_curve"] if "bits_o2" in k and k["K"] <= Kmax]
    if not rows:
        return {}
    b = min(rows, key=lambda k: k["bits_o2"])
    ng = min(r["bits_unit_ngram3"], r["bits_unit_ngram2"])
    return {"Kbest": b["K"], "d_ng": b["bits_o2"] - ng, "d_rand": b["bits_o2"] - b["bits_random_o2"],
            "d_ng_o1": min(k["bits_o1"] for k in rows) - ng}


def main():
    rs = [json.loads(p.read_text(encoding="utf-8")) | {"file": p.name} for p in sorted(RUNS.glob("cls_*.json"))]
    print("## K curves (held-out bits/unit, class o2; purity / inverse purity / ARI)\n")
    print("| text | seg | fold | flags | V | uni | ng2 | ng3 | truth-cls o2 | per K: o2 bits (rand o2) [pur/inv/ARI] {restarts within 0.1% of best ll} |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for r in rs:
        flags = ("dial " if r["dialects"] else "") + ("shuf" if r["shuffle_units"] else "")
        cells = []
        for k in r["K_curve"]:
            if "bits_o2" not in k:
                cells.append(f"K{k['K']}: skip"); continue
            s = f"K{k['K']}: {k['bits_o2']:.2f} ({k['bits_random_o2']:.2f})"
            if k.get("purity") is not None:
                best = max(k["restart_logliks"])
                ok = sum(abs(x - best) <= 1e-3 * abs(best) for x in k["restart_logliks"])
                s += f" [{k['purity']:.2f}/{k['inverse_purity']:.2f}/{k['ari']:.2f}] {{{ok}/{len(k['restart_logliks'])}}}"
            if r["dialects"]:
                s += f" pooled-emis {k['bits_o1_same_classes_pooled_emission']:.2f} o1 {k['bits_o1']:.2f}"
            cells.append(s)
        tc = r.get("truth_classes", {}).get("bits_o2")
        print(f"| {r['text']} | {r['seg']} | {r['fold']} | {flags} | {r['V']} | {f(r['bits_unit_unigram'],2)} | "
              f"{f(r['bits_unit_ngram2'],2)} | {f(r['bits_unit_ngram3'],2)} | {f(tc,2)} | {'; '.join(cells)} |")
    print("\n## Decision statistics (best K <= 30) and reading at K=26\n")
    print("| text | seg | fold | flags | Kbest | D_cls = cls_o2 - min(ng2,ng3) | cls_o2 - rand_o2 | reading: lang letter_acc gain gap nativeness |")
    print("|---|---|---|---|---|---|---|---|")
    for r in rs:
        s = stat(r)
        flags = ("dial " if r["dialects"] else "") + ("shuf" if r["shuffle_units"] else "")
        rd = "; ".join(f"{l}: {f(v.get('letter_acc_dev'),2)} {f(v['gain'],2)} {f(v['gap_to_ngram'],2)} {f(v['nativeness'],2)}"
                       for l, v in r.get("reading", {}).items())
        print(f"| {r['text']} | {r['seg']} | {r['fold']} | {flags} | {s.get('Kbest')} | {f(s.get('d_ng'))} | {f(s.get('d_rand'))} | {rd} |")


if __name__ == "__main__":
    main()
