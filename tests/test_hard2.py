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


def test_round2_relabel_bijective_and_roundtrip():
    """make_texts2.relabel: bijection into the 23 builder letters; encrypt -> readings -> inverse map is exact."""
    import random
    import sys
    from collections import Counter
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "experiments" / "A4c-dev"))
    sys.path.insert(0, str(root / "experiments" / "P-hard"))
    import build as PB
    from make_texts2 import relabel
    from voynich.harness import naibbe as N
    alpha = "abcdefghijklmnopqrstuvwxyz"                     # 26 letters: 3 must be dropped
    freq = Counter({c: 100 - i for i, c in enumerate(alpha)})
    fwd, drop = relabel(alpha, freq)
    assert len(drop) == 3 and set(fwd.values()) <= set(N.ALPHABET) and len(set(fwd.values())) == len(fwd)
    inv = {v: k for k, v in fwd.items()}
    rng = random.Random(408)
    src = "".join(rng.choice([c for c in alpha if c not in drop]) for _ in range(300))
    g, tables, rare = PB.build_glyph_map(6, 0)
    c = PB.HardNaibbe(g, tables, {t: 1 for t in tables}, rare, 0.0)
    stream = c.encrypt_line("".join(fwd[x] for x in src), random.Random(1))
    rd = c.readings()
    assert "".join(inv[x] for r in stream for x in next(iter(rd[r["token"]]))) == src
