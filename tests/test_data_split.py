"""W1-g: split, data API, locked door and audit. Never decrypts the real locked blob."""

from __future__ import annotations

import importlib.util
import json
import runpy
from collections import Counter
from pathlib import Path

import pytest

from voynich import data
from voynich.data import (LockedError, filter_pages, lines, load_pages, page_tokens,
                          pages_from_json, pages_to_json, split_manifest)
from voynich.paths import REPO_ROOT
from voynich.types import Locus, Page

SCRIPT = REPO_ROOT / "scripts" / "build_split.py"
HAVE_SPLIT = data.SPLIT_MANIFEST_PATH.is_file() and (
    data.PROCESSED_DIR / "pages.canonical.fit.json").is_file()
needs_split = pytest.mark.skipif(not HAVE_SPLIT, reason="run scripts/build_split.py first")


def _bs():
    spec = importlib.util.spec_from_file_location("build_split_mod", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def fake_page(folio, bifolio, ntok=3, currier="A", section="H", hand="1", pre="q"):
    toks = tuple(f"{pre}{folio}{i}" for i in range(ntok))
    seps = tuple("." if i % 2 else "," for i in range(max(ntok - 1, 0)))
    loc = Locus(f"{folio}.1", "P0", "@", toks, seps, ".".join(toks))
    lab = Locus(f"{folio}.2", "L0", "@", ("lab",), (), "lab")
    return Page(folio, bifolio.split("-")[0], bifolio, section, currier, hand, (loc, lab))


# ---- pure split logic -----------------------------------------------------------------------


def test_assign_is_deterministic_and_disjoint():
    bs = _bs()
    strata = {f"X-{i}": ("A/H" if i < 10 else "B/S") for i in range(1, 20)}
    tokens = {b: 100 + 37 * i for i, b in enumerate(strata)}
    sh = {"fit": .5, "validation": .25, "locked": .25}
    a1 = bs.assign_splits(strata, tokens, sh, 408)
    a2 = bs.assign_splits(strata, tokens, sh, 408)
    assert a1 == a2 and set(a1) == set(strata)
    assert set(a1.values()) <= set(bs.SPLITS)
    # a 3-bifolio stratum of equal sizes goes one to each split
    eq = bs.assign_splits({"a-1": "s", "a-2": "s", "a-3": "s"}, {"a-1": 10, "a-2": 10, "a-3": 10}, sh, 408)
    assert sorted(eq.values()) == ["fit", "locked", "validation"]


def test_strata_majority_and_merges():
    bs = _bs()
    pages = [fake_page("f1r", "A-1", 10, "A", "H"), fake_page("f1v", "A-1", 2, "B", "S"),
             fake_page("f2r", "A-2", 5, None, "Z")]
    st = bs.bifolio_strata(pages)
    assert st == {"A-1": "A/H", "A-2": "none/Z"}
    strata = {"a": "A/H", "b": "A/H", "c": "A/H", "d": "B/H", "e": "none/Z", "f": "none/Z",
              "g": "none/Z", "h": "none/C"}
    merged, merges = bs.merge_strata(strata)
    assert merged["d"] == "A/H"            # same section
    assert merged["h"] == "none/Z"         # same language, no other C stratum
    assert all(c >= 3 for c in Counter(merged.values()).values())
    assert [m["from"] for m in merges] == ["B/H", "none/C"]


# ---- built artefacts ------------------------------------------------------------------------


@needs_split
def test_manifest_consistency_and_shares():
    m = split_manifest()
    assert m["seed"] == 408
    assert m["raw_sha256"] == "bf5b6d4ac1e3a51b1847a9c388318d609020441ccd56984c901c32b09beccafc"
    rows = m["bifolios"]
    assert len(rows) == 52 and len({r["bifolio"] for r in rows}) == 52
    folios = [f for r in rows for f in r["folios"]]
    assert len(folios) == len(set(folios)) == 227          # each page in exactly one split
    assert set(m["folio_split"]) == set(folios)
    tot = sum(r["tokens"] for r in rows)
    assert tot == 39026
    for k, target in m["shares_target"].items():
        share = sum(r["tokens"] for r in rows if r["split"] == k) / tot
        assert abs(share - target) <= 0.05, (k, share)
    assert all(c >= 3 for c in Counter(r["stratum"] for r in rows).values())


@needs_split
def test_rebuild_is_byte_identical(tmp_path):
    bs = _bs()
    before = {p: p.read_bytes() for p in (data.SPLIT_MANIFEST_PATH,
              data.PROCESSED_DIR / "pages.canonical.fit.json",
              data.PROCESSED_DIR / "pages.canonical.validation.json",
              bs.LOCKED_BLOB)}
    if not bs.KEY_PATH.is_file():
        pytest.skip("no locked key on this machine")
    bs.build()
    for p, b in before.items():
        assert p.read_bytes() == b, p.name


@needs_split
def test_load_pages_respects_split():
    m = split_manifest()
    fs = m["folio_split"]
    fit, val, dev = load_pages("fit"), load_pages("validation"), load_pages("dev")
    assert {p.folio for p in fit} == {f for f, s in fs.items() if s == "fit"}
    assert {p.folio for p in val} == {f for f, s in fs.items() if s == "validation"}
    assert [p.folio for p in dev] == [f for f in fs if fs[f] != "locked"]
    assert not any(fs[p.folio] == "locked" for p in dev)
    assert m["totals"]["fit"]["tokens"] == sum(len(page_tokens(p)) for p in fit)
    for bad in ("locked", "test", "all", "LOCKED"):
        with pytest.raises(LockedError):
            load_pages(bad)
    with pytest.raises(ValueError):
        load_pages("train")


def test_helpers_and_roundtrip():
    ps = [fake_page("f1r", "A-1", 3), fake_page("f2r", "A-2", 2, "B", "S", "2")]
    assert pages_from_json(pages_to_json(ps)) == ps
    assert page_tokens(ps[1]) == ["qf2r0", "qf2r1", "lab"]
    assert lines(ps, kinds=["paragraph"]) == [["qf1r0", "qf1r1", "qf1r2"], ["qf2r0", "qf2r1"]]
    assert lines(ps[:1], kinds=["label"]) == [["lab"]]
    assert lines(ps[:1], kinds=["P0"], keep_seps=True) == [["qf1r0", ",", "qf1r1", ".", "qf1r2"]]
    assert [p.folio for p in filter_pages(ps, currier="B")] == ["f2r"]
    assert [p.folio for p in filter_pages(ps, section=["H", "S"], hand="1")] == ["f1r"]
    nolang = fake_page("f3r", "A-3", 1, None, "Z")
    assert filter_pages(ps + [nolang], currier="none") == [nolang]


# ---- locked door -----------------------------------------------------------------------------


def _fake_repo(tmp_path):
    from cryptography.fernet import Fernet

    from voynich.locked import BLOB_NAME

    root = tmp_path / "repo"
    (root / "reviews").mkdir(parents=True)
    (root / "prereg").mkdir()
    (root / "elsewhere").mkdir()
    (root / "prereg" / "H-T1.yaml").write_text("h_id: H-T1\n", encoding="utf-8")
    key = tmp_path / "k" / "locked.key"
    key.parent.mkdir()
    key.write_bytes(Fernet.generate_key())
    pages = [fake_page("f9r", "Z-1", 4), fake_page("f9v", "Z-1", 2)]
    blob = root / ".lab" / "locked" / BLOB_NAME
    blob.parent.mkdir(parents=True)
    blob.write_bytes(Fernet(key.read_bytes()).encrypt(pages_to_json(pages)))
    caller_src = (
        "from voynich.locked import load_locked\n"
        "def go(key, root, pid, purpose):\n"
        "    return load_locked(key, prereg_id=pid, purpose=purpose, _root=root)\n"
    )
    for d in ("reviews", "elsewhere"):
        (root / d / "evaluate.py").write_text(caller_src, encoding="utf-8")
    return root, key, pages


def test_locked_roundtrip_and_audit(tmp_path):
    from voynich.verify import locked_audit_clean

    root, key, pages = _fake_repo(tmp_path)
    go = runpy.run_path(str(root / "reviews" / "evaluate.py"))["go"]
    got = go(key, root, "H-T1", "unit test")
    assert got == pages
    lines_ = (root / ".lab" / "locked_audit.jsonl").read_text(encoding="utf-8").splitlines()
    e = json.loads(lines_[-1])
    assert e["prereg_id"] == "H-T1" and e["purpose"] == "unit test"
    assert e["caller"] == "reviews/evaluate.py" and e["n_pages"] == 2 and "time_utc" in e
    errs: list[str] = []
    assert locked_audit_clean(errs, root=root) is True, errs


def test_locked_refusals(tmp_path):
    from voynich.locked import LockedAccessError, load_locked
    from voynich.verify import locked_audit_clean

    root, key, _ = _fake_repo(tmp_path)
    audit = root / ".lab" / "locked_audit.jsonl"
    bad = runpy.run_path(str(root / "elsewhere" / "evaluate.py"))["go"]
    with pytest.raises(LockedAccessError, match="reviews"):
        bad(key, root, "H-T1", "x")
    with pytest.raises(LockedAccessError, match="reviews"):     # direct call from tests/
        load_locked(key, prereg_id="H-T1", purpose="x", _root=root)
    good = runpy.run_path(str(root / "reviews" / "evaluate.py"))["go"]
    with pytest.raises(LockedAccessError, match="prereg"):
        good(key, root, "H-NOPE", "x")
    with pytest.raises(LockedAccessError):
        good(key, root, "H-T1", "")
    assert not audit.exists()                                    # refusals are not logged
    # use cap (8 from the frozen YAML, fallback when the fake repo has no YAML)
    audit.parent.mkdir(parents=True, exist_ok=True)
    row = {"prereg_id": "H-T1", "purpose": "p", "caller": "reviews/evaluate.py"}
    audit.write_text("".join(json.dumps(row) + "\n" for _ in range(8)), encoding="utf-8")
    with pytest.raises(LockedAccessError, match="max"):
        good(key, root, "H-T1", "x")
    # audit checker flags bad lines and forbidden mentions
    with audit.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"prereg_id": "H-NOPE", "caller": "scripts/x.py"}) + "\n")
    (root / "src" / "voynich" / "leaves").mkdir(parents=True)
    (root / "src" / "voynich" / "leaves" / "h_bad.py").write_text(
        "from voynich.ivtff import " + "parse_" + "ivtff\n", encoding="utf-8")
    bad_ref = "from voynich.locked import " + "load_" + "locked\n"
    for rel in ("src/voynich/units/u_bad.py", "experiments/H-X/run.py", "experiments/H-X/notes.md",
                "experiments/H-X/out.json", "experiments/W1-z/build.py"):
        f = root / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(bad_ref, encoding="utf-8")
    errs: list[str] = []
    assert locked_audit_clean(errs, root=root) is False
    joined = "\n".join(errs)
    assert "H-NOPE" in joined and "not under reviews/" in joined and "h_bad.py" in joined
    assert "u_bad.py" in joined and "experiments/H-X/run.py" in joined
    assert "notes.md" not in joined and "out.json" not in joined     # code only
    assert "W1-z" not in joined                                      # W1 infrastructure exempt


def test_data_module_never_touches_raw():
    src = (REPO_ROOT / "src" / "voynich" / "data.py").read_text(encoding="utf-8")
    assert "parse_ivtff" not in src and "import voynich.ivtff" not in src
