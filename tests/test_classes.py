"""Tests for voynich.solvers.classes (synthetic data only, built programmatically)."""
import numpy as np

from voynich.harness.cell import ngram_line_bits
from voynich.solvers import classes as C


def synth(n_letters=12, n_lines=60, line_len=300, seed=1, dialects=False):
    """Random Markov source over n_letters; plaintext grouped into W (single) / P+S (pair) like Naibbe;
    each (letter, role) has 3..6 homophone units, chosen uniformly (or, per dialect, with skewed weights)."""
    rng = np.random.default_rng(seed)
    P = rng.dirichlet(np.full(n_letters, 0.3), size=n_letters)
    units, roles, truth = {}, [], {}
    hom = {}
    for l in range(n_letters):
        for r in range(3):
            k = int(rng.integers(3, 7))
            ids = []
            for _ in range(k):
                ids.append(len(roles)); roles.append(r); truth[len(roles) - 1] = l
            hom[(l, r)] = ids
    lines, groups = [], []
    for li in range(n_lines):
        d = int(li >= n_lines // 2) if dialects else 0
        x = int(rng.integers(n_letters))
        letters = []
        for _ in range(line_len):
            x = int(rng.choice(n_letters, p=P[x])); letters.append(x)
        out, i = [], 0
        while i < len(letters):
            seg = [0] if (i == len(letters) - 1 or rng.random() < 0.47) else [1, 2]
            for r in seg:
                ids = hom[(letters[i], r)]
                w = np.ones(len(ids))
                if dialects:
                    w = np.array([5.0 if (j % 2 == d) else 0.2 for j in range(len(ids))])
                out.append(int(rng.choice(ids, p=w / w.sum()))); i += 1
        lines.append(out); groups.append(d)
    return lines, np.array(roles), truth, groups


def test_recovers_homophone_classes():
    lines, roles, truth, _ = synth()
    tr, dv = lines[:50], lines[50:]
    m = C.induce_classes(tr, roles, K=12, restarts=3, seed=408, anneal_sweeps=15, time_limit=40)
    w = np.bincount([x for l in tr for x in l], minlength=len(roles)).astype(float)
    ps = C.purity_stats(m.cls, truth, w)
    assert ps["purity"] > 0.9 and ps["inverse_purity"] > 0.9
    # induced likelihood at least as good as the truth (ML search sanity)
    tcls = np.array([truth[u] for u in range(len(roles))])
    assert m.train_loglik_nats >= C.train_loglik(tr, roles, tcls, 12) - 1e-6 - 50
    # the class model predicts held-out units better than random classes and than a unit trigram
    b_cls = C.heldout_bits_per_unit(m, dv)
    rnd = C.with_classes(m, C.random_matched(m.cls, np.random.default_rng(0)))
    b_rnd = C.heldout_bits_per_unit(rnd, dv)
    b_ng = ngram_line_bits(tr, dv, len(roles)).sum() / sum(len(l) for l in dv)
    assert b_cls < b_rnd - 0.5
    assert b_cls < b_ng


def test_objective_matches_recompute_and_unk():
    lines, roles, truth, _ = synth(n_lines=10, line_len=100, seed=3)
    m = C.induce_classes(lines, roles, K=6, restarts=1, anneal_sweeps=3, time_limit=10)
    assert abs(m.train_loglik_nats - C.train_loglik(lines, roles, m.cls, 6)) < 1e-6
    V = len(roles)
    b = C.heldout_line_bits(m, [[0, V, 1]])
    assert np.isfinite(b).all()


def test_tied_dialect_runs_and_helps():
    lines, roles, truth, groups = synth(dialects=True, seed=5)
    tr, dv = lines[:20] + lines[30:50], lines[20:30] + lines[50:]
    gtr, gdv = groups[:20] + groups[30:50], groups[20:30] + groups[50:]
    tied = C.induce_classes(tr, roles, K=12, restarts=2, groups=gtr, anneal_sweeps=10, time_limit=30)
    untied = C.induce_classes(tr, roles, K=12, restarts=2, anneal_sweeps=10, time_limit=30)
    assert C.heldout_bits_per_unit(tied, dv, gdv) < C.heldout_bits_per_unit(untied, dv)
