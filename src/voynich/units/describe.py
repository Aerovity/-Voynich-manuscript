"""Descriptive statistics of unit streams (W2-u scheme table).

All quantities are plug-in estimates in bits, computed within lines (no pair crosses a line end):

* ``M`` unit types; ``N`` stream length (space units included); ``units_per_token`` = non-space
  units / tokens;
* ``h1`` unigram entropy; ``h2`` conditional entropy H(X[t+1] | X[t]) over within-line bigrams;
* ``top30_share`` share of the stream covered by the 30 most frequent units; ``hapax_type_share``;
* ``mi_d`` mutual information between units at distance d (1, 2, 5, 10) within lines, with a
  within-line shuffle null (mean and 95th percentile over ``n_shuffles`` shuffles) and
  ``mi_d_excess`` = mi_d - null mean.

Nearness of a scheme to the language rows is descriptive only, not evidence of anything.

Run: ``uv run python -m voynich.units.describe`` (writes experiments/W2-u/).
"""

from __future__ import annotations

import json
import subprocess
import time
from collections import Counter
from pathlib import Path
from typing import Sequence

import numpy as np

__all__ = ["stream_stats", "corpus_lines", "DISTANCES"]

DISTANCES = (1, 2, 5, 10)
SEED = 408


def _H(counts: np.ndarray) -> float:
    c = counts[counts > 0].astype(float)
    p = c / c.sum()
    return float(-(p * np.log2(p)).sum())


def _mi_pairs(a: np.ndarray, b: np.ndarray, M: int) -> float:
    if len(a) == 0:
        return 0.0
    joint = np.unique(a.astype(np.int64) * M + b, return_counts=True)[1]
    return _H(np.bincount(a, minlength=M)) + _H(np.bincount(b, minlength=M)) - _H(joint)


def _flatten(lines: Sequence[Sequence[int]]):
    lines = [l for l in lines if len(l)]
    x = np.fromiter((u for l in lines for u in l), dtype=np.int64)
    lid = np.repeat(np.arange(len(lines)), [len(l) for l in lines])
    return x, lid


def _mis(x: np.ndarray, lid: np.ndarray, M: int) -> dict[int, float]:
    out = {}
    for d in DISTANCES:
        ok = np.nonzero(lid[:-d] == lid[d:])[0] if len(x) > d else np.array([], dtype=int)
        out[d] = _mi_pairs(x[ok], x[ok + d], M)
    return out


def stream_stats(lines: Sequence[Sequence[int]], n_tokens: int, space_ids: Sequence[int] = (),
                 n_shuffles: int = 20, seed: int = SEED) -> dict:
    """Statistics of an integer-coded stream given as lines (see module docstring)."""
    x, lid = _flatten(lines)
    M = int(x.max()) + 1 if len(x) else 0
    cnt = np.bincount(x, minlength=M)
    present = cnt[cnt > 0]
    n_space = int(sum(cnt[i] for i in space_ids if i < M))
    ok = np.nonzero(lid[:-1] == lid[1:])[0]
    pair = np.unique(x[ok] * M + x[ok + 1], return_counts=True)[1]
    h2 = _H(pair) - _H(np.bincount(x[ok], minlength=M))
    res = {
        "M": int((cnt > 0).sum()), "N": int(len(x)),
        "units_per_token": (len(x) - n_space) / n_tokens if n_tokens else None,
        "h1": _H(cnt), "h2": h2,
        "top30_share": float(np.sort(present)[::-1][:30].sum() / len(x)),
        "hapax_type_share": float((present == 1).sum() / len(present)),
    }
    real = _mis(x, lid, M)
    rng = np.random.default_rng(seed)
    nulls = {d: [] for d in DISTANCES}
    for _ in range(n_shuffles):
        perm = np.lexsort((rng.random(len(x)), lid))
        for d, v in _mis(x[perm], lid, M).items():
            nulls[d].append(v)
    for d in DISTANCES:
        res[f"mi_{d}"] = real[d]
        res[f"mi_{d}_null_mean"] = float(np.mean(nulls[d]))
        res[f"mi_{d}_null_p95"] = float(np.percentile(nulls[d], 95))
        res[f"mi_{d}_excess"] = real[d] - float(np.mean(nulls[d]))
    return res


