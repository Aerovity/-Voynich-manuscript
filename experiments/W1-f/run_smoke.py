"""W1-f end-to-end check of the Modal gateway: sum of squares over 4 inputs.

uv run python experiments/W1-f/run_smoke.py
"""

from __future__ import annotations

import json

from voynich.modal_jobs import runner


def main() -> None:
    out = runner.run_map(
        "W1-f-smoke",
        "W1-f",
        "voynich.modal_jobs.demo:sum_of_squares",
        [{"n": n} for n in (10, 100, 1000, 10000)],
        cores=1,
        mem_gib=0.5,
        timeout_s=60,
        max_containers=2,
        est_seconds_per_input=1.0,
        smoke_inputs=2,
        meta={"seed": 408, "purpose": "runner smoke test; no manuscript data"},
    )
    print(json.dumps(out))


if __name__ == "__main__":
    main()
