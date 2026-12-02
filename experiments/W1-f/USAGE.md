# Launching a Modal job (W1-f gateway)

Every heavy job goes through `voynich.modal_jobs.runner.run_map`. Nothing else may call Modal.

## 1. Write the remote function

A plain top-level function inside the `voynich` package taking ONE JSON-serialisable argument
and returning a JSON-serialisable result, e.g. `src/voynich/leaves/H7.py`:

```python
def score_chunk(arg: dict) -> dict:
    import numpy as np                      # heavy imports inside the function are fine
    rng = np.random.default_rng(arg["seed"])
    ...
    return {"chunk": arg["chunk"], "score": float(score)}
```

Rules for the remote side:
- Only the `voynich` package's `*.py` files are shipped. `voynich.paths` cannot be used in the
  container (there is no `pyproject.toml` there) -- pass data as arguments, or bake a file in with
  `local_files={"C:/.../data/processed/x.json": "/data/x.json"}` and open `/data/x.json` remotely.
- Never pass locked pages. Anything under `.lab/locked/` or any `*.key` file is refused.
- Load pages locally with `voynich.data.load_pages(split=...)` and pass what you need as inputs.

## 2. Price it

```
uv run python -m voynich.modal_jobs.runner estimate --cores 2 --mem-gib 4 --seconds 600 --containers 4
uv run python -m voynich.modal_jobs.runner estimate --gpu L4 --cores 4 --mem-gib 16 --seconds 900
uv run python -m voynich.modal_jobs.runner status      # cumulative spend, remaining budget
```

`estimate = (gpu + cores*0.0000131 + GiB*0.00000222) * seconds * containers * 1.3`.
The runner plans `seconds` per container as `ceil(n/containers) * s_per_input + 30 s cold start + scaledown`.

| estimate | what happens |
|---|---|
| < $3 | runs after the job JSON is written |
| $3 - $15 | refused unless `approved_by="PI"` -- stop and ask the PI in your summary |
| > $15 | refused unless `approved_by="PI"` and a non-empty `justification` |
| cumulative + estimate > $100, or cumulative >= $90 | always refused |

GPUs: T4, L4, A10, L40S, A100-40GB (counts like `"L4:2"`). H100, A100-80GB, plain "A100" and
anything else are refused. Never pass `approved_by="PI"` unless the PI wrote that approval to you.

## 3. Launch (complete example)

`experiments/H7/run_modal.py`:

```python
from voynich.data import load_pages
from voynich.modal_jobs import runner


def main() -> None:
    pages = load_pages(split="fit")
    inputs = [{"chunk": i, "seed": 408 + i, "folios": [p.folio for p in pages[i::8]]} for i in range(8)]
    results = runner.run_map(
        "H7-score-001",                   # unique job id -> .lab/modal_jobs/H7-score-001.json
        "H7",                             # results -> experiments/H7/modal/H7-score-001/results.json
        "voynich.leaves.H7:score_chunk",
        inputs,
        cores=2,
        mem_gib=4,
        gpu=None,                         # or "L4"
        timeout_s=900,                    # per input, hard
        max_containers=4,
        est_seconds_per_input=300,
        extra_pip=(),                     # e.g. ("torch==2.9.1",)
        smoke_inputs=2,                   # always >= 1; smoke is hard-limited to 120 s
        meta={"seed": 408},               # stored in results.json (add translit SHA-256 here)
    )
    print(results)


if __name__ == "__main__":
    main()
```

Run with `uv run python experiments/H7/run_modal.py`.

## 4. What the runner does

1. Validates arguments, refuses forbidden GPUs, locked paths, `*.key`, non-JSON inputs, duplicate job ids.
2. Estimates and checks tiers/caps. A refusal raises `BudgetRefused`; nothing is written or launched.
3. Writes `.lab/modal_jobs/<job_id>.json` with `status: running` and `est_usd`.
4. Builds a slim Debian image (local Python version, pinned numpy/scipy/pandas/scikit-learn/pyyaml/
   tokenizers + `extra_pip`), ships `voynich` via `add_local_python_source`. Preemptible, no region,
   `retries=0`, `scaledown_window=5` s (2-60 allowed), `max_containers` and `timeout` always set.
5. Smoke: first `smoke_inputs` inputs, 120 s limit. Any error stops the job (`failed`).
6. Re-estimates from the measured seconds/input and re-checks the tiers; a refusal here stops the job,
   records the smoke cost and raises `BudgetRefused`.
7. Runs the remaining inputs, writes results, finalises the JSON (`done`/`failed`, wall clock,
   containers used, `actual_usd` + `actual_basis`, `upper_bound_usd`).

Failed inputs raise `RunnerError` after bookkeeping; pass `allow_failures=True` to get `None`
in their slots instead. Never edit `.lab/modal_jobs/*.json` or `.lab/ledger/modal.csv` by hand.
