"""Diagnostic: objective of the TRUE key vs the solver's key (search failure vs objective failure).
usage: diag_truekey.py <plant> <lang> <order> <restarts> <iters> [oracle]"""
import json, sys, time
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from voynich.solvers import twopart as tp
from voynich.solvers.homophonic import Key, SolverConfig, full_score, solve
from voynich.solvers.lm_dense import load_dense
from voynich.harness.cell import inner_split, score_key, cell_job

def main(name, lang, order, restarts, iters, oracle):
    PL = tp.ROOT / "data/processed/plants"
    pages = tp.load_plant(PL / f"{name}.pages.json")
    truth = tp.naibbe_truth(json.loads((PL / f"{name}.key.json").read_text(encoding="utf-8")))
    tr, dv = inner_split(pages, seed=408, fold=0, k=5)
    JOIN = sys.argv[7] if len(sys.argv) > 7 else "line"
    trt, dvt = tp.token_lines(tr, JOIN), tp.token_lines(dv, JOIN)
    if oracle:
        m = tp.TruthSegmenter(truth)
    else:
        from voynich.units.split2 import fit_split2
        m, _ = fit_split2([t for l in trt for t in l])
    from voynich.units.split2 import unit_lines
    tru, dvu = unit_lines(m, trt), unit_lines(m, dvt)
    pc = Counter(u for l in tru for u in l)
    trp, (dvp,) = tp.pool_rare(tru, [dvu])
    vocab, tri, dvi = tp.encode(trp, dvp)
    ix = {u: i for i, u in enumerate(vocab)}
    votes = defaultdict(Counter)
    for t in [t for l in trt for t in l]:
        us = m.segment(t); tl = truth[t][0]
        if len(us) == len(tl):
            for u, c in zip(us, tl):
                votes[ix[u if pc[u] >= 5 else u[:2] + "*"]][c] += 1
    lm = load_dense(lang, "nospace", order)
    cfg = SolverConfig(spaces="none", restarts=restarts, iters_per_unit=iters)
    t0 = time.time()
    key = solve(tri, lm, cfg, np.random.default_rng(408))
    ts = time.time() - t0
    tmap = {str(u): (votes[u].most_common(1)[0][0] if votes[u] else lm.alphabet[0]) for u in range(len(vocab))}
    tkey = Key(maps={"0": tmap}, alphabet=key.alphabet, spaced=False, config=key.config, score=0.0,
               lm_bits_per_symbol=0.0, restart_scores=[], restart_seconds=[], n_units=key.n_units,
               n_symbols=key.n_symbols, moves_per_second=0.0)
    f_true = full_score(tri, lm, cfg, tkey); f_found = full_score(tri, lm, cfg, key)
    V = len(vocab); N = sum(len(l) for l in dvi)
    from voynich.harness.cell import _baselines
    bl = _baselines(tri, dvi, V)
    J_true = float(score_key(tkey, tri, dvi, V, lm)["line_bits"].sum() / N)
    J_found = float(score_key(key, tri, dvi, V, lm)["line_bits"].sum() / N)
    fmap = next(iter(key.maps.values()))
    agree = np.mean([fmap.get(str(u)) == tmap[str(u)] for l in tri for u in l])
    r = {"plant": name, "lm": f"{lang}{order}", "oracle_seg": oracle, "join": JOIN, "restarts": restarts, "iters": iters,
         "objective_true_key": f_true, "objective_found": f_found, "restart_scores": key.restart_scores,
         "J_uni": bl["J_uni"], "J_ngram": bl["J_ngram"], "J_true_key": J_true, "J_found": J_found,
         "gain_true_key": bl["J_uni"] - J_true, "gain_found": bl["J_uni"] - J_found,
         "train_unit_letter_agreement_found_vs_true": float(agree), "V": V, "solve_seconds": ts, **tp.provenance(408)}
    out = Path(__file__).parent / "runs" / f"diag_{name}_{lang}{order}_{'oracle' if oracle else 'split2'}_r{restarts}_i{iters}_{JOIN}.json"
    out.write_text(json.dumps(r, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in r.items() if k not in ("data_hashes",)}))

if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], int(a[3]), int(a[4]), int(a[5]), len(a) > 6 and a[6] == "oracle")
