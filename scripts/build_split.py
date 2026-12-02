"""Build the canonical pages and the frozen bifolio split (prereg/TOKENISATION.yaml).

This is the ONLY place in the project that parses the raw transliteration. Outputs:

* ``data/split_manifest.json``                       (committed; no page text)
* ``data/processed/pages.canonical.fit.json``        (not committed)
* ``data/processed/pages.canonical.validation.json`` (not committed)
* ``.lab/locked/locked.canonical.enc``               (Fernet blob; never plaintext)
* key: ``~/.voynich-lab/locked.key``                 (outside the repo; reused if present)

Deterministic: a second run gives byte-identical manifest and processed files. Fernet tokens
carry a random IV, so the blob is rewritten only when its decrypted content would change.

Usage: ``uv run python scripts/build_split.py``
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from voynich.data import pages_to_json  # noqa: E402
from voynich.types import Page  # noqa: E402

RAW_PATH = REPO_ROOT / "data" / "raw" / "ZL3b-n.txt"
RAW_SHA256 = "bf5b6d4ac1e3a51b1847a9c388318d609020441ccd56984c901c32b09beccafc"
PREREG = REPO_ROOT / "prereg" / "TOKENISATION.yaml"
MANIFEST_PATH = REPO_ROOT / "data" / "split_manifest.json"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
LOCKED_BLOB = REPO_ROOT / ".lab" / "locked" / "locked.canonical.enc"
KEY_PATH = Path.home() / ".voynich-lab" / "locked.key"

SPLITS = ("fit", "validation", "locked")
MIN_STRATUM = 3
NO_LANG = "none"


# ---------------------------------------------------------------------------------------------
# helpers


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load_prereg(path: Path = PREREG) -> dict:
    with path.open("r", encoding="utf-8", newline="") as fh:
        return yaml.safe_load(fh)


def canonical_config(canon: dict):
    """Map the YAML ``canonical`` block onto a TokeniseConfig (every key is consumed)."""
    from voynich.ivtff.tokenise import ALL_KINDS, TokeniseConfig

    known = {"transliteration", "uncertain_space", "alternative", "ligature", "rare_glyph",
             "unreadable", "breaks", "break_sep", "kinds", "include_nonexistent",
             "drop_empty_loci", "drop_empty_pages"}
    extra = set(canon) - known
    if extra:
        raise ValueError(f"unhandled keys in canonical block: {sorted(extra)}")
    kinds = canon["kinds"]
    kinds = ALL_KINDS if kinds == "all" else frozenset(kinds)
    return TokeniseConfig(
        uncertain_space=canon["uncertain_space"],
        alternative=canon["alternative"],
        ligature=canon["ligature"],
        rare_glyph=canon["rare_glyph"],
        unreadable=canon["unreadable"],
        breaks=canon["breaks"],
        break_sep=canon["break_sep"],
        kinds=kinds,
        include_nonexistent=bool(canon["include_nonexistent"]),
        drop_empty_loci=bool(canon["drop_empty_loci"]),
        drop_empty_pages=bool(canon["drop_empty_pages"]),
    )


def page_ntok(p: Page) -> int:
    return sum(len(l.tokens) for l in p.loci)


def bifolio_sort_key(b: str) -> tuple:
    q, _, n = b.partition("-")
    return (q, int(n) if n.isdigit() else 10**6, n)


# ---------------------------------------------------------------------------------------------
# split logic (pure; tested in tests/test_data_split.py)


def stratum_label(currier: str | None, section: str) -> str:
    return f"{currier or NO_LANG}/{section}"


def bifolio_strata(pages: list[Page]) -> dict[str, str]:
    """bifolio -> majority (currier, section) stratum by tokens; ties -> sorted label."""
    tok: dict[str, Counter] = defaultdict(Counter)
    for p in pages:
        tok[p.bifolio][stratum_label(p.currier, p.section)] += page_ntok(p)
    out = {}
    for b, c in tok.items():
        best = max(c.values())
        out[b] = sorted(k for k, v in c.items() if v == best)[0]
    return out


def merge_strata(strata: dict[str, str]) -> tuple[dict[str, str], list[dict]]:
    """Merge any stratum with < MIN_STRATUM bifolios into the nearest one by section.

    Nearest = (1) another stratum with the same section (the largest; ties by label); else
    (2) another stratum with the same Currier language (largest); else (3) the largest stratum.
    Smallest stratum first (ties by label); repeat until none is small or one is left.
    Merged strata keep the target's label.
    """
    cur = dict(strata)
    merges: list[dict] = []
    while True:
        members: dict[str, list[str]] = defaultdict(list)
        for b, s in cur.items():
            members[s].append(b)
        small = sorted((len(v), k) for k, v in members.items() if len(v) < MIN_STRATUM)
        if not small or len(members) == 1:
            return cur, merges
        _, src = small[0]
        lang, sec = src.split("/", 1)
        others = [k for k in members if k != src]

        def pick(cands: list[str]) -> str:
            return sorted(cands, key=lambda k: (-len(members[k]), k))[0]

        same_sec = [k for k in others if k.split("/", 1)[1] == sec]
        same_lang = [k for k in others if k.split("/", 1)[0] == lang]
        if same_sec:
            dst, rule = pick(same_sec), "same section"
        elif same_lang:
            dst, rule = pick(same_lang), "same language (no stratum with this section)"
        else:
            dst, rule = pick(others), "largest stratum (no same section or language)"
        merges.append({"from": src, "into": dst, "rule": rule,
                       "bifolios": sorted(members[src], key=bifolio_sort_key)})
        for b in members[src]:
            cur[b] = dst


GAP_MODES = ("relative", "absolute")
DEFAULT_GAP = "relative"


def assign_splits(
    strata: dict[str, str], tokens: dict[str, int], shares: dict[str, float], seed: int,
    gap: str = DEFAULT_GAP,
) -> dict[str, str]:
    """Within each stratum (sorted by label), order bifolios with one default_rng(seed) stream
    (permutation of the bifolios in bifolio order) and give each to the split furthest below its
    target token share of the stratum (ties: fit, validation, locked).

    "Furthest below" is ambiguous in the YAML. ``gap="relative"`` (default) measures it as a
    fraction of the target, (target - share) / target, i.e. the split with the lowest fill ratio;
    ``gap="absolute"`` uses target - share. The absolute reading was tried first and gave overall
    token shares 46.3 / 33.8 / 19.9 %, outside the PI's +-5-point acceptance check; the relative
    reading gives 49.8 / 21.9 / 28.3 %. See experiments/W1-g/worklog.md."""
    if gap not in GAP_MODES:
        raise ValueError(f"gap must be one of {GAP_MODES}")
    rng = np.random.default_rng(seed)
    out: dict[str, str] = {}
    members: dict[str, list[str]] = defaultdict(list)
    for b, s in strata.items():
        members[s].append(b)
    for s in sorted(members):
        bs = sorted(members[s], key=bifolio_sort_key)
        total = sum(tokens[b] for b in bs)
        got = {k: 0 for k in SPLITS}
        for i in rng.permutation(len(bs)):
            b = bs[int(i)]
            d = {k: shares[k] - (got[k] / total if total else 0.0) for k in SPLITS}
            if gap == "relative":
                d = {k: d[k] / shares[k] for k in SPLITS}
            best = max(d.values())
            k = next(k for k in SPLITS if d[k] == best)
            out[b] = k
            got[k] += tokens[b]
    return out


# ---------------------------------------------------------------------------------------------
# I/O


def git_commit() -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True,
                           text=True, timeout=30)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def write_bytes_if_changed(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and path.read_bytes() == data:
        return
    path.write_bytes(data)


def get_or_make_key(key_path: Path) -> bytes:
    from cryptography.fernet import Fernet

    if key_path.is_file():
        return key_path.read_bytes().strip()
    key_path.parent.mkdir(parents=True, exist_ok=True)
    key = Fernet.generate_key()
    key_path.write_bytes(key)
    return key


def write_locked_blob(plain: bytes, blob_path: Path, key_path: Path) -> None:
    """Encrypt ``plain`` to ``blob_path``; skip if the existing blob already decrypts to it."""
    from cryptography.fernet import Fernet, InvalidToken

    f = Fernet(get_or_make_key(key_path))
    if blob_path.is_file():
        try:
            if f.decrypt(blob_path.read_bytes()) == plain:
                return
        except InvalidToken:
            pass
    blob_path.parent.mkdir(parents=True, exist_ok=True)
    blob_path.write_bytes(f.encrypt(plain))


def dumps(obj) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=False) + "\n").encode("utf-8")


def build(raw_path: Path = RAW_PATH, key_path: Path = KEY_PATH, gap: str = DEFAULT_GAP) -> dict:
    from voynich.ivtff.parser import parse_ivtff
    from voynich.ivtff.tokenise import to_pages

    digest = sha256_file(raw_path)
    if digest != RAW_SHA256:
        raise SystemExit(f"refusing to run: {raw_path.name} sha256 {digest} != {RAW_SHA256}")
    pre = load_prereg()
    canon = pre["canonical"]
    sp = pre["split"]
    seed = int(sp["seed"])
    shares = {k: float(sp["shares"][k]) for k in SPLITS}
    cfg = canonical_config(canon)
    pages = to_pages(parse_ivtff(raw_path), cfg)

    tokens: dict[str, int] = Counter()
    folios: dict[str, list[str]] = defaultdict(list)
    for p in pages:
        tokens[p.bifolio] += page_ntok(p)
        folios[p.bifolio].append(p.folio)
    raw_strata = bifolio_strata(pages)
    strata, merges = merge_strata(raw_strata)
    assignment = assign_splits(strata, tokens, shares, seed, gap=gap)

    bif_order = sorted(tokens, key=bifolio_sort_key)
    table = [
        {"bifolio": b, "split": assignment[b], "stratum": strata[b],
         "majority_stratum": raw_strata[b], "folios": folios[b], "tokens": int(tokens[b])}
        for b in bif_order
    ]
    table_hash = sha256_bytes(json.dumps(table, ensure_ascii=False, sort_keys=True,
                                         separators=(",", ":")).encode("utf-8"))

    by_split: dict[str, list[Page]] = {k: [] for k in SPLITS}
    for p in pages:
        by_split[assignment[p.bifolio]].append(p)
    totals = {
        k: {"bifolios": len({p.bifolio for p in v}), "pages": len(v),
            "loci": sum(len(p.loci) for p in v), "tokens": sum(page_ntok(p) for p in v)}
        for k, v in by_split.items()
    }
    all_tok = sum(t["tokens"] for t in totals.values())
    for k in SPLITS:
        totals[k]["token_share"] = round(totals[k]["tokens"] / all_tok, 4)
    strat_tab = {}
    for s in sorted(set(strata.values())):
        bs = [b for b in bif_order if strata[b] == s]
        tot = sum(tokens[b] for b in bs)
        row = {"bifolios": len(bs), "tokens": tot}
        for k in SPLITS:
            kb = [b for b in bs if assignment[b] == k]
            kt = sum(tokens[b] for b in kb)
            row[k] = {"bifolios": len(kb), "tokens": kt, "share": round(kt / tot, 4) if tot else 0.0}
        strat_tab[s] = row

    # metadata counts per split (pages / tokens by Currier language, section, hand); no text
    def _counts(attr: str) -> dict:
        out = {}
        for k in SPLITS:
            c_p: Counter = Counter()
            c_t: Counter = Counter()
            for p in by_split[k]:
                v = getattr(p, attr) or NO_LANG
                c_p[v] += 1
                c_t[v] += page_ntok(p)
            out[k] = {v: {"pages": c_p[v], "tokens": c_t[v]} for v in sorted(c_p)}
        return out

    covariates = {"currier": _counts("currier"), "section": _counts("section"),
                  "hand": _counts("hand")}
    blobs = {k: pages_to_json(by_split[k]) for k in SPLITS}
    manifest = {
        "about": "Frozen bifolio split (prereg/TOKENISATION.yaml). Built by scripts/build_split.py.",
        "seed": seed,
        "transliteration": canon["transliteration"],
        "raw_file": "data/raw/" + raw_path.name,
        "raw_sha256": digest,
        "prereg_sha256": sha256_file(PREREG),
        "tokenisation": dict(canon),
        "shares_target": shares,
        "assignment_rule": {
            "rng": f"numpy.random.default_rng({seed}); one stream; strata in sorted label order; "
                   "rng.permutation over the stratum's bifolios in bifolio order",
            "gap": gap,
            "gap_definition": "(target - share) / target" if gap == "relative" else "target - share",
            "ties": list(SPLITS),
        },
        "min_stratum_bifolios": MIN_STRATUM,
        "stratum_merges": merges,
        "assignment_sha256": table_hash,
        "processed_sha256": {
            "pages.canonical.fit.json": sha256_bytes(blobs["fit"]),
            "pages.canonical.validation.json": sha256_bytes(blobs["validation"]),
            "locked.canonical (plaintext, encrypted at .lab/locked/locked.canonical.enc)":
                sha256_bytes(blobs["locked"]),
        },
        "totals": totals,
        "strata": strat_tab,
        "covariates_by_split": covariates,
        "folio_split": {f: r["split"] for r in table for f in r["folios"]},
        "bifolios": table,
    }

    write_bytes_if_changed(PROCESSED_DIR / "pages.canonical.fit.json", blobs["fit"])
    write_bytes_if_changed(PROCESSED_DIR / "pages.canonical.validation.json", blobs["validation"])
    write_locked_blob(blobs["locked"], LOCKED_BLOB, key_path)
    write_bytes_if_changed(MANIFEST_PATH, dumps(manifest))
    return manifest


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gap", choices=GAP_MODES, default=DEFAULT_GAP)
    args = ap.parse_args(argv)
    m = build(gap=args.gap)
    # print only counts and hashes; never page text, never the key
    print(json.dumps({"assignment_sha256": m["assignment_sha256"], "totals": m["totals"],
                      "merges": [(x["from"], x["into"]) for x in m["stratum_merges"]]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
