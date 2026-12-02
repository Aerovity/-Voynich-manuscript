"""R-A3 check 3: run the token-Markov nulls (and ms_fit as a reproduction check) through the three A3 cells
on fit inner fold 0, the same path as experiments/A3 (make_inputs.make_one logic + harness cell_job, seed 408,
8 restarts, controls off, n_cells 1080). One JSON per (text, scheme) in reviews/A3/runs/null_fold0/.
Usage: uv run python run_null_fold0.py [texts comma-separated]
"""
from __future__ import annotations

import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

from common import HERE, MS_SCHEMES, SEED, cell, dump_json, encode, lm_for, text_pages, unit_scheme

LIMIT = 280
OUT = HERE / "runs" / "null_fold0"


def job(text, sch, model=None):
    model = model or MS_SCHEMES[sch]
    from make_inputs import split_like_fit
    from voynich.harness.cell import cell_job
    t0 = time.time()
    fitp = text_pages("ms_fit")
    pages = text_pages(text)
    tr_p, dv_p, _ = split_like_fit(pages, fitp, 0)
    tr, (dv,), vocab, sp, st = encode(unit_scheme(sch), tr_p, [dv_p])
    c = cell(sch, model)
    r = cell_job({"train_lines": tr, "dev_lines": dv, "n_units": len(vocab), "lm": {"path": "local"},
                  "ref_bits": None, "config": dict(c["config"]), "seeds": [SEED], "n_cells": 1080,
                  "controls": False, "space_units": [] if sp is None else [sp]}, lm=lm_for(c["lm_file"]))
    run = r["runs"][0]
    out = {"text": text, "a3_scheme": sch, "model": model, "fold": 0, "seed": SEED,
           "n_units": len(vocab), "n_pooled_types": st.get("n_pooled_types"), "J": run["J"], "J_uni": r["J_uni"],
           "J_ngram": r["J_ngram"], "gain": run["gain"], "gain_ci95": run["gain_ci95"],
           "gap_to_ngram": run["gap_to_ngram"], "nativeness": run["nativeness"],
           "restart_scores": run["restart_scores"], "key": run["key"], "seconds": time.time() - t0}
    dump_json(OUT / (f"{text}__{sch}.json" if model == MS_SCHEMES[sch] else f"{text}__{sch}__{model}.json"), out)
    return text, sch, model, out["gain"], out["seconds"]


def main():
    t0 = time.time()
    texts = sys.argv[1].split(",") if len(sys.argv) > 1 else ["ms_fit", "null_tokmarkov", "null_tokmarkov_r1",
                                                              "null_tokmarkov_r2"]
    model = sys.argv[2] if len(sys.argv) > 2 else None
    schemes = sys.argv[3].split(",") if len(sys.argv) > 3 else list(MS_SCHEMES)
    jobs = [(t, s, model) for t in texts for s in schemes]
    ex = ProcessPoolExecutor(max_workers=4)
    futs = [ex.submit(job, *j) for j in jobs]
    try:
        for f in as_completed(futs, timeout=LIMIT):
            print(f.result(), flush=True)
    except Exception as e:  # time limit: report, leave unfinished
        print("stopped:", type(e).__name__, e, flush=True)
        for f in futs:
            f.cancel()
    ex.shutdown(wait=False, cancel_futures=True)
    print(f"done {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
