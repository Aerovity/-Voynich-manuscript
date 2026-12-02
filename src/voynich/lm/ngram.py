"""Character and word n-gram language models with interpolated modified Kneser-Ney smoothing.

Conventions
-----------
* All log-probabilities are in **bits** (log base 2). ``logprob`` returns log2 P (<= 0);
  ``bits_per_char`` returns a positive cross-entropy.
* A *line* is a string; it is split on whitespace into tokens. Empty lines are ignored.
* Character model symbols: the closed alphabet learned in training, plus
  ``WB`` (word boundary, between tokens), ``EOL`` (end of line, predicted), ``UNK``
  (any character not in the alphabet) and ``BOS`` (start-of-line padding; never predicted).
  ``bits_per_char`` divides total bits by the number of predicted symbols
  (characters + word boundaries + one EOL per line).
* Word model: interpolated modified Kneser-Ney over words with an open vocabulary.
  The lowest-order distribution is not uniform but a spelling model: with
  q = 1/(n_types+1), P0(EOS) = q and P0(w) = (1-q) * P_spell(w) for every string w,
  where P_spell is a character n-gram model (trained on word *types*, one type per line)
  that is itself normalised over all finite strings. Unseen words therefore receive
  different probabilities according to how well-formed their spelling is, and the word
  model stays normalised over the infinite set of strings.

Smoothing follows Chen & Goodman (1998), interpolated modified KN with three discounts
per order (D1, D2, D3+), estimated from count-of-counts of each order. Lower orders use
continuation counts N1+(. g). All model state derives from the highest-order counts,
so ``save`` stores only those (gzip-compressed JSON, deterministic bytes).
"""

from __future__ import annotations

import gzip
import json
import math
from collections import Counter
from pathlib import Path
from typing import Iterable, Sequence

__all__ = ["CharNgramLM", "WordNgramLM", "BOS", "EOL", "WB", "UNK"]

BOS = "\x02"
EOL = "\x03"
WB = " "
UNK = "\x1a"
_RESERVED = {BOS, EOL, WB, UNK}
_FORMAT_VERSION = 1


class _MKN:
    """Interpolated modified Kneser-Ney core over sequences (str or tuple) of fixed order."""

    def __init__(self, order: int, top_counts: dict):
        self.order = order
        levels: list[dict] = [dict() for _ in range(order + 1)]  # levels[k]: k-gram -> count
        levels[order] = dict(top_counts)
        for k in range(order - 1, 0, -1):
            cont: dict = {}
            for g in levels[k + 1]:
                s = g[1:]
                cont[s] = cont.get(s, 0) + 1
            levels[k] = cont
        self.levels = levels
        self.discounts: list[tuple[float, float, float]] = [(0.0, 0.0, 0.0)]
        self.stats: list[dict] = [dict()]
        for k in range(1, order + 1):
            coc = Counter(min(c, 4) for c in levels[k].values())
            d = _mkn_discounts(coc[1], coc[2], coc[3], coc[4])
            self.discounts.append(d)
            st: dict = {}
            for g, c in levels[k].items():
                h = g[:-1]
                rec = st.get(h)
                if rec is None:
                    rec = st[h] = [0, 0.0]
                rec[0] += c
                rec[1] += d[min(c, 3) - 1]
            self.stats.append({h: (t, gm) for h, (t, gm) in st.items()})

    def prob(self, hist, w, base: float) -> float:
        """P(w | hist) where hist has length >= order-1 (only the last order-1 used)."""
        p = base
        n = len(hist)
        for k in range(1, self.order + 1):
            h = hist[n - (k - 1):] if k > 1 else hist[:0]
            st = self.stats[k].get(h)
            if st is None:
                continue
            total, gm = st
            c = self.levels[k].get(h + w, 0)
            num = c - self.discounts[k][min(c, 3) - 1] if c else 0.0
            p = (num + gm * p) / total
        return p


