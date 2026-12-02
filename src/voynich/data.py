"""Data access (contract: docs/INTERFACES.md).

Experiment code gets pages ONLY through ``load_pages(split=...)``. Locked/test pages are
never served here; they come only from ``voynich.locked.load_locked(key_path, ...)``.

Pages are built once by ``scripts/build_split.py`` (the only code that parses the raw file) and
stored as plain JSON in ``data/processed/pages.canonical.<split>.json``. This module never reads
``data/raw`` and never imports the parser.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Literal

from voynich.paths import DATA_DIR, DATA_MANIFEST, PROCESSED_DIR, RAW_DIR
from voynich.types import Locus, Page

__all__ = [
    "LockedError", "load_pages", "split_manifest", "data_hashes", "ALLOWED_SPLITS",
    "page_tokens", "lines", "filter_pages", "pages_to_json", "pages_from_json",
]

ALLOWED_SPLITS = ("fit", "validation", "dev")
FORBIDDEN_SPLITS = ("locked", "test", "all")

SPLIT_MANIFEST_PATH = DATA_DIR / "split_manifest.json"
TRANSLITS = {"ZL3b": "canonical"}


class LockedError(PermissionError):
    """Raised when code asks for locked/test/all pages through the public API."""


def _check_split(split: str) -> None:
    if not isinstance(split, str) or split.strip().lower() in FORBIDDEN_SPLITS:
        raise LockedError(
            f"split {split!r} is locked; locked pages come only from voynich.locked.load_locked"
        )
    if split not in ALLOWED_SPLITS:
        raise ValueError(f"unknown split {split!r}; expected one of {ALLOWED_SPLITS}")


# ---- (de)serialisation ------------------------------------------------------------------------


def _page_to_dict(p: Page) -> dict:
    return {
        "folio": p.folio, "quire": p.quire, "bifolio": p.bifolio, "section": p.section,
        "currier": p.currier, "hand": p.hand,
        "loci": [
            {"locus_id": l.locus_id, "locus_type": l.locus_type, "unit_flag": l.unit_flag,
             "tokens": list(l.tokens), "seps": list(l.seps), "raw": l.raw}
            for l in p.loci
        ],
    }


def _page_from_dict(d: dict) -> Page:
    return Page(
        folio=d["folio"], quire=d["quire"], bifolio=d["bifolio"], section=d["section"],
        currier=d["currier"], hand=d["hand"],
        loci=tuple(
            Locus(l["locus_id"], l["locus_type"], l["unit_flag"], tuple(l["tokens"]),
                  tuple(l["seps"]), l["raw"])
            for l in d["loci"]
        ),
    )


def pages_to_json(pages: Sequence[Page]) -> bytes:
    """Deterministic UTF-8 JSON (one page per line) of a list of pages."""
    body = ",\n".join(json.dumps(_page_to_dict(p), ensure_ascii=False, separators=(",", ":"))
                      for p in pages)
    return ("[\n" + body + "\n]\n").encode("utf-8")


def pages_from_json(data: bytes | str) -> list[Page]:
    if isinstance(data, bytes):
        data = data.decode("utf-8")
    return [_page_from_dict(d) for d in json.loads(data)]


# ---- public API -------------------------------------------------------------------------------


def _processed_path(view: str, split: str) -> Path:
    return PROCESSED_DIR / f"pages.{view}.{split}.json"


def _read_split(view: str, split: str) -> list[Page]:
    path = _processed_path(view, split)
    if not path.is_file():
        raise FileNotFoundError(f"{path.name} missing; run `uv run python scripts/build_split.py`")
    return pages_from_json(path.read_bytes())


def load_pages(
    split: Literal["fit", "validation", "dev"], translit: str = "ZL3b"
) -> list[Page]:
    """Return the pages of ``split`` (``dev`` = fit + validation, in manuscript order)."""
    _check_split(split)
    if translit not in TRANSLITS:
        raise ValueError(f"no processed pages for transliteration {translit!r}; have {list(TRANSLITS)}")
    view = TRANSLITS[translit]
    if split != "dev":
        return _read_split(view, split)
    fit = _read_split(view, "fit")
    val = _read_split(view, "validation")
    order = {f: i for i, f in enumerate(split_manifest().get("folio_split", {}))}
    return sorted(fit + val, key=lambda p: order.get(p.folio, len(order)))


def split_manifest() -> dict:
    """The committed split manifest: seed, hashes, folio -> split, per-bifolio table."""
    if not SPLIT_MANIFEST_PATH.is_file():
        raise FileNotFoundError("data/split_manifest.json missing; run scripts/build_split.py")
    with SPLIT_MANIFEST_PATH.open("r", encoding="utf-8", newline="") as fh:
        return json.load(fh)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def data_hashes() -> dict:
    """filename -> sha256 of the raw file(s) used, plus the split manifest's assignment hash.

    Taken from the split manifest (the transliteration the pages were built from) and
    data/MANIFEST.json; never hashes data/raw directly unless neither exists.
    """
    out: dict[str, str] = {}
    if SPLIT_MANIFEST_PATH.is_file():
        m = split_manifest()
        out[Path(m["raw_file"]).name] = m["raw_sha256"]
        out["split_manifest.assignment"] = m["assignment_sha256"]
        return out
    if DATA_MANIFEST.is_file():
        with DATA_MANIFEST.open("r", encoding="utf-8", newline="") as fh:
            manifest = json.load(fh)
        files = manifest.get("files", manifest)
        if isinstance(files, dict):
            return {k: (v["sha256"] if isinstance(v, dict) else v) for k, v in files.items()}
        return {f["name"]: f["sha256"] for f in files}
    if not RAW_DIR.is_dir():
        return {}
    return {p.name: _sha256(p) for p in sorted(RAW_DIR.iterdir())
            if p.is_file() and p.name != ".gitkeep"}


# ---- helpers ----------------------------------------------------------------------------------


def page_tokens(page: Page) -> list[str]:
    """All tokens of a page, loci in order."""
    return [t for l in page.loci for t in l.tokens]


def lines(
    pages: Iterable[Page], kinds: Iterable[str] | None = None, keep_seps: bool = False
) -> list[list[str]]:
    """One list per locus. ``kinds`` filters by locus kind ("paragraph", "label", "circular",
    "radial", or a raw locus_type such as "P0"). With ``keep_seps`` each separator is kept
    between the tokens: ``["a", ".", "b", ",", "c"]``."""
    want = None if kinds is None else set(kinds)
    out: list[list[str]] = []
    for p in pages:
        for l in p.loci:
            if want is not None and _locus_kind(l.locus_type) not in want and l.locus_type not in want:
                continue
            if not keep_seps:
                out.append(list(l.tokens))
                continue
            row: list[str] = []
            for i, t in enumerate(l.tokens):
                if i:
                    row.append(l.seps[i - 1])
                row.append(t)
            out.append(row)
    return out


def _locus_kind(locus_type: str) -> str:
    """Mirror of voynich.ivtff.parser.locus_kind (data.py must not import the parser)."""
    c = locus_type[:1]
    return {"P": "paragraph", "L": "label", "C": "circular", "R": "radial"}.get(c, "other")


def filter_pages(
    pages: Iterable[Page],
    currier: str | Iterable[str] | None = None,
    section: str | Iterable[str] | None = None,
    hand: str | Iterable[str] | None = None,
) -> list[Page]:
    """Pages whose Currier language / section ($I) / hand match (a value or a collection).
    Pass ``currier="none"`` or include None to select pages without a language label."""

    def norm(v):
        if v is None:
            return None
        return {v} if isinstance(v, str) else set(v)

    cs, ss, hs = norm(currier), norm(section), norm(hand)

    def ok(val, want):
        if want is None:
            return True
        return val in want or (val is None and ("none" in want or None in want))

    return [p for p in pages if ok(p.currier, cs) and ok(p.section, ss) and ok(p.hand, hs)]
