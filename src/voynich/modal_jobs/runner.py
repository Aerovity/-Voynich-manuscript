"""The single gateway from the lab to Modal, with a hard cost guard.

Workers call :func:`run_map`; nothing else in the repository may launch Modal work.

    uv run python -m voynich.modal_jobs.runner status      # one JSON line: spend summary
    uv run python -m voynich.modal_jobs.runner estimate --cores 1 --mem-gib 0.5 --seconds 60

Lifecycle of a job (``.lab/modal_jobs/<job_id>.json``):
  checks -> JSON ``running`` with the estimate -> smoke on the first inputs (<= 120 s)
  -> re-estimate and re-check tiers -> rest of the inputs -> results file -> JSON ``done``/``failed``
  with wall-clock, containers used and ``actual_usd``.
A refusal before launch raises :class:`BudgetRefused` and writes nothing anywhere.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as _dt
import json
import math
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from importlib import metadata as _md
from importlib import util as _iu
from pathlib import Path
from typing import Any, Callable, Iterator, Protocol, Sequence

from voynich import paths
from voynich.modal_jobs import _remote, budget, rates
from voynich.modal_jobs.budget import BudgetRefused

JOBS_DIR: Path = paths.LAB_DIR / "modal_jobs"
LEDGER_CSV: Path = paths.LEDGER_DIR / "modal.csv"  # read only
BASE_PACKAGES = ("numpy", "scipy", "pandas", "scikit-learn", "pyyaml", "tokenizers")
PYTHON_VERSION = f"{sys.version_info.major}.{sys.version_info.minor}"
BOOT_ALLOWANCE_S = 5.0  # container start before our module is imported (not measurable)
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$")


class RunnerError(RuntimeError):
    """A job could not run or finished with failures (its JSON is finalised first)."""


# --------------------------------------------------------------------------- helpers


def _now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        json.dump(obj, fh, indent=2, sort_keys=False)
        fh.write("\n")
    os.replace(tmp, path)


def _git_commit() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=paths.REPO_ROOT, capture_output=True,
                             text=True, timeout=10, check=False)
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def _is_forbidden_path(p: Path, locked_dir: Path) -> bool:
    p = p.resolve()
    locked = locked_dir.resolve()
    if p.suffix.lower() == ".key" or any(part.lower().endswith(".key") for part in p.parts):
        return True
    return p == locked or locked in p.parents


def assert_shippable(path: str | Path, *, locked_dir: Path | None = None) -> Path:
    """Refuse anything under ``.lab/locked/`` or any ``*.key`` file (also inside a directory)."""
    locked_dir = locked_dir or paths.LOCKED_DIR
    p = Path(path)
    if _is_forbidden_path(p, locked_dir):
        raise BudgetRefused(f"refusing to ship {p}: LOCKED folder or *.key file")
    if p.is_dir():
        for child in p.rglob("*"):
            if _is_forbidden_path(child, locked_dir):
                raise BudgetRefused(f"refusing to ship {p}: it contains {child}")
    return p


def assert_inputs_clean(inputs: Sequence[Any]) -> None:
    """Inputs must be JSON-serialisable and must not point at locked material."""
    for i, x in enumerate(inputs):
        try:
            s = json.dumps(x)
        except (TypeError, ValueError) as exc:
            raise RunnerError(f"input {i} is not JSON-serialisable: {exc}") from exc
        low = s.lower().replace("\\\\", "/")
        if ".lab/locked" in low or re.search(r"\.key\"", low):
            raise BudgetRefused(f"input {i} references LOCKED material or a *.key file")


def _pip_specs(extra_pip: Sequence[str]) -> list[str]:
    specs = []
    for pkg in BASE_PACKAGES:
        try:
            specs.append(f"{pkg}=={_md.version(pkg)}")
        except _md.PackageNotFoundError:
            specs.append(pkg)
    return specs + [str(x) for x in extra_pip]


# --------------------------------------------------------------------------- job spec


@dataclass
class JobSpec:
    job_id: str
    hypothesis_id: str
    fn: str
    gpu: str | None
    cores: float
    mem_gib: float
    timeout_s: int
    max_containers: int
    scaledown_s: int
    extra_pip: tuple[str, ...] = ()
    local_files: dict[str, str] = field(default_factory=dict)  # local path -> absolute remote path

    @property
    def modal_gpu(self) -> str | None:
        name, count = budget.normalize_gpu(self.gpu)
        if name is None:
            return None
        return name if count == 1 else f"{name}:{count}"


# --------------------------------------------------------------------------- executors


class Session(Protocol):
    app_id: str | None

    def smoke(self, payloads: list[dict], limit_s: float) -> list[dict]: ...

    def map(self, payloads: list[dict]) -> list[dict]: ...


Executor = Callable[[JobSpec], contextlib.AbstractContextManager[Session]]


def _error_env(exc: BaseException | str) -> dict:
    return {"ok": False, "error": exc if isinstance(exc, str) else f"{type(exc).__name__}: {exc}"}


class _ModalSession:
    def __init__(self, fn_handle: Any, app: Any) -> None:
        self._fn = fn_handle
        self.app_id = getattr(app, "app_id", None)

    def smoke(self, payloads: list[dict], limit_s: float) -> list[dict]:
        deadline = time.monotonic() + limit_s
        calls = [self._fn.spawn(p) for p in payloads]
        out: list[dict] = []
        for call in calls:
            remaining = deadline - time.monotonic()
            try:
                if remaining <= 0:
                    raise TimeoutError(f"smoke exceeded {limit_s:.0f} s")
                out.append(call.get(timeout=remaining))
            except Exception as exc:  # timeout or remote crash
                with contextlib.suppress(Exception):
                    call.cancel(terminate_containers=True)
                out.append(_error_env(exc))
        return out

    def map(self, payloads: list[dict]) -> list[dict]:
        res = []
        for r in self._fn.map(payloads, return_exceptions=True, order_outputs=True):
            res.append(r if isinstance(r, dict) else _error_env(r))
        return res


def build_image(spec: JobSpec):
    """Slim Debian + pinned project deps + extra_pip + local files + the ``voynich`` package."""
    import modal

    image = modal.Image.debian_slim(python_version=PYTHON_VERSION).uv_pip_install(*_pip_specs(spec.extra_pip))
    for local, remote in spec.local_files.items():
        assert_shippable(local)
        image = image.add_local_file(Path(local), remote)
    assert_shippable(paths.SRC_DIR)
    # Default ignore ships only *.py files of the package; *.key is refused above anyway.
    return image.add_local_python_source("voynich")


@contextlib.contextmanager
def modal_executor(spec: JobSpec, verbose: bool = True) -> Iterator[Session]:
    """Real executor: one ephemeral app per job; preemptible, no region, bounded everything."""
    import modal

    app = modal.App(f"voynich-{spec.job_id}")
    fn = app.function(
        image=build_image(spec),
        gpu=spec.modal_gpu,
        cpu=float(spec.cores),
        memory=int(math.ceil(spec.mem_gib * 1024)),
        timeout=int(spec.timeout_s),
        max_containers=int(spec.max_containers),
        scaledown_window=int(spec.scaledown_s),
        retries=0,
        include_source=False,
        # region: never set. nonpreemptible: never set (default False = preemptible).
    )(_remote.invoke)
    ctx = modal.enable_output() if verbose else contextlib.nullcontext()
    with ctx, app.run():
        yield _ModalSession(fn, app)


# --------------------------------------------------------------------------- accounting


def measured_cost(envs: Sequence[dict], spec: JobSpec, wall_s: float) -> dict:
    """Billed-seconds estimate from container-side timings; upper bound from wall-clock."""
    rate = budget.rate_per_second(spec.gpu, spec.cores, spec.mem_gib)
    spans: dict[str, list[float]] = {}
    for e in envs:
        if "task_id" in e and "boot" in e and "t_end" in e:
            lo_hi = spans.setdefault(e["task_id"], [e["boot"], e["t_end"]])
            lo_hi[0] = min(lo_hi[0], e["boot"])
            lo_hi[1] = max(lo_hi[1], e["t_end"])
    upper = rate * wall_s * spec.max_containers
    if spans:
        per = {k: (v[1] - v[0]) + spec.scaledown_s + BOOT_ALLOWANCE_S for k, v in spans.items()}
        actual = rate * sum(per.values())
        basis = (f"measured per-container span (module import -> last output) + scaledown_window "
                 f"{spec.scaledown_s}s + {BOOT_ALLOWANCE_S:.0f}s boot allowance, x rates (no 1.3 factor)")
        # Calls that died without timings are covered by the upper bound.
        if any("t_end" not in e for e in envs):
            actual = max(actual, upper)
            basis = "UPPER BOUND: some calls returned no timings; wall-clock x max_containers x rates"
        return {"actual_usd": round(actual, 6), "actual_basis": basis, "upper_bound_usd": round(upper, 6),
                "containers_used": len(spans), "container_seconds": {k: round(v, 3) for k, v in per.items()}}
    return {"actual_usd": round(upper, 6),
            "actual_basis": "UPPER BOUND: per-container seconds unknown; wall-clock x max_containers x rates",
            "upper_bound_usd": round(upper, 6), "containers_used": None, "container_seconds": {}}


# --------------------------------------------------------------------------- main API


def run_map(
    job_id: str,
    hypothesis_id: str,
    fn: str,
    inputs: Sequence[Any],
    *,
    cores: float,
    mem_gib: float,
    gpu: str | None = None,
    timeout_s: int,
    max_containers: int,
    est_seconds_per_input: float,
    approved_by: str | None = None,
    justification: str | None = None,
    extra_pip: Sequence[str] = (),
    smoke_inputs: int = 2,
    scaledown_s: int = rates.DEFAULT_SCALEDOWN_S,
    local_files: dict[str, str] | None = None,
    meta: dict | None = None,
    allow_failures: bool = False,
    verbose: bool = True,
    executor: Executor | None = None,
    jobs_dir: Path | None = None,
    ledger_csv: Path | None = None,
    experiments_dir: Path | None = None,
) -> list:
    """Run ``fn`` (``"voynich.pkg.module:function"``, one JSON arg -> JSON result) over ``inputs``
    on Modal, under the cost guard. Returns results in input order (``None`` for failed inputs
    when ``allow_failures``; otherwise any failure raises RunnerError after bookkeeping)."""
    jobs_dir = jobs_dir or JOBS_DIR
    ledger_csv = LEDGER_CSV if ledger_csv is None else ledger_csv
    experiments_dir = experiments_dir or paths.EXPERIMENTS_DIR
    executor = executor or (lambda s: modal_executor(s, verbose=verbose))
    inputs = list(inputs)
    local_files = dict(local_files or {})

    # ---- validation (nothing written yet) ----
    for name, val in (("job_id", job_id), ("hypothesis_id", hypothesis_id)):
        if not _ID_RE.match(str(val)):
            raise RunnerError(f"{name} {val!r} must match {_ID_RE.pattern}")
    if not (fn.startswith("voynich.") and fn.count(":") == 1):
        raise RunnerError(f"fn must be 'voynich.pkg.module:function', got {fn!r}")
    try:
        found = _iu.find_spec(fn.split(":")[0]) is not None
    except ModuleNotFoundError:
        found = False
    if not found:
        raise RunnerError(f"module of {fn!r} not found locally")
    if not inputs:
        raise RunnerError("no inputs")
    if not (1 <= int(timeout_s) <= 24 * 3600):
        raise RunnerError("timeout_s must be in [1, 86400]")
    if int(max_containers) < 1:
        raise RunnerError("max_containers must be >= 1")
    if not (2 <= int(scaledown_s) <= rates.MAX_SCALEDOWN_S):
        raise RunnerError(f"scaledown_s must be in [2, {rates.MAX_SCALEDOWN_S}] (keep it short)")
    if est_seconds_per_input <= 0:
        raise RunnerError("est_seconds_per_input must be > 0")
    if smoke_inputs < 1:
        raise RunnerError("smoke_inputs must be >= 1 (a smoke test always runs first)")
    assert_inputs_clean(inputs)
    for local, remote in local_files.items():
        assert_shippable(local)
        if not Path(local).is_file():
            raise RunnerError(f"local file {local} does not exist")
        if not remote.startswith("/"):
            raise RunnerError(f"remote path {remote!r} must be absolute (e.g. /data/x.json)")
    assert_shippable(paths.SRC_DIR)
    job_path = jobs_dir / f"{job_id}.json"
    if job_path.exists():
        raise RunnerError(f"job {job_id} already exists at {job_path}; pick a new job_id")

    spec = JobSpec(job_id, hypothesis_id, fn, gpu, float(cores), float(mem_gib), int(timeout_s),
                   int(max_containers), int(scaledown_s), tuple(extra_pip), local_files)
    n = len(inputs)
    planned = min(spec.max_containers, n)
    secs = budget.job_seconds_per_container(n, planned, est_seconds_per_input, spec.scaledown_s)
    est = budget.estimate(gpu, cores, mem_gib, secs, planned)  # also refuses forbidden GPUs
    cum = budget.cumulative(jobs_dir, ledger_csv)["cumulative_usd"]
    tier = budget.check_launch(est, cum, approved_by, justification)

    # ---- JSON 'running' before anything reaches Modal ----
    rec: dict[str, Any] = {
        "job_id": job_id, "hypothesis_id": hypothesis_id, "fn": fn, "status": "running",
        "gpu": spec.modal_gpu or "none", "cores": spec.cores, "mem_gib": spec.mem_gib,
        "timeout_s": spec.timeout_s, "max_containers": spec.max_containers, "containers": planned,
        "scaledown_window_s": spec.scaledown_s, "preemptible": True, "region": None,
        "n_inputs": n, "smoke_inputs": min(smoke_inputs, n), "est_seconds_per_input": est_seconds_per_input,
        "est_usd_initial": round(est, 6), "est_usd": round(est, 6), "tier": tier,
        "approved_by": approved_by, "justification": justification,
        "cumulative_before_usd": cum, "extra_pip": list(extra_pip),
        "local_files": {str(k): v for k, v in local_files.items()},
        "start": _now(), "end": None, "wall_clock_s": None, "containers_used": None,
        "actual_usd": None, "actual_basis": None, "upper_bound_usd": None,
        "result_path": None, "modal_app_id": None, "git_commit": _git_commit(), "error": None,
    }
    _write_json(job_path, rec)

    payloads = [{"fn": fn, "arg": x} for x in inputs]
    k = min(smoke_inputs, n)
    envs: list[dict] = []
    t0 = time.monotonic()
    failure: str | None = None
    refusal: BudgetRefused | None = None
    try:
        with executor(spec) as session:
            rec["modal_app_id"] = getattr(session, "app_id", None)
            t_smoke = time.monotonic()
            smoke = session.smoke(payloads[:k], rates.SMOKE_LIMIT_S)
            smoke_wall = time.monotonic() - t_smoke
            envs.extend(smoke)
            bad = [e.get("error") for e in smoke if not e.get("ok")]
            spi = max((e.get("seconds", 0.0) for e in smoke), default=0.0)
            rec["smoke"] = {"wall_clock_s": round(smoke_wall, 3), "max_seconds_per_input": round(spi, 4),
                            "errors": bad}
            if bad:
                failure = f"smoke failed: {bad[0]}"
            else:
                rest = n - k
                if rest > 0:
                    # Re-estimate the full job from measured seconds (never below 0.01 s/input).
                    spi_eff = max(spi, 0.01)
                    secs2 = budget.job_seconds_per_container(n, planned, spi_eff, spec.scaledown_s)
                    est2 = budget.estimate(gpu, cores, mem_gib, secs2, planned)
                    rec["est_usd"] = round(est2, 6)
                    rec["est_seconds_per_input_measured"] = round(spi_eff, 4)
                    cum2 = budget.cumulative(jobs_dir, ledger_csv, exclude_job=job_id)["cumulative_usd"]
                    try:
                        rec["tier"] = budget.check_launch(est2, cum2, approved_by, justification)
                    except BudgetRefused as exc:
                        refusal = exc
                        failure = f"refused after smoke re-estimate: {exc}"
                    if refusal is None:
                        _write_json(job_path, rec)
                        envs.extend(session.map(payloads[k:]))
    except Exception as exc:  # executor/Modal failure: still finalise the JSON
        failure = failure or f"{type(exc).__name__}: {exc}"
    wall = time.monotonic() - t0

    # ---- results + final accounting ----
    results = [e.get("result") if e.get("ok") else None for e in envs]
    n_failed = sum(1 for e in envs if not e.get("ok"))
    if failure is None and n_failed:
        failure = f"{n_failed} of {n} inputs failed; first: {next(e.get('error') for e in envs if not e.get('ok'))}"
    if failure is None and len(envs) != n:
        failure = f"expected {n} outputs, got {len(envs)}"
    out_dir = experiments_dir / hypothesis_id / "modal" / job_id
    res_path = out_dir / "results.json"
    _write_json(res_path, {
        "job_id": job_id, "hypothesis_id": hypothesis_id, "fn": fn, "git_commit": rec["git_commit"],
        "meta": meta or {}, "n_inputs": n, "finished": _now(),
        "outputs": [{"index": i, "input": inputs[i] if i < n else None, "ok": e.get("ok", False),
                     "result": e.get("result"), "error": e.get("error"),
                     "seconds": e.get("seconds"), "task_id": e.get("task_id")} for i, e in enumerate(envs)],
    })
    cost = measured_cost(envs, spec, wall)
    try:
        rel = res_path.resolve().relative_to(paths.REPO_ROOT).as_posix()
    except ValueError:
        rel = str(res_path)
    rec.update(cost)
    rec.update({"status": "failed" if failure else "done", "end": _now(), "wall_clock_s": round(wall, 3),
                "result_path": rel, "error": failure})
    _write_json(job_path, rec)

    if refusal is not None:
        raise BudgetRefused(f"{job_id} refused after smoke re-estimate: {refusal} "
                            f"(smoke cost ${rec['actual_usd']:.6f} recorded; nothing else ran)")
    if failure and not (allow_failures and len(envs) == n and envs):
        raise RunnerError(f"{job_id} failed: {failure}. See {job_path} and {res_path}")
    return results


# --------------------------------------------------------------------------- CLI


def status(jobs_dir: Path | None = None, ledger_csv: Path | None = None) -> dict:
    return budget.cumulative(jobs_dir or JOBS_DIR, LEDGER_CSV if ledger_csv is None else ledger_csv)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m voynich.modal_jobs.runner")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="one JSON line: cumulative spend, running estimates, remaining, job count")
    e = sub.add_parser("estimate", help="price a job without launching it")
    e.add_argument("--gpu", default=None)
    e.add_argument("--cores", type=float, required=True)
    e.add_argument("--mem-gib", type=float, required=True)
    e.add_argument("--seconds", type=float, required=True, help="billed seconds per container")
    e.add_argument("--containers", type=int, default=1)
    args = ap.parse_args(argv)
    if args.cmd == "status":
        print(json.dumps(status()))
        return 0
    try:
        est = budget.estimate(args.gpu, args.cores, args.mem_gib, args.seconds, args.containers)
        cum = status()["cumulative_usd"]
        try:
            tier = budget.check_launch(est, cum)
        except BudgetRefused as exc:
            tier = f"needs approval/refused: {exc}"
        print(json.dumps({"est_usd": round(est, 6), "cumulative_usd": cum, "tier": tier}))
        return 0
    except BudgetRefused as exc:
        print(json.dumps({"refused": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
