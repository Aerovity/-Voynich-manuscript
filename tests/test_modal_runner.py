"""Offline tests for voynich.modal_jobs (no network; a fake executor stands in for Modal)."""

from __future__ import annotations

import contextlib
import json
import math
from pathlib import Path

import pytest

from voynich.modal_jobs import _remote, budget, rates, runner
from voynich.modal_jobs.budget import BudgetRefused

FN = "voynich.modal_jobs.demo:sum_of_squares"


# ------------------------------------------------------------------ estimate arithmetic


def test_estimate_formula_cpu_only():
    got = budget.estimate(None, 2, 4, 100, 3)
    want = (2 * 0.0000131 + 4 * 0.00000222) * 100 * 3 * 1.3
    assert math.isclose(got, want, rel_tol=1e-12)


@pytest.mark.parametrize("gpu,rate", [("T4", 0.000150), ("L4", 0.000206), ("A10", 0.000275),
                                      ("A10G", 0.000275), ("L40S", 0.000553), ("A100-40GB", 0.000608),
                                      ("l4", 0.000206)])
def test_estimate_formula_gpu(gpu, rate):
    got = budget.estimate(gpu, 1, 2, 60, 2)
    want = (rate + 0.0000131 + 2 * 0.00000222) * 60 * 2 * 1.3
    assert math.isclose(got, want, rel_tol=1e-12)


def test_estimate_multi_gpu_count():
    assert math.isclose(budget.estimate("T4:2", 1, 1, 10, 1),
                        (2 * 0.000150 + 0.0000131 + 0.00000222) * 10 * 1.3, rel_tol=1e-12)


@pytest.mark.parametrize("gpu", ["H100", "h100", "H100!", "A100-80GB", "A100", "H200", "B200", "MI300X", "V100", "H100:2"])
def test_forbidden_or_unknown_gpu_refused(gpu):
    with pytest.raises(BudgetRefused):
        budget.estimate(gpu, 1, 1, 10, 1)


def test_bad_resources_refused():
    with pytest.raises(BudgetRefused):
        budget.estimate(None, 0, 1, 10, 1)
    with pytest.raises(BudgetRefused):
        budget.estimate(None, 1, 1, 10, 0)


# ------------------------------------------------------------------ tiers and caps


def test_tier_auto_below_3():
    assert budget.check_launch(2.99, 0.0) == "auto"


@pytest.mark.parametrize("est", [3.0, 10.0, 15.0])
def test_tier_pi_required(est):
    with pytest.raises(BudgetRefused, match="approved_by"):
        budget.check_launch(est, 0.0)
    with pytest.raises(BudgetRefused):
        budget.check_launch(est, 0.0, approved_by="worker")
    assert budget.check_launch(est, 0.0, approved_by="PI") == "pi"


def test_tier_justification_above_15():
    with pytest.raises(BudgetRefused, match="justification"):
        budget.check_launch(15.01, 0.0, approved_by="PI")
    with pytest.raises(BudgetRefused, match="justification"):
        budget.check_launch(20.0, 0.0, approved_by="PI", justification="   ")
    with pytest.raises(BudgetRefused):
        budget.check_launch(20.0, 0.0, justification="because")
    assert budget.check_launch(20.0, 0.0, approved_by="PI", justification="needed for H7") == "pi+justification"


def test_hard_cap_and_freeze():
    with pytest.raises(BudgetRefused, match="hard cap"):
        budget.check_launch(12.0, 89.0, approved_by="PI")  # below freeze, but 89 + 12 > 100
    with pytest.raises(BudgetRefused, match="hard cap"):
        budget.check_launch(20.0, 85.0, approved_by="PI", justification="x")
    with pytest.raises(BudgetRefused, match="frozen"):
        budget.check_launch(0.001, 90.0)
    assert budget.check_launch(0.5, 89.99) == "auto"
    with pytest.raises(BudgetRefused):
        budget.check_launch(float("nan"), 0.0)


