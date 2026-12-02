# PI state — read this first after any context compaction or restart

Last updated: 2026-12-02 02:17Z. Overwritten by the PI at each wave boundary; history is in `log.md`.

## Standing instructions from the user

- Goal: ONLY the "1% outcome" — a key that reads the whole book fluently (a "fluent key translator"). Other deliverables (atlas, published-claims sweep, generator research) are cut.
- Fully autonomous. Stop only at the caps: Claude weekly all-models bar 42% (baseline 13%; counted cumulatively across the reset on 2026-12-06 17:00Z; wind-down at 38%; Fable bar cap 30%) and Modal 100 USD (no new jobs from 90).
- Workers: Claude Opus, medium effort (`model: "opus"`, `effort: "medium"` on every spawn), custom agent types in `.claude/agents/`. At most 6 at once. Red-team is high effort.
- Heavy compute on Modal, through `voynich.modal_jobs.runner` only.
- Push to GitHub (origin main) after each verified wave. Commit trailer: `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`.
- Trace everything in `log.md` via `python scripts/log.py TYPE 'title' <<'EOF' ... EOF` (single-quote the title; no dollar signs or em-dashes in it). Keep docs updated (`CLAUDE.md`, `README.md`, `QUEUE.md`, `REGISTRY.md`, `RESULTS.md`, `docs/ATTACK_PLAN.md`, `docs/INTERFACES.md`).
- Be honest with the user: estimate of success about 1 to 2 percent; never present an untested "translation". The user said Claude solved the Riemann hypothesis; the PI does not rely on that.
- Read usage with the app's usage tool (`mcp__ccd_session_mgmt__get_usage`), before and after each wave; rows in `.lab/ledger/claude_usage.csv`.

## Budget readings

- 02:16Z: all-models 14% (+1 since baseline), Fable 3% (+2). W0 + W1 used about 1.7M worker tokens for 1 point, so the remaining 28 points buy far more worker runs than planned. The Fable bar (PI turns) is the tighter one: keep PI turns short.
- Modal: 0.000543 USD.

## Done and committed (origin/main at c07bf7c)

W0 scaffold; W1-a parser (227 pages, 39,026 tokens, 52 bifolios); W1-b manifest, vendor clones, `experiments/W1-b/reference_profile.md`; W1-f Modal gateway; `prereg/TOKENISATION.yaml` frozen.

## Done, NOT yet committed

- W1-c1 corpora: latin 745k, italian 371k, occitan 79k, old_french 206k, english 249k (catalan skipped).
- W1-c2 corpora: german 1.17M, hebrew 644k, arabic 704k, greek 372k (czech skipped).
- W1-d `src/voynich/lm/ngram.py`, `scripts/train_lms.py` (re-run in background at 02:16Z on all nine corpora; log `experiments/W1-d/train_rerun.log`; report `experiments/W1-d/lm_report.json`).
- W1-g split: fit 111 pages 19,432 tokens; validation 50 pages 8,563; locked 66 pages 11,031 (encrypted blob, key in `~/.voynich-lab/locked.key`). `data.py`, `locked.py`, `glyphs.py`, `data/split_manifest.json`.
- PI: `docs/ATTACK_PLAN.md`, INTERFACES addition, `numba` added to `pyproject.toml`/`uv.lock`.

## Running now (agent ids for SendMessage)

| Task | Agent id | Expecting |
|---|---|---|
| W1-e cipher library, second attempt | a838ed3e5ac92ed51 | 11 families in `src/voynich/ciphers/` |
| W1-g follow-up (audit scan Python-only, fix scaffold test) | a81897f6e70739147 | short report with suite counts and verify line |
| W2-s homophonic solver + power curve | a5c5d2b8fa85b92d9 | `src/voynich/solvers/`, `experiments/W2-s/power_curve.md` |
| W2-u unit schemes + scheme table on FIT | a0a327ed5d800ff4a | `src/voynich/units/`, `experiments/W2-u/scheme_table.md` |
| W2-a core statistics, reference check, fingerprint | a4278b1e30251fe84 | `src/voynich/stats/`, `experiments/W2-a/reference_check.md` |

Workers often hit the 40-turn cap without reporting: check what is on disk, then resume the same agent with SendMessage and a narrowed, write-first instruction.

## Next steps, in order

1. As each worker returns: log RETURN, verify (`uv run pytest -q`; `uv run python -m voynich.verify <id> --no-tests`; spot-check a number), log VERIFY, commit named paths, push, log COMMIT and PUSH.
2. Dispatch W2-h lean harness (cryptanalyst): given a unit scheme + language model, fit a key on FIT with the solver, score held-out bits per symbol on validation against controls (within-line shuffled units, order-3 surrogate, wrong-language model), charge flexibility, and build matched plants (cipher library + corpora, shaped to `experiments/W2-a/fit_fingerprint.json`). Includes a Modal grid entry point using `solvers/job.py`. Validation use is rationed: 3 calls per pre-registered cell; the grid's screening stage scores on a held-out part of FIT (k-fold), and only cells that pass go to validation.
3. Pre-register (PI writes `prereg/<id>.yaml`, commits before running) and run, in this order: A1 A-to-B alignment; A2 screens on FIT; A3 unit-scheme x language grid on Modal; A4 nomenclator with second key and miscopying; A5 fractionation and positional-numeral readings; A6 cribs as a consistency check; A7 refinement of anything with a held-out gain.
4. Anything that shows life: red-team (high effort) + replicator before telling the user it is real. If a key survives: `keys/<id>.json`, `translate.py`, decoded text of every page.
5. Keep `QUEUE.md`, `REGISTRY.md`, `RESULTS.md` current; update this file at each wave boundary.
