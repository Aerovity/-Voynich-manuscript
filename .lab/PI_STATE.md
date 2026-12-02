# PI state

Last updated: 2026-12-02T11:13Z

## Running now

Nothing. The run is finished. No worker, no Modal job.

## Where things stand

- No key found. Final report: `REPORT.md`. Notebook: `RESULTS.md`. Status per hypothesis: `REGISTRY.md`. Audit trail: `log.md`.
- Killed (within limits): A1 (A-to-B relabelling), A2-S1 (per-line key), A3 (fixed-unit homophonic, nomenclator, verbose), A4c (Naibbe type, whole text, 6 language models, manuscript difficulty), A4d (same, Currier B alone).
- A7: one token per word of running text excluded for Italian, Occitan, German, Hebrew; Latin not testable.
- Open, no valid test: one token = one Latin word under a word-internal cipher (A6c-dev: key agreement does not separate); Currier A alone; out-of-reach languages; keys changing by section.
- Locked pages: 0 of 8 uses. Validation: A1 2 of 3, A3 1 per scheme, A4d 1 of 3.
- Budget: Claude all models 22 percent (baseline 13, cap 42), Fable 10 percent (cap 30); Modal 20.71 of 100 USD.

## Next steps

1. Wait for the user. Do not start new attack waves without their word.
2. If the user wants to go on: REPORT.md section 6, step 1 (held-out-type statistic for word-internal ciphers against a Latin lexicon; plants and nulls first; stop if it does not separate). Pre-register before any manuscript page.

## How to work (unchanged)

- Workers: model opus, effort medium (red-team high); 40-turn cap, check disk if a worker ends without a report.
- Record-keeping: a Python script in the scratchpad that edits the shared files and calls `scripts/log.py KIND title` with the body on stdin; run with `uv run python` from the repo root.
- Modal only through `voynich.modal_jobs.runner`. Never print token values. Locked key stays outside the repo.
