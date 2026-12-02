# PI state — read this first after any context compaction or restart

Last updated: 2026-12-02 05:12Z. Overwritten by the PI at each wave boundary; history is in `log.md`.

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
| R-A3: red-team review (high effort) of the 3 A3 schemes that met the validation rule by the letter (null_excess 0.12-0.17 with interval above 0; G negative). PI position: not readings. No locked pages. | (new red-team agent, id in the task list) | `reviews/A3.md` |
| A5-run: class-structure test, prereg/A5.yaml at 8c05d12, step 1 only, controls first (approval up to 3 USD logged 05:15Z) | ae7bfd45f94c75ae6 (resumed A5-dev worker) | `experiments/A5/{table.jsonl,power.json,verdict.json,summary.md}` |

State at 05:12Z (origin/main 608722e):
- A4b DONE: two-part token cipher (Naibbe type) killed for all fit pages and for Currier A (0 of 78 cells pass either fold; D +0.18..+0.77, inside the null range; controls 8/8 full plants, 4/4 A size, 1/4 B size, 0/73 negatives). Currier B not tested. Nothing to validation.
- A3: fold 0 + stability done. 3 stable schemes. A3-acc: passing keys decode homophonic / nomenclator / verbose plants, but Naibbe and slotted plants pass with keys that decode nothing, and the manuscript's passes have that profile (G below 0). Validation step running; expected outcome "passes the screen, not a reading"; if it "shows life" by the letter of the rule, send to red-team with that note.
- Modal spend about 4.4 USD. Usage 04:14Z: all-models 17, Fable 6 (take a new reading at the next wave boundary).

Workers often hit the 40-turn cap without reporting: check what is on disk, then resume the same agent with SendMessage and a narrowed, write-first instruction.

## Next steps, in order

1. R-A3 returns: read reviews/A3.md; set the A3 registry status accordingly (expected: killed for homophonic / nomenclator / verbose families with fixed units, the 3 passes recorded as artefacts of a rule that lacked an absolute criterion); RESULTS + REGISTRY. Only if the red-team upholds a candidate: replicator, then PI decision on the locked test.
2. A5-run returns: verify power and the rule; if a cell passes step 1, the PI runs step 2 (letters against 13 models) per prereg/A5.yaml; otherwise verdict killed for Naibbe-type homophonic ciphers in any language.
3. Next new attack (design after A5): three-part / syllable model (token = onset + middle + coda, parts map to 0-2 letters), i.e. joint segmentation with multi-letter values; nomenclator with second key.
4. Anything that shows life: red-team (high effort) + replicator. If a key survives: keys/<id>.json, translate.py, decoded text of every page.
5. Keep QUEUE.md, REGISTRY.md, RESULTS.md, docs/ATTACK_PLAN.md current; usage reading at each wave boundary; stop at 42 percent all-models / 30 Fable / Modal 100 USD.
