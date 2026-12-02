# PI state — read this first after any context compaction or restart

Last updated: 2026-12-02 04:41Z. Overwritten by the PI at each wave boundary; history is in `log.md`.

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

## Done and committed (origin/main at 05aef27)

W0 scaffold; W1-a parser (227 pages, 39,026 tokens, 52 bifolios); W1-b manifest, vendor clones, `experiments/W1-b/reference_profile.md`; W1-f Modal gateway; `prereg/TOKENISATION.yaml` frozen.

All of W1 is committed, including W1-e cipher library (16 families, 228 tests) and the LM retrain report. prereg/A2.yaml committed at d76f551, prereg/A1.yaml at ab31214. W2-u unit schemes committed at bccad17 (no scheme near language rows; glyph streams have about 100 unit types because of rare glyph codes: A3 needs a pool-rare-units option).

Also committed: W2-s solver (53/56 plants recovered, seconds per solve), W2-a statistics (published profile reproduced; fingerprint in experiments/W2-a/fit_fingerprint.json), A2-line (no per-line key; line-edge tokens are different material -> A3 option nulls=line_edges), A2-order (no interleave; periodic transposition untested; 4 join-like space classes).
Usage 02:51Z: all-models 15, Fable 4. Modal 0.000543 USD.

A1 killed (B is not A under a glyph relabelling; same glyph values in both dialects). W2-h1 scorer committed (J in bits per cipher unit; token-bag control matters). W2-h2 plants committed: no library family reaches the fingerprint (best verbose 8.7 RMS z; nulls 3.7 to 4.7). prereg/A3.yaml committed at 05aef27 (1080 cells x manuscript + 10 nulls + 12 plants; screening rule null_excess and language_specificity >= 0.10).

W2-h2 collision fix committed (all plants round-trip). W2-h3 Naibbe plants committed c1808e4 (4 plants, exact round trip, distance 12.8 to 15.2; cipher described in experiments/W2-h3/naibbe_notes.md). After A3-prep returns, re-run make_inputs with --texts for the Naibbe plants if they were not picked up.

A2 closed (S2 no power; only option carried: line_edges). A3-prep committed d4f8abe: 1,080 cells, 1,104 input files, 23 texts. CLAUDE.md rule 14 added (never kill by name).

## Running now (agent ids for SendMessage)

| Task | Agent id | Expecting |
|---|---|---|
| A3-stability: top-20 schemes, folds 1-4, manuscript + 10 nulls, Modal (approval up to 5 USD, logged 04:40Z) | a4386823ee716d2b5 (resumed A3-run worker) | `experiments/A3/results/screen_fold{1..4}.jsonl`, `experiments/A3/analysis_stability/report.md` |
| A3-acc: plant decode accuracy for passing schemes (plants only) | a27dbeff5e7a828d8 | `experiments/A3-acc/accuracy.json`, `summary.md` |
| A4b-run: robust two-part attack, prereg/A4b.yaml at 66f89b8, controls then manuscript (approval up to 5 USD, logged 04:51Z); worker must NOT run validation | ad45f6ddf62cde690 (resumed A4-run worker) | `experiments/A4b/results/{table.jsonl,power.json,verdict.json}`, `summary.md` |
| A5-dev: language-free homophone merging (plants only) | ae7bfd45f94c75ae6 | `experiments/A5-dev/results.md`, `src/voynich/solvers/classes.py` |

State at 04:41Z (origin/main fcb27e8):
- A3 fold 0 done (24,840 solves, 2.01 USD). Rule: 6 of 72 manuscript schemes pass (all "drop-lm-spaced" with a vowel-less model); nulls 0 or 1. PI note logged BEFORE stability: these are not readings (G below 0 in 5 of 6, 1.06 to 1.58 bits per unit worse than the unit n-gram) and the Naibbe plants pass the same schemes with the same numbers although those keys cannot decode Naibbe. Follow the prereg anyway: stability, plant accuracy, at most 5 to validation; then report "passes the screen but is not a reading" unless validation plus red-team say otherwise.
- A4 (prereg/A4.yaml): no_power, manuscript NOT run (6 of 8 plants; 0 of 8 at Currier A/B size; 0 of 73 negative controls pass). Search fragility is the bottleneck. Next: A4-search result, then prereg/A4b.yaml, then the manuscript.
- Modal spend: about 2.17 USD. Usage 04:14Z: all-models 17, Fable 6.

Workers often hit the 40-turn cap without reporting: check what is on disk, then resume the same agent with SendMessage and a narrowed, write-first instruction.

## Next steps, in order

1. A3: when stability and accuracy return: fold stability cost into the Modal ledger; for stable schemes (4 of 5 folds) run the validation step of the prereg (at most 5 schemes; key refitted on all fit, 8 restarts x 3 seeds, scored on validation, nulls regenerated with the validation skeleton, bootstrap interval of null_excess). Report A3 with the power table by token accuracy. Anything that "shows life" by the letter of the rule goes to red-team with the PI note above.
2. A4b: A4-search done and committed 66f89b8 (class-start search: 8 of 8 full size, A size 4 of 4, B size 1 of 4, 0 of 28 negative controls). When A4b-run returns: check hashes, control counts, that keys were chosen by training objective, cost into the ledger; apply verdict. Any cell passing both folds: PI runs the confirmation on validation (at most 5 cells, 3 calls each), then red-team (high effort) + replicator.
3. A5: when A5-dev returns: prereg/A5.yaml (class induction on the manuscript, dialect-tied; then mono substitution of the class sequence against the 13 models), commit, dispatch.
4. A6 joint segmentation + key; A7 nomenclator / fractionation; A8 cribs on survivors.
5. If a key survives review: keys/<id>.json, translate.py, decoded text of every page.
6. Keep QUEUE.md, REGISTRY.md, RESULTS.md, docs/ATTACK_PLAN.md current; update this file at each wave boundary.
