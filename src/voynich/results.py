"""Result records (contract: docs/INTERFACES.md). Strictly validated JSON."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

__all__ = ["Result", "ResultValidationError", "write_result", "read_result", "validate_result_dict"]

KINDS = ("decoder", "generator", "statistic")
SPLITS = ("fit", "validation", "locked")
VERDICTS = ("killed", "weakened", "indeterminate", "surviving", "candidate")


class ResultValidationError(ValueError):
    """Raised when a result dict does not match the schema."""


@dataclass
class Result:
    h_id: str
    kind: str
    split: str
    git_commit: str
    prereg_commit: str
    harness_hash: str
    data_hashes: dict[str, str]
    seed: int
    metrics: dict[str, Any]
    controls: dict[str, Any]
    flexibility_bits: float
    validation_calls_used: int
    mde: dict[str, Any]
    verdict: str
    started: str
    finished: str
    modal_cost_usd: float = 0.0

    def __post_init__(self) -> None:
        validate_result_dict(asdict(self))


_FIELD_TYPES: dict[str, type | tuple[type, ...]] = {
    "h_id": str,
    "kind": str,
    "split": str,
    "git_commit": str,
    "prereg_commit": str,
    "harness_hash": str,
    "data_hashes": dict,
    "seed": int,
    "metrics": dict,
    "controls": dict,
    "flexibility_bits": (int, float),
    "validation_calls_used": int,
    "mde": dict,
    "verdict": str,
    "started": str,
    "finished": str,
    "modal_cost_usd": (int, float),
}
REQUIRED_KEYS = frozenset(_FIELD_TYPES)


def validate_result_dict(d: dict) -> None:
    if not isinstance(d, dict):
        raise ResultValidationError("result must be a JSON object")
    keys = set(d)
    missing = REQUIRED_KEYS - keys
    unknown = keys - REQUIRED_KEYS
    if missing:
        raise ResultValidationError(f"missing keys: {sorted(missing)}")
    if unknown:
        raise ResultValidationError(f"unknown keys: {sorted(unknown)}")
    for key, typ in _FIELD_TYPES.items():
        val = d[key]
        if isinstance(val, bool) or not isinstance(val, typ):
            raise ResultValidationError(f"{key}: expected {typ}, got {type(val).__name__}")
    if d["kind"] not in KINDS:
        raise ResultValidationError(f"invalid kind {d['kind']!r}; expected one of {KINDS}")
    if d["split"] not in SPLITS:
        raise ResultValidationError(f"invalid split {d['split']!r}; expected one of {SPLITS}")
    if d["verdict"] not in VERDICTS:
        raise ResultValidationError(f"invalid verdict {d['verdict']!r}; expected one of {VERDICTS}")
    if d["validation_calls_used"] < 0:
        raise ResultValidationError("validation_calls_used must be >= 0")


def write_result(path: str | Path, result: Result) -> None:
    d = asdict(result)
    validate_result_dict(d)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        json.dump(d, fh, indent=2, sort_keys=False, ensure_ascii=False)
        fh.write("\n")


def read_result(path: str | Path) -> Result:
    with Path(path).open("r", encoding="utf-8", newline="") as fh:
        d = json.load(fh)
    validate_result_dict(d)
    names = {f.name for f in fields(Result)}
    return Result(**{k: d[k] for k in names})
