"""Unit schemes: deterministic rewrites of the glyph stream into candidate units of writing.

A :class:`UnitScheme` is a frozen, JSON-serialisable config. ``fit(scheme, pages)`` learns the
data-dependent part (BPE merges, slot classes, MDL lexicon) on the pages given (fit split only);
``apply(scheme, state, pages)`` returns one :class:`UnitLine` per locus in scope. ``apply`` is a
pure function of (scheme, state, pages).

Pipeline, per locus (line):

1. tokens -> glyphs under ``view`` (``voynich.glyphs.to_glyphs``);
2. glyph-level nulls (``line_initial`` / ``para_initial``); a token left empty is removed;
   ``line_edges`` removes the first and the last token of every line before anything else (a line
   with fewer than 3 tokens becomes empty and is dropped: no UnitLine is produced for it);
3. ``order=reverse_tokens`` reverses the glyphs inside every token;
4. the spaces rule joins tokens into *words* (maximal glyph runs between space units):
   ``unit`` -> "_" between every pair of tokens; ``mark`` -> "_" for "." and "-", "~" for ",";
   ``drop_uncertain`` -> "," joins the tokens, "." and "-" give "_"; ``drop`` -> the whole line is
   one word. Drawing breaks "-" always count as a certain space;
5. grouping inside words (``none`` / ``bpe:k`` / ``mdl:n``); ``slots`` parses each original
   token separately (the chunk grammar is token-level) and the words are then formed from the
   token chunks, so slot units never cross a token boundary;
6. unit-set nulls (``units:a+b+c``) delete those unit strings;
7. ``order=reverse_lines`` reverses the unit order of the line;
8. rare-unit pooling (``min_count`` > 0): ``fit`` counts the units of steps 1-7 on the training pages;
   ``apply`` maps every unit with fewer than ``min_count`` training occurrences (including units
   unseen in training) to the single unit ``OTHER`` = "<OTHER>". ``min_count=0`` (default) is off and
   leaves scheme_id, to_dict and the output of every existing scheme unchanged.

Unit strings are the concatenation of the glyph strings they cover, so with ``nulls=none`` and
``order=as_written`` the units of a word concatenate back to its glyphs.

Slot grammar (``slots``): every token is read as composite groups (in the atomic view the
composite collapse is applied to the atoms to find bench groups such as ``ch``). A *cycle* is
``PREFIX* CORE* VOWEL* FINAL*`` where CORE is fixed a priori as the gallows and benches
(k t p f, cth ckh cph cfh, ch sh) and the other three classes are learned from the fit data by
positional shares (thresholds ``SLOT_*`` below, fixed before looking at results). A token is
parsed by the longest cycle that matches from its start; any remainder is parsed again by new
cycles; a group that can start no cycle becomes a unit of its own. A token parsed by exactly one
cycle is a *clean parse*. Each non-empty slot of a cycle is one unit.

MDL (``mdl:n``): unigram segmentation into a lexicon of glyph strings. All single glyphs are
always in the lexicon; ``n`` caps the number of multi-glyph entries. The lexicon is pruned by
minimising description length = corpus code length (-log2 p per unit) + lexicon code length
((len+1) * log2(A+1) bits per multi-glyph entry, A = glyph alphabet size).
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Any, Iterable, Sequence

from voynich.glyphs import COMPOSITE_RULES, to_glyphs
from voynich.types import Page

__all__ = [
    "UnitScheme", "UnitLine", "fit", "apply", "to_ints", "named_schemes", "SPACE", "SPACE_UNCERTAIN",
    "NULL_RULES", "slot_report", "locus_kind", "OTHER",
]

SPACE = "_"
SPACE_UNCERTAIN = "~"
SPACE_UNITS = frozenset({SPACE, SPACE_UNCERTAIN})
OTHER = "<OTHER>"

VIEWS = ("atomic", "composite")
SPACES = ("unit", "drop", "drop_uncertain", "mark")
ORDERS = ("as_written", "reverse_tokens", "reverse_lines")
NULL_RULES = ("none", "line_initial", "para_initial", "line_edges", "units:")  # "units:a+b+c"

# slot thresholds (fixed a priori; see module docstring)
SLOT_MIN_COUNT = 30
SLOT_PREFIX_SHARE = 0.20    # share of a group's occurrences that are token-initial
SLOT_FINAL_SHARE = 0.30     # ... token-final
SLOT_VOWEL_SHARE = 0.30     # ... token-medial
CORE_GROUPS = frozenset({"k", "t", "p", "f", "cth", "ckh", "cph", "cfh", "ch", "sh",
                         "K", "T", "P", "F", "C", "S"})

MDL_MAX_LEN = 8
MDL_CANDIDATES = 2000
MDL_MAX_ITERS = 40


# ---------------------------------------------------------------------------------------------
# config


@dataclass(frozen=True)
class UnitScheme:
    view: str = "composite"
    grouping: str = "none"          # none | bpe:k | slots | mdl:n
    spaces: str = "unit"            # unit | drop | drop_uncertain | mark
    nulls: str = "none"             # none | line_initial | para_initial | units:a+b+c
    order: str = "as_written"       # as_written | reverse_tokens | reverse_lines
    scope: tuple[str, ...] = ()     # () = all; items: currier:A, section:H, kinds:paragraph
    min_count: int = 0              # rare-unit pooling threshold (0 = off), see step 8

    def __post_init__(self) -> None:
        object.__setattr__(self, "scope", tuple(sorted(set(self.scope))))
        if self.view not in VIEWS:
            raise ValueError(f"view {self.view!r}")
        g = self.grouping
        if not (g in ("none", "slots") or re.fullmatch(r"bpe:\d+", g) or re.fullmatch(r"mdl:\d+", g)):
            raise ValueError(f"grouping {g!r}")
        if self.spaces not in SPACES:
            raise ValueError(f"spaces {self.spaces!r}")
        if int(self.min_count) < 0:
            raise ValueError(f"min_count {self.min_count!r}")
        object.__setattr__(self, "min_count", int(self.min_count))
        if not (self.nulls in ("none", "line_initial", "para_initial", "line_edges") or self.nulls.startswith("units:")):
            raise ValueError(f"nulls {self.nulls!r}")
        if self.order not in ORDERS:
            raise ValueError(f"order {self.order!r}")
        for s in self.scope:
            k, _, v = s.partition(":")
            if k not in ("currier", "section", "kinds") or not v:
                raise ValueError(f"scope item {s!r}")

    # --- identity / serialisation
    @property
    def scheme_id(self) -> str:
        sc = "+".join(s.replace(":", "-") for s in self.scope) or "all"
        nl = self.nulls if not self.nulls.startswith("units:") else "units" + _short(self.nulls)
        sid = "__".join([self.view, self.grouping.replace(":", ""), self.spaces, nl, self.order, sc])
        return sid + (f"__min{self.min_count}" if self.min_count else "")

    def to_dict(self) -> dict:
        d = asdict(self)
        d["scope"] = list(self.scope)
        if not self.min_count:
            del d["min_count"]  # keeps the serialisation of pre-existing schemes unchanged
        return d

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True)

    @classmethod
    def from_dict(cls, d: dict) -> "UnitScheme":
        d = dict(d)
        d["scope"] = tuple(d.get("scope", ()))
        return cls(**d)

    @classmethod
    def from_json(cls, s: str) -> "UnitScheme":
        return cls.from_dict(json.loads(s))


def _short(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]


@dataclass(frozen=True)
class UnitLine:
    locus_id: str
    folio: str
    kind: str
    currier: str | None
    section: str
    units: tuple[str, ...]
    n_tokens: int = 0            # tokens of the locus after glyph-level nulls


def locus_kind(locus_type: str) -> str:
    return {"P": "paragraph", "L": "label", "C": "circular", "R": "radial"}.get(locus_type[:1], "other")


# ---------------------------------------------------------------------------------------------
# preprocessing shared by fit and apply


def _in_scope(scheme: UnitScheme, page: Page, kind: str) -> bool:
    by: dict[str, set[str]] = {}
    for s in scheme.scope:
        k, _, v = s.partition(":")
        by.setdefault(k, set()).add(v)
    if "currier" in by and (page.currier or "none") not in by["currier"]:
        return False
    if "section" in by and page.section not in by["section"]:
        return False
    if "kinds" in by and kind not in by["kinds"]:
        return False
    return True


def _prepared(scheme: UnitScheme, pages: Iterable[Page]):
    """Yield (page, locus, tokens: list[list[str]], seps: list[str]) after steps 1-3."""
    for p in pages:
        for l in p.loci:
            kind = locus_kind(l.locus_type)
            if not _in_scope(scheme, p, kind):
                continue
            raw_toks, raw_seps = list(l.tokens), list(l.seps)
            if scheme.nulls == "line_edges":
                if len(raw_toks) < 3:
                    continue
                raw_toks, raw_seps = raw_toks[1:-1], raw_seps[1:len(raw_toks) - 2]
            toks = [to_glyphs(t, scheme.view) for t in raw_toks]
            seps = ["." if s in ("-", "~") else s for s in raw_seps]
            seps = [s if s in (".", ",") else "." for s in seps]
            drop_first = scheme.nulls == "line_initial" or (
                scheme.nulls == "para_initial" and "<%>" in l.raw)
            if drop_first:
                for t in toks:
                    if t:
                        del t[0]
                        break
            # remove empty tokens with one adjacent separator
            nt, ns = [], []
            for i, t in enumerate(toks):
                if not t:
                    continue
                if nt:
                    ns.append(seps[i - 1] if i >= 1 else ".")
                nt.append(t)
            if scheme.order == "reverse_tokens":
                nt = [t[::-1] for t in nt]
            yield p, l, kind, nt, ns


def _joins(spaces: str, sep: str) -> str | None:
    """Space unit between two tokens, or None if the tokens are joined."""
    if spaces == "drop":
        return None
    if spaces == "unit":
        return SPACE
    if spaces == "drop_uncertain":
        return None if sep == "," else SPACE
    return SPACE_UNCERTAIN if sep == "," else SPACE  # mark


def _words(spaces: str, items: list[list[Any]], seps: list[str]) -> list[Any]:
    """Join per-token item lists into a line: list of words (lists) and space strings."""
    out: list[Any] = []
    cur: list[Any] = []
    for i, t in enumerate(items):
        if i:
            sp = _joins(spaces, seps[i - 1])
            if sp is not None:
                out.append(cur)
                out.append(sp)
                cur = []
        cur = cur + list(t)
    if items:
        out.append(cur)
    return out


def _fit_words(scheme: UnitScheme, pages: Iterable[Page]) -> Counter:
    c: Counter = Counter()
    for _p, _l, _k, toks, seps in _prepared(scheme, pages):
        for w in _words(scheme.spaces, toks, seps):
            if isinstance(w, list) and w:
                c[tuple(w)] += 1
    return c


# ---------------------------------------------------------------------------------------------
# BPE


def _bpe_learn(words: Counter, k: int) -> list[tuple[str, str]]:
    vocab = {w: list(w) for w in words}
    merges: list[tuple[str, str]] = []
    for _ in range(k):
        pc: Counter = Counter()
        for w, seq in vocab.items():
            n = words[w]
            for a, b in zip(seq, seq[1:]):
                pc[(a, b)] += n
        if not pc:
            break
        best = min(pc.items(), key=lambda kv: (-kv[1], kv[0]))
        if best[1] < 2:
            break
        a, b = best[0]
        merges.append((a, b))
        for w, seq in vocab.items():
            vocab[w] = _merge_pair(seq, a, b)
    return merges


def _merge_pair(seq: list[str], a: str, b: str) -> list[str]:
    out, i = [], 0
    while i < len(seq):
        if i + 1 < len(seq) and seq[i] == a and seq[i + 1] == b:
            out.append(a + b)
            i += 2
        else:
            out.append(seq[i])
            i += 1
    return out


def _bpe_apply(word: Sequence[str], merges: Sequence[Sequence[str]]) -> list[str]:
    seq = list(word)
    for a, b in merges:  # merges applied in learned order (identical to training)
        if len(seq) < 2:
            break
        seq = _merge_pair(seq, a, b)
    return seq


# ---------------------------------------------------------------------------------------------
# slots


def _composite_groups(atoms: Sequence[str]) -> list[str]:
    """Group atomic glyphs by the composite collapse; returns joined group strings."""
    out: list[str] = []
    i, n = 0, len(atoms)
    while i < n:
        for src, _dst in COMPOSITE_RULES:
            k = len(src)
            if i + k <= n and all(len(a) == 1 for a in atoms[i:i + k]) and "".join(atoms[i:i + k]) == src:
                out.append(src)
                i += k
                break
        else:
            out.append(atoms[i])
            i += 1
    return out


def _groups(glyphs: Sequence[str], view: str) -> list[str]:
    return _composite_groups(glyphs) if view == "atomic" else list(glyphs)


def _slots_learn(scheme: UnitScheme, pages: Iterable[Page]) -> dict:
    tot: Counter = Counter()
    ini: Counter = Counter()
    fin: Counter = Counter()
    for _p, _l, _k, toks, _s in _prepared(scheme, pages):
        for t in toks:
            g = _groups(t, scheme.view)
            if len(g) < 2:
                continue
            for j, x in enumerate(g):
                tot[x] += 1
                if j == 0:
                    ini[x] += 1
                elif j == len(g) - 1:
                    fin[x] += 1
    P, V, F = [], [], []
    for x in sorted(tot):
        n = tot[x]
        if n < SLOT_MIN_COUNT or x in CORE_GROUPS:
            continue
        if ini[x] / n >= SLOT_PREFIX_SHARE:
            P.append(x)
        if fin[x] / n >= SLOT_FINAL_SHARE:
            F.append(x)
        if (n - ini[x] - fin[x]) / n >= SLOT_VOWEL_SHARE:
            V.append(x)
    core = sorted(x for x in tot if x in CORE_GROUPS)
    return {"prefix": P, "core": core, "vowel": V, "final": F,
            "positional": {x: [tot[x], ini[x], fin[x]] for x in sorted(tot)}}


_SLOT_NAMES = ("prefix", "core", "vowel", "final")


def _slot_parse(groups: Sequence[str], st: dict) -> tuple[list[list[str]], int]:
    """Return (chunks, n_cycles). Chunks are lists of groups; a group that starts no cycle is
    its own chunk and counts as a cycle."""
    sets = [set(st[n]) for n in _SLOT_NAMES]
    chunks: list[list[str]] = []
    cycles = 0
    i, n = 0, len(groups)
    while i < n:
        best = _longest_cycle(groups, i, sets)
        cycles += 1
        if best is None:
            chunks.append([groups[i]])
            i += 1
            continue
        end, parts = best
        chunks.extend(pt for pt in parts if pt)
        i = end
    return chunks, cycles


def _longest_cycle(groups: Sequence[str], start: int, sets: list[set]):
    """Longest match of PREFIX* CORE* VOWEL* FINAL* from ``start``; ties broken by putting as
    many groups as possible in earlier slots (greedy, deterministic)."""
    n = len(groups)

    def rec(i: int, slot: int):
        # returns (end, parts) maximising end; parts for slots >= slot
        if slot == 4:
            return i, []
        best = None
        # longest run in this slot first
        j = i
        while j < n and groups[j] in sets[slot]:
            j += 1
        for e in range(j, i - 1, -1):
            r = rec(e, slot + 1)
            if best is None or r[0] > best[0]:
                best = (r[0], [list(groups[i:e])] + r[1])
            if best[0] == n:
                break
        return best

    end, parts = rec(start, 0)
    if end == start:
        return None
    return end, parts


def _slot_units(glyphs: Sequence[str], view: str, st: dict) -> list[str]:
    chunks, _ = _slot_parse(_groups(glyphs, view), st)
    return ["".join(c) for c in chunks]


# ---------------------------------------------------------------------------------------------
# MDL


def _viterbi(word: Sequence[str], cost: dict, single_cost: float, exclude=None) -> list[tuple[str, ...]]:
    n = len(word)
    best = [0.0] + [math.inf] * n
    back = [0] * (n + 1)
    for e in range(1, n + 1):
        for L in range(1, min(MDL_MAX_LEN, e) + 1):
            piece = tuple(word[e - L:e])
            c = cost.get(piece, single_cost if L == 1 else None)
            if piece == exclude and L > 1:
                c = None
            if c is None:
                continue
            v = best[e - L] + c
            if v < best[e] - 1e-12:
                best[e], back[e] = v, L
    out = []
    e = n
    while e > 0:
        L = back[e]
        out.append(tuple(word[e - L:e]))
        e -= L
    return out[::-1]


def _mdl_learn(words: Counter, cap: int) -> dict:
    alphabet = sorted({g for w in words for g in w})
    A = len(alphabet)
    gbits = math.log2(A + 1)
    cand: Counter = Counter()
    for w, n in words.items():
        for L in range(2, MDL_MAX_LEN + 1):
            for i in range(len(w) - L + 1):
                cand[w[i:i + L]] += n
    ranked = sorted(((s, c) for s, c in cand.items() if c >= 3), key=lambda sc: (-sc[1] * (len(sc[0]) - 1), sc[0]))
    lex = set(s for s, _ in ranked[:MDL_CANDIDATES])
    singles = {(g,) for g in alphabet}

    # EM-Viterbi with pruning
    counts: Counter = Counter({s: 1 for s in lex | singles})
    history = []
    for it in range(MDL_MAX_ITERS):
        total = sum(counts.values())
        cost = {s: -math.log2(c / total) for s, c in counts.items() if c > 0 and (len(s) == 1 or s in lex)}
        floor = -math.log2(0.5 / total)
        new: Counter = Counter()
        for w, n in words.items():
            for piece in _viterbi(w, cost, floor):
                new[piece] += n
        # gains of multi-glyph entries
        total = sum(new.values())
        cost2 = {s: -math.log2(c / total) for s, c in new.items()}
        gains = {}
        for s in lex:
            c = new.get(s, 0)
            if c == 0:
                gains[s] = -math.inf
                continue
            alt = sum(cost2.get(p, floor) for p in _viterbi(s, cost2, floor, exclude=s))
            gains[s] = c * (alt - cost2[s]) - (len(s) + 1) * gbits
        keep = [s for s in lex if gains[s] > 0]
        keep.sort(key=lambda s: (-gains[s], s))
        target = max(cap, int(len(keep) * 0.8)) if len(keep) > cap else len(keep)
        keep = keep[:target]
        dl = sum(n * cost2[p] for p, n in new.items()) + sum((len(s) + 1) * gbits for s in lex)
        history.append({"iter": it, "lexicon": len(lex), "dl_bits": round(dl, 1)})
        changed = set(keep) != lex
        lex = set(keep)
        counts = Counter({s: c for s, c in new.items() if len(s) == 1 or s in lex})
        for g in singles:
            counts.setdefault(g, 0)
        counts = Counter({s: c + 0.5 for s, c in counts.items()})
        if not changed and len(lex) <= cap:
            break
    total = sum(counts.values())
    final_cost = {s: -math.log2(c / total) for s, c in counts.items()}
    return {
        "lexicon": sorted(["\u0001".join(s) for s in lex]),
        "cost": {"\u0001".join(s): v for s, v in sorted(final_cost.items())},
        "floor": -math.log2(0.5 / total),
        "history": history,
    }


def _mdl_apply(word: Sequence[str], st: dict, _cache: dict | None = None) -> list[str]:
    cost = st["_cost_t"]
    return ["".join(p) for p in _viterbi(word, cost, st["floor"])]


# ---------------------------------------------------------------------------------------------
# public API


def fit(scheme: UnitScheme, pages: Sequence[Page]) -> dict:
    """Learn the data-dependent part of ``scheme`` on ``pages`` (scope applied). JSON-serialisable."""
    g = scheme.grouping
    state: dict = {"scheme": scheme.to_dict(), "scheme_id": scheme.scheme_id}
    if g.startswith("bpe:"):
        state["merges"] = [list(m) for m in _bpe_learn(_fit_words(scheme, pages), int(g[4:]))]
    elif g == "slots":
        state["slots"] = _slots_learn(scheme, pages)
    elif g.startswith("mdl:"):
        state["mdl"] = _mdl_learn(_fit_words(scheme, pages), int(g[4:]))
    if scheme.min_count:
        c = Counter(u for ul in _apply(scheme, state, pages, pool=False) for u in ul.units)
        state["kept_units"] = sorted(u for u, n in c.items() if n >= scheme.min_count)
        state["n_pooled_types"] = sum(1 for n in c.values() if n < scheme.min_count)
    return state


def apply(scheme: UnitScheme, state: dict, pages: Sequence[Page]) -> list[UnitLine]:
    """Rewrite ``pages`` as unit lines (one per locus in scope). Does not mutate ``state``."""
    if state.get("scheme_id") != scheme.scheme_id:
        raise ValueError("state was fitted for a different scheme")
    return _apply(scheme, state, pages, pool=True)


def _apply(scheme: UnitScheme, state: dict, pages: Sequence[Page], pool: bool) -> list[UnitLine]:
    g = scheme.grouping
    kept = set(state["kept_units"]) if (pool and scheme.min_count) else None
    cache: dict = {}
    if g.startswith("mdl:"):
        mdl = {"floor": state["mdl"]["floor"],
               "_cost_t": {tuple(k.split("\u0001")): v for k, v in state["mdl"]["cost"].items()}}
    drop = set(scheme.nulls[6:].split("+")) if scheme.nulls.startswith("units:") else set()
    out: list[UnitLine] = []
    for p, l, kind, toks, seps in _prepared(scheme, pages):
        if g == "slots":
            items = []
            for t in toks:
                key = tuple(t)
                if key not in cache:
                    cache[key] = _slot_units(t, scheme.view, state["slots"])
                items.append(cache[key])
            line = []
            for w in _words(scheme.spaces, items, seps):
                line.extend(w if isinstance(w, list) else [w])
        else:
            line = []
            for w in _words(scheme.spaces, toks, seps):
                if not isinstance(w, list):
                    line.append(w)
                    continue
                key = tuple(w)
                if key not in cache:
                    if g == "none":
                        cache[key] = list(w)
                    elif g.startswith("bpe:"):
                        cache[key] = _bpe_apply(w, state["merges"])
                    else:
                        cache[key] = _mdl_apply(w, mdl)
                line.extend(cache[key])
        if drop:
            line = [u for u in line if u not in drop]
        if scheme.order == "reverse_lines":
            line = line[::-1]
        if kept is not None:
            line = [u if u in kept else OTHER for u in line]
        out.append(UnitLine(l.locus_id, p.folio, kind, p.currier, p.section, tuple(line), len(toks)))
    return out


def to_ints(unit_lines: Sequence[UnitLine]) -> tuple[list[list[int]], list[str]]:
    """Integer-code unit lines. Vocab ordered by frequency (desc), ties by string."""
    c = Counter(u for ul in unit_lines for u in ul.units)
    vocab = [u for u, _ in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))]
    idx = {u: i for i, u in enumerate(vocab)}
    return [[idx[u] for u in ul.units] for ul in unit_lines], vocab


def slot_report(scheme: UnitScheme, state: dict, pages: Sequence[Page]) -> dict:
    """Share of tokens parsed by exactly one slot cycle, and cycle-count distribution."""
    cyc: Counter = Counter()
    for _p, _l, _k, toks, _s in _prepared(scheme, pages):
        for t in toks:
            _, n = _slot_parse(_groups(t, scheme.view), state["slots"])
            cyc[n] += 1
    tot = sum(cyc.values())
    return {"tokens": tot, "clean_share": cyc[1] / tot if tot else 0.0,
            "cycles": {str(k): v for k, v in sorted(cyc.items())}}


def named_schemes() -> list[UnitScheme]:
    """The W2-u grid (50 schemes)."""
    para = ("kinds:paragraph",)
    out: list[UnitScheme] = []
    for view in VIEWS:
        for grp in ("none", "bpe:16", "bpe:32", "bpe:64", "bpe:128", "slots", "mdl:60", "mdl:120"):
            for sp in ("unit", "drop"):
                out.append(UnitScheme(view, grp, sp, "none", "as_written", para))
    for grp in ("none", "bpe:32", "slots"):
        out += [
            UnitScheme("composite", grp, "unit", "none", "as_written", para + ("currier:A",)),
            UnitScheme("composite", grp, "unit", "none", "as_written", para + ("currier:B",)),
            UnitScheme("composite", grp, "drop_uncertain", "none", "as_written", para),
            UnitScheme("composite", grp, "unit", "none", "reverse_tokens", para),
            UnitScheme("composite", grp, "unit", "none", "reverse_lines", para),
            UnitScheme("composite", grp, "unit", "line_initial", "as_written", para),
        ]
    return out
