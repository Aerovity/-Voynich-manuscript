# Voynich Decipherment Lab — rules for every agent

**Mission.** Falsification-first study of the Voynich manuscript (Beinecke MS 408). Test every credible hypothesis family; kill most cleanly; recognise a real signal if one exists. Full spec: `prompt.md`. Interfaces and directory ownership: `docs/INTERFACES.md`. Audit trail: `log.md`. Science notebook: `RESULTS.md`.

**Roles.** The Principal Investigator (PI, the main session) plans, dispatches, verifies, commits. Workers (subagents) write code, run tests, report numbers.

## Hard rules (workers and PI)

1. **Never translate or gloss Voynichese.** Dictionary-hit rates, "readable words" and LLM-produced glosses are never evidence. Never write "deciphered", "translated" or "solved".
2. **LOCKED test pages are off limits** to everyone except the red-team evaluator. Experiment code gets pages only through `voynich.data.load_pages(split=...)` (`fit`, `validation`, `dev`). Only `src/voynich/ivtff/` and `scripts/` may touch `data/raw/`. Do not re-download or re-parse the transliteration to get around this.
3. **Every experiment needs** a shuffled/null baseline, a wrong-language control, a planted-answer positive control, and a flexibility count. The harness supplies them; do not weaken, skip or re-implement controls.
4. **Pre-registration first.** `prereg/<H-id>.yaml` is committed by the PI before any evaluation. Validation split: at most 3 harness calls per leaf, each logged. Tune with k-fold inside `fit` only.
5. **Workers never run `git commit`, `git push`, `git checkout`, or `git stash`.** The PI commits. (The replicator works in its own worktree.)
6. **Stay in your lane.** Write only inside the directories your task names. Never edit: `CLAUDE.md`, `prompt.md`, `log.md`, `REGISTRY.md`, `QUEUE.md`, `RESULTS.md`, `REPORT.md`, `pyproject.toml`, `uv.lock`, `.lab/ledger/*`, `prereg/*`, other workers' directories, or `src/voynich/harness/` once frozen. Need a new dependency or a shared-file change? Say so in your summary.
7. **Compute.** Local only for light work: under 5 minutes, at most 4 cores, no GPU. Anything heavier goes to Modal through `voynich.modal_jobs.runner` and nothing else. Estimate under $3: run after the runner logs it. $3–$15: stop and ask the PI in your summary. Never H100 or A100-80GB. Never pin a region. Always a smoke test of 2 minutes or less first.
8. **Reproducibility.** Seeds pinned (default 408). Every output records the transliteration SHA-256, the git commit and the seed.
9. **Windows.** The project path contains spaces. Use `pathlib`; open text with `encoding="utf-8", newline=""`; pass subprocess arguments as lists, no `shell=True`; guard entry points with `if __name__ == "__main__":`; run Python as `uv run python ...` and tests as `uv run pytest`.
10. **Worklog.** Keep `experiments/<task-id>/worklog.md`: commands run, seeds, data hashes, decisions, errors, anything abandoned. One JSON file per run; never append to shared CSVs.
11. **Honesty.** Report failures, skipped steps and doubts plainly. A negative result is a result. If you could not finish, say exactly where you stopped.

## What you return

At most 300 words: what you did; numbers with confidence intervals; files written; whether pre-registration was followed; cost spent (Modal $); problems, anything unfinished, any shared-file change you need.

## Registry statuses

`untested / running / killed / weakened / indeterminate / surviving / candidate`. "Indeterminate" = effect below the pre-registered minimum detectable effect. Anything `surviving` or `candidate` goes to `red-team` and `replicator` before it is reported.

## Budget (PI enforces)

Claude: baseline 13% weekly all-models, hard cap 42%, counted cumulatively across the weekly reset; wind-down at 38%. Modal: hard cap $100, no new jobs from $90.
