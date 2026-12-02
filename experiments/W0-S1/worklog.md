# W0-S1 worklog — Python scaffold

Date: 2026-12-02. No git state changed (only `git status` read). No seeds or data involved.

## Commands run (repo root, Git Bash)

1. `uv --version` -> uv 0.9.0; `uv python list --only-installed` -> 3.13.3, 3.12.11, 3.11.13/3.11.3, 3.10.0.
2. Wrote `pyproject.toml` (hatchling, package `src/voynich`, `requires-python >=3.11`, dev group `pytest`, no torch), `.python-version` = `3.13`.
3. `uv sync` -> success first try on CPython 3.13.3 (~33 s); created `.venv/` and `uv.lock`.
4. Import check: `uv run python -c "import numpy, scipy, pandas, sklearn, yaml, tokenizers, cryptography, modal"` -> all OK.
5. Wrote `.gitignore`, `.gitattributes`, directory tree with `.gitkeep`, `__init__.py` per subpackage, stubs `types.py data.py leaf.py results.py paths.py run.py verify.py`, `tests/test_scaffold.py`.
6. `uv run pytest -q` -> **26 passed** in 3.1 s.
7. `uv run python -m voynich.verify H_DEMO` (runs real `pytest -q` subprocess) -> one JSON line, `tests_pass: true`, other checks `null` with reasons in `errors`.
8. `uv run modal profile current` -> `zizoubrahmi7`; `uv run modal profile list` -> workspace `zizoubrahmi7` (authenticated; no tokens printed).
9. `uv run modal run src/voynich/modal_jobs/hello.py` (cpu=0.25, memory=256 MB, timeout=60, no GPU, no region) -> `hello result: 4`, app `ap-LZFIv7lWB3kW1XoUCVKzXz` completed.

## Versions resolved

Python 3.13.3 | numpy 2.5.5 | scipy 1.18.1 | pandas 3.1.2 | scikit-learn 1.9.1 | pyyaml 6.0.4 |
tokenizers 0.23.3 | cryptography 51.0.0 | modal 1.7.0 | pytest 9.2.0 (dev). Build backend: hatchling.

## Decisions

- `load_pages`: `locked`/`test`/`all` (case-insensitive) -> `LockedError` (subclass of `PermissionError`); `fit`/`validation`/`dev` -> `NotImplementedError("built in W1")` inside a marked `W1 SEAM` block; any other string -> `ValueError`.
- `results.py`: strict schema; also rejects wrong types (e.g. `seed` as string or bool) and negative `validation_calls_used`. `Result` validates on construction too.
- `verify`: sets `VOYNICH_IN_VERIFY=1` for its pytest subprocess to prevent recursion when a test calls verify; `--no-tests` flag skips pytest (used by the test). `harness_hash_ok` implemented against `harness/MANIFEST.sha256` (`<sha256>  <relpath>` lines) but null until the harness is frozen. `prereg_precedes_result` uses read-only `git merge-base --is-ancestor prereg_commit git_commit`. `locked_audit_clean` always null: audit format not defined yet.
- `run`: argparse stub, `--split {fit,validation}` only (locked rejected), exits 2 with "harness not built yet (W3)".

## Problems

- Modal wall-clock not measured precisely: my timing wrapper used `bc`, which Git Bash lacks. `modal app list` shows the app created and stopped within the same minute (02:47 local), so < 60 s. Not re-run, to respect "run once". Estimated cost < $0.0001.
- `src/voynich/modal_jobs/runner` (referenced in CLAUDE.md rule 7) does not exist yet; out of scope here.
