"""Shared helpers for the R-A3 red-team scripts. Scores and unit->letter maps only; no decoded text."""
from __future__ import annotations

import gzip
import json
import os
import sys
from collections import Counter
from pathlib import Path

os.environ.setdefault("NUMBA_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "src", ROOT / "experiments" / "A3"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

HERE = Path(__file__).resolve().parent
SEED = 408
MS_SCHEMES = {"bpe64__drop-lm-spaced__edges-keep__as_written": "latin-novowel",
              "bpe16__drop-lm-spaced__edges-keep__as_written": "old_french-novowel",
              "bpe32__drop-lm-spaced__edges-keep__as_written": "old_french-novowel"}


def load_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def dump_json(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    t = p.with_suffix(p.suffix + ".tmp")
    t.write_text(json.dumps(obj, indent=1, default=str), encoding="utf-8", newline="")
    t.replace(p)


def text_pages(text: str):
    from voynich.data import load_pages, pages_from_json
    if text == "ms_fit":
        return load_pages("fit")
    if text.startswith("plant_"):
        return pages_from_json((ROOT / "data/processed/plants" / f"{text}.pages.json").read_bytes())
    if text.startswith("null_tokmarkov"):
        return pages_from_json((HERE / "nulls" / f"{text}.pages.json").read_bytes())
    if text.startswith("null_"):
        return pages_from_json((ROOT / "data/processed/nulls" / f"{text}.pages.json").read_bytes())
    raise ValueError(text)


def cell(a3_scheme: str, model: str) -> dict:
    cj = load_json(ROOT / "experiments/A3/cells.json")
    return next(c for c in cj["cells"] if c["a3_scheme"] == a3_scheme and c["model"] == model)


def unit_scheme(a3_scheme: str):
    from make_inputs import a3_schemes
    from voynich.units.scheme import UnitScheme
    lab = {s["a3_scheme"]: s for s in a3_schemes()}
    return UnitScheme.from_dict(lab[a3_scheme]["unit_scheme"])


def encode(us, train_pages, other_pages_list):
    """Fit scheme on train_pages; vocab by train frequency (as make_inputs). Returns train ids, list of ids for
    each page-list in other_pages_list, vocab (unit names, kept only in memory), space id."""
    from voynich.units.scheme import SPACE, apply, fit
    st = fit(us, train_pages)
    tr_ul = [ul for ul in apply(us, st, train_pages) if ul.units]
    c = Counter(u for ul in tr_ul for u in ul.units)
    vocab = [u for u, _ in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))]
    idx = {u: i for i, u in enumerate(vocab)}
    V = len(vocab)
    tr = [[idx[u] for u in ul.units] for ul in tr_ul]
    others = []
    for pl in other_pages_list:
        others.append([[idx.get(u, V) for u in ul.units] for ul in apply(us, st, pl) if ul.units])
    return tr, others, vocab, idx.get(SPACE), st


def lm_for(lm_file: str):
    from voynich.solvers.lm_dense import load_dense
    return load_dense(str(ROOT / "data/processed/lm_dense" / lm_file))
