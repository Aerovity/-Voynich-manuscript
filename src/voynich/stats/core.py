"""Core text statistics (task W2-a).

Every function is pure and works on plain token lines (``list[list[str]]``: one list of tokens per
line), so it applies equally to the manuscript, to language corpora and to planted ciphers. Functions
that need page structure (separator classes, paragraph starts) take ``voynich.types.Page`` objects.

Glyph views (``view``): ``"atomic"`` / ``"composite"`` as in ``voynich.glyphs.to_glyphs``; ``"chars"``
= one Python character per symbol (language corpora, and the published voynich-units convention where
``@123;`` is counted as five symbols); or any callable ``token -> list[str]``.

Published definitions (read from vendor/voynich-units, see experiments/W1-b/reference_profile.md):
* h1/h2: ``reproduce_headlines.py:699-714`` -- one stream of glyphs, spaces and line ends deleted.
* order share: ``reproduce_scale_transition.py:152-205`` -- capped vocabulary, within-line shuffle null.
* edge coupling: ``reproduce_edge_order.py:180-237, 354-431``.
* hapax: ``reproduce_scale_transition.py:223-236``.
* internality: ``reproduce_headlines.py:72-197``.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from functools import lru_cache
from typing import Any

import numpy as np

from voynich.glyphs import to_glyphs
from voynich.types import Page

__all__ = [
    "SEED", "glyphs_of", "entropy_bits", "glyph_entropies", "token_order_share", "edge_coupling",
    "hapax_share", "type_token_curve", "token_length_distribution", "repeat_share",
    "internality_lines_from_pages", "internality_index", "separator_internality",
    "line_position_effects", "lines_by_group", "bootstrap", "jackknife", "permutation_subsample",
    "ENTROPY_CONVENTIONS",
]

SEED = 408
Lines = Sequence[Sequence[str]]


# ----------------------------------------------------------------------------- helpers

@lru_cache(maxsize=200_000)
def _cached_glyphs(token: str, view: str) -> tuple[str, ...]:
    return tuple(to_glyphs(token, view))


def glyphs_of(token: str, view: Any = "composite") -> list[str]:
    """Glyph list of one token under ``view`` (see module docstring)."""
    if callable(view):
        return list(view(token))
    if view == "chars":
        return list(token)
    return list(_cached_glyphs(token, view))


def entropy_bits(counts: Iterable[int] | Mapping[Any, int]) -> float:
    """Plug-in Shannon entropy (bits) of a count vector."""
    vals = counts.values() if isinstance(counts, Mapping) else counts
    c = np.asarray([v for v in vals if v > 0], dtype=float)
    if c.size == 0:
        return 0.0
    p = c / c.sum()
    return float(-(p * np.log2(p)).sum())


def _np_entropy(codes: np.ndarray) -> float:
    if codes.size == 0:
        return 0.0
    _, c = np.unique(codes, return_counts=True)
    p = c / c.sum()
    return float(-(p * np.log2(p)).sum())


def _pair_mi(x: np.ndarray, y: np.ndarray, ny: int) -> float:
    """Plug-in MI with marginals over pair positions (reproduce_edge_order.py:232-237)."""
    return _np_entropy(x) + _np_entropy(y) - _np_entropy(x * ny + y)


def _encode_lines(lines: Lines, min_len: int = 2):
    """Keep lines with >= min_len tokens; return (kept lines, flat tokens, line ids, same-line mask)."""
    kept = [list(l) for l in lines if len(l) >= min_len]
    flat = [t for l in kept for t in l]
    line_ids = np.repeat(np.arange(len(kept)), [len(l) for l in kept]) if kept else np.zeros(0, int)
    same = line_ids[:-1] == line_ids[1:] if len(flat) > 1 else np.zeros(0, bool)
    return kept, flat, line_ids, same


def _shuffled_perms(line_ids: np.ndarray, shuffles: int, seed: int):
    """Within-line random permutations (as reproduce_edge_order.py:394-400: lexsort by line, random key)."""
    rng = np.random.default_rng(seed)
    n = line_ids.size
    for _ in range(shuffles):
        yield np.lexsort((rng.random(n), line_ids))


# ----------------------------------------------------------------------------- glyph entropy

ENTROPY_CONVENTIONS = {
    "published": "glyphs of all tokens concatenated into one stream; no separator and no line-end symbols; "
                 "bigrams cross token and line boundaries (voynich-units reproduce_headlines.py:699-714)",
    "spaced": "plain variant: one space symbol '_' between tokens and one line-end symbol '\\n' after each "
              "line, both counted as symbols in h1 and h2; bigrams run through the whole stream",
    "within_token": "h1 over glyphs only; h2 from bigrams inside tokens only (no cross-token pairs)",
}


def glyph_entropies(lines: Lines, view: Any = "composite", convention: str = "published") -> tuple[float, float]:
    """(h1, h2) in bits, plug-in. h1 = H(X); h2 = H(X_{t+1} | X_t) from the bigram table with
    p(b|a) = c(a,b)/c(a,.) (left marginal of the bigram table). See ``ENTROPY_CONVENTIONS``."""
    if convention not in ENTROPY_CONVENTIONS:
        raise ValueError(f"unknown convention {convention!r}")
    uni: Counter = Counter()
    bi: Counter = Counter()
    if convention == "within_token":
        for line in lines:
            for t in line:
                g = glyphs_of(t, view)
                uni.update(g)
                bi.update(zip(g, g[1:]))
    else:
        stream: list[str] = []
        for line in lines:
            for i, t in enumerate(line):
                if i and convention == "spaced":
                    stream.append("_")
                stream.extend(glyphs_of(t, view))
            if convention == "spaced" and line:
                stream.append("\n")
        uni.update(stream)
        bi.update(zip(stream, stream[1:]))
    h1 = entropy_bits(uni)
    left: Counter = Counter()
    for (a, _), c in bi.items():
        left[a] += c
    tot = sum(bi.values())
    h2 = -sum(c / tot * math.log2(c / left[a]) for (a, _), c in bi.items()) if tot else 0.0
    return h1, float(h2)


# ----------------------------------------------------------------------------- token order

def token_order_share(lines: Lines, cap: int | None = 2000, shuffles: int = 100, seed: int = SEED) -> dict:
    """Adjacent-token mutual information within lines as a share of capped token entropy.

    Published convention (reproduce_scale_transition.py:152-205): lines with < 2 tokens dropped; the
    ``cap`` most frequent types kept, all others recoded to one ``<other>`` type; MI = H(prev) + H(next)
    - H(pair) with marginals over pair positions; null = mean MI over ``shuffles`` within-line
    permutations; share = (MI - null mean) / H(capped token unigram stream). ``cap=None`` = no cap.
    The null uses numpy (as reproduce_edge_order.py), not python ``random``."""
    kept, flat, line_ids, same = _encode_lines(lines)
    freq = Counter(flat)
    # tie-break as Counter.most_common in the published code (first-seen order among equal counts)
    retained = set(freq) if cap is None else {t for t, _ in freq.most_common(cap)}
    vocab: dict[str, int] = {}
    codes = np.fromiter((vocab.setdefault(t if t in retained else "<other>", len(vocab)) for t in flat),
                        dtype=np.int64, count=len(flat))
    nv = max(len(vocab), 1)
    h_tok = _np_entropy(codes)
    pos = np.arange(len(flat))
    left, right = pos[:-1][same], pos[1:][same]
    obs = _pair_mi(codes[left], codes[right], nv) if left.size else 0.0
    null = np.array([_pair_mi(codes[p[:-1][same]], codes[p[1:][same]], nv)
                     for p in _shuffled_perms(line_ids, shuffles, seed)]) if left.size else np.zeros(1)
    excess = obs - float(null.mean())
    return {
        "observed_mi_bits": obs, "shuffle_mean_mi_bits": float(null.mean()),
        "shuffle_sd_mi_bits": float(null.std(ddof=1)) if null.size > 1 else 0.0,
        "excess_bits": excess, "capped_token_entropy_bits": h_tok,
        "share": excess / h_tok if h_tok > 0 else float("nan"),
        "n_tokens": len(flat), "n_pairs": int(left.size), "cap": cap, "shuffles": shuffles,
    }


# ----------------------------------------------------------------------------- edge coupling

def edge_coupling(lines: Lines, view: Any = "composite", shuffles: int = 100, seed: int = SEED) -> dict:
    """MI between the last glyph of token t and the first glyph of token t+1, within lines.

    Published convention (reproduce_edge_order.py:180-237, 354-431): lines with < 2 tokens dropped;
    plug-in MI with marginals over pair positions; excess = MI - mean of ``shuffles`` within-line
    permutations; share = excess / H(first glyph) where H is over ALL tokens (not pair positions).
    ``top_pair``: the largest pointwise term p(a,b) log2[p(a,b) / (pL(a) pR(b))] of the observed MI
    (our definition; the published code does not compute it). Empty tokens are not allowed."""
    kept, flat, line_ids, same = _encode_lines(lines)
    gl = [glyphs_of(t, view) for t in flat]
    if any(len(g) == 0 for g in gl):
        raise ValueError("empty token in edge_coupling input")
    voc: dict[str, int] = {}
    last = np.fromiter((voc.setdefault(g[-1], len(voc)) for g in gl), dtype=np.int64, count=len(gl))
    first = np.fromiter((voc.setdefault(g[0], len(voc)) for g in gl), dtype=np.int64, count=len(gl))
    nv = max(len(voc), 1)
    inv = {i: s for s, i in voc.items()}
    pos = np.arange(len(flat))
    L, R = pos[:-1][same], pos[1:][same]
    if L.size == 0:
        return {"observed_mi_bits": 0.0, "excess_bits": 0.0, "share": float("nan"), "n_pairs": 0}
    x, y = last[L], first[R]
    obs = _pair_mi(x, y, nv)
    null = np.array([_pair_mi(last[p[:-1][same]], first[p[1:][same]], nv)
                     for p in _shuffled_perms(line_ids, shuffles, seed)])
    h_first = _np_entropy(first)
    # pointwise contributions
    n = x.size
    joint = Counter(zip(x.tolist(), y.tolist()))
    px, py = Counter(x.tolist()), Counter(y.tolist())
    terms = {(a, b): c / n * math.log2((c / n) / ((px[a] / n) * (py[b] / n))) for (a, b), c in joint.items()}
    (ta, tb), tbits = max(terms.items(), key=lambda kv: kv[1])
    excess = obs - float(null.mean())
    return {
        "observed_mi_bits": obs, "shuffle_mean_mi_bits": float(null.mean()),
        "shuffle_sd_mi_bits": float(null.std(ddof=1)) if null.size > 1 else 0.0,
        "excess_bits": excess, "first_glyph_entropy_bits": h_first,
        "share": excess / h_first if h_first > 0 else float("nan"),
        "top_pair": f"{inv[ta]}->{inv[tb]}", "top_pair_bits": tbits,
        "top_pair_share_of_observed": tbits / obs if obs > 0 else float("nan"),
        "n_pairs": int(n), "shuffles": shuffles,
    }


# ----------------------------------------------------------------------------- vocabulary

def _flat(lines: Lines) -> list[str]:
    return [t for l in lines for t in l]


def hapax_share(lines: Lines) -> float:
    """Hapax types / types (reproduce_scale_transition.py:223-236), no cap."""
    f = Counter(_flat(lines))
    return sum(c == 1 for c in f.values()) / len(f) if f else float("nan")


def type_token_curve(lines: Lines, points: Sequence[int]) -> list[float]:
    """Number of distinct types among the first n tokens (reading order) for each n in ``points``;
    NaN where the text has fewer than n tokens."""
    flat = _flat(lines)
    seen: set[str] = set()
    curve = np.empty(len(flat), dtype=np.int64)
    for i, t in enumerate(flat):
        seen.add(t)
        curve[i] = len(seen)
    return [float(curve[n - 1]) if 0 < n <= len(flat) else float("nan") for n in points]


def token_length_distribution(lines: Lines, view: Any = "composite") -> dict:
    """Token length in glyphs: mean, SD (population), and counts per length."""
    lens = np.array([len(glyphs_of(t, view)) for t in _flat(lines)], dtype=float)
    if lens.size == 0:
        return {"mean": float("nan"), "sd": float("nan"), "counts": {}}
    return {"mean": float(lens.mean()), "sd": float(lens.std()),
            "counts": {int(k): int(v) for k, v in sorted(Counter(lens.astype(int).tolist()).items())}}


def repeat_share(lines: Lines, window: int = 3) -> float:
    """Share of tokens equal to one of the previous ``window - 1`` tokens of the same line."""
    hits = tot = 0
    for l in lines:
        for i, t in enumerate(l):
            tot += 1
            if t in l[max(0, i - window + 1):i]:
                hits += 1
    return hits / tot if tot else float("nan")


# ----------------------------------------------------------------------------- separator internality

def internality_lines_from_pages(
    pages: Sequence[Page], view: Any = "composite", kinds: Iterable[str] = ("P",), min_valid: int = 4,
    invalid_glyphs: Iterable[str] = ("?",),
) -> list[dict]:
    """Canonical-convention input for :func:`internality_index`. One dict per locus whose type starts
    with one of ``kinds`` (default paragraph loci, as published): ``tokens`` = glyph lists or ``None``
    for an invalid token (one containing a glyph in ``invalid_glyphs``), ``seps`` = canonical separator
    characters ('.', ',', '-', '~'). Lines with < ``min_valid`` valid tokens dropped (HL:90)."""
    bad = set(invalid_glyphs)
    out = []
    for p in pages:
        for l in p.loci:
            if not l.locus_type.startswith(tuple(kinds)):
                continue
            toks = []
            for t in l.tokens:
                g = glyphs_of(t, view)
                toks.append(None if (not g or bad & set(g)) else g)
            if sum(t is not None for t in toks) < min_valid:
                continue
            out.append({"page": p.folio, "marker": l.unit_flag, "quire": p.quire, "bifolio": p.bifolio,
                        "tokens": toks, "seps": list(l.seps)})
    return out


def internality_index(blines: Sequence[dict]) -> dict:
    """Boundary 'internality' index I per separator class (reproduce_headlines.py:141-197).

    PMI s(a,c) = log2 p_int(a,c) / (p(a) p(c)) from within-token glyph bigrams, add-0.5 on every cell
    of the V x V table, p = within-token glyph unigram distribution. I(pool) = (mean s over the pool's
    (last glyph left, first glyph right) pairs - s_random) / (s_internal - s_random). Pools: uncertain
    (','), certain ('.'), break ('-' or '~', canonical only), first / mid (separator position in the
    line, '.' and ',' only), linebreak (last valid token of a line -> first valid token of the next
    line on the same page unless the next line starts a paragraph, marker '@')."""
    internal, unig = [], []
    for bl in blines:
        for t in bl["tokens"]:
            if t is not None:
                internal.extend(zip(t, t[1:]))
                unig.extend(t)
    vocab = sorted(set(unig))
    idx = {g: i for i, g in enumerate(vocab)}
    V = len(vocab)
    M = np.full((V, V), 0.5)
    for (a, b), c in Counter(internal).items():
        M[idx[a], idx[b]] += c
    M /= len(internal) + 0.5 * V * V
    marg = np.array([Counter(unig)[g] for g in vocab], dtype=float)
    marg /= marg.sum()
    S = np.log2(M / np.outer(marg, marg))
    s_int = float(np.mean([S[idx[a], idx[b]] for a, b in internal]))
    s_rand = float(np.sum(np.outer(marg, marg) * S))
    pools: dict[str, list] = defaultdict(list)
    for bl in blines:
        toks, seps = bl["tokens"], bl["seps"]
        for i, d in enumerate(seps):
            a, b = toks[i], toks[i + 1]
            if a is None or b is None:
                continue
            pair = (a[-1], b[0])
            if d == ",":
                pools["uncertain"].append(pair)
            elif d == ".":
                pools["certain"].append(pair)
            else:
                pools["break"].append(pair)
                continue
            if i == 0:
                pools["first"].append(pair)
            elif i < len(seps) - 1:
                pools["mid"].append(pair)
    for b1, b2 in zip(blines, blines[1:]):
        if b1["page"] != b2["page"] or b2["marker"] == "@":
            continue
        lft = next((t for t in reversed(b1["tokens"]) if t is not None), None)
        rgt = next((t for t in b2["tokens"] if t is not None), None)
        if lft and rgt:
            pools["linebreak"].append((lft[-1], rgt[0]))
    denom = s_int - s_rand
    res: dict[str, Any] = {"s_internal": s_int, "s_random": s_rand, "glyph_types": V}
    for name in ("uncertain", "certain", "break", "first", "mid", "linebreak"):
        vals = [S[idx[a], idx[b]] for a, b in pools.get(name, []) if a in idx and b in idx]
        res[name] = float((np.mean(vals) - s_rand) / denom) if vals else float("nan")
        res[f"n_{name}"] = len(vals)
    return res


def separator_internality(pages: Sequence[Page], view: Any = "composite", **kw) -> dict:
    """Internality index for uncertain vs certain spaces on canonical pages (see the two helpers)."""
    return internality_index(internality_lines_from_pages(pages, view, **kw))


# ----------------------------------------------------------------------------- line position

def line_position_effects(pages: Sequence[Page], view: Any = "composite", kinds: Iterable[str] | None = None,
                          min_count: int = 20) -> dict:
    """Enrichment of each glyph at line-initial, line-final and paragraph-initial positions.

    Positions: line-initial = first glyph of a locus's first token; line-final = last glyph of its last
    token; paragraph-initial = first glyph of a locus with unit marker '@'. Baselines: ``overall`` =
    rate among all glyphs; ``token_initial`` / ``token_final`` = rate among first / last glyphs of all
    tokens (so a line effect is separated from a word-edge effect). Enrichment = position rate /
    baseline rate. ``kinds`` filters loci by locus_type prefix (e.g. ("P",)); None = all loci.
    Glyphs with fewer than ``min_count`` occurrences overall are omitted."""
    allg, tin, tfi, lin, lfi, pin = Counter(), Counter(), Counter(), Counter(), Counter(), Counter()
    for p in pages:
        for l in p.loci:
            if kinds is not None and not l.locus_type.startswith(tuple(kinds)):
                continue
            gl = [glyphs_of(t, view) for t in l.tokens]
            gl = [g for g in gl if g]
            if not gl:
                continue
            for g in gl:
                allg.update(g)
                tin[g[0]] += 1
                tfi[g[-1]] += 1
            lin[gl[0][0]] += 1
            lfi[gl[-1][-1]] += 1
            if l.unit_flag == "@":
                pin[gl[0][0]] += 1
    N, NT = sum(allg.values()), sum(tin.values())
    nL, nF, nP = sum(lin.values()), sum(lfi.values()), sum(pin.values())
    out: dict[str, Any] = {"n_glyphs": N, "n_tokens": NT, "n_lines": nL, "n_paragraphs": nP, "glyphs": {}}
    for g, c in sorted(allg.items(), key=lambda kv: -kv[1]):
        if c < min_count:
            continue
        r = c / N
        ti, tf = tin[g] / NT, tfi[g] / NT

        def ratio(num, base):
            return num / base if base > 0 else float("inf") if num > 0 else float("nan")

        out["glyphs"][g] = {
            "count": c, "overall_rate": r,
            "line_initial": {"count": lin[g], "rate": lin[g] / nL, "enrich_overall": ratio(lin[g] / nL, r),
                             "enrich_token_initial": ratio(lin[g] / nL, ti)},
            "line_final": {"count": lfi[g], "rate": lfi[g] / nF, "enrich_overall": ratio(lfi[g] / nF, r),
                           "enrich_token_final": ratio(lfi[g] / nF, tf)},
            "paragraph_initial": {"count": pin[g], "rate": pin[g] / nP if nP else float("nan"),
                                  "enrich_overall": ratio(pin[g] / nP, r) if nP else float("nan"),
                                  "enrich_line_initial": ratio(pin[g] / nP, lin[g] / nL) if nP else float("nan")},
        }
    return out


# ----------------------------------------------------------------------------- bootstrap

def lines_by_group(pages: Sequence[Page], key: str = "bifolio", kinds: Iterable[str] | None = None) -> dict[str, list[list[str]]]:
    """Token lines grouped by ``key`` ('bifolio' or 'quire'), page and locus order preserved."""
    out: dict[str, list[list[str]]] = defaultdict(list)
    for p in pages:
        for l in p.loci:
            if kinds is not None and not l.locus_type.startswith(tuple(kinds)):
                continue
            if l.tokens:
                out[getattr(p, key)].append(list(l.tokens))
    return dict(out)


def _scalars(v: Any, prefix: str = "") -> dict[str, float]:
    if isinstance(v, Mapping):
        out = {}
        for k, x in v.items():
            out.update(_scalars(x, f"{prefix}{k}."))
        return out
    if isinstance(v, (int, float, np.floating, np.integer)) and not isinstance(v, bool):
        return {prefix.rstrip("."): float(v)}
    if isinstance(v, (tuple, list)) and all(isinstance(x, (int, float)) for x in v):
        return {f"{prefix}{i}": float(x) for i, x in enumerate(v)}
    return {}


def bootstrap(groups: Mapping[str, Sequence], statistic: Callable[[list], Any], n_boot: int = 1000,
              seed: int = SEED, alpha: float = 0.05) -> dict:
    """Cluster bootstrap: resample GROUPS (bifolios or quires) with replacement, never tokens.

    ``groups`` maps a group id to a list of items (lines, pages, ...). Each replicate concatenates the
    item lists of the drawn groups (groups in drawn order) and calls ``statistic`` on it. The statistic
    may return a number, a tuple of numbers or a (nested) dict; every numeric leaf gets a point estimate
    (on all groups in sorted-id order), a percentile (1-alpha) interval, the bootstrap SD and mean.
    Deterministic for a given seed."""
    keys = sorted(groups)
    point = _scalars(statistic([x for k in keys for x in groups[k]]))
    rng = np.random.default_rng(seed)
    reps: dict[str, list[float]] = defaultdict(list)
    for _ in range(n_boot):
        pick = rng.integers(0, len(keys), len(keys))
        val = _scalars(statistic([x for i in pick for x in groups[keys[i]]]))
        for k in point:
            reps[k].append(val.get(k, float("nan")))
    out = {}
    for k, pv in point.items():
        a = np.asarray(reps[k], dtype=float)
        a = a[np.isfinite(a)]
        out[k] = {"point": pv,
                  "lo": float(np.percentile(a, 100 * alpha / 2)) if a.size else float("nan"),
                  "hi": float(np.percentile(a, 100 * (1 - alpha / 2))) if a.size else float("nan"),
                  "sd": float(a.std(ddof=1)) if a.size > 1 else float("nan"),
                  "mean": float(a.mean()) if a.size else float("nan"), "n_valid": int(a.size)}
    return {"groups": len(keys), "n_boot": n_boot, "seed": seed, "stats": out}


def jackknife(groups: Mapping[str, Sequence], statistic: Callable[[list], Any], alpha: float = 0.05) -> dict:
    """Delete-one-group jackknife (bifolios or quires, never tokens). SE = sqrt((g-1)/g * sum (t_i - t_bar)^2);
    interval = point +/- z * SE (normal). Use for statistics that the with-replacement cluster bootstrap
    biases because duplicated groups create spurious repeats (hapax share, token-order MI)."""
    from statistics import NormalDist

    keys = sorted(groups)
    point = _scalars(statistic([x for k in keys for x in groups[k]]))
    reps: dict[str, list[float]] = defaultdict(list)
    for drop in keys:
        val = _scalars(statistic([x for k in keys if k != drop for x in groups[k]]))
        for k in point:
            reps[k].append(val.get(k, float("nan")))
    z = NormalDist().inv_cdf(1 - alpha / 2)
    g = len(keys)
    out = {}
    for k, pv in point.items():
        a = np.asarray(reps[k], dtype=float)
        se = float(math.sqrt((g - 1) / g * np.sum((a - a.mean()) ** 2))) if g > 1 else float("nan")
        out[k] = {"point": pv, "lo": pv - z * se, "hi": pv + z * se, "sd": se, "mean": float(a.mean()),
                  "n_valid": int(np.isfinite(a).sum())}
    return {"groups": g, "method": "jackknife", "stats": out}


def permutation_subsample(groups: Mapping[str, Sequence], statistic: Callable[[list], Any], n_rep: int = 200,
                          seed: int = SEED, alpha: float = 0.05) -> dict:
    """Each replicate concatenates ALL groups in a random order (no duplicates). For statistics computed on
    the first n tokens (types at n, hapax share at n) this samples which bifolios make up a fixed-size
    sample, without the duplication bias of the with-replacement bootstrap. Order-invariant statistics get
    zero spread, so use it only for prefix statistics."""
    keys = sorted(groups)
    point = _scalars(statistic([x for k in keys for x in groups[k]]))
    rng = np.random.default_rng(seed)
    reps: dict[str, list[float]] = defaultdict(list)
    for _ in range(n_rep):
        order = rng.permutation(len(keys))
        val = _scalars(statistic([x for i in order for x in groups[keys[i]]]))
        for k in point:
            reps[k].append(val.get(k, float("nan")))
    out = {}
    for k, pv in point.items():
        a = np.asarray(reps[k], dtype=float)
        a = a[np.isfinite(a)]
        out[k] = {"point": pv, "lo": float(np.percentile(a, 100 * alpha / 2)) if a.size else float("nan"),
                  "hi": float(np.percentile(a, 100 * (1 - alpha / 2))) if a.size else float("nan"),
                  "sd": float(a.std(ddof=1)) if a.size > 1 else float("nan"),
                  "mean": float(a.mean()) if a.size else float("nan"), "n_valid": int(a.size)}
    return {"groups": len(keys), "n_rep": n_rep, "seed": seed, "method": "permutation_subsample", "stats": out}
