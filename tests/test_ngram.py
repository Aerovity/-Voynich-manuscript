"""Tests for voynich.lm.ngram. All data is synthetic (seeded Markov sources); no real text."""

from __future__ import annotations

import math

import numpy as np
import pytest

from voynich.lm.ngram import EOL, UNK, WB, CharNgramLM, WordNgramLM

LETTERS = "abcdefghijklmn"


def _source(seed: int, ctx: int = 2, letters: str = LETTERS, k: int = 3):
    """A random sparse order-`ctx` Markov source over letters + word end ('#')."""
    rng = np.random.default_rng(seed)
    syms = letters + "#"
    table = {}

    def dist(h):
        if h not in table:
            p = np.zeros(len(syms))
            allowed = rng.choice(len(syms), size=k, replace=False)
            p[allowed] = rng.dirichlet(np.ones(k) * 0.7)
            if len(h) - h.count("#") < 2:  # discourage empty / very short words
                p[-1] *= 0.05
            p /= p.sum()
            table[h] = p
        return table[h]

    return syms, dist


def _gen(seed_lang: int, seed_text: int, n_lines: int, ctx: int = 2) -> list[str]:
    syms, dist = _source(seed_lang, ctx)
    rng = np.random.default_rng(seed_text)
    lines = []
    for _ in range(n_lines):
        n_words = int(rng.integers(4, 10))
        words, h = [], "#" * ctx
        while len(words) < n_words:
            w = ""
            for _ in range(12):
                c = syms[rng.choice(len(syms), p=dist(h[-ctx:]))]
                h += c
                if c == "#":
                    break
                w += c
            if w:
                words.append(w)
            if not h.endswith("#"):
                h += "#"
        lines.append(" ".join(words))
    return lines


def _word_lang(seed_lang: int, seed_text: int, n_lines: int, vocab: list[str]) -> list[str]:
    """Word-level first-order Markov source over a fixed vocabulary."""
    rng = np.random.default_rng(seed_lang)
    V = len(vocab)
    trans = np.zeros((V, V))
    for i in range(V):
        nxt = rng.choice(V, size=4, replace=False)
        trans[i, nxt] = rng.dirichlet(np.ones(4))
    rng2 = np.random.default_rng(seed_text)
    lines = []
    for _ in range(n_lines):
        i = int(rng2.integers(V))
        ws = [vocab[i]]
        for _ in range(int(rng2.integers(3, 9))):
            i = int(rng2.choice(V, p=trans[i]))
            ws.append(vocab[i])
        lines.append(" ".join(ws))
    return lines


@pytest.fixture(scope="module")
def lang_a():
    lines = _gen(1, 100, 1400)
    return lines[:1200], lines[1200:]


@pytest.fixture(scope="module")
def char5(lang_a):
    return CharNgramLM(order=5).fit(lang_a[0])


@pytest.fixture(scope="module")
def vocab():
    return sorted(set(" ".join(_gen(7, 7, 200)).split()))[:150]


@pytest.fixture(scope="module")
def word_a(vocab):
    lines = _word_lang(11, 1, 1500, vocab)
    return lines[:1300], lines[1300:]


@pytest.fixture(scope="module")
def word2(word_a):
    return WordNgramLM(order=2).fit(word_a[0])


# ---------- normalisation ----------

@pytest.mark.parametrize("order", [1, 2, 3, 5])
def test_char_probs_sum_to_one(lang_a, order):
    m = CharNgramLM(order=order).fit(lang_a[0])
    rng = np.random.default_rng(408)
    pool = LETTERS + "xyz" + " "  # includes unknown characters
    for _ in range(25):
        L = int(rng.integers(0, 9))
        hist = "".join(pool[int(i)] for i in rng.integers(len(pool), size=L))
        probs = [m.prob(hist, s) for s in m.symbols]
        assert all(p > 0 for p in probs)
        assert math.isclose(sum(probs), 1.0, rel_tol=0, abs_tol=1e-9)


def test_char_symbols_and_unknown(char5):
    assert set(char5.alphabet) <= set(LETTERS) and len(char5.alphabet) >= 8
    assert WB in char5.symbols and EOL in char5.symbols and UNK in char5.symbols
    # an unknown character is scored as the UNK class, finitely
    assert math.isfinite(char5.logprob("abéc"))
    assert char5.prob("ab", "é") == char5.prob("ab", UNK)


def test_word_probs_normalised(word2, vocab):
    rng = np.random.default_rng(3)
    spell = word2.spell
    p_spell_known = sum(2.0 ** spell.logprob(w) for w in word2.vocab)
    assert 0 < p_spell_known < 1
    for _ in range(15):
        hist = [vocab[int(i)] for i in rng.integers(len(vocab), size=int(rng.integers(0, 3)))]
        if rng.random() < 0.3:
            hist.append("zzqq")  # unseen history word
        s = sum(word2.prob(hist, w) for w in word2.vocab) + word2.prob(hist, None)
        # mass on all strings outside the vocabulary = Gamma(h) * (1-q) * P_spell(not in vocab)
        rest = word2.backoff_weight(hist) * (1 - word2._q) * (1 - p_spell_known)
        assert math.isclose(s + rest, 1.0, abs_tol=1e-9)


