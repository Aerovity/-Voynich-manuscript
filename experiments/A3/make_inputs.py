"""A3-prep: integer unit-line inputs for the A3 grid (prereg/A3.yaml, committed at 05aef27).

For every TEXT (manuscript fit split, the 10 nulls, every plant set found on disk) and every unit scheme of
A3, for inner fold ``--fold``: split pages train/dev, fit the scheme on train, apply to train and dev,
integer-code the units on the training stream and write one gzip JSON per (text, scheme, fold) under
data/processed/a3_inputs/<fold>/<text>/<scheme_id>.json.gz, plus experiments/A3/inputs_index.json.

Split of synthetic texts: every null/plant file copies the fit page skeleton page by page
(``plants.fill_skeleton``: page i of the set = page i of load_pages("fit"), same bifolio and loci; checked
here, the script stops if it does not hold). ``inner_split`` is run on the fit pages and a synthetic page
goes to train/dev by its position, so all texts share the same train/dev page positions.

Schemes: 72 A3 schemes = grouping (6) x spacing triple (3) x line_edges (2) x order (2); scope
kinds:paragraph, view composite, rare units pooled at min_count=5. The spacing triples [drop, none,
nospace] and [drop, lm, spaced] use the same UnitScheme (spaces=drop), so there are 48 distinct unit
streams per text; the index lists all 72 A3 scheme labels, each pointing at its (shared) file.

Nulls (prereg): 4 within-line token shuffles, 4 within-token glyph Markov, 2 token-bag. Replicate r=0 is the
W2-h2 file null_<kind>.pages.json (rng seed [408, 100+i]); replicates r>=1 are generated here as
null_<kind>_r<r>.pages.json with rng seed [408+r, 100+i] (i = index of kind in nulls.NULL_KINDS, as in W2-h2).

Usage: uv run python experiments/A3/make_inputs.py [--fold 0] [--texts substr1,substr2] [--workers 4]
Re-runnable: existing files are skipped (their index entries are rebuilt from the files).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

from voynich.data import data_hashes, load_pages, pages_from_json, pages_to_json  # noqa: E402
from voynich.harness import nulls as N  # noqa: E402
from voynich.harness.cell import inner_split  # noqa: E402
from voynich.units.scheme import SPACE, UnitScheme, apply, fit  # noqa: E402

SEED = 408
MIN_COUNT = 5
SCOPE = ("kinds:paragraph",)
GROUPINGS = ["none", "bpe:8", "bpe:16", "bpe:32", "bpe:64", "slots"]
SPACINGS = [("unit", "fixed", "spaced"), ("drop", "none", "nospace"), ("drop", "lm", "spaced")]
LINE_EDGES = {"keep": "none", "drop": "line_edges"}
ORDERS = ["as_written", "reverse_tokens"]
NULL_PLAN = {"line_shuffle": 4, "glyph_markov": 4, "token_bag": 2}
NULL_DIR = ROOT / "data" / "processed" / "nulls"
PLANT_DIR = ROOT / "data" / "processed" / "plants"
OUT_DIR = ROOT / "data" / "processed" / "a3_inputs"
INDEX = ROOT / "experiments" / "A3" / "inputs_index.json"


def a3_schemes() -> list[dict]:
    """The 72 A3 schemes: label, spacing triple, UnitScheme."""
    out = []
    for g in GROUPINGS:
        for sp in SPACINGS:
            for le, nl in LINE_EDGES.items():
                for o in ORDERS:
                    us = UnitScheme("composite", g, sp[0], nl, o, SCOPE, min_count=MIN_COUNT)
                    label = f"{g.replace(':', '')}__{'-'.join(sp)}__edges-{le}__{o}"
                    out.append({"a3_scheme": label, "spacing": list(sp), "line_edges": le, "grouping": g,
                                "order": o, "scheme_id": us.scheme_id, "unit_scheme": us.to_dict()})
    assert len(out) == 72 and len({s["a3_scheme"] for s in out}) == 72
    return out


def ensure_nulls(fit_pages) -> None:
    kinds = list(N.NULL_KINDS)
    for kind, n in NULL_PLAN.items():
        i = kinds.index(kind)
        for r in range(1, n):
            p = NULL_DIR / f"null_{kind}_r{r}.pages.json"
            if p.exists():
                continue
            pages = N.NULL_KINDS[kind](fit_pages, np.random.default_rng([SEED + r, 100 + i]),
                                       prefix=f"null_{kind}_r{r}")
            p.write_bytes(pages_to_json(pages))
            print(f"wrote {p.name} (seed [{SEED + r}, {100 + i}])", flush=True)


def texts_on_disk() -> dict[str, Path | None]:
    t: dict[str, Path | None] = {"ms_fit": None}
    for kind, n in NULL_PLAN.items():
        t[f"null_{kind}"] = NULL_DIR / f"null_{kind}.pages.json"
        for r in range(1, n):
            t[f"null_{kind}_r{r}"] = NULL_DIR / f"null_{kind}_r{r}.pages.json"
    for p in sorted(PLANT_DIR.glob("plant_*.pages.json")):
        t[p.name[: -len(".pages.json")]] = p
    return t


def split_like_fit(pages, fit_pages, fold: int):
    if len(pages) != len(fit_pages):
        raise ValueError("text does not copy the fit skeleton (page count)")
    for p, q in zip(pages, fit_pages):
        if p.bifolio != q.bifolio or len(p.loci) != len(q.loci):
            raise ValueError(f"text does not copy the fit skeleton at {p.folio}")
    _, dev = inner_split(fit_pages, seed=SEED, fold=fold)
    dev_f = {p.folio for p in dev}
    is_dev = [q.folio in dev_f for q in fit_pages]
    return ([p for p, d in zip(pages, is_dev) if not d], [p for p, d in zip(pages, is_dev) if d],
            sorted(i for i, d in enumerate(is_dev) if d))


def _sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


_CACHE: dict = {}


def _pages_cached(key: str | None):
    if key not in _CACHE:
        _CACHE[key] = load_pages("fit") if key is None else pages_from_json(Path(key).read_bytes())
    return _CACHE[key]


def make_one(text: str, text_path: str | None, us_dict: dict, fold: int, meta: dict) -> dict:
    us = UnitScheme.from_dict(us_dict)
    out = OUT_DIR / f"fold{fold}" / text / f"{us.scheme_id}.json.gz"
    if not out.exists():
        fit_pages = _pages_cached(None)
        pages = _pages_cached(text_path)
        train_p, dev_p, dev_pos = split_like_fit(pages, fit_pages, fold)
        st = fit(us, train_p)
        tr = [ul.units for ul in apply(us, st, train_p) if ul.units]
        dv = [ul.units for ul in apply(us, st, dev_p) if ul.units]
        from collections import Counter
        c = Counter(u for ln in tr for u in ln)
        vocab = [u for u, _ in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))]
        idx = {u: i for i, u in enumerate(vocab)}
        V = len(vocab)
        rec = {"text": text, "fold": fold, "scheme_id": us.scheme_id, "unit_scheme": us.to_dict(),
               "n_units": V, "space_unit": idx.get(SPACE), "dev_page_positions": dev_pos,
               "train_lines": [[idx[u] for u in ln] for ln in tr],
               "dev_lines": [[idx.get(u, V) for u in ln] for ln in dv],
               "vocab_len": [len(u) for u in vocab], "n_pooled_types": st.get("n_pooled_types"),
               **meta}
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".tmp")
        with gzip.open(tmp, "wt", encoding="utf-8", newline="") as f:  # vocab strings deliberately not stored
            json.dump(rec, f, separators=(",", ":"))
        tmp.replace(out)
    with gzip.open(out, "rt", encoding="utf-8") as f:
        rec = json.load(f)
    return {"text": text, "scheme_id": us.scheme_id, "fold": fold, "path": str(out.relative_to(ROOT)).replace("\\", "/"),
            "n_train_units": sum(map(len, rec["train_lines"])), "n_dev_units": sum(map(len, rec["dev_lines"])),
            "n_train_lines": len(rec["train_lines"]), "n_dev_lines": len(rec["dev_lines"]),
            "n_unit_types": rec["n_units"], "space_unit": rec["space_unit"],
            "n_dev_unk": sum(int(x == rec["n_units"]) for ln in rec["dev_lines"] for x in ln),
            "bytes": out.stat().st_size, "sha256": _sha_file(out)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fold", type=int, default=0)
    ap.add_argument("--texts", default="", help="comma-separated text names; a trailing * matches a prefix (e.g. plant_*)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--schemes", default="", help="optional JSON file with a 'schemes' list of {a3_scheme} "
                    "(e.g. experiments/A3/results/stability_schemes.json): only their unit streams are built")
    ap.add_argument("--max-seconds", type=float, default=270.0,
                    help="stop submitting/collecting after this many seconds; re-run to finish (files are skipped)")
    a = ap.parse_args()
    t0 = time.time()
    fit_pages = load_pages("fit")
    ensure_nulls(fit_pages)
    texts = texts_on_disk()
    if a.texts:
        keys = [k.strip() for k in a.texts.split(",") if k.strip()]
        texts = {t: p for t, p in texts.items()
                 if any(t == k or (k.endswith("*") and t.startswith(k[:-1])) for k in keys)}
    from voynich.harness.cell import _git_commit
    dh = data_hashes()
    meta = {"seed": SEED, "git_commit": _git_commit(), "data_hashes": dh}
    schemes = a3_schemes()
    if a.schemes:
        want = {x["a3_scheme"] for x in json.loads((ROOT / a.schemes).read_text(encoding="utf-8"))["schemes"]}
        unknown = want - {s["a3_scheme"] for s in schemes}
        if unknown:
            raise SystemExit(f"unknown A3 schemes {sorted(unknown)}")
        uniq = {s["scheme_id"]: s["unit_scheme"] for s in schemes if s["a3_scheme"] in want}
    else:
        uniq = {s["scheme_id"]: s["unit_scheme"] for s in schemes}
    jobs = [(t, None if p is None else str(p), us, a.fold, meta) for t, p in texts.items() for us in uniq.values()]
    print(f"{len(texts)} texts x {len(uniq)} unit schemes = {len(jobs)} files (fold {a.fold})", flush=True)
    from concurrent.futures import as_completed
    rows, timed_out = [], False
    ex = ProcessPoolExecutor(max_workers=min(a.workers, 4))
    futs = [ex.submit(make_one, *j) for j in jobs]
    for f in as_completed(futs):
        rows.append(f.result())
        if time.time() - t0 > a.max_seconds:
            timed_out = True
            break
    ex.shutdown(wait=True, cancel_futures=True)
    rows += [f.result() for f in futs if f.done() and not f.cancelled() and f.result() not in rows]
    if timed_out:
        print(f"TIME LIMIT {a.max_seconds}s reached: {len(rows)}/{len(jobs)} files; re-run to finish", flush=True)
    # merge into the index (entries of other texts/folds are kept)
    idx = json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else {"entries": []}
    new = {(r["text"], r["scheme_id"], r["fold"]): r for r in rows}
    entries = [e for e in idx["entries"] if (e["text"], e["scheme_id"], e["fold"]) not in new] + list(new.values())
    entries.sort(key=lambda e: (e["fold"], e["text"], e["scheme_id"]))
    idx = {"seed": SEED, "git_commit": meta["git_commit"], "data_hashes": dh, "min_count": MIN_COUNT,
           "split": "fit; synthetic texts split by fit page position (inner_split seed 408, k=5)",
           "a3_schemes": schemes, "texts": sorted({e["text"] for e in entries}),
           "n_files": len(entries), "bytes_total": sum(e["bytes"] for e in entries), "entries": entries}
    INDEX.write_text(json.dumps(idx, indent=1), encoding="utf-8", newline="")
    print(f"done in {time.time() - t0:.1f}s; index has {len(entries)} files, {idx['bytes_total'] / 1e6:.1f} MB",
          flush=True)


if __name__ == "__main__":
    main()