# ------------------------------------------------------------------ cumulative accounting


def _job(d: Path, jid: str, status: str, est: float, actual):
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{jid}.json").write_text(json.dumps({"job_id": jid, "status": status, "est_usd": est,
                                               "actual_usd": actual}), encoding="utf-8")


def test_cumulative_mixes_actual_and_estimate(tmp_path):
    jd = tmp_path / "jobs"
    _job(jd, "a", "done", 5.0, 1.0)
    _job(jd, "b", "failed", 5.0, 0.5)
    _job(jd, "c", "running", 2.0, None)
    ledger = tmp_path / "modal.csv"
    ledger.write_text("job_id,hypothesis_id,gpu,containers,est_usd,actual_usd,start,end,approved_by,result_path\n"
                      "W0-hello,W0,none,1,0.0002,0.0002,,,PI,\n"
                      "a,X,none,1,5,1.0,,,PI,\n", encoding="utf-8")
    s = budget.cumulative(jd, ledger)
    assert math.isclose(s["cumulative_usd"], 3.5002)
    assert math.isclose(s["running_est_usd"], 2.0)
    assert math.isclose(s["ledger_only_usd"], 0.0002)
    assert s["jobs"] == 4 and s["running_jobs"] == 1
    assert math.isclose(s["remaining_usd"], 100 - 3.5002)
    assert math.isclose(budget.cumulative(jd, ledger, exclude_job="c")["cumulative_usd"], 1.5002)


def test_cumulative_empty(tmp_path):
    assert budget.cumulative(tmp_path / "none", None)["cumulative_usd"] == 0.0


# ------------------------------------------------------------------ fake executor


class FakeSession:
    app_id = "ap-fake"

    def __init__(self, log, seconds=None):
        self.log = log
        self.seconds = seconds

    def _call(self, i, p):
        env = _remote.invoke(p)
        env["task_id"] = f"task-{i % 2}"
        if self.seconds is not None:
            env["seconds"] = self.seconds
        return env

    def smoke(self, payloads, limit_s):
        self.log.append(("smoke", len(payloads), limit_s))
        return [self._call(i, p) for i, p in enumerate(payloads)]

    def map(self, payloads):
        self.log.append(("map", len(payloads)))
        return [self._call(i, p) for i, p in enumerate(payloads)]


def fake_executor(log, seconds=None, check_json=None):
    @contextlib.contextmanager
    def ex(spec):
        log.append(("open", spec))
        if check_json is not None:
            check_json()
        yield FakeSession(log, seconds)
    return ex


def _kw(tmp_path, **over):
    kw = dict(cores=1, mem_gib=0.5, timeout_s=60, max_containers=2, est_seconds_per_input=1.0,
              jobs_dir=tmp_path / "jobs", ledger_csv=tmp_path / "none.csv",
              experiments_dir=tmp_path / "exp", verbose=False)
    kw.update(over)
    return kw


def test_json_lifecycle_done(tmp_path):
    log = []
    job_json = tmp_path / "jobs" / "T-1.json"

    def check():  # JSON must exist with status running BEFORE the executor opens
        rec = json.loads(job_json.read_text(encoding="utf-8"))
        assert rec["status"] == "running" and rec["est_usd"] > 0 and rec["actual_usd"] is None

    out = runner.run_map("T-1", "HX", FN, [{"n": k} for k in range(5)],
                         executor=fake_executor(log, check_json=check), **_kw(tmp_path))
    assert out == [{"n": k, "value": sum(i * i for i in range(k))} for k in range(5)]
    assert [x[0] for x in log] == ["open", "smoke", "map"]
    assert log[1][1] == 2 and log[1][2] == 120.0 and log[2][1] == 3
    rec = json.loads(job_json.read_text(encoding="utf-8"))
    assert rec["status"] == "done" and rec["error"] is None
    assert rec["actual_usd"] is not None and rec["actual_usd"] < 0.01
    assert rec["containers_used"] == 2 and rec["wall_clock_s"] >= 0
    assert rec["preemptible"] is True and rec["region"] is None
    assert rec["est_usd"] != rec["est_usd_initial"]  # re-estimated from the smoke timings
    res = json.loads((tmp_path / "exp" / "HX" / "modal" / "T-1" / "results.json").read_text(encoding="utf-8"))
    assert len(res["outputs"]) == 5 and all(o["ok"] for o in res["outputs"])
    s = budget.cumulative(tmp_path / "jobs", None)
    assert math.isclose(s["cumulative_usd"], rec["actual_usd"]) and s["running_jobs"] == 0