# ---------- discrimination ----------

def test_char_a_beats_b_and_shuffled(char5, lang_a):
    held_a = lang_a[1]
    held_b = _gen(2, 200, 200)
    rng = np.random.default_rng(5)
    shuf = ["".join(rng.permutation(list(ln))) for ln in held_a]
    shuf = [" ".join(ln.split()) for ln in shuf]
    ba = char5.bits_per_char(held_a)
    assert ba < char5.bits_per_char(held_b) - 0.5
    assert ba < char5.bits_per_char(shuf) - 0.5


def test_word_a_beats_b_and_shuffled(word2, word_a, vocab):
    held_a = word_a[1]
    held_b = _word_lang(12, 2, 200, vocab)
    rng = np.random.default_rng(6)
    shuf = [" ".join(rng.permutation(ln.split())) for ln in held_a]
    pa = word2.perplexity(held_a)
    assert pa < 0.8 * word2.perplexity(held_b)
    assert pa < 0.8 * word2.perplexity(shuf)


def test_word_unseen_wellformed_beats_illformed(word2, vocab):
    # an unseen word built from the training letter distribution vs. an implausible string
    lines = _gen(7, 999, 400)
    unseen = sorted({w for ln in lines for w in ln.split()} - set(word2.vocab), key=len)
    good = [w for w in unseen if 4 <= len(w) <= 6][:20]
    assert good
    rng = np.random.default_rng(8)
    bad = ["".join(rng.choice(list("nmlk"), size=len(w))) for w in good]
    lp_good = np.mean([word2.score_tokens([vocab[0], w]) for w in good])
    lp_bad = np.mean([word2.score_tokens([vocab[0], w]) for w in bad])
    assert lp_good > lp_bad
    assert len({round(word2.score_tokens([w]), 9) for w in good}) > 1  # not all equal


def test_higher_order_does_not_hurt(lang_a):
    # source with 4 symbols of context (true order 5): higher orders must help
    lines = _gen(1, 100, 1400, ctx=4)
    tr, te = lines[:1200], lines[1200:]
    bpc = {k: CharNgramLM(order=k).fit(tr).bits_per_char(te) for k in (1, 3, 5)}
    assert bpc[3] < bpc[1] - 0.1
    assert bpc[5] < bpc[3] - 0.1
    # source with 2 symbols of context (true order 3): surplus orders cost little
    # (measured: +0.06 bits at 77k training chars, shrinking to ~0 at 800k)
    tr, te = lang_a
    bpc = {k: CharNgramLM(order=k).fit(tr).bits_per_char(te) for k in (1, 2, 3, 5)}
    assert bpc[2] < bpc[1] - 0.1
    assert bpc[3] < bpc[2] - 0.1
    assert bpc[5] <= bpc[3] + 0.1


# ---------- persistence and determinism ----------

def test_char_save_load_roundtrip(char5, lang_a, tmp_path):
    p = tmp_path / "m.c5.lm"
    char5.save(p)
    m2 = CharNgramLM.load(p)
    assert m2.alphabet == char5.alphabet
    for ln in lang_a[1][:50]:
        assert m2.logprob(ln) == char5.logprob(ln)
    assert m2.score_tokens(["abc", "de"]) == char5.score_tokens(["abc", "de"])


def test_word_save_load_roundtrip(word2, word_a, tmp_path):
    p = tmp_path / "m.w2.lm"
    word2.save(p)
    m2 = WordNgramLM.load(p)
    for ln in word_a[1][:50] + ["zzqq " + word_a[1][0]]:
        assert m2.logprob(ln) == word2.logprob(ln)


def test_determinism(lang_a, word_a, tmp_path):
    a = CharNgramLM(order=5).fit(lang_a[0])
    b = CharNgramLM(order=5).fit(list(lang_a[0]))
    assert a.bits_per_char(lang_a[1]) == b.bits_per_char(lang_a[1])
    a.save(tmp_path / "a.lm")
    b.save(tmp_path / "b.lm")
    assert (tmp_path / "a.lm").read_bytes() == (tmp_path / "b.lm").read_bytes()
    w1 = WordNgramLM().fit(word_a[0])
    w2 = WordNgramLM().fit(word_a[0])
    w1.save(tmp_path / "w1.lm")
    w2.save(tmp_path / "w2.lm")
    assert (tmp_path / "w1.lm").read_bytes() == (tmp_path / "w2.lm").read_bytes()
    assert _gen(1, 100, 5) == _gen(1, 100, 5)


def test_empty_and_errors(char5):
    assert char5.logprob("   ") == 0.0
    with pytest.raises(RuntimeError):
        CharNgramLM().logprob("abc")
    with pytest.raises(ValueError):
        char5.bits_per_char(["", " "])
