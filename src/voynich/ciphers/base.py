"""Common contract for every cipher family.

Plaintext and ciphertext are ``list[list[str]]`` (lines of tokens). Plaintext tokens are words written in a
plaintext alphabet of single characters; ciphertext tokens are concatenations of glyph strings drawn from a
caller-supplied glyph inventory.

Every family is a singleton :class:`CipherFamily` registered in :data:`REGISTRY` and exposes::

    random_key(rng, **params) -> Key
    encode(lines, key, rng, *, units=None) -> lines
    decode(lines, key, *, units=None) -> lines          # deterministic, never raises on odd glyphs ("?")
    key_bits(key) -> float                               # description length of the key, formula in KEY_BITS_FORMULA
    n_free_params(**params) -> int                       # number of free categorical choices in a key
    DECODABLE, LOSSY, RECOVERABLE, SHAPING, KEY_BITS_FORMULA

``units`` (optional) gives one page/section label per line; only switching rules use it. It is observable
side information (which page a line is on), never key material.
"""

from __future__ import annotations

import json
import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Sequence

import numpy as np

Lines = list[list[str]]
UNKNOWN = "?"
SPACE = " "  # internal word-boundary symbol for families that encode word breaks as a plaintext symbol

DEFAULT_ALPHABET: tuple[str, ...] = tuple("abcdefghijklmnopqrstuvwxyz")
# Neutral default inventory (30 single-character glyphs). Callers normally pass their own.
DEFAULT_GLYPHS: tuple[str, ...] = tuple("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123")

REGISTRY: dict[str, "CipherFamily"] = {}


class CipherError(ValueError):
    """Raised for impossible parameter combinations or plaintext outside the alphabet."""


# ---------------------------------------------------------------------------------------------------------
# Key
# ---------------------------------------------------------------------------------------------------------
def canon(obj: Any) -> Any:
    """Convert to JSON-native types (dict keys -> str, tuples -> lists, numpy scalars -> python)."""

    def default(o: Any) -> Any:
        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, (set, frozenset)):
            return sorted(o)
        raise TypeError(f"not JSON-serialisable: {type(o)!r}")

    return json.loads(json.dumps(obj, sort_keys=True, default=default))


@dataclass(frozen=True)
class Key:
    """Frozen, JSON-serialisable key. ``params``: the shaping/hyper-parameters the key was drawn with;
    ``data``: the key material. Both are JSON-native (see :func:`canon`)."""

    family: str
    params: dict
    data: dict

    @classmethod
    def make(cls, family: str, params: dict, data: dict) -> "Key":
        return cls(family, canon(params), canon(data))

    def to_dict(self) -> dict:
        return {"family": self.family, "params": self.params, "data": self.data}

    @classmethod
    def from_dict(cls, d: dict) -> "Key":
        return cls.make(d["family"], d["params"], d["data"])

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=True)

    @classmethod
    def from_json(cls, s: str) -> "Key":
        return cls.from_dict(json.loads(s))

    def __hash__(self) -> int:
        return hash(self.to_json())


# ---------------------------------------------------------------------------------------------------------
# Glyph inventory
# ---------------------------------------------------------------------------------------------------------
class GlyphSet:
    """A glyph inventory with greedy longest-match parsing of ciphertext tokens into glyphs."""

    def __init__(self, glyphs: Sequence[str]):
        glyphs = list(glyphs)
        if not glyphs:
            raise CipherError("empty glyph inventory")
        if len(set(glyphs)) != len(glyphs):
            raise CipherError("duplicate glyphs in inventory")
        for g in glyphs:
            if not isinstance(g, str) or not g or any(ch.isspace() for ch in g):
                raise CipherError(f"bad glyph {g!r}: glyphs are non-empty strings without whitespace")
        self.glyphs = glyphs
        self._set = frozenset(glyphs)
        self.maxlen = max(len(g) for g in glyphs)
        if self.maxlen > 1:
            self._check_greedy()

    def __len__(self) -> int:
        return len(self.glyphs)

    def __contains__(self, g: str) -> bool:
        return g in self._set

    def parse(self, token: str, strict: bool = False) -> list[str]:
        out: list[str] = []
        i, n = 0, len(token)
        while i < n:
            for L in range(min(self.maxlen, n - i), 0, -1):
                if token[i : i + L] in self._set:
                    out.append(token[i : i + L])
                    i += L
                    break
            else:
                if strict:
                    raise CipherError(f"token {token!r} not parseable into glyphs")
                out.append(token[i])  # foreign character kept as a pseudo-glyph; decoders map it to "?"
                i += 1
        return out

    def _check_greedy(self) -> None:
        G = self.glyphs
        for a in G:
            for b in G:
                if self.parse(a + b) != [a, b]:
                    raise CipherError(f"glyph inventory not greedy-parseable: {a!r}+{b!r}")
        if len(G) <= 40:
            for a in G:
                for b in G:
                    for c in G:
                        if self.parse(a + b + c) != [a, b, c]:
                            raise CipherError(f"glyph inventory not greedy-parseable: {a!r}+{b!r}+{c!r}")


