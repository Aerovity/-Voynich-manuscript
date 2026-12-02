# Voynich Decipherment Lab

A falsification-first, pre-registered study of the Voynich manuscript (Yale, Beinecke MS 408), run by a multi-agent Claude Code lab: one principal-investigator session plans and verifies, worker agents write code and run tests.

**No decipherment is claimed.** Nothing here is called "deciphered", "translated" or "solved" unless every criterion in `prompt.md` §3 is met and an adversarial review has signed off.

## What this repository is

- `prompt.md` — the full specification the lab runs under.
- `CLAUDE.md`, `docs/INTERFACES.md` — rules and interfaces every agent follows.
- `log.md` — append-only audit trail of everything that was done, in order.
- `RESULTS.md` — the lab notebook: what was found, negative results included.
- `REGISTRY.md` — the hypothesis tree and the status of every leaf.
- `prereg/` — pre-registrations, committed before the results they govern.
- `reviews/` — adversarial reviews and replications.
- `src/voynich/` — parser, statistics, evaluation harness, cipher families, generators, solvers.
- `experiments/` — one folder per task with its work log and result file.

## Method in one paragraph

Pages are split by bifolio (seed 408) into fit / validation / locked test. Every hypothesis is a small module with a pre-registered key-search procedure; a shared, frozen harness scores it on held-out pages against shuffled, wrong-language, surrogate, generator and planted-answer controls, with a penalty for every free choice. Validation calls are rationed, solvers must first recover planted ciphers that match the manuscript's statistics, and the locked test is opened at most eight times in the whole project.

## Data

Raw transliterations (voynich.nu), comparison corpora and images are not redistributed here. `data/MANIFEST.json` lists each source with URL, size and SHA-256; `scripts/` re-fetches them.

## Reproduce

```
uv sync
uv run python scripts/fetch_data.py
uv run pytest -q
```
