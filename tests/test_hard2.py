from collections import Counter

from voynich.solvers.hard2 import key_agreement


def test_key_agreement_identical_and_permuted():
    a = {0: "a", 1: "b", 2: "c", 3: "a"}
    ca = Counter({0: 5, 1: 5, 2: 5, 3: 5})
    r = key_agreement(a, dict(a), ca, ca)
    assert r["agree"] == 1.0 and r["kappa"] == 1.0 and r["n_units"] == 4
    b = {0: "b", 1: "c", 2: "a", 3: "b"}           # relabelled key: no letter agreement
    r2 = key_agreement(a, b, ca, ca)
    assert r2["agree"] == 0.0 and r2["kappa"] < 0


def test_key_agreement_only_common_units():
    a = {0: "a", 1: "b"}
    b = {0: "a", 1: "b", 2: "c"}
    r = key_agreement(a, b, Counter({0: 3}), Counter({0: 1, 2: 4}))
    assert r["n_units"] == 1 and r["agree"] == 1.0
