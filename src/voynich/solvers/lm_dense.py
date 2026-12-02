"""Dense character n-gram tensors for the substitution solvers.

A ``DenseLM`` holds ``log2 P(c_n | c_1..c_{n-1})`` as one float32 array of shape
``S**n`` (flattened, C order) over a closed symbol set:

    index 0..K-1   letters (sorted)
    index K        word space (spaced variant only)
    index S-1      line boundary ``#`` (start-of-line padding and the predicted end of line)

Smoothing: interpolated Kneser-Ney with one absolute discount per order
(D = n1 / (n1 + 2 n2)), continuation counts for lower orders, uniform base.
The boundary symbol is predicted only as end-of-line; it is in the base
distribution like any other symbol (the leak is small and identical for all keys).

Split: every ``norm.txt`` is split by line with ``numpy.random.default_rng(408)``;
a line is held out when its uniform draw is < 0.10. Held-out lines are never trained on.
Files: ``data/processed/lm_dense/<lang>.<variant>.o<n>.npz`` (variant = spaced | nospace).
"""

from __future__ import annotations

import hashlib
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np

__all__ = ["DenseLM", "split_lines", "read_corpus", "build_dense", "load_dense",
           "build_all", "dense_path", "SPLIT_SEED", "HELDOUT_FRAC", "BOUNDARY"]

SPLIT_SEED = 408
HELDOUT_FRAC = 0.10
BOUNDARY = "#"
MIN_CHAR_COUNT = 20

_REPO = Path(__file__).resolve().parents[3]
CORPORA = _REPO / "data" / "corpora"
OUT_DIR = _REPO / "data" / "processed" / "lm_dense"


@dataclass
class DenseLM:
    order: int
    alphabet: str            # letters only (no space, no boundary)
    spaced: bool
    logp: np.ndarray         # float32, flat, length S**order
    unigram: np.ndarray      # float64, length S: training share of each symbol (boundary = EOL share)
    meta: dict

    @property
    def K(self) -> int:
        return len(self.alphabet)

    @property
    def S(self) -> int:
        return self.K + (1 if self.spaced else 0) + 1

    @property
    def space_idx(self) -> int:
        return self.K if self.spaced else -1

    @property
    def bnd_idx(self) -> int:
        return self.S - 1

    def symbol(self, i: int) -> str:
        if i < self.K:
            return self.alphabet[i]
        if self.spaced and i == self.K:
            return " "
        return BOUNDARY

    def encode_line(self, text: str) -> np.ndarray:
        """Symbol ids of one decoded line, characters outside the closed set dropped,
        with ``order-1`` boundary pads in front and one boundary (EOL) at the end."""
        idx = {c: i for i, c in enumerate(self.alphabet)}
        if self.spaced:
            idx[" "] = self.K
        body = [idx[c] for c in text if c in idx]
        b = self.bnd_idx
        return np.array([b] * (self.order - 1) + body + [b], dtype=np.int32)

    def bits_per_symbol(self, lines: Iterable[str]) -> float:
        tot, n = 0.0, 0
        for ln in lines:
            s = self.encode_line(ln)
            if len(s) <= self.order:  # empty line: skip (EOL alone is not informative)
                continue
            lp, k = _seq_bits(s, self.logp, self.S, self.order)
            tot += lp
            n += k
        if n == 0:
            return float("nan")
        return -tot / n

    def save(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, logp=self.logp, unigram=self.unigram,
                            order=np.int64(self.order), alphabet=np.array(self.alphabet),
                            spaced=np.bool_(self.spaced), meta=np.array(_json(self.meta)))


def _json(d: dict) -> str:
    import json
    return json.dumps(d, sort_keys=True)


def _seq_bits(s: np.ndarray, logp: np.ndarray, S: int, n: int) -> tuple[float, int]:
    w = np.lib.stride_tricks.sliding_window_view(s.astype(np.int64), n)
    code = np.zeros(len(w), dtype=np.int64)
    for j in range(n):
        code = code * S + w[:, j]
    return float(logp[code].astype(np.float64).sum()), len(w)


def load_dense(path_or_lang: str | Path, variant: str | None = None, order: int = 4) -> DenseLM:
    """``load_dense(path)`` or ``load_dense("latin", "spaced", 4)``."""
    import json
    if variant is not None:
        path = dense_path(str(path_or_lang), variant, order)
    else:
        path = Path(path_or_lang)
    z = np.load(path, allow_pickle=False)
    return DenseLM(order=int(z["order"]), alphabet=str(z["alphabet"]), spaced=bool(z["spaced"]),
                   logp=z["logp"].astype(np.float32), unigram=z["unigram"].astype(np.float64),
                   meta=json.loads(str(z["meta"])))


def dense_path(lang: str, variant: str, order: int) -> Path:
    return OUT_DIR / f"{lang}.{variant}.o{order}.npz"


def read_corpus(lang: str, fname: str = "norm.txt") -> tuple[list[str], str]:
    """Non-empty, whitespace-normalised lines of a corpus and the file's SHA-256."""
    p = CORPORA / lang / fname
    raw = p.read_bytes()
    text = raw.decode("utf-8")
    lines = [" ".join(ln.split()) for ln in text.splitlines()]
    return [ln for ln in lines if ln], hashlib.sha256(raw).hexdigest()


