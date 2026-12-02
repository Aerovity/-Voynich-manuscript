"""A3-acc: plaintext recovery of the A3 keys on the 12 PLANTS (true plaintext known). Plants only.

For each plant: every passing scheme (schemes_<plant>.csv, column pass, model L_star) plus the best
non-passing scheme by G. Key = row of experiments/A3/results/keys/<plant>.jsonl for cell <scheme>__<L_star>.
Dev lines: the scheme is refitted on the plant's fold-0 train pages (positions not in dev_page_positions),
applied to the dev pages and integer-coded with the training vocabulary exactly as make_inputs.py; the
result must equal the stored dev_lines (checked, run stops otherwise), which gives the locus of every line.

Truth per dev line: plaintext letters per cipher token of the locus, with the scheme's own token
transforms (line_edges: drop first/last token; reverse_tokens: reverse letters inside each token),
concatenated without spaces; vowel-less model -> strip voynich.lm.normalise.VOWELS.
Accuracy = 1 - sum(lev) / sum(max(len(dec), len(truth))) over dev lines. Baseline: same after a random
permutation of the letter values among the key's non-space units (space units kept), mean of 20, seed 408.
Exact per-unit check (homophonic, grouping none): decoded letter per glyph vs plain letter per position.

Usage: uv run python experiments/A3-acc/accuracy.py
"""
from __future__ import annotations

import csv
import gzip
import json
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import numba  # noqa: E402
import numpy as np  # noqa: E402

from voynich.data import pages_from_json  # noqa: E402
from voynich.lm.normalise import VOWELS  # noqa: E402
from voynich.units.scheme import SPACE, UnitScheme, apply, fit  # noqa: E402

SEED = 408
N_PERM = 20
TIME_LIMIT = 280.0
OUT = ROOT / "experiments" / "A3-acc"
A3 = ROOT / "experiments" / "A3"
PLANTS = ROOT / "data" / "processed" / "plants"
INPUTS = ROOT / "data" / "processed" / "a3_inputs" / "fold0"
T0 = time.time()


@numba.njit(cache=True)
def lev(a, b):
    n, m = a.shape[0], b.shape[0]
    prev = np.arange(m + 1)
    cur = np.zeros(m + 1, dtype=np.int64)
    for i in range(1, n + 1):
        cur[0] = i
        for j in range(1, m + 1):
            c = prev[j - 1] + (0 if a[i - 1] == b[j - 1] else 1)
            d = prev[j] + 1
            if d < c:
                c = d
            d = cur[j - 1] + 1
            if d < c:
                c = d
            cur[j] = c
        for j in range(m + 1):
            prev[j] = cur[j]
    return prev[m]


def enc(s: str) -> np.ndarray:
    return np.array([ord(c) for c in s], dtype=np.int64)


def pooled_acc(decoded: list[str], truth: list, sg=None) -> tuple[float, int, int]:
    """truth items are strings; sg (optional, per line) = expected truth length for a semi-global match
    (line-level truth with first/last cipher token dropped), else None for global distance."""
    dist = tot = 0
    for i, (d, t) in enumerate(zip(decoded, truth)):
        if sg is not None and sg[i] is not None:
            dist += int(lev_semiglobal(enc(d), enc(t)))
            tot += max(len(d), int(round(sg[i])))
            continue
        dist += int(lev(enc(d), enc(t)))
        tot += max(len(d), len(t))
    return 1.0 - dist / max(tot, 1), dist, tot


def decode(m: dict, lines) -> list[str]:
    return ["".join((m.get(str(x)) or "") for x in ln).replace(" ", "") for ln in lines]


def truth_per_locus(text: str, pages) -> dict:
    """locus_id -> list of (cipher token, plaintext letters)."""
    k = json.loads((PLANTS / f"{text}.key.json").read_text(encoding="utf-8"))
    loci = [l for p in pages for l in p.loci]
    out = {}
    if k["family"] == "naibbe":
        tl = k["truth_lines"]
        assert len(tl) == len(loci)
        for l, row in zip(loci, tl):
            assert [r[0] for r in row] == list(l.tokens), l.locus_id
            out[l.locus_id] = [(r[0], r[1]) for r in row]
    else:
        pl = k["plain_lines"]
        assert len(pl) == len(loci)
        aligned = all(len(row) == len(l.tokens) for l, row in zip(loci, pl))
        for l, row in zip(loci, pl):
            # aligned: one plain word per cipher token; else (verbose, slotted): line-level truth only
            out[l.locus_id] = list(zip(l.tokens, row)) if aligned else ("line", "".join(row), list(l.tokens))
    return out, k


@numba.njit(cache=True)
def lev_semiglobal(a, b):
    """Edit distance of a against the best substring of b (free deletions at both ends of b)."""
    n, m = a.shape[0], b.shape[0]
    prev = np.zeros(m + 1, dtype=np.int64)
    cur = np.zeros(m + 1, dtype=np.int64)
    for i in range(1, n + 1):
        cur[0] = i
        for j in range(1, m + 1):
            c = prev[j - 1] + (0 if a[i - 1] == b[j - 1] else 1)
            d = prev[j] + 1
            if d < c:
                c = d
            d = cur[j - 1] + 1
            if d < c:
                c = d
            cur[j] = c
        for j in range(m + 1):
            prev[j] = cur[j]
    return prev.min()