def test_duplicate_job_id_refused(tmp_path):
    runner.run_map("T-dup", "HX", FN, [{"n": 1}], executor=fake_executor([]), **_kw(tmp_path))
    with pytest.raises(runner.RunnerError, match="already exists"):
        runner.run_map("T-dup", "HX", FN, [{"n": 1}], executor=fake_executor([]), **_kw(tmp_path))


def test_failure_finalises_json(tmp_path):
    with pytest.raises(runner.RunnerError, match="smoke failed"):
        runner.run_map("T-boom", "HX", "voynich.modal_jobs.demo:boom", [{"n": 1}, {"n": 2}, {"n": 3}],
                       executor=fake_executor([]), **_kw(tmp_path))
    rec = json.loads((tmp_path / "jobs" / "T-boom.json").read_text(encoding="utf-8"))
    assert rec["status"] == "failed" and "ValueError" in rec["error"] and rec["actual_usd"] is not None


def test_executor_crash_uses_upper_bound(tmp_path):
    @contextlib.contextmanager
    def bad(spec):
        raise ConnectionError("no network in tests")
        yield  # pragma: no cover

    with pytest.raises(runner.RunnerError):
        runner.run_map("T-crash", "HX", FN, [{"n": 1}], executor=bad, **_kw(tmp_path))
    rec = json.loads((tmp_path / "jobs" / "T-crash.json").read_text(encoding="utf-8"))
    assert rec["status"] == "failed" and rec["actual_basis"].startswith("UPPER BOUND")


@pytest.mark.parametrize("over,exc", [
    (dict(gpu="H100"), BudgetRefused),
    (dict(gpu="A100-80GB"), BudgetRefused),
    (dict(est_seconds_per_input=2000.0, max_containers=50), BudgetRefused),  # tier >= $3 without PI
    (dict(scaledown_s=600), runner.RunnerError),
    (dict(smoke_inputs=0), runner.RunnerError),
])
def test_refusals_write_nothing_and_never_open_executor(tmp_path, over, exc):
    log = []
    with pytest.raises(exc):
        runner.run_map("T-ref", "HX", FN, [{"n": k} for k in range(200)],
                       executor=fake_executor(log), **_kw(tmp_path, **over))
    assert log == []
    assert not (tmp_path / "jobs" / "T-ref.json").exists()
    assert not (tmp_path / "exp").exists()


def test_refused_when_frozen(tmp_path):
    _job(tmp_path / "jobs", "big", "done", 95.0, 90.0)
    log = []
    with pytest.raises(BudgetRefused, match="frozen"):
        runner.run_map("T-f", "HX", FN, [{"n": 1}], executor=fake_executor(log), **_kw(tmp_path))
    assert log == [] and not (tmp_path / "jobs" / "T-f.json").exists()


def test_reestimate_after_smoke_can_refuse(tmp_path):
    # Initial estimate is tiny, but the smoke says 300 s/input on L40S x 2 containers x 200 inputs.
    log = []
    with pytest.raises(BudgetRefused, match="after smoke"):
        runner.run_map("T-re", "HX", FN, [{"n": k} for k in range(200)], gpu="L40S",
                       executor=fake_executor(log, seconds=300.0),
                       **_kw(tmp_path, est_seconds_per_input=0.01))
    assert [x[0] for x in log] == ["open", "smoke"]  # the rest never ran
    rec = json.loads((tmp_path / "jobs" / "T-re.json").read_text(encoding="utf-8"))
    assert rec["status"] == "failed" and "refused after smoke" in rec["error"] and rec["est_usd"] >= 3


