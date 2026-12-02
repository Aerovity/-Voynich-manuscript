"""Data access (contract: docs/INTERFACES.md).

Experiment code gets pages ONLY through ``load_pages(split=...)``. Locked/test pages are
never served here; they come only from ``voynich.locked.load_locked(key_path)``.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

from voynich.paths import DATA_MANIFEST, PROCESSED_DIR, RAW_DIR
from voynich.types import Page

__all__ = ["LockedError", "load_pages", "split_manifest", "data_hashes", "ALLOWED_SPLITS"]

ALLOWED_SPLITS = ("fit", "validation", "dev")
FORBIDDEN_SPLITS = ("locked", "test", "all")

SPLIT_MANIFEST_PATH = PROCESSED_DIR / "split_manifest.json"


class LockedError(PermissionError):
    """Raised when code asks for locked/test/all pages through the public API."""


def _check_split(split: str) -> None:
    if not isinstance(split, str) or split.strip().lower() in FORBIDDEN_SPLITS:
        raise LockedError(
            f"split {split!r} is locked; locked pages come only from voynich.locked.load_locked"
        )
    if split not in ALLOWED_SPLITS:
        raise ValueError(f"unknown split {split!r}; expected one of {ALLOWED_SPLITS}")


def load_pages(
    split: Literal["fit", "validation", "dev"], translit: str = "ZL3b"
) -> list[Page]:
    """Return the pages of ``split`` (``dev`` = fit + validation) for transliteration ``translit``."""
    _check_split(split)
    # ---- W1 SEAM -------------------------------------------------------------------
    # W1 (data-engineer) replaces this block: parse via voynich.ivtff, apply the frozen
    # tokenisation (prereg/TOKENISATION.yaml), filter by split_manifest(), return Pages.
    raise NotImplementedError("built in W1")
    # ---- END W1 SEAM ---------------------------------------------------------------


def split_manifest() -> dict:
    """folio -> split, plus seed and hashes. Built in W1."""
    if not SPLIT_MANIFEST_PATH.is_file():
        raise NotImplementedError("built in W1")
    with SPLIT_MANIFEST_PATH.open("r", encoding="utf-8", newline="") as fh:
        return json.load(fh)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def data_hashes() -> dict:
    """filename -> sha256 of every raw file used (from data/MANIFEST.json, else data/raw/)."""
    if DATA_MANIFEST.is_file():
        with DATA_MANIFEST.open("r", encoding="utf-8", newline="") as fh:
            manifest = json.load(fh)
        files = manifest.get("files", manifest)
        if isinstance(files, dict):
            return {k: (v["sha256"] if isinstance(v, dict) else v) for k, v in files.items()}
        return {f["name"]: f["sha256"] for f in files}
    if not RAW_DIR.is_dir():
        return {}
    return {
        p.name: _sha256(p)
        for p in sorted(RAW_DIR.iterdir())
        if p.is_file() and p.name != ".gitkeep"
    }