def _encode(str_lines: Sequence[Sequence[str]]):
    c = Counter(u for l in str_lines for u in l)
    vocab = [u for u, _ in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))]
    idx = {u: i for i, u in enumerate(vocab)}
    return [[idx[u] for u in l] for l in str_lines], idx


def corpus_lines(path: Path, n_letters: int = 100_000, spaces: bool = True) -> tuple[list[list[str]], int]:
    """Letter lines of the first ``n_letters`` letters of a norm.txt (one line per text line);
    with ``spaces`` a "_" unit between words. Returns (lines, n_words)."""
    out, got, words = [], 0, 0
    with path.open("r", encoding="utf-8", newline="") as fh:
        for raw in fh:
            ws = raw.split()
            line: list[str] = []
            for w in ws:
                if got >= n_letters:
                    break
                w = w[: n_letters - got]
                if line and spaces:
                    line.append("_")
                line.extend(w)
                got += len(w)
                words += 1
            if line:
                out.append(line)
            if got >= n_letters:
                break
    return out, words


FEATURES = ("log2M", "h1", "h2", "mi_1_excess", "mi_2_excess", "mi_5_excess")


def _feat(r: dict) -> list[float]:
    return [float(np.log2(r["M"])), r["h1"], r["h2"], r["mi_1_excess"], r["mi_2_excess"], r["mi_5_excess"]]


def main() -> None:
    from voynich.data import data_hashes, load_pages
    from voynich.units.scheme import SPACE_UNITS, apply, fit, named_schemes, slot_report

    root = Path(__file__).resolve().parents[3]
    out_dir = root / "experiments" / "W2-u"
    (out_dir / "states").mkdir(parents=True, exist_ok=True)
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True,
                                text=True).stdout.strip() or None
    except OSError:
        commit = None
    pages = load_pages("fit")
    rows = []
    t0 = time.time()
    for sc in named_schemes():
        t = time.time()
        st = fit(sc, pages)
        uls = apply(sc, st, pages)
        lines, idx = _encode([ul.units for ul in uls])
        r = stream_stats(lines, sum(ul.n_tokens for ul in uls), [idx[s] for s in SPACE_UNITS if s in idx])
        r.update({"row": "scheme", "scheme_id": sc.scheme_id, "scheme": sc.to_dict(),
                  "spaced": sc.spaces != "drop", "n_lines": len(uls),
                  "seconds": round(time.time() - t, 2)})
        if sc.grouping == "slots":
            r["slot_report"] = slot_report(sc, st, pages)
            r["slot_classes"] = {k: st["slots"][k] for k in ("prefix", "core", "vowel", "final")}
        if sc.grouping.startswith("mdl:"):
            r["mdl_history"] = st["mdl"]["history"]
        (out_dir / "states" / f"{sc.scheme_id}.json").write_text(
            json.dumps(st, sort_keys=True), encoding="utf-8", newline="")
        rows.append(r)
        print(f"{sc.scheme_id}: M={r['M']} h2={r['h2']:.2f} mi1x={r['mi_1_excess']:.3f} {r['seconds']}s", flush=True)
    langs = []
    for lang in ("latin", "italian", "german"):
        for spaced in (True, False):
            p = root / "data" / "corpora" / lang / "norm.txt"
            ls, nw = corpus_lines(p, spaces=spaced)
            enc, idx = _encode(ls)
            r = stream_stats(enc, nw, [idx["_"]] if "_" in idx else [])
            r.update({"row": "language", "scheme_id": f"lang:{lang}:{'spaces' if spaced else 'nospaces'}",
                      "spaced": spaced, "n_lines": len(ls)})
            langs.append(r)
    # descriptive nearness: z-scored feature distance to the nearest language row of same spacing
    allf = np.array([_feat(r) for r in rows + langs])
    sd = allf.std(axis=0)
    sd[sd == 0] = 1
    for r in rows:
        best = None
        for lr in langs:
            if lr["spaced"] != r["spaced"]:
                continue
            d = float(np.linalg.norm((np.array(_feat(r)) - np.array(_feat(lr))) / sd))
            if best is None or d < best[0]:
                best = (d, lr["scheme_id"])
        r["nearest_language"], r["nearness_distance"] = best[1], best[0]
    meta = {"task": "W2-u", "split": "fit", "seed": SEED, "git_commit": commit,
            "data_hashes": data_hashes(), "n_shuffles": 20, "distances": list(DISTANCES),
            "nearness_features": list(FEATURES), "nearness_note":
            "Nearness to language rows is descriptive only, not evidence.",
            "runtime_s": round(time.time() - t0, 1)}
    (out_dir / "scheme_table.json").write_text(
        json.dumps({"meta": meta, "schemes": rows, "languages": langs}, indent=1, sort_keys=True),
        encoding="utf-8", newline="")
    _write_md(out_dir / "scheme_table.md", meta, rows, langs)