@lru_cache(maxsize=256)
def _glyphset_cached(glyphs: tuple[str, ...]) -> GlyphSet:
    return GlyphSet(glyphs)


def glyphset(glyphs: Sequence[str]) -> GlyphSet:
    return _glyphset_cached(tuple(glyphs))


# ---------------------------------------------------------------------------------------------------------
# Codes
# ---------------------------------------------------------------------------------------------------------
def len_dist(probs: dict) -> tuple[list[int], np.ndarray]:
    """``{"1": 0.3, "2": 0.7}`` (keys may be str after canonicalisation) -> sorted lengths, normalised probs."""
    items = sorted((int(k), float(v)) for k, v in probs.items())
    lens = [k for k, _ in items]
    if not lens or min(lens) < 1:
        raise CipherError(f"bad length distribution {probs!r}")
    p = np.array([v for _, v in items], dtype=float)
    if p.sum() <= 0:
        raise CipherError(f"bad length distribution {probs!r}")
    return lens, p / p.sum()


def sample_lengths(rng: np.random.Generator, n: int, probs: dict) -> list[int]:
    lens, p = len_dist(probs)
    return [int(lens[i]) for i in rng.choice(len(lens), size=n, p=p)] if n else []


def kraft_repair(lengths: list[int], q: int) -> list[int]:
    """Lengthen the shortest codes (one at a time) until the Kraft inequality sum q^-l <= 1 holds.
    Deterministic; preserves the original order of the list."""
    if q < 2 and len(lengths) > 1:
        raise CipherError("need at least 2 glyphs for a prefix code with more than one word")
    L = list(lengths)
    while sum(q ** (-l) for l in L) > 1 + 1e-12:
        i = min(range(len(L)), key=lambda j: (L[j], j))
        L[i] += 1
    return L


def random_prefix_code(rng: np.random.Generator, lengths: list[int], alphabet: Sequence[str]) -> list[list[str]]:
    """Random prefix-free code with the given code lengths (in glyphs) over ``alphabet``.

    Construction: a canonical prefix code is built for the lengths (ties between equal lengths broken at
    random), then every internal node of the code tree gets an independent random permutation of its q
    child labels. Relabelling is a tree automorphism, so the result stays prefix-free; it is O(total length).
    Always succeeds when the Kraft inequality holds. Returns the codes in the order of ``lengths``."""
    q = len(alphabet)
    n = len(lengths)
    if n == 0:
        return []
    if q < 2 and n > 1:
        raise CipherError("need at least 2 glyphs for a prefix code with more than one word")
    if sum(q ** (-l) for l in lengths) > 1 + 1e-12:
        raise CipherError("Kraft inequality violated; call kraft_repair first")
    tie = rng.permutation(n)
    order = sorted(range(n), key=lambda i: (lengths[i], int(tie[i])))
    perms: dict[tuple[int, ...], np.ndarray] = {}
    codes: list[list[str] | None] = [None] * n
    code, prev = 0, lengths[order[0]]
    for i in order:
        l = lengths[i]
        code *= q ** (l - prev)
        prev = l
        v, digs = code, []
        for _ in range(l):
            digs.append(v % q)
            v //= q
        digs.reverse()
        code += 1
        out, prefix = [], ()
        for d in digs:
            if prefix not in perms:
                perms[prefix] = rng.permutation(q)
            out.append(alphabet[int(perms[prefix][d])])
            prefix = prefix + (d,)
        codes[i] = out
    return codes  # type: ignore[return-value]


def random_distinct_codes(
    rng: np.random.Generator,
    lengths: list[int],
    first: Sequence[str],
    rest: Sequence[str],
    taken: set | None = None,
    max_tries: int = 200,
) -> list[list[str]]:
    """Distinct (not necessarily prefix-free) glyph strings: first glyph from ``first``, others from ``rest``.
    Used for whole-token code groups. If ``max_tries`` draws at the requested length all collide (that length
    is (nearly) exhausted), the length is increased by one and drawing continues."""
    taken = set() if taken is None else set(taken)
    out = []
    for l in lengths:
        while True:
            for _ in range(max_tries):
                c = [first[int(rng.integers(len(first)))]] + [rest[int(rng.integers(len(rest)))] for _ in range(l - 1)]
                t = tuple(c)
                if t not in taken:
                    taken.add(t)
                    out.append(c)
                    break
            else:
                l += 1
                if l > 64:
                    raise CipherError("cannot draw distinct code groups; enlarge the glyph inventory")
                continue
            break
    return out


