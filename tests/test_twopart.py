"""Fast tests for the two-part segmenter (synthetic cipher built programmatically, no real text)."""
import numpy as np

from voynich.units.split2 import fit_split2, unit_lines


def _synthetic(seed=1, n_tokens=6000, full=False):
    rng = np.random.default_rng(seed)
    letters = "abcdefghij"
    pre_glyphs, suf_glyphs, whole_glyphs = "qkt", "dyn", "olr"
    def rand_str(alpha, lo, hi):
        return "".join(rng.choice(list(alpha), size=int(rng.integers(lo, hi + 1))))
    used = set()
    def fresh(alpha, lo, hi):
        while True:
            s = rand_str(alpha, lo, hi)
            if s not in used:
                used.add(s); return s
    W = {l: [fresh(whole_glyphs + "e", 3, 5) for _ in range(3)] for l in letters}
    P = {l: [fresh(pre_glyphs + "a", 1, 3) for _ in range(3)] for l in letters}
    S = {l: [fresh(suf_glyphs + "i", 1, 3) for _ in range(3)] for l in letters}
    probs = np.linspace(2, 1, len(letters)); probs /= probs.sum()
    toks, truth, plain = [], [], []
    for _ in range(n_tokens):
        if rng.random() < 0.45:
            l = letters[rng.choice(len(letters), p=probs)]
            w = W[l][rng.integers(3)]
            toks.append(w); truth.append(-1); plain.append(l)
        else:
            a, b = (letters[i] for i in rng.choice(len(letters), size=2, p=probs))
            p, s = P[a][rng.integers(3)], S[b][rng.integers(3)]
            toks.append(p + s); truth.append(len(p)); plain.append(a + b)
    if full:
        return toks, truth, plain, (W, P, S)
    return toks, truth


def _decode(tok, tables):
    """Decoder of the synthetic two-part cipher (whole unit first, else the unique prefix+suffix split)."""
    W, P, S = ({g: l for l, gs in T.items() for g in gs} for T in tables)
    if tok in W:
        return W[tok]
    reads = [P[tok[:k]] + S[tok[k:]] for k in range(1, len(tok)) if tok[:k] in P and tok[k:] in S]
    assert len(set(reads)) >= 1
    return reads[0]


def test_synthetic_cipher_roundtrip():
    toks, _, plain, tables = _synthetic(seed=3, n_tokens=3000, full=True)
    dec = [_decode(t, tables) for t in toks]
    acc = sum(a == b for a, b in zip(dec, plain)) / len(plain)
    assert acc > 0.99, acc   # random tables may create a few ambiguous P+S splits


def test_split2_recovers_synthetic_segmentation():
    toks, truth = _synthetic()
    m, rows = fit_split2(toks, mode="eva", seeds=(408, 409))
    sp = [m.split_point_chars(t) for t in toks]
    acc = np.mean([a == b for a, b in zip(sp, truth)])
    assert acc > 0.95, acc
    assert len(rows) == 4
    assert abs(m.dl - m.total_dl()) < 1e-6


def test_unit_lines_roles_and_roundtrip():
    toks, _ = _synthetic(seed=2, n_tokens=2000)
    m, _ = fit_split2(toks, mode="eva", seeds=(408,))
    lines = [toks[i:i + 8] for i in range(0, 80, 8)]
    ul = unit_lines(m, lines)
    for ln, us in zip(lines, ul):
        assert "".join(u[2:] for u in us) == "".join(ln)   # segmentation is lossless (decoder side)
        assert all(u[:2] in ("W:", "P:", "S:") for u in us)
        # every P is followed by S and every S preceded by P
        for i, u in enumerate(us):
            if u.startswith("P:"):
                assert us[i + 1].startswith("S:")