def _write_md(path: Path, meta: dict, rows: list, langs: list) -> None:
    hdr = ("| row | M | N | u/tok | h1 | h2 | top30 | hapax | MI1 (null mean / p95) | MI2 x | MI5 x | MI10 x | near | dist |\n"
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|\n")

    def line(r):
        upt = f"{r['units_per_token']:.2f}" if r.get("units_per_token") is not None else "-"
        near = (f"{r['nearest_language'].replace('lang:', '')} | {r['nearness_distance']:.2f}"
                if "nearness_distance" in r else "- | -")
        return (f"| {r['scheme_id']} | {r['M']} | {r['N']} | {upt} | {r['h1']:.2f} | {r['h2']:.2f} | "
                f"{r['top30_share']:.2f} | {r['hapax_type_share']:.2f} | {r['mi_1']:.3f} ({r['mi_1_null_mean']:.3f} / "
                f"{r['mi_1_null_p95']:.3f}) | {r['mi_2_excess']:.3f} | {r['mi_5_excess']:.3f} | {r['mi_10_excess']:.3f} | "
                f"{near} |")

    def line2(r):
        s = line(r)
        return s
    ranked = sorted(rows, key=lambda r: r["nearness_distance"])
    txt = ["# W2-u scheme table (FIT split, 111 pages)", "",
           f"Seed {meta['seed']}; git {meta['git_commit']}; data {json.dumps(meta['data_hashes'])}.", "",
           "Plug-in estimates in bits, within lines. MIk x = MI at distance k minus its within-line-shuffle null "
           "mean (20 shuffles; null p95 for every distance is in scheme_table.json). u/tok = non-space units per "
           "token (language rows: letters per word). `near`/`dist`: nearest language row with the same spacing "
           "(spaced vs not), z-scored Euclidean distance on log2 M, h1, h2 and excess MI at 1, 2, 5. "
           "**Nearness is descriptive only, not evidence.**", "",
           "## Language rows (first 100,000 letters)", "", hdr + "\n".join(line2(r) for r in langs), "",
           "## Schemes, nearest to the language rows first", "", hdr + "\n".join(line2(r) for r in ranked), ""]
    slots = [r for r in rows if "slot_report" in r]
    if slots:
        r = slots[0]
        txt += ["## Slot grammar", "", f"Classes (fit, {r['scheme_id']}): {json.dumps(r['slot_classes'])}", "",
                "| scheme | clean-parse share | cycles |", "|---|---|---|"]
        txt += [f"| {r['scheme_id']} | {r['slot_report']['clean_share']:.3f} | {json.dumps(r['slot_report']['cycles'])} |"
                for r in slots]
    path.write_text("\n".join(txt) + "\n", encoding="utf-8", newline="")


def rewrite_md() -> None:
    """Re-render scheme_table.md from scheme_table.json (no recomputation)."""
    out_dir = Path(__file__).resolve().parents[3] / "experiments" / "W2-u"
    d = json.loads((out_dir / "scheme_table.json").read_text(encoding="utf-8"))
    _write_md(out_dir / "scheme_table.md", d["meta"], d["schemes"], d["languages"])


if __name__ == "__main__":
    import sys

    rewrite_md() if "--md-only" in sys.argv else main()
