"""W1-a: build summary.json, charset_report.json and tokenisation_options.md.

Run: uv run python experiments/W1-a/make_reports.py
Deterministic (no randomness; seed recorded for the lab convention).
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from voynich.ivtff.parser import locus_kind, parse_ivtff
from voynich.ivtff.tokenise import TokeniseConfig, TokeniseStats, to_pages
from voynich.paths import RAW_DIR, REPO_ROOT

OUT = Path(__file__).resolve().parent
FILES = ["ZL3b-n.txt", "IT2a-n.txt", "RF1b-e.txt"]
SEED = 408


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def git_commit() -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True,
                           text=True, check=True)
        return r.stdout.strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def counts(pages):
    toks = [t for p in pages for lc in p.loci for t in lc.tokens]
    return len(toks), len(set(toks))


def element_kinds(f):
    c: Counter = Counter()

    def walk(els):
        for e in els:
            c[e.kind] += 1
            for o in e.options:
                walk(o)
    for lc in f.loci():
        walk(lc.elements)
    return dict(sorted(c.items()))


def main() -> None:
    parsed = {fn: parse_ivtff(RAW_DIR / fn) for fn in FILES}
    hashes = {fn: sha256(RAW_DIR / fn) for fn in FILES}
    zl = parsed["ZL3b-n.txt"]
    default = TokeniseConfig()
    st = TokeniseStats()
    pages = to_pages(zl, default, st)

    by_kind = Counter(locus_kind(lc.locus_type) for lc in zl.loci())
    by_type = Counter(lc.locus_type for lc in zl.loci())
    n_tok, n_typ = counts(pages)
    unc = {}
    for opt in ("separator", "join", "marker"):
        t, y = counts(to_pages(zl, TokeniseConfig(uncertain_space=opt)))
        unc[opt] = {"tokens": t, "types": y}
    bif = defaultdict(list)
    for p in pages:
        bif[p.bifolio].append(p.folio)
    lxi = Counter(f"{p.currier}|{p.section}" for p in pages)
    sections = sorted({p.section for p in pages})
    langs = sorted({str(p.currier) for p in pages})
    table = {lang: {s: lxi.get(f"{lang}|{s}", 0) for s in sections} for lang in langs}
    text_pages = sum(1 for p in pages if any(lc.tokens for lc in p.loci))
    tokens_by_kind = Counter()
    for p in pages:
        for lc in p.loci:
            tokens_by_kind[locus_kind(lc.locus_type)] += len(lc.tokens)
    seps = Counter(s for p in pages for lc in p.loci for s in lc.seps)

    summary = {
        "task": "W1-a",
        "file": "ZL3b-n.txt",
        "sha256": hashes["ZL3b-n.txt"],
        "git_commit": git_commit(),
        "seed": SEED,
        "header": dataclasses.asdict(zl.header),
        "parser_warnings": len(zl.warnings),
        "pages": len(pages),
        "pages_with_text": text_pages,
        "loci": len(zl.loci()),
        "loci_by_kind": dict(sorted(by_kind.items())),
        "loci_by_type": dict(sorted(by_type.items())),
        "loci_by_locator": dict(sorted(Counter(lc.unit_flag for lc in zl.loci()).items())),
        "default_config": dataclasses.asdict(default) | {"kinds": sorted(default.kinds)},
        "tokens_default": n_tok,
        "types_default": n_typ,
        "tokens_by_kind_default": dict(sorted(tokens_by_kind.items())),
        "separators_default": dict(seps),
        "tokens_by_uncertain_space": unc,
        "empty_tokens_default": st.empty_tokens,
        "bifolios": len(bif),
        "pages_per_bifolio": {k: len(v) for k, v in bif.items()},
        "bifolio_folios": dict(bif),
        "pages_per_bifolio_distribution": dict(sorted(Counter(len(v) for v in bif.values()).items())),
        "page_variable_counts": dict(sorted(Counter(k for p in zl.pages for k in p.variables).items())),
        "pages_by_currier_x_section": table,
        "pages_by_hand": dict(sorted(Counter(str(p.hand) for p in pages).items())),
        "element_kinds": element_kinds(zl),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8", newline="")

    # ---- charset report: every character surviving the DEFAULT tokenisation, per file ----
    charset = {"config": "TokeniseConfig() defaults", "git_commit": summary["git_commit"],
               "seed": SEED, "files": {}}
    for fn, f in parsed.items():
        pg = to_pages(f, default)
        cc = Counter(ch for p in pg for lc in p.loci for t in lc.tokens for ch in t)
        rare = Counter(e.raw for lc in f.loci() for e in _walk(lc.elements) if e.kind == "RARE")
        charset["files"][fn] = {
            "sha256": hashes[fn],
            "alphabet": f.header.alphabet,
            "parser_warnings": len(f.warnings),
            "pages": len(pg),
            "loci": len(f.loci()),
            "tokens": sum(len(lc.tokens) for p in pg for lc in p.loci),
            "chars": {repr(k)[1:-1]: v for k, v in sorted(cc.items(), key=lambda kv: -kv[1])},
            "rare_glyph_codes": dict(sorted(rare.items())),
            "element_kinds": element_kinds(f),
        }
    (OUT / "charset_report.json").write_text(json.dumps(charset, indent=1), encoding="utf-8",
                                             newline="")

    # ---- one-at-a-time option sweep on ZL3b ----
    variants = [
        ("uncertain_space", "join"), ("uncertain_space", "marker"),
        ("alternative", "second"), ("alternative", "drop_token"), ("alternative", "keep"),
        ("ligature", "strip"),
        ("rare_glyph", "placeholder"), ("rare_glyph", "char"), ("rare_glyph", "drop_token"),
        ("unreadable", "drop_token"),
        ("breaks", "line_break"), ("breaks", "ignore"),
        ("kinds", frozenset({"paragraph"})), ("kinds", frozenset({"label"})),
        ("kinds", frozenset({"circular", "radial"})),
        ("include_nonexistent", False),
    ]
    rows = []
    for name, val in variants:
        s2 = TokeniseStats()
        t, y = counts(to_pages(zl, dataclasses.replace(default, **{name: val}), s2))
        v = sorted(val) if isinstance(val, frozenset) else val
        rows.append((name, v, t, y, t - n_tok, y - n_typ, dict(s2.tokens_dropped)))
    # a "cleaned" combination for reference (not a recommendation)
    clean = TokeniseConfig(ligature="strip", rare_glyph="drop_token", unreadable="drop_token",
                           alternative="first", kinds=frozenset({"paragraph"}))
    ct, cy = counts(to_pages(zl, clean))
    (OUT / "option_sweep.json").write_text(json.dumps({
        "file": "ZL3b-n.txt", "sha256": hashes["ZL3b-n.txt"], "git_commit": summary["git_commit"],
        "default": {"tokens": n_tok, "types": n_typ},
        "variants": [dict(option=r[0], value=r[1], tokens=r[2], types=r[3], d_tokens=r[4],
                          d_types=r[5], dropped=r[6]) for r in rows],
        "reference_combination": {"config": "ligature=strip rare=drop_token unreadable=drop_token "
                                  "alternative=first kinds={paragraph}",
                                  "tokens": ct, "types": cy},
    }, indent=1), encoding="utf-8", newline="")
    for r in rows:
        print(f"{r[0]:20s} {str(r[1]):28s} tokens={r[2]:6d} ({r[4]:+6d}) types={r[3]:6d} ({r[5]:+6d})")
    print("default", n_tok, n_typ, "clean", ct, cy)


def _walk(els):
    for e in els:
        yield e
        for o in e.options:
            yield from _walk(o)


if __name__ == "__main__":
    main()