def distinct_units(rng: np.random.Generator, n: int, glyphs: Sequence[str], unit_len: int) -> list[list[str]]:
    """``n`` distinct fixed-length glyph strings drawn uniformly without replacement from glyphs^unit_len."""
    q = len(glyphs)
    space = q**unit_len
    if n > space:
        raise CipherError(f"need {n} distinct units but only {space} = {q}^{unit_len} exist")
    idx = rng.choice(space, size=n, replace=False) if space <= 10**7 else _sample_big(rng, space, n)
    out = []
    for v in idx:
        v = int(v)
        digs = []
        for _ in range(unit_len):
            digs.append(glyphs[v % q])
            v //= q
        out.append(digs[::-1])
    return out


def _sample_big(rng: np.random.Generator, space: int, n: int) -> list[int]:
    seen: dict[int, None] = {}
    while len(seen) < n:
        seen[int(rng.integers(space))] = None
    return list(seen)


class PrefixParser:
    """Parse a glyph sequence with a prefix-free code table ``{tuple(glyphs): symbol}``."""

    def __init__(self, table: dict[tuple[str, ...], Any]):
        self.table = table
        self.prefixes = {c[:i] for c in table for i in range(1, len(c))}

    def parse_one(self, glyphs: Sequence[str], i: int) -> tuple[Any, int]:
        """Parse one code starting at ``i``. Returns (symbol or None, next index); on failure skips one glyph."""
        n = len(glyphs)
        j = i + 1
        while j <= n:
            seg = tuple(glyphs[i:j])
            if seg in self.table:
                return self.table[seg], j
            if seg in self.prefixes:
                j += 1
                continue
            break
        return None, i + 1

    def parse(self, glyphs: Sequence[str]) -> list[Any]:
        out, i = [], 0
        while i < len(glyphs):
            sym, i = self.parse_one(glyphs, i)
            out.append(sym)
        return out


# ---------------------------------------------------------------------------------------------------------
# Description-length helpers
# ---------------------------------------------------------------------------------------------------------
LN2 = math.log(2.0)


def log2_factorial(n: int) -> float:
    return math.lgamma(n + 1) / LN2


def log2_falling(n: int, k: int) -> float:
    """log2 of n!/(n-k)! (number of injective maps from k items into n)."""
    if k > n:
        raise CipherError(f"cannot place {k} items into {n}")
    return (math.lgamma(n + 1) - math.lgamma(n - k + 1)) / LN2


def log2_comb(n: int, k: int) -> float:
    return (math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)) / LN2


def code_table_bits(codes: Sequence[Sequence[str]], q: int, max_len: int | None = None) -> float:
    """Bits to write down a list of glyph codes: per code log2(max_len) for its length plus len*log2(q)."""
    if not codes:
        return 0.0
    m = max_len if max_len is not None else max(len(c) for c in codes)
    return float(sum(math.log2(max(m, 1)) + len(c) * math.log2(q) for c in codes))


# ---------------------------------------------------------------------------------------------------------
# Plaintext helpers
# ---------------------------------------------------------------------------------------------------------
def check_plain(lines: Lines, alphabet: Sequence[str]) -> None:
    ok = set(alphabet)
    for li, line in enumerate(lines):
        for w in line:
            if not w:
                raise CipherError(f"empty token in plaintext line {li}")
            for ch in w:
                if ch not in ok:
                    raise CipherError(f"plaintext character {ch!r} (line {li}) not in plain_alphabet")


def freqs_for(alphabet: Sequence[str], letter_freqs: dict | None) -> np.ndarray:
    """Letter frequencies aligned with ``alphabet``; default = built-in Latin counts (uniform for unknowns)."""
    if letter_freqs is None:
        from .synth import latin_letter_freqs

        letter_freqs = latin_letter_freqs()
    f = np.array([float(letter_freqs.get(a, 0.0)) for a in alphabet], dtype=float)
    floor = (f[f > 0].min() if (f > 0).any() else 1.0) * 0.5
    f = np.where(f > 0, f, floor)
    return f / f.sum()


def apportion(total: int, weights: np.ndarray, minimum: int = 1) -> list[int]:
    """Largest-remainder apportionment of ``total`` items with at least ``minimum`` per category."""
    k = len(weights)
    if total < minimum * k:
        raise CipherError(f"cannot give {minimum} each to {k} categories with total {total}")
    rest = total - minimum * k
    raw = weights / weights.sum() * rest
    base = np.floor(raw).astype(int)
    rem = rest - int(base.sum())
    order = sorted(range(k), key=lambda i: (-(raw[i] - base[i]), i))
    for i in order[:rem]:
        base[i] += 1
    return [int(b) + minimum for b in base]


