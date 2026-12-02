"""Repository paths. All paths are pathlib.Path objects; safe with spaces in the path."""

from __future__ import annotations

from pathlib import Path


def _find_repo_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / "pyproject.toml").is_file():
            return candidate
    raise RuntimeError(f"pyproject.toml not found above {start}")


REPO_ROOT: Path = _find_repo_root(Path(__file__).resolve().parent)

SRC_DIR = REPO_ROOT / "src" / "voynich"
DATA_DIR = REPO_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
CORPORA_DIR = DATA_DIR / "corpora"
IMAGES_DIR = DATA_DIR / "images"
DATA_MANIFEST = DATA_DIR / "MANIFEST.json"

EXPERIMENTS_DIR = REPO_ROOT / "experiments"
PREREG_DIR = REPO_ROOT / "prereg"
REVIEWS_DIR = REPO_ROOT / "reviews"
TESTS_DIR = REPO_ROOT / "tests"
SCRIPTS_DIR = REPO_ROOT / "scripts"

HARNESS_DIR = REPO_ROOT / "harness"
HARNESS_MANIFEST = HARNESS_DIR / "MANIFEST.sha256"
HARNESS_SRC_DIR = SRC_DIR / "harness"
LEAVES_DIR = SRC_DIR / "leaves"

LAB_DIR = REPO_ROOT / ".lab"
LEDGER_DIR = LAB_DIR / "ledger"
LOCKED_DIR = LAB_DIR / "locked"
LOCKED_AUDIT = LAB_DIR / "locked_audit.jsonl"


def experiment_dir(h_id: str) -> Path:
    return EXPERIMENTS_DIR / h_id


def result_path(h_id: str) -> Path:
    return experiment_dir(h_id) / "result.json"


def prereg_path(h_id: str) -> Path:
    return PREREG_DIR / f"{h_id}.yaml"
