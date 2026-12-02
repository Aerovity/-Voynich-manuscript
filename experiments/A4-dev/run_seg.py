"""Step 1: segmentation accuracy of split2 on the four Naibbe plants (train part of inner split fold 0)."""
import json, sys, time
from pathlib import Path
from voynich.solvers import twopart as tp
from voynich.units.split2 import fit_split2
from voynich.harness.cell import inner_split

OUT = Path(__file__).parent / "runs"
PL = tp.ROOT / "data/processed/plants"

def main(mode="eva", lam=1.0):
    OUT.mkdir(exist_ok=True)
    res = {"mode": mode, "lam": lam, "plants": {}, **tp.provenance(408)}
    for name in ["plant_naibbe_latin", "plant_naibbe_italian", "plant_naibbe_latin_s409", "plant_naibbe_italian_s409"]:
        t0 = time.time()
        pages = tp.load_plant(PL / f"{name}.pages.json")
        key = json.loads((PL / f"{name}.key.json").read_text(encoding="utf-8"))
        truth = tp.naibbe_truth(key)
        tr, dv = inner_split(pages, seed=408, fold=0, k=5)
        trt = [t for ln in tp.token_lines(tr) for t in ln]
        dvt = [t for ln in tp.token_lines(dv) for t in ln]
        m, rows = fit_split2(trt, mode=mode, lam=lam)
        r = {"fits": rows, "best": m.summary(), "true_inv_all": tp.true_inventories(truth),
             "true_inv_train": tp.true_inventories({t: truth[t] for t in set(trt)}),
             "seg_train": tp.seg_accuracy(m, trt, truth), "seg_dev": tp.seg_accuracy(m, dvt, truth),
             "pages_sha256": tp.file_sha(PL / f"{name}.pages.json"), "seconds": time.time() - t0}
        res["plants"][name] = r
        print(name, json.dumps({k: r[k] for k in ("best", "true_inv_train", "seg_train", "seg_dev", "seconds")}))
    (OUT / f"seg_{mode}_lam{lam}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "eva", float(sys.argv[2]) if len(sys.argv) > 2 else 1.0)