def test_bad_fn_and_inputs(tmp_path):
    with pytest.raises(runner.RunnerError):
        runner.run_map("T-x", "HX", "os:system", [1], executor=fake_executor([]), **_kw(tmp_path))
    with pytest.raises(runner.RunnerError):
        runner.run_map("T-x", "HX", "voynich.nope.missing:f", [1], executor=fake_executor([]), **_kw(tmp_path))
    with pytest.raises(runner.RunnerError):
        runner.run_map("T-x", "HX", FN, [object()], executor=fake_executor([]), **_kw(tmp_path))
    with pytest.raises(runner.RunnerError):
        runner.run_map("bad id", "HX", FN, [1], executor=fake_executor([]), **_kw(tmp_path))


# ------------------------------------------------------------------ locked-path check


def test_locked_and_key_paths_refused(tmp_path):
    locked = tmp_path / ".lab" / "locked"
    locked.mkdir(parents=True)
    (locked / "pages.json").write_text("{}", encoding="utf-8")
    with pytest.raises(BudgetRefused):
        runner.assert_shippable(locked / "pages.json", locked_dir=locked)
    with pytest.raises(BudgetRefused):
        runner.assert_shippable(locked, locked_dir=locked)
    k = tmp_path / "secret.key"
    k.write_text("x", encoding="utf-8")
    with pytest.raises(BudgetRefused):
        runner.assert_shippable(k, locked_dir=locked)
    d = tmp_path / "bundle"
    d.mkdir()
    (d / "a.KEY").write_text("x", encoding="utf-8")
    with pytest.raises(BudgetRefused):
        runner.assert_shippable(d, locked_dir=locked)
    ok = tmp_path / "ok.json"
    ok.write_text("{}", encoding="utf-8")
    assert runner.assert_shippable(ok, locked_dir=locked) == ok


def test_real_locked_dir_and_inputs_refused(tmp_path):
    from voynich import paths
    with pytest.raises(BudgetRefused):
        runner.assert_shippable(paths.LOCKED_DIR / "anything.json")
    with pytest.raises(BudgetRefused):
        runner.assert_inputs_clean([{"path": "C:\\x\\.lab\\locked\\f.json"}])
    with pytest.raises(BudgetRefused):
        runner.assert_inputs_clean(["test.key"])
    log = []
    with pytest.raises(BudgetRefused):
        runner.run_map("T-lk", "HX", FN, [{"n": 1}], executor=fake_executor(log),
                       local_files={str(paths.LOCKED_DIR / "x.json"): "/data/x.json"}, **_kw(tmp_path))
    assert log == [] and not (tmp_path / "jobs" / "T-lk.json").exists()
    runner.assert_shippable(paths.SRC_DIR)  # the package itself is clean


def test_status_cli(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(runner, "JOBS_DIR", tmp_path / "jobs")
    monkeypatch.setattr(runner, "LEDGER_CSV", tmp_path / "none.csv")
    _job(tmp_path / "jobs", "a", "running", 0.25, None)
    assert runner.main(["status"]) == 0
    line = capsys.readouterr().out.strip()
    s = json.loads(line)
    assert "\n" not in line and s["cumulative_usd"] == 0.25 and s["running_est_usd"] == 0.25
    assert s["remaining_usd"] == 99.75 and s["jobs"] == 1


def test_rates_table_matches_spec():
    assert rates.GPU_RATES == {"T4": 0.000150, "L4": 0.000206, "A10": 0.000275, "L40S": 0.000553,
                               "A100-40GB": 0.000608}
    assert (rates.HARD_CAP_USD, rates.FREEZE_AT_USD, rates.TIER_PI_USD, rates.TIER_JUSTIFY_USD) == (100, 90, 3, 15)
    assert rates.SMOKE_LIMIT_S <= 120
