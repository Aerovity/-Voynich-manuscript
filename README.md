# Voynich Decipherment Lab

A pre-registered attempt to find a key that reads the Voynich manuscript (Yale, Beinecke MS 408), run by a multi-agent Claude Code lab: one principal-investigator session plans and verifies, worker agents write code and run tests.

**Status (2026-12-02): no key found.** The run is finished and its report is `REPORT.md`. Several cipher families are excluded within stated limits; one hypothesis (each token is one Latin word under a cipher that works inside the word) stays open because no valid test for it could be built. The lab's own estimate of success before the run was about 1 to 2 percent.

**Focus: decoding only.** The lab searched for the manuscript's real units of writing, ran solvers on candidate unit streams against period language models, and would have accepted a key only if it produced fluent text on pages it was never fitted on.

**No decipherment is claimed.** Nothing here is called "deciphered", "translated" or "solved" unless every criterion in `prompt.md` §3 is met and an adversarial review has signed off.

## What this repository is

- `prompt.md` — the full specification the lab runs under.
- `CLAUDE.md`, `docs/INTERFACES.md` — rules and interfaces every agent follows.
- `log.md` — append-only audit trail of everything that was done, in order.
- `REPORT.md` — the final report of the run: every attack, what is excluded, what is open, what it would take next.
- `RESULTS.md` — the lab notebook: what was found, negative results included.
- `REGISTRY.md` — the hypothesis tree and the status of every leaf.
- `docs/ATTACK_PLAN.md` — the attacks in order, with their outcome.
- `prereg/` — pre-registrations, committed before the results they govern.
- `reviews/` — adversarial reviews and replications.
- `src/voynich/` — parser, statistics, evaluation harness, cipher families, generators, solvers.
- `experiments/` — one folder per task with its work log and result file.

## Method in one paragraph

Pages are split by bifolio (seed 408) into fit / validation / locked test. Every hypothesis is a small module with a pre-registered key-search procedure; a shared, frozen harness scores it on held-out pages against shuffled, wrong-language, surrogate, generator and planted-answer controls, with a penalty for every free choice. Validation calls are rationed, solvers must first recover planted ciphers that match the manuscript's statistics, and the locked test is opened at most eight times in the whole project.

## Data

Raw transliterations (voynich.nu, CC0 per its roadmap page), comparison corpora and images are not redistributed here. `data/MANIFEST.json` lists each source with URL, size and SHA-256; `scripts/` re-fetches them.

## Reproduce

```
uv sync
uv run python scripts/fetch_data.py
uv run pytest -q
```
