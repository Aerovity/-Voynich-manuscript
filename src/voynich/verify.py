"""PI check for one leaf: ``uv run python -m voynich.verify <h_id>``.

Prints exactly ONE JSON line on stdout with keys:
h_id, tests_pass, harness_hash_ok, result, prereg_precedes_result,
validation_calls_used, locked_audit_clean, errors.
A check that cannot be done yet is ``null`` and its reason goes into ``errors``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from voynich.paths import HARNESS_MANIFEST, LOCKED_AUDIT, REPO_ROOT, prereg_path, result_path
from voynich.results import read_result

# Set in the environment of the pytest subprocess so a test that calls verify does not recurse.
_IN_VERIFY_ENV = "VOYNICH_IN_VERIFY"

RESULT_SUMMARY_KEYS = (
    "kind", "split", "verdict", "metrics", "controls", "flexibility_bits",
    "seed", "git_commit", "prereg_commit", "harness_hash", "modal_cost_usd",
)


def _run_tests(errors: list[str]) -> bool | None:
    if os.environ.get(_IN_VERIFY_ENV):
        errors.append("tests_pass: skipped (verify invoked from inside its own pytest run)")
        return None
    env = dict(os.environ, **{_IN_VERIFY_ENV: "1"})
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q"],
            cwd=REPO_ROOT, env=env, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=1800,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        errors.append(f"tests_pass: could not run pytest: {exc}")
        return None
    if proc.returncode != 0:
        tail = (proc.stdout or proc.stderr).strip().splitlines()[-1:] or [""]
        errors.append(f"tests_pass: pytest exit {proc.returncode}: {tail[0]}")
    return proc.returncode == 0


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _check_harness(errors: list[str]) -> bool | None:
    if not HARNESS_MANIFEST.is_file():
        errors.append("harness_hash_ok: harness not frozen yet (no harness/MANIFEST.sha256)")
        return None
    ok = True
    for line in HARNESS_MANIFEST.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        digest, _, rel = line.partition("  ")
        target = REPO_ROOT / rel.strip().lstrip("*")
        if not target.is_file() or _sha256(target) != digest.strip().lower():
            ok = False
            errors.append(f"harness_hash_ok: mismatch or missing: {rel.strip()}")
    return ok


def _git_is_ancestor(a: str, b: str) -> bool | None:
    try:
        proc = subprocess.run(
            ["git", "merge-base", "--is-ancestor", a, b],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode in (0, 1):
        return proc.returncode == 0
    return None


# --- locked audit (W1-g) ------------------------------------------------------------------------
# Code that may not reach raw data or locked pages, and the strings that betray an attempt.
LOCKED_SCAN_DIRS = (
    "src/voynich/leaves", "src/voynich/solvers", "src/voynich/stats", "src/voynich/harness",
    "src/voynich/units", "experiments",
)
# infrastructure tasks that legitimately handled raw data (PI ruling, W1-g)
LOCKED_SCAN_EXEMPT_PREFIX = "experiments/W1-"
LOCKED_SCAN_PATTERNS = ("data/raw", "parse_ivtff", "load_locked", ".lab/locked")


def locked_audit_clean(errors: list[str], root: Path = REPO_ROOT) -> bool:
    """True when every line of .lab/locked_audit.jsonl names a prereg id whose prereg file exists
    and a caller under reviews/, and no *.py file under LOCKED_SCAN_DIRS (except experiments/W1-*/) mentions
    any of LOCKED_SCAN_PATTERNS (plain text scan of code only; backslash paths normalised). Offenders go to errors."""
    ok = True
    audit = root / ".lab" / "locked_audit.jsonl"
    if audit.is_file():
        with audit.open("r", encoding="utf-8", newline="") as fh:
            for n, line in enumerate(fh, 1):
                if not line.strip():
                    continue
                try:
                    e = json.loads(line)
                except json.JSONDecodeError:
                    ok = False
                    errors.append(f"locked_audit_clean: audit line {n} is not JSON")
                    continue
                pid = e.get("prereg_id")
                if not pid or not (root / "prereg" / f"{pid}.yaml").is_file():
                    ok = False
                    errors.append(f"locked_audit_clean: audit line {n}: no prereg file for {pid!r}")
                caller = str(e.get("caller") or "").replace("\\", "/")
                if not caller.startswith("reviews/"):
                    ok = False
                    errors.append(f"locked_audit_clean: audit line {n}: caller {caller!r} not under reviews/")
    for d in LOCKED_SCAN_DIRS:
        base = root / d
        if not base.is_dir():
            continue
        for f in sorted(base.rglob("*.py")):
            rel = f.relative_to(root).as_posix()
            if not f.is_file() or "__pycache__" in f.parts or rel.startswith(LOCKED_SCAN_EXEMPT_PREFIX):
                continue
            try:
                text = f.read_text(encoding="utf-8", errors="replace").replace("\\", "/")
            except OSError:
                continue
            hits = [pat for pat in LOCKED_SCAN_PATTERNS if pat in text]
            if hits:
                ok = False
                errors.append(f"locked_audit_clean: {rel} mentions {hits}")
    return ok


def verify(h_id: str, run_tests: bool = True) -> dict:
    errors: list[str] = []
    out: dict = {
        "h_id": h_id,
        "tests_pass": None,
        "harness_hash_ok": None,
        "result": None,
        "prereg_precedes_result": None,
        "validation_calls_used": None,
        "locked_audit_clean": None,
        "errors": errors,
    }

    if run_tests:
        out["tests_pass"] = _run_tests(errors)
    else:
        errors.append("tests_pass: skipped (--no-tests)")

    out["harness_hash_ok"] = _check_harness(errors)

    rpath = result_path(h_id)
    result = None
    if not rpath.is_file():
        errors.append(f"result: no {rpath.relative_to(REPO_ROOT).as_posix()}")
    else:
        try:
            result = read_result(rpath)
        except Exception as exc:  # noqa: BLE001 - report any parse/validation failure
            errors.append(f"result: invalid result.json: {exc}")
    if result is not None:
        out["result"] = {k: getattr(result, k) for k in RESULT_SUMMARY_KEYS}
        out["validation_calls_used"] = result.validation_calls_used
        if result.validation_calls_used > 3:
            errors.append("validation_calls_used: exceeds 3")

    if not prereg_path(h_id).is_file():
        errors.append(f"prereg_precedes_result: no prereg/{h_id}.yaml")
    elif result is None:
        errors.append("prereg_precedes_result: no valid result to compare against")
    elif not result.prereg_commit or not result.git_commit:
        errors.append("prereg_precedes_result: result lacks prereg_commit or git_commit")
    else:
        anc = _git_is_ancestor(result.prereg_commit, result.git_commit)
        if anc is None:
            errors.append("prereg_precedes_result: git could not compare the commits")
        else:
            out["prereg_precedes_result"] = anc and result.prereg_commit != result.git_commit

    out["locked_audit_clean"] = locked_audit_clean(errors)
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m voynich.verify", description=__doc__)
    p.add_argument("h_id")
    p.add_argument("--no-tests", action="store_true", help="skip running pytest")
    args = p.parse_args(argv)
    out = verify(args.h_id, run_tests=not args.no_tests)
    sys.stdout.write(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
