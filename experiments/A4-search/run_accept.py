"""A4-search acceptance batch on Modal (PLANTS and NULLS only; never load_pages).
usage: run_accept.py specs | local <spec_id> | smoke | run <tag> [--limit N] | collect
Remote fn voynich.solvers.robust:run_one = a4_twopart.pipeline with the solve step replaced by robust.solve."""
import json
import os
import sys
import time
from pathlib import Path

from common import HERE, _a4, dump, prov

RUNS = HERE / "runs" / "accept"
FN = "voynich.solvers.robust:run_one"
ROBUST = {"init": "classes", "n_classes": 30, "starts": 3, "final_top": 1, "class_restarts": 2,
          "class_ils_iters": 30, "class_time_s": 40.0, "class_solve_restarts": 8, "polish_iters_per_unit": 600}
SEED = 408
PLANTS = ["plant_naibbe_latin", "plant_naibbe_latin_s409", "plant_naibbe_italian", "plant_naibbe_italian_s409"]
NULLS = ["null_line_shuffle", "null_line_shuffle_r1", "null_glyph_markov", "null_glyph_markov_r1", "null_token_bag"]


def lang_of(t):
    return "latin" if "latin" in t else "italian"


def specs():
    S = []
    for t in PLANTS:
        for f in (0, 1):
            S.append({"group": "full", "text": t, "model": lang_of(t), "fold": f, "seg": "train"})
    for n, g in ((56, "A"), (41, "B"), (28, "halfA")):
        for t in PLANTS[::2]:
            for f in (0, 1):
                for seg in (("train", "wide") if g != "halfA" else ("wide", "train")):
                    S.append({"group": f"size_{g}", "text": f"{t}__first{n}", "model": lang_of(t), "fold": f, "seg": seg})
    for t in PLANTS:
        for m in ("german", "italian" if "latin" in t else "latin"):
            S.append({"group": "wrong_language", "text": t, "model": m, "fold": 0, "seg": "train"})
    for t in NULLS:
        for m in ("latin", "italian", "german", "hebrew"):
            S.append({"group": "null", "text": t, "model": m, "fold": 0, "seg": "train"})
    for s in S:
        s["spec_id"] = f"{s['text']}__{s['model']}__f{s['fold']}__seg{s['seg']}"
    return S


def make_input(spec, *, robust=None, max_pages=None, deadline=900.0):
    a4 = _a4()
    from voynich.data import pages_to_json
    from voynich.harness.cell import inner_split
    from voynich.modal_jobs.a4_twopart import encode_blob
    s4 = {"text": spec["text"], "model": spec["model"], "fold": spec["fold"], "spec_id": spec["spec_id"]}
    arg = a4.make_input(s4, SEED, deadline=deadline, max_pages=max_pages)
    arg["run_id"] = spec["spec_id"] + ("__PROBE" if max_pages else "")
    arg["robust"] = dict(robust or ROBUST, time_limit_s=deadline)
    arg["tag"] = spec
    if spec["seg"] == "wide":
        pages = a4.text_pages(spec["text"])
        _, dv = inner_split(pages, seed=408, fold=spec["fold"], k=5)
        dvf = {p.folio for p in dv}
        full = a4.text_pages(spec["text"].partition("__first")[0])
        arg["seg_pages_b64"] = encode_blob(json.loads(pages_to_json([p for p in full if p.folio not in dvf])))
    return arg


def ingest(r, job):
    if r is None:
        return "failed"
    r["job_id"] = job
    r["provenance"] = prov(SEED)
    dump(RUNS / f"{r['run_id']}.json", r)
    return "ok"


def main():
    cmd = sys.argv[1]
    a4 = _a4()
    if cmd == "specs":
        for s in specs():
            print(s["spec_id"], s["group"])
        print(len(specs()))
    elif cmd == "local":
        from voynich.solvers.lm_dense import load_dense
        from voynich.solvers.robust import run_one
        spec = next(s for s in specs() if s["spec_id"] == sys.argv[2])
        arg = make_input(spec, deadline=280)
        arg["lm_dir"] = str(a4.LM_DIR)
        r = run_one(arg)
        print(json.dumps({k: r.get(k) for k in ("run_id", "text_acc_dev", "gap_to_ngram", "gap_to_ngram_ci95",
                                                 "nativeness", "solver_objective_fit", "restart_scores",
                                                 "seconds_wall")}))
        r["run_id"] += "__LOCAL"
        ingest(r, "local")
    elif cmd in ("smoke", "run"):
        from voynich.modal_jobs import runner
        os.environ.setdefault("PYTHONIOENCODING", "utf-8")
        if cmd == "smoke":
            sp = [s for s in specs() if s["group"] in ("null", "full")]
            small = dict(ROBUST, starts=1, class_restarts=1, class_ils_iters=5, class_time_s=10, class_solve_restarts=2)
            inputs = [make_input(sp[-1], robust=small, max_pages=30, deadline=90),
                      make_input(sp[0], robust=small, max_pages=30, deadline=90)]
            job, timeout, spi, smoke_n = "A4-search-smoke-" + time.strftime("%H%M%S"), 150, 90, 2
        else:
            done = {p.stem for p in RUNS.glob("*.json")}
            pend = [s for s in specs() if s["spec_id"] not in done]
            if "--limit" in sys.argv:
                pend = pend[: int(sys.argv[sys.argv.index("--limit") + 1])]
            inputs = [make_input(s) for s in pend]
            job, timeout, spi, smoke_n = "A4-search-" + sys.argv[2], 1500, 200, 1
        print(json.dumps({"job": job, "n": len(inputs)}), flush=True)
        res = runner.run_map(job, "A4-search", FN, inputs, cores=1.0, mem_gib=2.0, timeout_s=timeout,
                             max_containers=min(30, len(inputs)), est_seconds_per_input=spi, smoke_inputs=smoke_n,
                             local_files=a4.local_files(), extra_pip=a4.EXTRA_PIP, allow_failures=True,
                             meta={"seed": SEED, "robust": ROBUST, "task": "A4-search", "plants_nulls_only": True})
        st = {}
        for r in res:
            k = ingest(r, job) if cmd == "run" else ("failed" if r is None else "ok")
            st[k] = st.get(k, 0) + 1
            if r is not None and cmd == "smoke":
                print(json.dumps({k: r.get(k) for k in ("run_id", "seconds_wall", "text_acc_dev", "nativeness")}))
        print(json.dumps(st))
    elif cmd == "collect":
        rows = []
        for s in specs():
            p = RUNS / f"{s['spec_id']}.json"
            if not p.exists():
                rows.append(dict(s, missing=True))
                continue
            r = json.loads(p.read_text(encoding="utf-8"))
            ci = r["gap_to_ngram_ci95"]
            rule = bool(ci[1] < -0.15 and r["nativeness"] <= 1.15)
            acc = r.get("text_acc_dev")
            rows.append(dict(s, D=r["gap_to_ngram"], D_lo=ci[0], D_hi=ci[1], nativeness=r["nativeness"], acc=acc,
                             rule_pass=rule, success=bool(rule and acc is not None and acc >= 0.90),
                             objective=r["solver_objective_fit"], restart_scores=r["restart_scores"],
                             starts=len(r["restart_scores"]), units=r["n_units"], train_units=r["n_train_units"],
                             cpu_s=r["seconds_wall"]))
        dump(HERE / "accept_table.json", rows)
        for x in rows:
            print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in x.items()
                              if k not in ("restart_scores", "text")}))


if __name__ == "__main__":
    main()
