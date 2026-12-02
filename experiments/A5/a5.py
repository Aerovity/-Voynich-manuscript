"""A5 step 1 driver (prereg/A5.yaml). Commands:
  uv run python experiments/A5/a5.py prep controls|manuscript   -> cache/<text>__<cell>__f<fold>.json (encoded units only)
  uv run python experiments/A5/a5.py local <problem_id> <K>      -> one local run (timing probe)
  uv run python experiments/A5/a5.py smoke                       -> Modal smoke (2 inputs, small)
  uv run python experiments/A5/a5.py run controls|manuscript     -> Modal batch, one JSON per (problem, K) in runs/
  uv run python experiments/A5/a5.py collect                     -> table.jsonl (one row per problem)
Manuscript pages only through voynich.data.load_pages("fit"); no decoded or mapped text anywhere.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import random
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CACHE, RUNS = HERE / "cache", HERE / "runs"
SEED = 408
KS = [15, 20, 23, 26, 30]
CELLS = ["untied_keep", "untied_drop", "tied_keep", "tied_drop"]
NAIBBE6 = ["plant_naibbe_latin", "plant_naibbe_italian", "plant_naibbe_latin_s409", "plant_naibbe_italian_s409",
           "plant_naibbe_german", "plant_naibbe_english"]
LIBRARY = [f"plant_{f}_{l}" for f in ("homophonic", "nomenclator", "verbose", "slotted") for l in ("latin", "italian")]
NULLS = sorted(p.name.removesuffix(".pages.json") for p in (ROOT / "data/processed/nulls").glob("*.pages.json"))
CLASSES_SHA = "44447f552f1041237eff125d93b25a3c21fb1d8fcda82f460850114672927a4c"
FN = "voynich.modal_jobs.a5_classes:run_one"


def _a4():
    spec = importlib.util.spec_from_file_location("a4_run_modal", ROOT / "experiments" / "A4" / "run_modal.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def check_classes_sha():
    s = sha_file(ROOT / "src/voynich/solvers/classes.py")
    if s != CLASSES_SHA:
        raise SystemExit(f"classes.py hash changed: {s}")
    return s


def specs(which: str) -> list[dict]:
    S = []
    if which == "controls":
        for t in NAIBBE6:
            for f in (0, 1):
                S.append({"group": "must_pass", "text": t, "cell": "untied_keep", "fold": f})
        for f in (0, 1):
            S.append({"group": "must_pass_dialect", "text": "plant_naibbe_latin_2dialect", "cell": "tied_keep", "fold": f})
        for t in LIBRARY:
            S.append({"group": "must_not_pass", "text": t, "cell": "untied_keep", "fold": 0})
        S.append({"group": "must_not_pass", "text": "plant_naibbe_latin__unitshuf", "cell": "untied_keep", "fold": 0})
        for t in ("plant_naibbe_latin__tokshuf", "plant_naibbe_italian__tokshuf"):
            S.append({"group": "reported", "text": t, "cell": "untied_keep", "fold": 0})
        for t in ("plant_naibbe_latin", "plant_naibbe_italian"):   # same-run reference for the token-shuffle decomposition
            pass
        for t in NULLS:
            for c in CELLS:
                for f in (0, 1):
                    S.append({"group": "null", "text": t, "cell": c, "fold": f})
    else:
        for c in CELLS:
            for f in (0, 1):
                S.append({"group": "manuscript", "text": "ms", "cell": c, "fold": f})
                S.append({"group": "manuscript_tokshuf", "text": "ms__tokshuf", "cell": c, "fold": f})
    for s in S:
        s["pid"] = f"{s['text']}__{s['cell']}__f{s['fold']}"
    return S


_FIT = None


def fit_pages():
    global _FIT
    if _FIT is None:
        from voynich.data import load_pages
        _FIT = load_pages("fit")
    return _FIT


def dialect_of_page(text: str, page, index: int, n_pages: int) -> int:
    lab = {"A": 0, "B": 1}
    if text.startswith("ms"):
        return lab.get(page.currier, 2)
    if text.startswith("null_"):
        fp = fit_pages()
        i = int(page.folio.rsplit("_p", 1)[1]) - 1
        assert fp[i].bifolio == page.bifolio, (text, page.folio)   # null page i was built from fit page i
        return lab.get(fp[i].currier, 2)
    if "2dialect" in text:
        return int(index >= n_pages // 2)
    return 0


def build(spec: dict) -> dict:
    import dataclasses
    from voynich.data import pages_from_json
    from voynich.harness.cell import inner_split, ngram_line_bits, unigram_line_bits
    from voynich.solvers import twopart as tp
    from voynich.solvers.classes import ROLE_IX
    from voynich.units.split2 import fit_split2, unit_lines
    a4 = _a4()
    text, cell, fold = spec["text"], spec["cell"], spec["fold"]
    base, _, variant = text.partition("__")
    edges = cell.split("_")[1]
    if base == "ms":
        raw = fit_pages()
    else:
        d = ROOT / "data/processed" / ("nulls" if base.startswith("null_") else "plants")
        raw = pages_from_json((d / f"{base}.pages.json").read_bytes())
    dial_full = {p.folio: dialect_of_page(base, p, i, len(raw)) for i, p in enumerate(raw)}
    pages = a4.paragraph_only(raw, edges)
    if variant == "tokshuf":   # tokens shuffled within each locus (line)
        rng = random.Random(SEED)
        new = []
        for p in pages:
            loci = []
            for l in p.loci:
                t = list(l.tokens); rng.shuffle(t)
                loci.append(dataclasses.replace(l, tokens=tuple(t)))
            new.append(dataclasses.replace(p, loci=tuple(loci)))
        pages = new
    tr_pages, dv_pages = inner_split(pages, seed=SEED, fold=fold, k=5)
    tr_tok, dv_tok = tp.token_lines(tr_pages, "page"), tp.token_lines(dv_pages, "page")
    model, _ = fit_split2([t for ln in tr_tok for t in ln], mode="eva", lam=1.0)
    tr_u, dv_u = unit_lines(model, tr_tok), unit_lines(model, dv_tok)
    pool_counts = Counter(u for ln in tr_u for u in ln)
    tr_p, (dv_p,) = tp.pool_rare(tr_u, [dv_u])
    if variant == "unitshuf":
        rng = np.random.default_rng(SEED)
        tr_p = [list(np.array(ln, dtype=object)[rng.permutation(len(ln))]) for ln in tr_p]
        dv_p = [list(np.array(ln, dtype=object)[rng.permutation(len(ln))]) for ln in dv_p]
    gtr = [dial_full[p.folio] for p, ln in zip(tr_pages, tr_p) if ln]
    gdv = [dial_full[p.folio] for p, ln in zip(dv_pages, dv_p) if ln]
    vocab, tr_i, dv_i = tp.encode(tr_p, dv_p)
    assert len(gtr) == len(tr_i) and len(gdv) == len(dv_i)
    V = len(vocab)
    roles = [ROLE_IX[u[0]] for u in vocab]
    nd = sum(map(len, dv_i))
    P = {"pid": spec["pid"], **spec, "V": V, "train": tr_i, "dev": dv_i, "roles": roles,
         "gtr": gtr if cell.startswith("tied") else None, "gdv": gdv if cell.startswith("tied") else None,
         "dialect_counts_train": dict(Counter(gtr)), "n_train_pages": len(tr_pages), "n_dev_pages": len(dv_pages),
         "n_train_units": sum(map(len, tr_i)), "n_dev_units": nd, "n_dev_unk": sum(int(x == V) for l in dv_i for x in l),
         "bits_unit_unigram": float(unigram_line_bits(tr_i, dv_i, V).sum() / nd),
         "bits_unit_ngram2": float(ngram_line_bits(tr_i, dv_i, V, 2).sum() / nd),
         "bits_unit_ngram3": float(ngram_line_bits(tr_i, dv_i, V, 3).sum() / nd),
         "segmentation": model.summary(), "input_sha256": hashlib.sha256(json.dumps([tr_i, dv_i]).encode()).hexdigest()}
    if base != "ms" and "naibbe" in base:
        truth = tp.naibbe_truth(json.loads((ROOT / "data/processed/plants" / f"{base}.key.json").read_text(encoding="utf-8")))
        ix = {u: i for i, u in enumerate(vocab)}
        votes = defaultdict(Counter)
        for t in (t for ln in tr_tok for t in ln):
            us = model.segment(t); tl = truth[t][0]
            if len(us) == len(tl):
                for u, l in zip(us, tl):
                    i = ix.get(u if pool_counts[u] >= 5 else u[:2] + "*", V)
                    if i < V:
                        votes[i][l] += 1
        P["unit_truth"] = {str(i): c.most_common(1)[0][0] for i, c in votes.items()}
    return P


def prep(which):
    CACHE.mkdir(exist_ok=True)
    for s in specs(which):
        cp = CACHE / f"{s['pid']}.json"
        if cp.exists():
            continue
        t = time.time()
        P = build(s)
        cp.write_text(json.dumps(P), encoding="utf-8")
        print(s["pid"], P["V"], P["n_train_units"], P["n_dev_units"], round(P["bits_unit_ngram2"], 3),
              round(P["bits_unit_ngram3"], 3), round(time.time() - t, 1), "s", flush=True)


def make_input(pid, K, time_limit=600.0, restarts=4):
    from voynich.modal_jobs.a4_twopart import encode_blob
    P = json.loads((CACHE / f"{pid}.json").read_text(encoding="utf-8"))
    blob = {k: P.get(k) for k in ("train", "dev", "roles", "gtr", "gdv", "unit_truth")}
    return {"run_id": f"{pid}__K{K}", "K": K, "restarts": restarts, "time_limit_s": time_limit, "seed": SEED,
            "blob": encode_blob(blob), "tag": {"pid": pid, "K": K}}


def git_head():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(ROOT), capture_output=True, text=True).stdout.strip()
    except Exception:
        return None


def ingest(r, job):
    if r is None:
        return "failed"
    r.update({"job_id": job, "git_commit": git_head(), "seed": SEED, "classes_sha256": CLASSES_SHA})
    with open(RUNS / f"{r['run_id']}.json", "w", encoding="utf-8", newline="") as f:
        json.dump(r, f)
    return "ok"


def main():
    cmd = sys.argv[1]
    check_classes_sha()
    RUNS.mkdir(exist_ok=True)
    if cmd == "prep":
        prep(sys.argv[2])
    elif cmd == "local":
        from voynich.modal_jobs.a5_classes import run_one
        r = run_one(make_input(sys.argv[2], int(sys.argv[3]), time_limit=280))
        print(json.dumps({k: r[k] for k in ("run_id", "bits_o2", "n_restarts_done", "n_restarts_at_best",
                                             "seconds_wall")} | {k: r.get(k) for k in ("purity", "inverse_purity")}))
    elif cmd in ("smoke", "run"):
        from voynich.modal_jobs import runner
        os.environ.setdefault("PYTHONIOENCODING", "utf-8")
        if cmd == "smoke":
            inputs = [make_input("plant_naibbe_latin__untied_keep__f0", 20, time_limit=60, restarts=1),
                      make_input("null_glyph_markov__tied_drop__f1", 15, time_limit=60, restarts=1)]
            for x in inputs:
                x["run_id"] += "__SMOKE"
            job, timeout, spi, smoke_n = "A5-smoke-" + time.strftime("%H%M%S"), 300, 90, 2
        else:
            done = {p.stem for p in RUNS.glob("*.json")}
            inputs = [make_input(s["pid"], K) for s in specs(sys.argv[2]) for K in KS
                      if f"{s['pid']}__K{K}" not in done]
            job, timeout, spi, smoke_n = f"A5-{sys.argv[2]}-" + time.strftime("%H%M%S"), 1200, 240, 1
        print(json.dumps({"job": job, "n": len(inputs)}), flush=True)
        if not inputs:
            return
        res = runner.run_map(job, "A5", FN, inputs, cores=1.0, mem_gib=2.0, timeout_s=timeout,
                             max_containers=min(40, len(inputs)), est_seconds_per_input=spi, smoke_inputs=smoke_n,
                             extra_pip=("numba==0.68.1", "llvmlite==0.50.0"), allow_failures=True,
                             approved_by="PI", justification="A5, prereg/A5.yaml, PI approval logged in log.md 2026-12-02 05:15Z",
                             meta={"seed": SEED, "task": "A5", "classes_sha256": CLASSES_SHA})
        st = Counter()
        for r in res:
            st[ingest(r, job) if cmd == "run" else ("failed" if r is None else "ok")] += 1
            if r is not None and cmd == "smoke":
                print(json.dumps({k: r.get(k) for k in ("run_id", "bits_o2", "seconds_wall", "n_restarts_done", "purity")}))
        print(dict(st))
    elif cmd == "collect":
        rows = []
        for which in ("controls", "manuscript"):
            for s in specs(which):
                cp = CACHE / f"{s['pid']}.json"
                if not cp.exists():
                    continue
                P = json.loads(cp.read_text(encoding="utf-8"))
                curve = []
                for K in KS:
                    p = RUNS / f"{s['pid']}__K{K}.json"
                    if p.exists():
                        r = json.loads(p.read_text(encoding="utf-8"))
                        curve.append({k: r.get(k) for k in ("K", "bits_o2", "bits_o1", "n_restarts_done",
                                                            "n_restarts_at_best", "purity", "inverse_purity", "ari",
                                                            "seconds_wall")})
                ng = min(P["bits_unit_ngram2"], P["bits_unit_ngram3"])
                row = {**s, "V": P["V"], "n_train_units": P["n_train_units"], "n_dev_units": P["n_dev_units"],
                       "bits_unit_unigram": P["bits_unit_unigram"], "bits_unit_ngram2": P["bits_unit_ngram2"],
                       "bits_unit_ngram3": P["bits_unit_ngram3"], "K_curve": curve, "complete": len(curve) == len(KS)}
                if curve:
                    b = min(curve, key=lambda c: c["bits_o2"])
                    row.update({"best_K": b["K"], "D_cls": b["bits_o2"] - ng})
                rows.append(row)
        with open(HERE / "table.jsonl", "w", encoding="utf-8", newline="") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        print(len(rows), "rows;", sum(r["complete"] for r in rows), "complete")


if __name__ == "__main__":
    main()
