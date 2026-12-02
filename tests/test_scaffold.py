"""W0-S1 scaffold tests."""

from __future__ import annotations

import dataclasses
import json
import subprocess
import sys

import pytest

from voynich import paths
from voynich.data import LockedError, load_pages
from voynich.leaf import Decoder, Generator
from voynich.results import Result, ResultValidationError, read_result, write_result
from voynich.types import Locus, Page


def _locus() -> Locus:
    return Locus("f1r.1", "P0", "@", ("fachys", "ykal"), (".",), "<f1r.1,@P0>fachys.ykal")


def _page() -> Page:
    return Page("f1r", "A", "A-1", "H", "A", "1", (_locus(),))


def _result_dict(**over) -> dict:
    d = dict(
        h_id="H_TEST", kind="decoder", split="fit", git_commit="abc", prereg_commit="def",
        harness_hash="0" * 64, data_hashes={"ZL3b.txt": "1" * 64}, seed=408,
        metrics={"x": 1.5}, controls={"null": {"p": 0.5}}, flexibility_bits=12.0,
        validation_calls_used=0, mde={"x": 0.1}, verdict="killed",
        started="2026-12-02T00:00:00Z", finished="2026-12-02T00:01:00Z", modal_cost_usd=0.0,
    )
    d.update(over)
    return d


# --- types -------------------------------------------------------------------------
def test_locus_is_frozen():
    with pytest.raises(dataclasses.FrozenInstanceError):
        _locus().tokens = ()


def test_page_is_frozen():
    with pytest.raises(dataclasses.FrozenInstanceError):
        _page().folio = "f2r"


def test_types_are_hashable():
    assert hash(_page()) == hash(_page())


# --- data --------------------------------------------------------------------------
@pytest.mark.parametrize("split", ["locked", "test", "all", "LOCKED"])
def test_load_pages_locked_raises(split):
    with pytest.raises(LockedError):
        load_pages(split)


@pytest.mark.parametrize("split", ["fit", "validation", "dev"])
def test_load_pages_built(split):
    # W1-g filled the seam: allowed splits return pages; locked/test/all still raise.
    if not (paths.DATA_DIR / "split_manifest.json").is_file() or not (
        paths.PROCESSED_DIR / "pages.canonical.fit.json"
    ).is_file():
        pytest.skip("run scripts/build_split.py first")
    pages = load_pages(split)
    assert pages and all(p.loci for p in pages)
    for bad in ("locked", "test", "all"):
        with pytest.raises(LockedError):
            load_pages(bad)


def test_load_pages_unknown_split():
    with pytest.raises(ValueError):
        load_pages("train")


# --- leaf protocols ---------------------------------------------------------------
def test_protocols_runtime_checkable():
    class D:
        h_id = "H"; family = "f"; language = "la"
        def fit(self, pages, rng): return None
        def decode(self, key, pages): return []
        def key_bits(self, key): return 0.0

    assert isinstance(D(), Decoder)
    assert not isinstance(D(), Generator)


# --- results -----------------------------------------------------------------------
def test_result_round_trip(tmp_path):
    r = Result(**_result_dict())
    p = tmp_path / "dir with space" / "result.json"
    write_result(p, r)
    assert read_result(p) == r
    assert b"\r\n" not in p.read_bytes()


@pytest.mark.parametrize(
    "bad",
    [
        {"kind": "oracle"},
        {"split": "test"},
        {"split": "dev"},
        {"verdict": "solved"},
        {"seed": "408"},
        {"seed": True},
        {"metrics": []},
        {"validation_calls_used": -1},
    ],
)
def test_result_invalid_values(tmp_path, bad):
    with pytest.raises(ResultValidationError):
        Result(**_result_dict(**bad))
    p = tmp_path / "r.json"
    p.write_text(json.dumps(_result_dict(**bad)), encoding="utf-8")
    with pytest.raises(ResultValidationError):
        read_result(p)


def test_result_unknown_key(tmp_path):
    p = tmp_path / "r.json"
    p.write_text(json.dumps(_result_dict(extra=1)), encoding="utf-8")
    with pytest.raises(ResultValidationError, match="unknown"):
        read_result(p)


def test_result_missing_key(tmp_path):
    d = _result_dict()
    del d["verdict"]
    p = tmp_path / "r.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    with pytest.raises(ResultValidationError, match="missing"):
        read_result(p)


# --- paths -------------------------------------------------------------------------
def test_repo_root_resolves():
    assert (paths.REPO_ROOT / "pyproject.toml").is_file()
    assert paths.SRC_DIR.is_dir()
    assert paths.result_path("H1") == paths.REPO_ROOT / "experiments" / "H1" / "result.json"


# --- CLIs --------------------------------------------------------------------------
def test_verify_emits_one_json_line():
    proc = subprocess.run(
        [sys.executable, "-m", "voynich.verify", "H_NONEXISTENT", "--no-tests"],
        cwd=paths.REPO_ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    lines = proc.stdout.strip().splitlines()
    assert len(lines) == 1
    out = json.loads(lines[0])
    assert set(out) == {
        "h_id", "tests_pass", "harness_hash_ok", "result", "prereg_precedes_result",
        "validation_calls_used", "locked_audit_clean", "errors",
    }
    assert out["h_id"] == "H_NONEXISTENT"
    assert out["tests_pass"] is None and out["result"] is None
    # W1-g implemented the audit: it is a bool now; when false the reasons are in errors
    assert isinstance(out["locked_audit_clean"], bool)
    assert out["locked_audit_clean"] or any("locked_audit_clean" in e for e in out["errors"])


def test_run_cli_rejects_locked_split():
    proc = subprocess.run(
        [sys.executable, "-m", "voynich.run", "H_X", "--split", "locked"],
        cwd=paths.REPO_ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120,
    )
    assert proc.returncode != 0