def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    except Exception:
        return "unknown"


def save(part, acc_out, details) -> None:
    if part:
        (OUT / "parts" / f"{part}.json").write_text(json.dumps({"accuracy": acc_out, "details": details}, indent=1),
                                                    encoding="utf-8", newline="")
    else:
        (OUT / "accuracy.json").write_text(json.dumps(acc_out, indent=1), encoding="utf-8", newline="")
        (OUT / "details.json").write_text(json.dumps(details, indent=1), encoding="utf-8", newline="")


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--texts", default=None, help="comma-separated plant names (default all)")
    ap.add_argument("--part", default=None, help="write parts/<part>.json instead of accuracy/details")
    ap.add_argument("--shard", default="0/1", help="i/n: take every n-th cell of each plant starting at i")
    ap.add_argument("--merge", action="store_true", help="merge parts/*.json into accuracy.json, details.json")
    a = ap.parse_args()
    if a.merge:
        acc_out, details = {}, {"seed": SEED, "n_perm": N_PERM, "git_commit": git_commit(), "plants": {}}
        for p in sorted((OUT / "parts").glob("*.json")):
            d = json.loads(p.read_text(encoding="utf-8"))
            for t, v in d["accuracy"].items():
                acc_out.setdefault(t, {}).update(v)
            for t, v in d["details"]["plants"].items():
                if t in details["plants"]:
                    details["plants"][t]["cells"].extend(v["cells"])
                else:
                    details["plants"][t] = v
            details.setdefault("part_seconds", {})[p.stem] = d["details"].get("seconds")
            if d["details"].get("stopped_early"):
                details.setdefault("stopped_early_parts", []).append(p.stem)
        (OUT / "accuracy.json").write_text(json.dumps(acc_out, indent=1), encoding="utf-8", newline="")
        (OUT / "details.json").write_text(json.dumps(details, indent=1), encoding="utf-8", newline="")
        print("merged", sorted(acc_out))
        return
    want = set(a.texts.split(",")) if a.texts else None
    if a.part:
        (OUT / "parts").mkdir(exist_ok=True)
    index = json.loads((A3 / "inputs_index.json").read_text(encoding="utf-8"))
    sch = {s["a3_scheme"]: s for s in index["a3_schemes"]}
    rng = np.random.default_rng(SEED)
    acc_out: dict = {}
    details: dict = {"seed": SEED, "n_perm": N_PERM, "git_commit": git_commit(), "plants": {}}
    for csvp in sorted(A3.glob("analysis/schemes_plant_*.csv")):
        text = csvp.stem[len("schemes_"):]
        if want is not None and text not in want:
            continue
        rng = np.random.default_rng([SEED, sum(map(ord, text))])  # per-plant stream: parts are order-independent
        rows = list(csv.DictReader(csvp.open(encoding="utf-8", newline="")))
        passing = [r for r in rows if r["pass"] == "True"]
        nonpass = sorted([r for r in rows if r["pass"] != "True" and r["G"] not in ("", "nan")],
                         key=lambda r: -float(r["G"]))
        todo = [(r, True) for r in passing] + ([(nonpass[0], False)] if nonpass else [])
        si, sn = map(int, a.shard.split("/"))
        todo = todo[si::sn]
        pages = pages_from_json((PLANTS / f"{text}.pages.json").read_bytes())
        truth, kmeta = truth_per_locus(text, pages)
        keys = {}
        for line in (A3 / "results" / "keys" / f"{text}.jsonl").open(encoding="utf-8"):
            r = json.loads(line)
            keys[r["cell_id"]] = r["key"]
        pd = {"family": kmeta["family"], "language": kmeta["language"],
              "plant_key_sha256": __import__("hashlib").sha256((PLANTS / f"{text}.key.json").read_bytes()).hexdigest(),
              "cells": []}
        acc_out[text] = {}
        cache_lines: dict = {}
        for r, is_pass in todo:
            if time.time() - T0 > TIME_LIMIT:
                print("TIME LIMIT reached; stopping", flush=True)
                details["stopped_early"] = True
                break
            a3s, L = r["a3_scheme"], r["L_star"]
            s = sch[a3s]
            us = UnitScheme.from_dict(s["unit_scheme"])
            inp = json.loads(gzip.open(INPUTS / text / f"{s['scheme_id']}.json.gz", "rt", encoding="utf-8").read())
            if s["scheme_id"] not in cache_lines:
                devpos = set(inp["dev_page_positions"])
                tr_p = [p for i, p in enumerate(pages) if i not in devpos]
                dv_p = [p for i, p in enumerate(pages) if i in devpos]
                st = fit(us, tr_p)
                tr = [ul.units for ul in apply(us, st, tr_p) if ul.units]
                dv = [ul for ul in apply(us, st, dv_p) if ul.units]
                c = Counter(u for ln in tr for u in ln)
                vocab = [u for u, _ in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))]
                idx = {u: i for i, u in enumerate(vocab)}
                V = len(vocab)
                dev_int = [[idx.get(u, V) for u in ul.units] for ul in dv]
                if dev_int != inp["dev_lines"] or [[idx[u] for u in ln] for ln in tr] != inp["train_lines"]:
                    raise SystemExit(f"re-encoding mismatch for {text} {s['scheme_id']}")
                cache_lines[s["scheme_id"]] = (dv, vocab)
            dv, vocab = cache_lines[s["scheme_id"]]
            novowel = L.endswith("-novowel")
            tlines, sg, line_level = [], [], False
            for ul in dv:
                pairs = truth[ul.locus_id]
                if isinstance(pairs, tuple):  # line-level truth (verbose, slotted)
                    line_level = True
                    _, t, toks = pairs
                    if novowel:
                        t = "".join(ch for ch in t if ch not in VOWELS)
                    tlines.append(t)
                    if us.nulls == "line_edges":
                        kept = sum(len(x) for x in toks[1:-1]) / max(sum(len(x) for x in toks), 1)
                        sg.append(len(t) * kept)
                    else:
                        sg.append(None)
                    continue
                sg.append(None)
                if us.nulls == "line_edges":
                    pairs = pairs[1:-1]
                ws = [p[1] for p in pairs]
                if us.order == "reverse_tokens":
                    ws = [w[::-1] for w in ws]
                t = "".join(ws)
                if novowel:
                    t = "".join(ch for ch in t if ch not in VOWELS)
                tlines.append(t)
            key = keys[f"{a3s}__{L}"]
            assert len(key["maps"]) == 1, "multi-group key"
            m = next(iter(key["maps"].values()))
            dec = decode(m, inp["dev_lines"])
            acc, dist, tot = pooled_acc(dec, tlines, sg)
            # baseline: permute letter values among non-space units
            ks = [u for u, v in m.items() if v and v != " "]
            vals = [m[u] for u in ks]
            bl = []
            for _ in range(N_PERM):
                pv = rng.permutation(len(vals))
                pm = dict(m)
                for u, j in zip(ks, pv):
                    pm[u] = vals[j]
                bl.append(pooled_acc(decode(pm, inp["dev_lines"]), tlines, sg)[0])
            rec = {"a3_scheme": a3s, "L_star": L, "pass": is_pass, "null_excess": float(r["null_excess"]),
                   "G": float(r["G"]), "accuracy": acc, "lev_sum": dist, "len_sum": tot,
                   "baseline_mean": float(np.mean(bl)), "baseline_sd": float(np.std(bl, ddof=1)),
                   "baseline_max": float(np.max(bl)), "excess": acc - float(np.mean(bl)),
                   "n_dev_lines": len(dec), "decoded_letters": sum(map(len, dec)),
                   "truth_letters": sum(map(len, tlines)), "novowel": novowel,
                   "truth_mode": ("line-level" + ("+semiglobal" if us.nulls == "line_edges" else "")
                                  + ("+reverse_tokens-NOT-applied" if us.order == "reverse_tokens" else ""))
                   if line_level else "per-token"}
            # exact per-unit check: grouping none on homophonic plants (one composite glyph = one letter)
            if us.grouping == "none" and kmeta["family"] == "homophonic":
                ok = n = 0
                for ul, ints in zip(dv, inp["dev_lines"]):
                    pairs = truth[ul.locus_id]
                    if us.nulls == "line_edges":
                        pairs = pairs[1:-1]
                    letters = [ch for _, w in pairs for ch in (w[::-1] if us.order == "reverse_tokens" else w)]
                    if novowel:
                        letters = [ch if ch not in VOWELS else "" for ch in letters]
                    units_nospace = [x for x, u in zip(ints, ul.units) if u != SPACE]
                    if len(units_nospace) != len(letters):
                        continue
                    for x, ch in zip(units_nospace, letters):
                        if novowel and ch == "":
                            continue
                        n += 1
                        ok += (m.get(str(x)) or "") == ch
                rec["exact_per_unit_accuracy"] = ok / max(n, 1)
                rec["exact_per_unit_n"] = n
            pd["cells"].append(rec)
            if is_pass:
                acc_out[text][a3s] = acc
            print(f"{text:30s} {a3s:45s} {L:20s} pass={is_pass!s:5s} acc={acc:.3f} base={np.mean(bl):.3f}"
                  + (f" exact={rec['exact_per_unit_accuracy']:.3f}" if "exact_per_unit_accuracy" in rec else ""),
                  flush=True)
        details["plants"][text] = pd
        save(a.part, acc_out, details)
    details["seconds"] = time.time() - T0
    save(a.part, acc_out, details)
    print(f"done in {details['seconds']:.0f}s", flush=True)


if __name__ == "__main__":
    main()