def split_lines(lines: Sequence[str], seed: int = SPLIT_SEED,
                frac: float = HELDOUT_FRAC) -> tuple[list[str], list[str]]:
    """Deterministic (train, heldout) line split; order inside each part is preserved."""
    u = np.random.default_rng(seed).random(len(lines))
    train = [ln for ln, x in zip(lines, u) if x >= frac]
    held = [ln for ln, x in zip(lines, u) if x < frac]
    return train, held


def closed_alphabet(lines: Iterable[str], min_count: int = MIN_CHAR_COUNT) -> str:
    cc: Counter = Counter()
    for ln in lines:
        cc.update(ln)
    return "".join(sorted(c for c, k in cc.items()
                          if k >= min_count and not c.isspace() and c != BOUNDARY and c.isprintable()))


def _kn_discount(counts: np.ndarray) -> float:
    n1 = int((counts == 1).sum())
    n2 = int((counts == 2).sum())
    if n1 == 0:
        return 0.5
    return float(min(max(n1 / (n1 + 2 * n2), 0.05), 0.95))


def build_dense(lines: Sequence[str], alphabet: str, order: int, spaced: bool,
                meta: dict | None = None) -> DenseLM:
    """Interpolated Kneser-Ney dense tensor trained on ``lines``."""
    K = len(alphabet)
    S = K + (1 if spaced else 0) + 1
    b = S - 1
    idx = {c: i for i, c in enumerate(alphabet)}
    if spaced:
        idx[" "] = K
    uni = np.zeros(S, dtype=np.float64)
    codes = []
    for ln in lines:
        if not spaced:
            ln = ln.replace(" ", "")
        body = [idx[c] for c in ln if c in idx]
        if not body:
            continue
        s = np.array([b] * (order - 1) + body + [b], dtype=np.int64)
        uni += np.bincount(s[order - 1:], minlength=S)
        w = np.lib.stride_tricks.sliding_window_view(s, order)
        code = np.zeros(len(w), dtype=np.int64)
        for j in range(order):
            code = code * S + w[:, j]
        codes.append(code)
    top = np.bincount(np.concatenate(codes) if codes else np.zeros(0, np.int64),
                      minlength=S ** order).astype(np.float64)
    # counts per order: top for the highest order, continuation counts below
    levels: dict[int, np.ndarray] = {order: top.reshape((S,) * order)}
    for k in range(order - 1, 0, -1):
        levels[k] = (levels[k + 1] > 0).sum(axis=0).astype(np.float64)
    p = np.full(S, 1.0 / S)  # order-0 base
    for k in range(1, order + 1):
        c = levels[k]                                    # shape S^k: (h..., w)
        d = _kn_discount(c[c > 0])
        tot = c.sum(axis=-1, keepdims=True)              # c(h .)
        nz = (c > 0).sum(axis=-1, keepdims=True)         # N1+(h .)
        lower = np.broadcast_to(p, c.shape) if k > 1 else np.broadcast_to(p, c.shape)
        with np.errstate(invalid="ignore", divide="ignore"):
            pk = (np.maximum(c - d, 0.0) + d * nz * lower) / tot
        pk = np.where(tot > 0, pk, lower)
        p = pk
    logp = np.log2(p).astype(np.float32).ravel()
    m = dict(meta or {})
    m.update({"order": order, "S": S, "smoothing": "interpolated KN, one discount per order"})
    return DenseLM(order=order, alphabet=alphabet, spaced=spaced, logp=logp,
                   unigram=uni / max(uni.sum(), 1.0), meta=m)


def build_all(langs: Sequence[str] | None = None, orders: Sequence[int] = (3, 4),
              force: bool = False, verbose: bool = True) -> list[Path]:
    """Spaced and unspaced tensors for every corpus with a norm.txt. Re-runnable:
    an existing file whose recorded corpus SHA-256 matches is kept unless ``force``."""
    out: list[Path] = []
    if langs is None:
        langs = sorted(p.parent.name for p in CORPORA.glob("*/norm.txt"))
    for lang in langs:
        lines, sha = read_corpus(lang)
        train, held = split_lines(lines)
        alpha = closed_alphabet(train)
        for variant in ("spaced", "nospace"):
            for n in orders:
                path = dense_path(lang, variant, n)
                if path.exists() and not force:
                    try:
                        if load_dense(path).meta.get("corpus_sha256") == sha:
                            out.append(path)
                            continue
                    except Exception:
                        pass
                t0 = time.time()
                meta = {"lang": lang, "variant": variant, "corpus": f"data/corpora/{lang}/norm.txt",
                        "corpus_sha256": sha, "split_seed": SPLIT_SEED, "heldout_frac": HELDOUT_FRAC,
                        "n_train_lines": len(train), "n_heldout_lines": len(held)}
                lm = build_dense(train, alpha, n, variant == "spaced", meta)
                lm.meta["heldout_bits_per_symbol"] = lm.bits_per_symbol(
                    held if variant == "spaced" else [h.replace(" ", "") for h in held])
                lm.save(path)
                out.append(path)
                if verbose:
                    print(f"{path.name}: S={lm.S} heldout={lm.meta['heldout_bits_per_symbol']:.3f} "
                          f"bits/sym ({time.time() - t0:.1f}s)")
    return out


if __name__ == "__main__":
    build_all()
