"""Render power_curve.json as power_curve.md (tables only; prose is added by hand below the marker)."""
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def main():
    d = json.loads((HERE / "power_curve.json").read_text(encoding="utf-8"))
    cells = d["cells"]
    rows = []
    for c in sorted(cells, key=lambda c: (c["lang"], bool(c.get("nulls")), bool(c.get("two_keys")),
                                          c["spaces"], c["M"], c["length"])):
        kind = "nulls10%" if c.get("nulls") else ("2 keys" if c.get("two_keys") else "plain")
        good = sum(1 for s in c["restart_scores"] if s >= max(c["restart_scores"]) - 1e-6 * abs(max(c["restart_scores"])) - 1)
        rows.append(f"| {c['lang']} | {kind} | {c['spaces']} | {c['M']} | {c['length']//1000}k | "
                    f"{c['unit_accuracy']:.3f} | {c['text_accuracy']:.3f} | {c['heldout_bits_recovered']:.3f} | "
                    f"{c['heldout_bits_true']:.3f} | {c['heldout_bits_shuffled_control']:.3f} | "
                    f"{c['control_unit_accuracy']:.3f} | {c['seconds']:.1f} | {c['restarts']} ({good} at best) | "
                    f"{c['moves_per_second']/1000:.0f}k |")
    ok = [c for c in cells if c["text_accuracy"] >= 0.9]
    lo, hi = wilson(len(ok), len(cells))
    gap = np.array([c["heldout_bits_shuffled_control"] - c["heldout_bits_recovered"] for c in ok])
    tot = sum(c["seconds"] + c["seconds_control"] for c in cells)
    head = [
        "# W2-s power curve — homophonic solver on planted real-language ciphers",
        "",
        f"git {d['git_commit'][:10]}, seed {d['seed']}, solver order {d['solver_order']}, "
        f"{d['restarts']} restarts x {d['iters_per_unit']} SA moves per unit (control: 1 restart), "
        f"held-out cipher {d['heldout_symbols']} symbols. Wall clock {d['wall_seconds']} s on 4 processes; "
        f"solver CPU {tot:.0f} s.",
        "",
        f"Design: {d['design']}. Corpora: " + ", ".join(f"{l} (sha256 {v['sha256'][:12]}, alphabet {len(v['alphabet'])})"
                                                      for l, v in d["corpora"].items()) + ".",
        "",
        f"**Cells with text accuracy >= 0.9: {len(ok)}/{len(cells)} (Wilson 95% CI {lo:.2f}-{hi:.2f}).** "
        f"In those cells held-out bits/symbol of the recovered key minus the true key: "
        f"max {max(c['heldout_bits_recovered'] - c['heldout_bits_true'] for c in ok):.3f}; "
        f"shuffled-control minus recovered: mean {gap.mean():.2f}, min {gap.min():.2f} bits/symbol.",
        "",
        "Columns: unit acc = share of unit types mapped to their true symbol (space/NULL included); "
        "text acc = share of cipher tokens decoded correctly; bits = held-out cross-entropy per decoded "
        "symbol (incl. one end-of-line per line) under the half-A model for the recovered key, the true key, "
        "and a key fitted to a within-line-shuffled copy of the fit ciphertext; ctrl acc = unit accuracy of "
        "that control key; restarts = run (how many reached the best score within 1 bit).",
        "",
        "| lang | set | spaces | M | length | unit acc | text acc | bits rec | bits true | bits shuf | ctrl acc | s | restarts | moves/s |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    (HERE / "power_curve.md").write_text("\n".join(head + rows) + "\n\n<!-- notes -->\n", encoding="utf-8")


if __name__ == "__main__":
    main()
