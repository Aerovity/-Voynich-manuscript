"""The only door to the LOCKED test pages (red-team evaluators in ``reviews/`` only).

``load_locked(key_path, prereg_id=..., purpose=...)`` decrypts ``.lab/locked/locked.canonical.enc``
(Fernet; key outside the repo, default ``~/.voynich-lab/locked.key``) and appends one JSON line
to ``.lab/locked_audit.jsonl``. It refuses unless

* the calling script lives under ``reviews/``,
* ``prereg/<prereg_id>.yaml`` exists,
* fewer than ``split.locked_uses_max`` (prereg/TOKENISATION.yaml; 8) uses are already logged.

Audit line keys: ``time_utc, prereg_id, purpose, caller, git_commit, blob_sha256, n_pages``.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import inspect
import json
import subprocess
from pathlib import Path

from voynich.data import pages_from_json
from voynich.paths import REPO_ROOT
from voynich.types import Page

__all__ = ["load_locked", "LockedAccessError", "DEFAULT_KEY_PATH", "audit_path", "BLOB_NAME"]

DEFAULT_KEY_PATH = Path.home() / ".voynich-lab" / "locked.key"
BLOB_NAME = "locked.canonical.enc"
DEFAULT_USES_MAX = 8


class LockedAccessError(PermissionError):
    """A refused request for locked pages."""


def audit_path(root: Path = REPO_ROOT) -> Path:
    return root / ".lab" / "locked_audit.jsonl"


def _uses_max(root: Path) -> int:
    p = root / "prereg" / "TOKENISATION.yaml"
    try:
        import yaml

        with p.open("r", encoding="utf-8", newline="") as fh:
            return int(yaml.safe_load(fh)["split"]["locked_uses_max"])
    except Exception:  # noqa: BLE001 - missing/odd file: fall back to the frozen value
        return DEFAULT_USES_MAX


def _caller_file() -> Path | None:
    here = Path(__file__).resolve()
    for fr in inspect.stack()[1:]:
        fn = fr.filename
        if not fn or fn.startswith("<"):
            continue
        p = Path(fn).resolve()
        if p != here:
            return p
    return None


def _is_under(p: Path, d: Path) -> bool:
    try:
        p.resolve().relative_to(d.resolve())
        return True
    except ValueError:
        return False


def _git_commit(root: Path) -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True,
                           text=True, timeout=30)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _count_uses(audit: Path) -> int:
    if not audit.is_file():
        return 0
    with audit.open("r", encoding="utf-8", newline="") as fh:
        return sum(1 for line in fh if line.strip())


def load_locked(
    key_path: str | Path = DEFAULT_KEY_PATH,
    *,
    prereg_id: str,
    purpose: str,
    _root: Path | None = None,
    _blob: Path | None = None,
) -> list[Page]:
    """Decrypt and return the locked pages, logging the access. See module docstring.

    ``_root`` / ``_blob`` exist only so the test-suite can use a temporary repo, blob and key.
    """
    from cryptography.fernet import Fernet

    root = Path(_root) if _root is not None else REPO_ROOT
    blob = Path(_blob) if _blob is not None else root / ".lab" / "locked" / BLOB_NAME

    if not isinstance(prereg_id, str) or not prereg_id.strip() or any(c in prereg_id for c in "/\\"):
        raise LockedAccessError(f"invalid prereg_id {prereg_id!r}")
    if not isinstance(purpose, str) or not purpose.strip():
        raise LockedAccessError("purpose is required")
    caller = _caller_file()
    if caller is None or not _is_under(caller, root / "reviews"):
        raise LockedAccessError(f"load_locked may only be called from a script under reviews/ (caller: {caller})")
    if not (root / "prereg" / f"{prereg_id}.yaml").is_file():
        raise LockedAccessError(f"no prereg/{prereg_id}.yaml")
    audit = audit_path(root)
    used, cap = _count_uses(audit), _uses_max(root)
    if used >= cap:
        raise LockedAccessError(f"locked set already used {used} times (max {cap})")
    key_path = Path(key_path)
    if not key_path.is_file():
        raise LockedAccessError(f"key not found at {key_path}")
    if not blob.is_file():
        raise FileNotFoundError(f"locked blob missing: {blob}")

    data = blob.read_bytes()
    plain = Fernet(key_path.read_bytes().strip()).decrypt(data)
    pages = pages_from_json(plain)

    entry = {
        "time_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "prereg_id": prereg_id,
        "purpose": purpose,
        "caller": caller.resolve().relative_to(root.resolve()).as_posix(),
        "git_commit": _git_commit(root),
        "blob_sha256": hashlib.sha256(data).hexdigest(),
        "n_pages": len(pages),
    }
    audit.parent.mkdir(parents=True, exist_ok=True)
    with audit.open("a", encoding="utf-8", newline="") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n")
    return pages
