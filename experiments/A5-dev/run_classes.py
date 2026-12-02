"""A5-dev: class induction (language-free homophone merging) on one plant / null. One JSON per run in runs/.

usage: uv run python experiments/A5-dev/run_classes.py <plants|nulls> <name> [--seg oracle|split2] [--fold 0]
       [--Ks 15,20,23,26,30,40,60] [--restarts 4] [--ils 40] [--read-K 26] [--read-langs latin,italian,german]
       [--dialects] [--shuffle-units] [--budget 270] [--tag x]
Development on PLANTS and NULLS only: no manuscript page is loaded.
"""
import argparse
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from voynich.harness.cell import cell_job, inner_split, ngram_line_bits, unigram_line_bits
from voynich.solvers import classes as C
from voynich.solvers import twopart as tp
from voynich.units.split2 import fit_split2, unit_lines

OUT = Path(__file__).parent / "runs"
SEED = 408


def main():
    t0 = time.time()
    ap = argparse.ArgumentParser()
    ap.add_argument("kind"); ap.add_argument("name")
    ap.add_argument("--seg", default="split2")
    ap.add_argument("--fold", type=int, default=0)
    ap.add_argument("--Ks", default="15,20,23,26,30,40,60")
    ap.add_argument("--restarts", type=int, default=4)
    ap.add_argument("--ils", type=int, default=40)
    ap.add_argument("--read-K", type=int, default=26)
    ap.add_argument("--read-langs", default="")
    ap.add_argument("--read-restarts", type=int, default=8)
    ap.add_argument("--dialects", action="store_true")
    ap.add_argument("--shuffle-units", action="store_true")
    ap.add_argument("--budget", type=float, default=270.0)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    d = tp.ROOT / "data/processed" / a.kind
    pages_path = d / f"{a.name}.pages.json"
    pages = tp.load_plant(pages_path)
    kp = d / f"{a.name}.key.json"
    truth = tp.naibbe_truth(json.loads(kp.read_text(encoding="utf-8"))) if ("naibbe" in a.name and kp.exists()) else None
    page_ix = {p.folio: i for i, p in enumerate(pages)}
    tr_pages, dv_pages = inner_split(pages, seed=SEED, fold=a.fold, k=5)
    tr_tok, dv_tok = tp.token_lines(tr_pages, "page"), tp.token_lines(dv_pages, "page")
    half = len(pages) // 2
    gtr = [int(page_ix[p.folio] >= half) for p in tr_pages]
    gdv = [int(page_ix[p.folio] >= half) for p in dv_pages]
    if a.seg == "oracle":
        if truth is None:
            raise SystemExit("oracle segmentation needs a Naibbe key")
        model = tp.TruthSegmenter(truth)
    else:
        model, _ = fit_split2([t for ln in tr_tok for t in ln])
    tr_u, dv_u = unit_lines(model, tr_tok), unit_lines(model, dv_tok)
    pool_counts = Counter(u for ln in tr_u for u in ln)
    tr_p, (dv_p,) = tp.pool_rare(tr_u, [dv_u])
    if a.shuffle_units:
        rng = np.random.default_rng(SEED)
        tr_p = [list(np.array(ln, dtype=object)[rng.permutation(len(ln))]) for ln in tr_p]
        dv_p = [list(np.array(ln, dtype=object)[rng.permutation(len(ln))]) for ln in dv_p]
    keep_tr = [i for i, ln in enumerate(tr_p) if ln]
    keep_dv = [i for i, ln in enumerate(dv_p) if ln]
    gtr, gdv = [gtr[i] for i in keep_tr], [gdv[i] for i in keep_dv]
    vocab, tr_i, dv_i = tp.encode(tr_p, dv_p)
    V = len(vocab)
    ix = {u: i for i, u in enumerate(vocab)}
    roles = np.array([C.ROLE_IX[u[0]] for u in vocab])
    ndev = sum(len(l) for l in dv_i)
    weights = np.bincount([x for l in tr_i for x in l], minlength=V).astype(float)

    # unit -> true letter (majority over aligned train tokens)
    unit_truth = {}
    if truth is not None:
        votes = defaultdict(Counter)
        for t in (t for ln in tr_tok for t in ln):
            us = model.segment(t); tl = truth[t][0]
            if len(us) == len(tl):
                for u, l in zip(us, tl):
                    votes[ix.get(u if pool_counts[u] >= 5 else u[:2] + "*", V)][l] += 1
        unit_truth = {u: c.most_common(1)[0][0] for u, c in votes.items() if u < V}

    def nbits(lines_bits):
        return float(np.sum(lines_bits) / ndev)
    out = {"text": a.name, "kind": a.kind, "seg": a.seg, "fold": a.fold, "join": "page", "V": V,
           "n_train_units": int(weights.sum()), "n_dev_units": ndev,
           "n_dev_unk": sum(int(x == V) for l in dv_i for x in l), "dialects": a.dialects,
           "shuffle_units": a.shuffle_units, "restarts": a.restarts, "ils_iters": a.ils,
           "pages_sha256": tp.file_sha(pages_path), **tp.provenance(SEED)}
    out["bits_unit_unigram"] = nbits(unigram_line_bits(tr_i, dv_i, V))
    out["bits_unit_ngram3"] = nbits(ngram_line_bits(tr_i, dv_i, V, 3))
    out["bits_unit_ngram2"] = nbits(ngram_line_bits(tr_i, dv_i, V, 2))
    if unit_truth:
        tcls_letters = sorted(set(unit_truth.values()))
        tc = np.array([tcls_letters.index(unit_truth[u]) if u in unit_truth else len(tcls_letters) for u in range(V)])
        Kt = len(tcls_letters) + 1
        mt = C.ClassModel(K=Kt, order=1, cls=tc, roles=roles, n_units=V, n_dialects=1, train_loglik_nats=0.0,
                          train_lines=tr_i, train_groups=None)
        out["truth_classes"] = {"K": Kt, "bits_o1": C.heldout_bits_per_unit(mt, dv_i, order=1),
                                "bits_o2": C.heldout_bits_per_unit(mt, dv_i, order=2),
                                "train_ll": C.train_loglik(tr_i, roles, tc, Kt)}
    Ks = [int(k) for k in a.Ks.split(",") if k]
    out["K_curve"] = []
    models = {}
    for j, K in enumerate(Ks):
        left = a.budget - (time.time() - t0) - (25 * len(a.read_langs.split(",")) if a.read_langs else 5)
        tl = left / (len(Ks) - j)
        if tl < 3:
            out["K_curve"].append({"K": K, "skipped": "time"}); continue
        m = C.induce_classes(tr_i, roles, K, restarts=a.restarts, seed=SEED, groups=gtr if a.dialects else None,
                             time_limit=tl, ils_iters=a.ils)
        models[K] = m
        g = gdv if a.dialects else None
        row = {"K": K, "seconds": round(m.seconds, 1), "n_restarts_done": len(m.restart_logliks),
               "restart_logliks": m.restart_logliks, "ils_accepted": m.ils_accepted,
               "bits_o1": C.heldout_bits_per_unit(m, dv_i, g, 1), "bits_o2": C.heldout_bits_per_unit(m, dv_i, g, 2)}
        if a.dialects:
            m0 = C.with_classes(m, m.cls); m0.n_dialects = 1; m0.train_groups = None
            row["bits_o1_same_classes_pooled_emission"] = C.heldout_bits_per_unit(m0, dv_i, None, 1)
        rb1, rb2 = [], []
        for s in range(3):
            r = C.with_classes(m, C.random_matched(m.cls, np.random.default_rng([SEED, K, s])))
            rb1.append(C.heldout_bits_per_unit(r, dv_i, g, 1)); rb2.append(C.heldout_bits_per_unit(r, dv_i, g, 2))
        row["bits_random_o1"], row["bits_random_o2"] = float(np.mean(rb1)), float(np.mean(rb2))
        if unit_truth:
            row.update(C.purity_stats(m.cls, unit_truth, weights))
            row["restart_purity"] = [C.purity_stats(c, unit_truth, weights)["purity"] for c in m.restart_classes]
            row["restart_inverse_purity"] = [C.purity_stats(c, unit_truth, weights)["inverse_purity"] for c in m.restart_classes]
        out["K_curve"].append(row)
        print(a.name, a.seg, K, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in row.items()
                                 if k in ("bits_o1", "bits_o2", "bits_random_o1", "purity", "inverse_purity", "ari", "seconds")}, flush=True)
    for k in ("bits_unit_unigram", "bits_unit_ngram2", "bits_unit_ngram3"):
        print(" ", k, round(out[k], 3))
    # ---- reading: classes -> letters against each LM
    out["reading"] = {}
    if a.read_langs and a.read_K in models:
        from voynich.solvers.lm_dense import load_dense
        m = models[a.read_K]
        ctr, cdv = m.class_lines(tr_i), m.class_lines(dv_i)
        for lang in a.read_langs.split(","):
            lm = load_dense(lang, "nospace", 3)
            res = cell_job({"train_lines": ctr, "dev_lines": cdv, "n_units": a.read_K,
                            "lm": {"lang": lang, "variant": "nospace", "order": 3}, "ref_bits": None,
                            "config": {"spaces": "none", "restarts": a.read_restarts, "channel_weight": 1.0},
                            "seeds": [SEED], "controls": True, "space_units": [], "tag": "A5-dev"}, lm=lm)
            run = res["runs"][0]
            cmap = {int(k): v for k, v in next(iter(run["key"]["maps"].values())).items()}
            rr = {k: run.get(k) for k in ("J", "gain", "gain_ci95", "gap_to_ngram", "gap_to_ngram_ci95",
                                          "nativeness", "restart_scores", "gain_minus_shuffle")}
            rr.update({"J_uni": res["J_uni"], "J_ngram": res["J_ngram"], "class_map": cmap})
            if truth is not None:
                ok = tot = 0
                for t in (t for ln in dv_tok for t in ln):
                    tl = truth[t][0]
                    rd = []
                    for u in model.segment(t):
                        uu = u if pool_counts[u] >= 5 else u[:2] + "*"
                        i = ix.get(uu, V)
                        rd.append((cmap.get(int(m.cls[i])) or "?") if i < V else "?")
                    tot += len(tl); ok += sum(x == y for x, y in zip("".join(rd), tl))
                rr["letter_acc_dev"] = ok / max(tot, 1)
            out["reading"][lang] = rr
            print("  read", lang, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in rr.items()
                                   if k in ("letter_acc_dev", "gain", "gap_to_ngram", "nativeness")}, flush=True)
    out["wall_seconds"] = time.time() - t0
    tag = f"{a.name}__{a.seg}__f{a.fold}" + ("__dial" if a.dialects else "") + ("__shuf" if a.shuffle_units else "") + (f"__{a.tag}" if a.tag else "")
    with open(OUT / f"cls_{tag}.json", "w", encoding="utf-8", newline="") as f:
        json.dump(out, f, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    print("wrote", tag, round(out["wall_seconds"], 1), "s")


if __name__ == "__main__":
    main()
