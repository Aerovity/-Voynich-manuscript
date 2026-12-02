# PI state — read this first after any context compaction or restart

Last updated: 2026-12-02 04:16Z. Overwritten by the PI at each wave boundary; history is in `log.md`.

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
| A3-run Modal screening grid (PI approval up to 25 USD, logged 03:59Z; solves take about 0.6 s, so cost should be near 5 USD) | a4386823ee716d2b5 | `experiments/A3/results/screen_fold0.jsonl`, `run_manifest.json` |
| A4-run two-part token cipher on the manuscript, prereg/A4.yaml at 79d42be (PI approval up to 10 USD, logged 04:09Z) | ad45f6ddf62cde690 | `experiments/A4/results/table.jsonl`, `verdict.json`, `summary.md` |
| A5-dev language-free homophone merging, plants and nulls only (NO manuscript) | ae7bfd45f94c75ae6 | `experiments/A5-dev/results.md`, `src/voynich/solvers/classes.py` |

Done since the last update: A4-dev committed 2292aab (two-part solver reads Naibbe plants blind at 0.95 to 0.97; true readings D = J - J_ngram -0.45..-0.59, everything else +0.09..+1.63; join=page is essential; 32 restarts). A3-analysis committed 11837db.
Usage 04:14Z: all-models 17, Fable 6. Modal ledger still 0.000543 USD (A3 and A4 costs not folded in yet).

Workers often hit the 40-turn cap without reporting: check what is on disk, then resume the same agent with SendMessage and a narrowed, write-first instruction.

## Next steps, in order

1. A3: when A3-run returns, check run_manifest.json counts and Modal cost (fold into .lab/ledger/modal.csv, log MODAL). Run `experiments/A3/analyze.py` on the real table, log the verdict; note which plant families are within reach (A3 uses one solver line per manuscript line, which A4-dev showed can make the search fail). Stability folds 1-4 for the top-20 only if anything passes; at most 5 schemes to validation.
2. A4: when A4-run returns, check the control pass counts (power), the rule script, the cost; verify that the chosen runs were picked by training objective; log the verdict. A passing cell goes to validation (at most 5 cells, 3 calls each), then red-team (high effort) + replicator.
3. A5: when A5-dev returns, read purity / letter accuracy and the separating statistic; write prereg/A5.yaml, commit, dispatch the manuscript run (class induction, dialect-tied, then mono substitution of the class sequence against the 13 models).
4. A6 joint segmentation + key only if A3 plants show families out of reach; A7 nomenclator / fractionation; A8 cribs on survivors.
5. If a key survives review: keys/<id>.json, translate.py, decoded text of every page.
6. Keep QUEUE.md, REGISTRY.md, RESULTS.md, docs/ATTACK_PLAN.md current; update this file at each wave boundary.
