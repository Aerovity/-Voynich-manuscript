"""Step 2/4: segment + solve + score one text against one nospace LM. One JSON per run in runs/.

usage: uv run python experiments/A4-dev/run_solve.py <plants|nulls> <name> <lm_lang> [--oracle-seg]
       [--restarts 8] [--iters 3000] [--no-controls] [--tag x]
"""
import argparse, json, time
from pathlib import Path
from voynich.solvers import twopart as tp

OUT = Path(__file__).parent / "runs"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind"); ap.add_argument("name"); ap.add_argument("lm")
    ap.add_argument("--order", type=int, default=3)
    ap.add_argument("--oracle-seg", action="store_true")
    ap.add_argument("--restarts", type=int, default=8)
    ap.add_argument("--iters", type=int, default=3000)
    ap.add_argument("--no-controls", action="store_true")
    ap.add_argument("--tag", default="")
    ap.add_argument("--join", default="line")
    ap.add_argument("--fold", type=int, default=0)
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    d = tp.ROOT / "data/processed" / a.kind
    pages = tp.load_plant(d / f"{a.name}.pages.json")
    truth = None
    kp = d / f"{a.name}.key.json"
    if "naibbe" in a.name and kp.exists():
        truth = tp.naibbe_truth(json.loads(kp.read_text(encoding="utf-8")))
    model = tp.TruthSegmenter(truth) if a.oracle_seg else None
    t0 = time.time()
    r = tp.run_pipeline(pages, a.lm, a.order, seed=408, truth=truth, model=model, join=a.join, fold=a.fold, controls=not a.no_controls,
                        solver_cfg={"restarts": a.restarts, "iters_per_unit": a.iters})
    r.update({"text": a.name, "kind": a.kind, "lm": a.lm, "order": a.order, "oracle_seg": a.oracle_seg, "fold": a.fold,
              "pages_sha256": tp.file_sha(d / f"{a.name}.pages.json"), "wall_seconds": time.time() - t0,
              **tp.provenance(408)})
    tag = f"{a.name}__{a.lm}{a.order}" + ("__oracleseg" if a.oracle_seg else "") + (f"__{a.join}" if a.join != "line" else "") + (f"__fold{a.fold}" if a.fold else "") + (f"__{a.tag}" if a.tag else "")
    (OUT / f"solve_{tag}.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    keys = ["J_uni", "J", "J_ngram", "gain", "gain_ci95", "gap_to_ngram", "nativeness", "gain_minus_shuffle",
            "text_acc_dev", "text_acc_train", "oracle_map_text_acc_dev", "n_units", "n_heldout_unk", "seconds_solve", "wall_seconds"]
    print(tag, json.dumps({k: r.get(k) for k in keys}), "shuffle:", r["controls"].get("shuffle", {}).get("gain"))

if __name__ == "__main__":
    main()