def _mkn_discounts(n1: int, n2: int, n3: int, n4: int) -> tuple[float, float, float]:
    """Chen & Goodman discounts with safe fall-backs for degenerate count-of-counts."""
    y = n1 / (n1 + 2 * n2) if (n1 + 2 * n2) > 0 else 0.5
    d1 = 1 - 2 * y * n2 / n1 if n1 > 0 else 0.5
    d2 = 2 - 3 * y * n3 / n2 if n2 > 0 else 1.0
    d3 = 3 - 4 * y * n4 / n3 if n3 > 0 else 1.5
    out = []
    for i, d in enumerate((d1, d2, d3), start=1):
        if not math.isfinite(d):
            d = 0.5 * i
        out.append(min(max(d, 0.1), float(i)))
    return tuple(out)  # type: ignore[return-value]


def _dump(path: Path, obj: dict) -> None:
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("utf-8")
    path = Path(path)
    with open(path, "wb") as fh:
        with gzip.GzipFile(filename="", mode="wb", fileobj=fh, mtime=0, compresslevel=9) as gz:
            gz.write(raw)


def _load(path: Path) -> dict:
    with gzip.open(Path(path), "rb") as gz:
        return json.loads(gz.read().decode("utf-8"))


def _tokens(line: str) -> list[str]:
    return line.split()


class CharNgramLM:
    """Character n-gram LM (interpolated modified Kneser-Ney), scores in bits."""

    def __init__(self, order: int = 5, min_char_count: int = 1):
        if order < 1:
            raise ValueError("order must be >= 1")
        self.order = order
        self.min_char_count = min_char_count
        self.alphabet: tuple[str, ...] = ()
        self._alpha_set: frozenset[str] = frozenset()
        self._core: _MKN | None = None
        self._top: dict[str, int] = {}

    # ---------- encoding ----------
    @property
    def symbols(self) -> tuple[str, ...]:
        """Predicted symbol set: alphabet + WB + EOL + UNK. Probabilities over it sum to 1."""
        return self.alphabet + (WB, EOL, UNK)

    def _encode(self, line: str) -> str | None:
        toks = _tokens(line)
        if not toks:
            return None
        a = self._alpha_set
        body = WB.join("".join(ch if ch in a else UNK for ch in t) for t in toks)
        return BOS * (self.order - 1) + body + EOL

    # ---------- training ----------
    def fit(self, lines: Iterable[str]) -> "CharNgramLM":
        lines = [ln for ln in lines if ln.split()]
        cc: Counter = Counter()
        for ln in lines:
            for t in _tokens(ln):
                cc.update(t)
        self.alphabet = tuple(sorted(
            ch for ch, c in cc.items()
            if c >= self.min_char_count and ch not in _RESERVED and ch.isprintable()
        ))
        self._alpha_set = frozenset(self.alphabet)
        n = self.order
        top: Counter = Counter()
        for ln in lines:
            s = self._encode(ln)
            top.update(s[i:i + n] for i in range(len(s) - n + 1))
        self._top = dict(top)
        self._core = _MKN(n, self._top)
        return self

    # ---------- scoring ----------
    def _check(self) -> _MKN:
        if self._core is None:
            raise RuntimeError("model is not fitted")
        return self._core

    def prob(self, history: str, symbol: str) -> float:
        """P(symbol | history). ``history`` is raw text since line start (encoded internally,
        with spaces as word boundaries); ``symbol`` is a character, WB, EOL or UNK."""
        core = self._check()
        a = self._alpha_set
        h = BOS * (self.order - 1) + "".join(
            c if (c in a or c == WB) else UNK for c in history)
        if symbol not in a and symbol not in (WB, EOL):
            symbol = UNK
        return core.prob(h, symbol, 1.0 / len(self.symbols))

    def _encoded_bits(self, s: str) -> tuple[float, int]:
        core = self._core
        base = 1.0 / (len(self.alphabet) + 3)
        n1 = self.order - 1
        lp = 0.0
        for i in range(n1, len(s)):
            lp += math.log2(core.prob(s[i - n1:i], s[i], base))
        return lp, len(s) - n1

    def logprob(self, line: str) -> float:
        """log2 P(line), including the end-of-line symbol. Empty line -> 0.0."""
        self._check()
        s = self._encode(line)
        if s is None:
            return 0.0
        return self._encoded_bits(s)[0]

    def bits_per_char(self, lines: Iterable[str]) -> float:
        """Cross-entropy in bits per predicted symbol (chars + word boundaries + EOL)."""
        self._check()
        tot, n = 0.0, 0
        for ln in lines:
            s = self._encode(ln)
            if s is None:
                continue
            lp, k = self._encoded_bits(s)
            tot += lp
            n += k
        if n == 0:
            raise ValueError("no symbols to score")
        return -tot / n

    def score_tokens(self, tokens: Sequence[str]) -> float:
        """log2 P of a token sequence scored as one line (tokens joined by word boundaries)."""
        return self.logprob(" ".join(t for t in tokens if t))

    # ---------- persistence ----------
    def to_dict(self) -> dict:
        self._check()
        return {"type": "CharNgramLM", "version": _FORMAT_VERSION, "order": self.order,
                "min_char_count": self.min_char_count, "alphabet": "".join(self.alphabet),
                "counts": self._top}

    @classmethod
    def from_dict(cls, d: dict) -> "CharNgramLM":
        if d.get("type") != "CharNgramLM":
            raise ValueError("not a CharNgramLM file")
        m = cls(order=int(d["order"]), min_char_count=int(d["min_char_count"]))
        m.alphabet = tuple(d["alphabet"])
        m._alpha_set = frozenset(m.alphabet)
        m._top = {k: int(v) for k, v in d["counts"].items()}
        m._core = _MKN(m.order, m._top)
        return m

    def save(self, path: str | Path) -> None:
        _dump(Path(path), self.to_dict())

    @classmethod
    def load(cls, path: str | Path) -> "CharNgramLM":
        return cls.from_dict(_load(Path(path)))


