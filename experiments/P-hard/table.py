"""Print the markdown results table (plant x hapax, types, distance, worst z, A5, A4b) from runs/build/*.json
and collected.json (run.py collect). usage: uv run python experiments/P-hard/table.py"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from plantlist import PLANTLIST  # noqa: E402

col = json.loads((HERE / "collected.json").read_text(encoding="utf-8"))


def f(x, d=2):
    return "-" if x is None else f"{x:.{d}f}"


print("| plant | hapax15k | types15k | dist | worst 3 z | A5 D_cls f0/f1 (K) | purity f0/f1 | A5 pass | "
      "A4b D [95% CI] f0 ; f1 | nativeness f0/f1 | acc f0/f1 | A4b pass |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|")
for name, lang, cfg in PLANTLIST:
    b = json.loads((HERE / "runs" / "build" / f"{name}.json").read_text(encoding="utf-8"))
    c = col.get(name, {})
    w = ", ".join(f"{k} {v:+.1f}" for k, v in b["worst3"])
    a5 = [c.get(f"a5_f{i}") for i in (0, 1)]
    a4 = [c.get(f"a4b_f{i}") for i in (0, 1)]
    a5s = " / ".join(f"{f(x['D_cls'])} ({x['best_K']})" if x else "-" for x in a5)
    pur = " / ".join(f(x["purity"]) if x and x.get("purity") is not None else "-" for x in a5)
    a5p = "/".join(("P" if x["pass"] else "F") if x else "-" for x in a5)
    a4s = " ; ".join(f"{f(x['D'])} [{f(x['D_ci95'][0])}, {f(x['D_ci95'][1])}]" if x else "-" for x in a4)
    nat = " / ".join(f(x["nativeness"]) if x else "-" for x in a4)
    acc = " / ".join(f(x["text_acc_dev"]) if x else "-" for x in a4)
    a4p = "/".join(("P" if x["pass"] else "F") if x else "-" for x in a4)
    print(f"| {name.replace('plant_naibbe_hard_', '')} | {b['hapax_15k']:.3f} | {b['types_15k']:.0f} | {b['distance']:.1f} | {w} | "
          f"{a5s} | {pur} | {a5p} | {a4s} | {nat} | {acc} | {a4p} |")