def join(glyphs: Sequence[str]) -> str:
    return "".join(glyphs)


# ---------------------------------------------------------------------------------------------------------
# Miscopy (scribal noise) channel
# ---------------------------------------------------------------------------------------------------------
def miscopy(
    lines: Lines,
    rate: float,
    rng: np.random.Generator,
    glyphs: Sequence[str] | None = None,
    p_sub: float = 1 / 3,
    p_del: float = 1 / 3,
    p_ins: float = 1 / 3,
) -> Lines:
    """With probability ``rate`` per token apply exactly one glyph edit inside the token: substitution by a
    different glyph, deletion of one glyph (1-glyph tokens get a substitution instead), or insertion of a
    random glyph. Token count and line structure are unchanged. ``glyphs`` defaults to the sorted set of
    characters occurring in ``lines``."""
    if glyphs is None:
        glyphs = sorted({ch for line in lines for t in line for ch in t})
    gs = glyphset(glyphs)
    G = list(glyphs)
    p = np.array([p_sub, p_del, p_ins], dtype=float)
    p = p / p.sum()
    out: Lines = []
    for line in lines:
        new = []
        for tok in line:
            if rng.random() >= rate:
                new.append(tok)
                continue
            gl = gs.parse(tok)
            op = int(rng.choice(3, p=p))
            if op == 1 and len(gl) < 2:
                op = 0
            if op == 0 and len(G) > 1:
                i = int(rng.integers(len(gl)))
                choices = [g for g in G if g != gl[i]]
                gl[i] = choices[int(rng.integers(len(choices)))]
            elif op == 1:
                del gl[int(rng.integers(len(gl)))]
            else:
                gl.insert(int(rng.integers(len(gl) + 1)), G[int(rng.integers(len(G)))])
            new.append(join(gl))
        out.append(new)
    return out


# ---------------------------------------------------------------------------------------------------------
# Family base class
# ---------------------------------------------------------------------------------------------------------
class CipherFamily(ABC):
    name: str = ""
    DECODABLE: bool = True
    LOSSY: bool = False
    RECOVERABLE: str = "everything: decode(encode(x)) == x"
    KEY_BITS_FORMULA: str = ""
    N_FREE_PARAMS_FORMULA: str = ""
    SHAPING: tuple[str, ...] = ()
    DEFAULTS: dict = {}

    # -- parameters -------------------------------------------------------------------------------------
    def params(self, **params: Any) -> dict:
        unknown = sorted(set(params) - set(self.DEFAULTS))
        if unknown:
            raise CipherError(f"{self.name}: unknown parameters {unknown}; known: {sorted(self.DEFAULTS)}")
        merged = {**self.DEFAULTS, **{k: v for k, v in params.items()}}
        return canon(merged)

    def random_key(self, rng: np.random.Generator, **params: Any) -> Key:
        p = self.params(**params)
        return Key.make(self.name, p, self._make_key(rng, p))

    def decodable(self, key: Key) -> bool:
        """Per-key decodability (some families are decodable only for some parameter settings)."""
        return self.DECODABLE

    def lossy(self, key: Key) -> bool:
        """Per-key lossiness."""
        return self.LOSSY

    def recoverable(self, lines: Lines, key: Key) -> Lines:
        """What ``decode(encode(lines))`` returns for this key (noise-free). Identity for exact families;
        lossy families override it (e.g. vowels dropped, letters sorted, OOV words -> '?')."""
        return [list(l) for l in lines]

    def glyphs(self, key: Key) -> list[str]:
        """The output glyph inventory of this key."""
        return list(key.params["glyphs"])

    def _check(self, key: Key) -> None:
        if key.family != self.name:
            raise CipherError(f"key of family {key.family!r} given to {self.name!r}")

    @abstractmethod
    def _make_key(self, rng: np.random.Generator, p: dict) -> dict: ...

    @abstractmethod
    def encode(self, lines: Lines, key: Key, rng: np.random.Generator, *, units: Sequence | None = None) -> Lines: ...

    @abstractmethod
    def decode(self, lines: Lines, key: Key, *, units: Sequence | None = None) -> Lines: ...

    @abstractmethod
    def key_bits(self, key: Key) -> float: ...

    @abstractmethod
    def n_free_params(self, **params: Any) -> int: ...


def register(cls: type[CipherFamily]) -> type[CipherFamily]:
    inst = cls()
    if inst.name in REGISTRY:
        raise RuntimeError(f"duplicate family {inst.name}")
    REGISTRY[inst.name] = inst
    return cls


def get_family(name: str) -> CipherFamily:
    try:
        return REGISTRY[name]
    except KeyError:
        raise CipherError(f"unknown cipher family {name!r}; known: {sorted(REGISTRY)}") from None


def family_of(key: Key) -> CipherFamily:
    return get_family(key.family)
