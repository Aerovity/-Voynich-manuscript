"""A3 confirmation step (prereg/A3.yaml confirmation_rule), validation call 1.

Modes
  step0 : dry run on fit only: train = fit inner-split fold-4 train pages (folds 0-3), "validation" = fold-4 dev
          pages; nulls: fit part = existing fit-skeleton null at the train positions, validation part regenerated
          on the fold-4 dev skeleton. One scheme (or all with --all).
  val   : train = all fit pages, validation = load_pages("validation"); nulls regenerated on the validation
          skeleton -> data/processed/nulls_validation/.

Sub-commands:  build --mode M  |  run --mode M  |  analyze --mode M
Null regeneration: line_shuffle = nulls.line_shuffle(val pages) (the validation lines' own tokens);
token_bag / glyph_markov take statistics from the manuscript FIT part and the skeleton from the validation
part. voynich.harness.nulls has one `pages` argument for both, so the generators below use the module's own
pieces (Counter of fit tokens / fit_glyph_markov, sample_markov_token, COMPOSITE_TO_EVA, fill_skeleton) with
the module's sampling code. Seeds as in the grid: replicate r of kind i -> rng [408 + r, 100 + i].
Solving: voynich.modal_jobs.a3_screen.screen_input (cell_job per model, seeds 408/409/410 x 8 restarts, the
best FIT objective seed is kept). Scoring: harness cell_job on the validation part; per-line bits recomputed
with harness score_key / unigram_line_bits and checked against the harness J and J_uni (1e-9).
Decision: voynich.harness.screen_rule.scheme_row with L* fixed (Design with only L* eligible).
No decoded text is produced or printed.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import json
import math
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments" / "A3"))

import numpy as np  # noqa: E402

HERE = ROOT / "experiments" / "A3" / "validation"
SEED = 408
SEEDS = [408, 409, 410]
SCHEMES = {"bpe64__drop-lm-spaced__edges-keep__as_written": "latin-novowel",
           "bpe16__drop-lm-spaced__edges-keep__as_written": "old_french-novowel",
           "bpe32__drop-lm-spaced__edges-keep__as_written": "old_french-novowel"}
STEP0_SCHEME = "bpe16__drop-lm-spaced__edges-keep__as_written"
NULL_PLAN = {"line_shuffle": 4, "glyph_markov": 4, "token_bag": 2}
FN = "voynich.modal_jobs.a3_screen:screen_input"
JUST = "A3 validation step, prereg/A3.yaml, PI approval logged in log.md 2026-12-02 05:11Z"
N_BOOT = 1000


def _dump(p: Path, obj, indent=None):
    p.parent.mkdir(parents=True, exist_ok=True)
    t = p.with_suffix(p.suffix + ".tmp")
    t.write_text(json.dumps(obj, indent=indent), encoding="utf-8", newline="")
    t.replace(p)


def _load(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def null_names() -> list[tuple[str, str, int]]:
    out = []
    for kind, n in NULL_PLAN.items():
        for r in range(n):
            out.append((f"null_{kind}" + (f"_r{r}" if r else ""), kind, r))
    return out


def regen_null(kind: str, r: int, stat_pages, skel_pages, prefix: str):
    from voynich.harness import nulls as N
    from voynich.harness.plants import COMPOSITE_TO_EVA, fill_skeleton
    i = list(N.NULL_KINDS).index(kind)
    rng = np.random.default_rng([SEED + r, 100 + i])
    if kind == "line_shuffle":
        return N.line_shuffle(skel_pages, rng, prefix=prefix)
    if kind == "token_bag":
        c = Counter(N._tokens(stat_pages))
        types = sorted(c)
        pr = np.array([c[t] for t in types], dtype=float)
        pr /= pr.sum()
        lines = []
        for p in skel_pages:
            for l in p.loci:
                idx = rng.choice(len(types), size=len(l.tokens), p=pr) if l.tokens else []
                lines.append([types[k] for k in idx])
        return fill_skeleton(skel_pages, lines, prefix)
    if kind == "glyph_markov":
        model = N.fit_glyph_markov(stat_pages)
        lines = []
        for p in skel_pages:
            for l in p.loci:
                lines.append(["".join(COMPOSITE_TO_EVA.get(g, g) for g in N.sample_markov_token(model, rng))
                              for _ in l.tokens])
        return fill_skeleton(skel_pages, lines, prefix)
    raise ValueError(kind)


def parts(mode: str):
    """{text: (train_pages, val_pages)}, val bifolios by position, provenance."""
    from voynich.data import load_pages, pages_from_json, pages_to_json
    from voynich.harness.cell import inner_split
    fit = load_pages("fit")
    if mode == "step0":
        train_ms, val_ms = inner_split(fit, seed=SEED, fold=4)
        dev_f = {p.folio for p in val_ms}
        is_dev = [p.folio in dev_f for p in fit]
        out_dir = ROOT / "data" / "processed" / "nulls_validation" / "step0_fold4"
    else:
        train_ms, val_ms = fit, load_pages("validation")
        is_dev = None
        out_dir = ROOT / "data" / "processed" / "nulls_validation"
    texts = {"ms_fit": (train_ms, val_ms)}
    for name, kind, r in null_names():
        fit_null = pages_from_json((ROOT / "data/processed/nulls" / f"{name}.pages.json").read_bytes())
        assert len(fit_null) == len(fit) and all(a.bifolio == b.bifolio for a, b in zip(fit_null, fit))
        tr = [p for p, d in zip(fit_null, is_dev) if not d] if mode == "step0" else fit_null
        vp = out_dir / f"{name}.pages.json"
        if vp.exists():
            v = pages_from_json(vp.read_bytes())
        else:
            v = regen_null(kind, r, train_ms, val_ms, prefix=f"{name}_{mode}")
            vp.parent.mkdir(parents=True, exist_ok=True)
            vp.write_bytes(pages_to_json(v))
        assert len(v) == len(val_ms) and all(a.bifolio == b.bifolio and len(a.loci) == len(b.loci)
                                             for a, b in zip(v, val_ms))
        texts[name] = (tr, v)
    return texts, [p.bifolio for p in val_ms]


def build(mode: str, schemes: list[str]) -> None:
    from make_inputs import a3_schemes
    from voynich.data import data_hashes
    from voynich.units.scheme import SPACE, UnitScheme, apply, fit
    t0 = time.time()
    lab = {s["a3_scheme"]: s for s in a3_schemes()}
    texts, bif = parts(mode)
    meta = {"seed": SEED, "git_commit": git_head(), "data_hashes": data_hashes(), "mode": mode}
    for sch in schemes:
        us = UnitScheme.from_dict(lab[sch]["unit_scheme"])
        for text, (tr_p, va_p) in texts.items():
            out = HERE / f"inputs_{mode}" / f"{text}__{sch}.json.gz"
            if out.exists():
                continue
            st = fit(us, tr_p)
            pos = {p.folio: i for i, p in enumerate(va_p)}
            tr = [ul.units for ul in apply(us, st, tr_p) if ul.units]
            dv_ul = [ul for ul in apply(us, st, va_p) if ul.units]
            c = Counter(u for ln in tr for u in ln)
            vocab = [u for u, _ in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))]
            idx = {u: i for i, u in enumerate(vocab)}
            V = len(vocab)
            rec = {"text": text, "fold": mode, "scheme_id": us.scheme_id, "a3_scheme": sch, "n_units": V,
                   "space_unit": idx.get(SPACE), "train_lines": [[idx[u] for u in ln] for ln in tr],
                   "dev_lines": [[idx.get(u, V) for u in ul.units] for ul in dv_ul],
                   "dev_line_page": [pos[ul.folio] for ul in dv_ul], "val_bifolio_by_page": bif,
                   "n_pooled_types": st.get("n_pooled_types"), **meta}
            out.parent.mkdir(parents=True, exist_ok=True)
            with gzip.open(out, "wt", encoding="utf-8", newline="") as f:
                json.dump(rec, f, separators=(",", ":"))
            print(f"{text} {sch}: V={V} train={sum(map(len, tr))} val={sum(map(len, rec['dev_lines']))} "
                  f"unk={sum(x == V for l in rec['dev_lines'] for x in l)}", flush=True)
    print(f"build {mode} done in {time.time() - t0:.0f}s", flush=True)


def git_head():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:
        return None


def cells_for(sch: str) -> list[dict]:
    cells = [c for c in _load(ROOT / "experiments/A3/cells.json")["cells"] if c["a3_scheme"] == sch]
    assert len(cells) == 15
    return cells


def make_arg(path: Path, cells: list[dict], refs: dict, *, seeds=SEEDS, restarts=None, probe=False, deadline=3000):
    rec = json.loads(gzip.decompress(path.read_bytes()).decode("utf-8"))
    out = []
    for c in cells:
        cfg = dict(c["config"])
        assert cfg["spaces"] == "lm" and cfg["restarts"] == 8 and cfg["nulls"] is False
        out.append({"cell_id": c["cell_id"], "lm_file": c["lm_file"], "ref_bits": refs[c["lm_file"]],
                    "config": cfg, "space_units": [] if rec["space_unit"] is None else [int(rec["space_unit"])]})
    return {"text": rec["text"], "scheme_id": rec["scheme_id"], "file_sha256": None,
            "data_b64": base64.b64encode(path.read_bytes()).decode("ascii"), "lm_dir": "/data", "cells": out,
            "seeds": list(seeds), "n_cells": 1080, "controls": False, "restarts": restarts,
            "deadline_s": deadline, "probe": probe}


def run(mode: str, schemes: list[str], job_id: str, max_usd: float) -> None:
    from voynich.modal_jobs import runner
    import run_modal as RM
    refs = RM.ref_bits()
    paths = [(sch, p) for sch in schemes for p in sorted((HERE / f"inputs_{mode}").glob(f"*__{sch}.json.gz"))]
    assert len(paths) == 11 * len(schemes), len(paths)
    inputs = [make_arg(p, cells_for(sch), refs) for sch, p in paths]
    probe = make_arg(paths[0][1], cells_for(paths[0][0])[:1], refs, seeds=[408], restarts=1, probe=True, deadline=60)
    s_in = 15 * 3 * 7.0 + 30
    res = runner.run_map(job_id, "A3", FN, [probe] + inputs, cores=RM.CORES, mem_gib=RM.MEM_GIB, timeout_s=3600,
                         max_containers=min(100, len(inputs) + 1), est_seconds_per_input=s_in,
                         approved_by="PI", justification=JUST, smoke_inputs=1, extra_pip=RM.EXTRA_PIP,
                         local_files=RM.local_files(), allow_failures=True,
                         meta={"mode": mode, "seeds": SEEDS, "restarts": 8, "schemes": schemes,
                               "validation_call": 1 if mode == "val" else 0})
    for r in res[1:]:
        if r is None:
            continue
        sch = next(s for s in schemes if r["rows"][0]["cell_id"].startswith(s + "__"))
        _dump(HERE / f"raw_{mode}" / f"{r['text']}__{sch}.json", r)
    print(json.dumps({"job_id": job_id, "returned": len(res), "none": sum(x is None for x in res)}))


def analyze(mode: str, schemes: list[str]) -> dict:
    from voynich.harness.cell import score_key, unigram_line_bits
    from voynich.harness.screen_rule import Design, Table, scheme_row
    from voynich.solvers.homophonic import Key
    from voynich.solvers.lm_dense import load_dense
    import run_modal as RM
    cj = _load(ROOT / "experiments/A3/cells.json")
    design = Design.from_cells_json(cj)
    cell_of = {c["cell_id"]: c for c in cj["cells"]}
    nulls = [n for n, _, _ in null_names()]
    texts = ["ms_fit"] + nulls
    lms = {}
    out = {"mode": mode, "seeds": SEEDS, "restarts": 8, "git_commit": git_head(), "schemes": {}}
    for sch in schemes:
        Lstar = SCHEMES[sch]
        rows, per = [], {}
        for t in texts:
            r = _load(HERE / f"raw_{mode}" / f"{t}__{sch}.json")
            assert not r["truncated"] and r["n_cells_done"] == 15
            rec = json.loads(gzip.decompress((HERE / f"inputs_{mode}" / f"{t}__{sch}.json.gz").read_bytes()))
            out.setdefault("data_hashes", rec["data_hashes"])
            for row in r["rows"]:
                c = cell_of[row["cell_id"]]
                rows.append({"text": t, "a3_scheme": sch, "model": c["model"], **{k: row[k] for k in (
                    "gain", "J", "J_uni", "J_ngram", "gap_to_ngram", "nativeness", "key_bits", "n_units",
                    "n_heldout_units", "seed", "restart_agreement", "solver_objective_fit")}})
            # per-page bits at L* (key = best-fit-objective seed), checked against harness J / J_uni
            row = next(x for x in r["rows"] if cell_of[x["cell_id"]]["model"] == Lstar)
            lf = cell_of[row["cell_id"]]["lm_file"]
            if lf not in lms:
                lms[lf] = load_dense(str(RM.LM_DIR / lf))
            train, dev, V = rec["train_lines"], rec["dev_lines"], rec["n_units"]
            key = Key.from_json(r["keys"][row["cell_id"]])
            lb = score_key(key, train, dev, V, lms[lf])["line_bits"]
            ub = unigram_line_bits(train, dev, V)
            n = np.array([len(l) for l in dev], dtype=float)
            dJ, dU = abs(lb.sum() / n.sum() - row["J"]), abs(ub.sum() / n.sum() - row["J_uni"])
            assert dJ < 1e-9 and dU < 1e-9, (t, sch, dJ, dU)
            npg = len(rec["val_bifolio_by_page"])
            num, den = np.zeros(npg), np.zeros(npg)
            np.add.at(num, rec["dev_line_page"], ub - lb)
            np.add.at(den, rec["dev_line_page"], n)
            per[t] = (num, den, rec["val_bifolio_by_page"], max(dJ, dU))
        table = Table.from_rows(rows)
        d_fix = Design(design.schemes, design.models, design.group, {m: m == Lstar for m in design.models},
                       design.lang_group)
        sr = scheme_row(table, d_fix, "ms_fit", sch, nulls)
        assert sr["L_star"] == Lstar
        # bootstrap over validation bifolios (shared skeleton), key not refitted
        bifs = sorted(set(per["ms_fit"][2]))
        for t in texts:
            assert per[t][2] == per["ms_fit"][2]
        B = {t: (np.array([per[t][0][[i for i, b in enumerate(per[t][2]) if b == x]].sum() for x in bifs]),
                 np.array([per[t][1][[i for i, b in enumerate(per[t][2]) if b == x]].sum() for x in bifs]))
             for t in texts}
        for t in texts:  # pooled check
            g = table.gain(t, sch, Lstar)
            assert abs(B[t][0].sum() / B[t][1].sum() - g) < 1e-9, t
        rng = np.random.default_rng(SEED)
        idx = rng.integers(0, len(bifs), size=(N_BOOT, len(bifs)))
        Gb = {t: B[t][0][idx].sum(1) / np.maximum(B[t][1][idx].sum(1), 1) for t in texts}
        ne_b = Gb["ms_fit"] - np.max(np.vstack([Gb[n] for n in nulls]), axis=0)
        ci = [float(np.percentile(ne_b, 2.5)), float(np.percentile(ne_b, 97.5))]
        shows = bool(sr["null_excess"] >= 0.10 and sr["language_specificity"] >= 0.10 and ci[0] > 0)
        at_l = {t: {k: table.rows[(t, sch, Lstar)][k] for k in ("gain", "gap_to_ngram", "nativeness", "J", "J_uni",
                                                              "J_ngram", "key_bits", "n_units", "n_heldout_units",
                                                              "seed", "restart_agreement")} for t in texts}
        best_null = max(nulls, key=lambda n: at_l[n]["gain"])
        out["schemes"][sch] = {
            "L_star_fixed_from_fold0": Lstar, "G": sr["G"], "null_max": sr["null_max"],
            "null_excess": sr["null_excess"], "null_excess_ci95": ci, "n_bifolios": len(bifs), "n_boot": N_BOOT,
            "other_group_median": sr["other_group_median"], "language_specificity": sr["language_specificity"],
            "pass_null": sr["pass_null"], "pass_spec": sr["pass_spec"], "shows_life": shows,
            "max_abs_check_diff": max(v[3] for v in per.values()),
            "NOT_PREREGISTERED_extra": {"G_sign": "positive" if sr["G"] > 0 else "negative or zero",
                                        "at_L_star": at_l, "best_null_at_L_star": best_null},
            "gains_ms_all_models": {m: table.gain("ms_fit", sch, m) for m in design.models},
            "validation_calls_used": 1 if mode == "val" else 0}
    _dump(HERE / f"result_{mode}.json" if mode != "val" else HERE / "result.json", out, indent=1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "run", "analyze"])
    ap.add_argument("--mode", choices=["step0", "val"], required=True)
    ap.add_argument("--job-id", default=None)
    a = ap.parse_args()
    schemes = [STEP0_SCHEME] if a.mode == "step0" else list(SCHEMES)
    if a.cmd == "build":
        build(a.mode, schemes)
    elif a.cmd == "run":
        run(a.mode, schemes, a.job_id, 2.0)
    else:
        o = analyze(a.mode, schemes)
        for s, v in o["schemes"].items():
            print(s, {k: v[k] for k in ("G", "null_excess", "null_excess_ci95", "language_specificity", "shows_life",
                                        "max_abs_check_diff")})


if __name__ == "__main__":
    main()
