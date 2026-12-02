"""Cost estimate, cumulative spend and launch checks for Modal jobs.

Pure Python, no network. Every refusal raises :class:`BudgetRefused`.

Cumulative spend = sum over ``.lab/modal_jobs/*.json`` of ``actual_usd`` when the job is
finished (``done``/``failed`` with an ``actual_usd``), else ``est_usd``; plus any row of the
PI's read-only ledger ``.lab/ledger/modal.csv`` whose ``job_id`` has no JSON file (jobs that
pre-date this runner, e.g. ``W0-hello``). The ledger is only read, never written.
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

from voynich.modal_jobs import rates


class BudgetRefused(RuntimeError):
    """Raised when a launch would break a money rule. Nothing is sent to Modal."""


FINISHED = ("done", "failed")


def normalize_gpu(gpu: str | None) -> tuple[str | None, int]:
    """Return (canonical name, count) or raise BudgetRefused. ``None``/"none" = CPU only."""
    if gpu is None or str(gpu).strip().lower() in ("", "none", "cpu"):
        return None, 0
    raw = str(gpu).strip().upper()
    name, _, count_s = raw.partition(":")
    count = 1
    if count_s:
        if not count_s.isdigit() or int(count_s) < 1:
            raise BudgetRefused(f"bad GPU count in {gpu!r}")
        count = int(count_s)
    aliases = {"A10G": "A10", "A100-40G": "A100-40GB"}
    name = aliases.get(name, name)
    if name in rates.FORBIDDEN_GPUS or name.startswith(("H100", "H200", "B200", "A100-80")):
        raise BudgetRefused(
            f"GPU {gpu!r} is forbidden (never H100, A100-80GB or larger; plain 'A100' is "
            f"ambiguous, ask for 'A100-40GB'). Allowed: {sorted(rates.GPU_RATES)}"
        )
    if name not in rates.GPU_RATES:
        raise BudgetRefused(f"GPU {gpu!r} is unknown and therefore refused. Allowed: {sorted(rates.GPU_RATES)}")
    return name, count


def rate_per_second(gpu: str | None, cores: float, mem_gib: float) -> float:
    """USD per second for one container (no safety factor)."""
    if cores <= 0 or mem_gib <= 0:
        raise BudgetRefused(f"cores and mem_gib must be positive (got {cores}, {mem_gib})")
    name, count = normalize_gpu(gpu)
    gpu_rate = rates.GPU_RATES[name] * count if name else 0.0
    return gpu_rate + cores * rates.CPU_RATE_PER_CORE + mem_gib * rates.MEM_RATE_PER_GIB


def estimate(gpu: str | None, cores: float, mem_gib: float, seconds: float, containers: int) -> float:
    """(gpu_rate + cores*cpu_rate + mem_gib*mem_rate) * seconds * containers * 1.3, in USD."""
    if seconds < 0 or containers < 1:
        raise BudgetRefused(f"seconds must be >= 0 and containers >= 1 (got {seconds}, {containers})")
    return rate_per_second(gpu, cores, mem_gib) * seconds * containers * rates.SAFETY_FACTOR


def job_seconds_per_container(n_inputs: int, containers: int, seconds_per_input: float, scaledown_s: float) -> float:
    """Planned billed seconds per container: its share of inputs + cold start + idle tail."""
    per = math.ceil(n_inputs / max(containers, 1)) * seconds_per_input
    return per + rates.COLD_START_S + scaledown_s


def job_charge(rec: dict[str, Any]) -> float:
    """What one job JSON counts towards cumulative spend."""
    if rec.get("status") in FINISHED and rec.get("actual_usd") is not None:
        return float(rec["actual_usd"])
    return float(rec.get("est_usd") or 0.0)


def load_jobs(jobs_dir: Path) -> list[dict[str, Any]]:
    out = []
    if not jobs_dir.is_dir():
        return out
    for p in sorted(jobs_dir.glob("*.json")):
        with p.open("r", encoding="utf-8", newline="") as fh:
            try:
                rec = json.load(fh)
            except json.JSONDecodeError as exc:  # a corrupt file must not hide spend
                raise BudgetRefused(f"unreadable job file {p}: {exc}") from exc
        rec.setdefault("job_id", p.stem)
        out.append(rec)
    return out


def load_ledger(ledger_csv: Path | None) -> list[dict[str, str]]:
    if ledger_csv is None or not ledger_csv.is_file():
        return []
    with ledger_csv.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def cumulative(jobs_dir: Path, ledger_csv: Path | None = None, exclude_job: str | None = None) -> dict[str, Any]:
    """Spend summary. ``exclude_job`` leaves one job out (used when re-checking that job)."""
    jobs = [j for j in load_jobs(jobs_dir) if j.get("job_id") != exclude_job]
    ids = {j["job_id"] for j in jobs}
    finished = sum(job_charge(j) for j in jobs if j.get("status") in FINISHED)
    running = sum(job_charge(j) for j in jobs if j.get("status") not in FINISHED)
    ledger_only = 0.0
    n_ledger = 0
    for row in load_ledger(ledger_csv):
        jid = (row.get("job_id") or "").strip()
        if not jid or jid in ids or jid == exclude_job:
            continue
        val = row.get("actual_usd") or row.get("est_usd") or "0"
        try:
            ledger_only += float(val)
        except ValueError:
            continue
        n_ledger += 1
    total = finished + running + ledger_only
    return {
        "cumulative_usd": round(total, 6),
        "finished_usd": round(finished, 6),
        "running_est_usd": round(running, 6),
        "ledger_only_usd": round(ledger_only, 6),
        "remaining_usd": round(rates.HARD_CAP_USD - total, 6),
        "jobs": len(jobs) + n_ledger,
        "jobs_json": len(jobs),
        "running_jobs": sum(1 for j in jobs if j.get("status") not in FINISHED),
        "hard_cap_usd": rates.HARD_CAP_USD,
        "freeze_at_usd": rates.FREEZE_AT_USD,
    }


def check_launch(est_usd: float, cumulative_usd: float, approved_by: str | None = None,
                 justification: str | None = None) -> str:
    """Raise BudgetRefused unless the launch is allowed. Returns the tier name."""
    if not math.isfinite(est_usd) or est_usd < 0:
        raise BudgetRefused(f"invalid estimate {est_usd!r}")
    if cumulative_usd >= rates.FREEZE_AT_USD:
        raise BudgetRefused(
            f"budget frozen: cumulative ${cumulative_usd:.4f} >= ${rates.FREEZE_AT_USD:.0f}; no new Modal jobs"
        )
    if cumulative_usd + est_usd > rates.HARD_CAP_USD:
        raise BudgetRefused(
            f"hard cap: cumulative ${cumulative_usd:.4f} + estimate ${est_usd:.4f} > ${rates.HARD_CAP_USD:.0f}"
        )
    if est_usd < rates.TIER_PI_USD:
        return "auto"
    if approved_by != "PI":
        raise BudgetRefused(
            f"estimate ${est_usd:.2f} >= ${rates.TIER_PI_USD:.0f} needs approved_by='PI' (got {approved_by!r}); "
            "stop and ask the PI in your summary"
        )
    if est_usd > rates.TIER_JUSTIFY_USD:
        if not (justification and justification.strip()):
            raise BudgetRefused(
                f"estimate ${est_usd:.2f} > ${rates.TIER_JUSTIFY_USD:.0f} needs approved_by='PI' and a non-empty justification"
            )
        return "pi+justification"
    return "pi"