class WordNgramLM:
    """Word n-gram LM (interpolated modified KN) with an open vocabulary and a
    character-model spelling back-off. Scores in bits."""

    BOS_ID = 0
    EOS_ID = 1
    _NEW_ID = -1  # any word outside the training vocabulary

    def __init__(self, order: int = 2, spell_order: int = 4):
        if order < 1:
            raise ValueError("order must be >= 1")
        self.order = order
        self.spell_order = spell_order
        self.vocab: tuple[str, ...] = ()
        self._ids: dict[str, int] = {}
        self._top: dict[tuple, int] = {}
        self._core: _MKN | None = None
        self.spell: CharNgramLM | None = None
        self._q = 0.0
        self._spell_cache: dict[str, float] = {}

    @property
    def alphabet(self) -> tuple[str, ...]:
        return self.spell.alphabet if self.spell is not None else ()

    def _ids_for(self, toks: Sequence[str]) -> tuple:
        g = self._ids.get
        return tuple(g(t, self._NEW_ID) for t in toks)

    def fit(self, lines: Iterable[str]) -> "WordNgramLM":
        lines = [_tokens(ln) for ln in lines]
        lines = [t for t in lines if t]
        types = sorted({w for t in lines for w in t})
        self.vocab = tuple(types)
        self._ids = {w: i + 2 for i, w in enumerate(types)}
        self.spell = CharNgramLM(order=self.spell_order).fit(types)
        self._q = 1.0 / (len(types) + 1)
        n = self.order
        top: Counter = Counter()
        for t in lines:
            s = (self.BOS_ID,) * (n - 1) + self._ids_for(t) + (self.EOS_ID,)
            top.update(s[i:i + n] for i in range(len(s) - n + 1))
        self._top = dict(top)
        self._core = _MKN(n, self._top)
        self._spell_cache = {}
        return self

    def _base(self, wid: int, word: str | None) -> float:
        if wid == self.EOS_ID:
            return self._q
        p = self._spell_cache.get(word)
        if p is None:
            p = 2.0 ** self.spell.logprob(word)
            if len(self._spell_cache) < 2_000_000:
                self._spell_cache[word] = p
        return (1.0 - self._q) * p

    def prob(self, history: Sequence[str], word: str | None) -> float:
        """P(word | history); ``word=None`` means end of line."""
        if self._core is None:
            raise RuntimeError("model is not fitted")
        h = (self.BOS_ID,) * (self.order - 1) + self._ids_for(history)
        if word is None:
            return self._core.prob(h, (self.EOS_ID,), self._q)
        wid = self._ids.get(word, self._NEW_ID)
        return self._core.prob(h, (wid,), self._base(wid, word))

    def backoff_weight(self, history: Sequence[str]) -> float:
        """Total weight Gamma(h) given to the base distribution P0 in context ``history``."""
        h = (self.BOS_ID,) * (self.order - 1) + self._ids_for(history)
        return self._core.prob(h, (self._NEW_ID,), 1.0)

    def _line_bits(self, toks: Sequence[str]) -> tuple[float, int]:
        core = self._core
        n1 = self.order - 1
        ids = (self.BOS_ID,) * n1 + self._ids_for(toks) + (self.EOS_ID,)
        words = [None] * n1 + list(toks) + [None]
        lp = 0.0
        for i in range(n1, len(ids)):
            w = ids[i]
            base = self._base(w, words[i])
            lp += math.log2(core.prob(ids[i - n1:i], (w,), base))
        return lp, len(ids) - n1

    def logprob(self, line: str) -> float:
        """log2 P(line) including end-of-line. Empty line -> 0.0."""
        if self._core is None:
            raise RuntimeError("model is not fitted")
        toks = _tokens(line)
        return self._line_bits(toks)[0] if toks else 0.0

    def score_tokens(self, tokens: Sequence[str]) -> float:
        """log2 P of a token sequence scored as one line."""
        return self.logprob(" ".join(t for t in tokens if t))

    def bits_per_token(self, lines: Iterable[str]) -> tuple[float, int]:
        """(bits per predicted token incl. EOL, number of predicted tokens)."""
        tot, n = 0.0, 0
        for ln in lines:
            toks = _tokens(ln)
            if not toks:
                continue
            lp, k = self._line_bits(toks)
            tot += lp
            n += k
        if n == 0:
            raise ValueError("no tokens to score")
        return -tot / n, n

    def perplexity(self, lines: Iterable[str]) -> float:
        return 2.0 ** self.bits_per_token(lines)[0]

    def to_dict(self) -> dict:
        if self._core is None:
            raise RuntimeError("model is not fitted")
        return {"type": "WordNgramLM", "version": _FORMAT_VERSION, "order": self.order,
                "spell_order": self.spell_order, "vocab": list(self.vocab),
                "counts": [[list(k), v] for k, v in sorted(self._top.items())],
                "spell": self.spell.to_dict()}

    @classmethod
    def from_dict(cls, d: dict) -> "WordNgramLM":
        if d.get("type") != "WordNgramLM":
            raise ValueError("not a WordNgramLM file")
        m = cls(order=int(d["order"]), spell_order=int(d["spell_order"]))
        m.vocab = tuple(d["vocab"])
        m._ids = {w: i + 2 for i, w in enumerate(m.vocab)}
        m._q = 1.0 / (len(m.vocab) + 1)
        m._top = {tuple(k): int(v) for k, v in d["counts"]}
        m._core = _MKN(m.order, m._top)
        m.spell = CharNgramLM.from_dict(d["spell"])
        return m

    def save(self, path: str | Path) -> None:
        _dump(Path(path), self.to_dict())

    @classmethod
    def load(cls, path: str | Path) -> "WordNgramLM":
        return cls.from_dict(_load(Path(path)))
