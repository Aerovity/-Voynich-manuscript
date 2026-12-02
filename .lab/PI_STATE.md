# PI state — read this first after any context compaction or restart

Last updated: 2026-12-02 08:30Z. Overwritten by the PI at each wave boundary; history is in `log.md`.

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
| A4c-dev round 2: split-half key agreement (kappa) under configs A and o4, plants in all candidate languages, size cuts. Round 1 (committed fe75d3b): only kappa separates true partial keys (Italian plants 0.75-0.87, nulls <= 0.50, wrong language <= 0.56; Latin fails on halves). PLANTS AND NULLS ONLY; Modal up to 6 USD | ae2cb47a85c621ca9 | `experiments/A4c-dev/results2.md`: one config, one threshold, margins, power per language and size |
| A7: token-order test (`prereg/A7.yaml`, committed 3d51a00), controls and references before the manuscript | ad245d45798034cdd | `experiments/A7/{power.json,verdict.json,summary.md,table.jsonl}` |

A6-dev is finished and committed (9327d1b): solver `voynich.solvers.wordint` validated on plants only (spaced order-4 reads 10 of 12; order-3 not identifiable); manuscript NOT run (decision in log.md 06:58Z).

## Verdicts so far (origin/main ecc8df4)

- A1 killed: Currier B is not Currier A under a glyph relabelling.
- A2: no per-line key; line-edge tokens differ (option used in later attacks); no interleave.
- A3 killed (homophonic / nomenclator / verbose with fixed units; 1,080 cells). Three schemes met the validation rule by the letter; red-team (`reviews/A3.md`) showed artefacts of the null set (no excess over a token-Markov null; split-half key agreement 0.62-0.66 against 0.96-0.99 for real readings). Locked pages unopened (0 of 8 uses).
- A4 no_power (search too weak) -> A4b killed: two-part token cipher (Naibbe type), 13 language models, all fit pages and Currier A; Currier B not tested. Plants 8 of 8 read.
- A5 killed: language-free class test (plants 12 of 12 detected incl. German and English); manuscript inside the null range. Token order is worth only 0.04-0.11 bits per unit to the class model (Naibbe plants 0.6): weak, not zero (corrected 06:48Z).
- Method lessons now standard: token-order-preserving null in every decoder prereg; split-half key agreement on any candidate; power stated by decode accuracy; controls run before the manuscript.
- Tools built: `voynich.solvers.classes` (language-free class induction), `voynich.solvers.robust` (class-start search), `voynich.solvers.twopart`, `voynich.units.split2`.

Budget: usage 07:03Z all-models 19, Fable 8 (cap 42 / 30). Modal about 5.2 USD of 100 (ledger `.lab/ledger/modal.csv`).

Workers often hit the 40-turn cap without reporting: check what is on disk, then resume the same agent with SendMessage and a narrowed, write-first instruction.

## Next steps, in order

1. A7 returns: check power.json was written before the manuscript numbers, check r_L per language in cell drop, spot-check one reference text and the code of `t_stat`. Log, RESULTS.md, REGISTRY.md, commit, push.
   - If some candidate language is compatible (r_L >= 1) or indeterminate: develop A8 (lexicon-and-channel decoder: token = word of L through a channel where each letter, by position class, writes a glyph string of length 0 to 2; EM against the lexicon of L with word frequencies, then word bigram; scored on held-out pages against glyph-Markov pseudo-word inventories and wrong languages; plants first: A6-dev plants plus a one-glyph-per-letter and an abbreviation variant). Prereg before any manuscript run.
   - If every testable language is excluded: the family one-token-one-word of running text is closed (A6, code books, nomenclators included). Then go to step 3.
2. A4c-dev returns: if a rule passes at least 7 of 8 matched plants on both folds and no null or wrong-language run, write prereg/A4c.yaml (pipeline pinned by hash, the rule, controls first incl. token-Markov nulls of the manuscript, 13 languages x scope x line edges, split-half agreement), commit, run on Modal. State in the prereg that A4b manuscript D values (+0.18 to +0.77) are known. If no rule separates: Naibbe type at manuscript difficulty is 'not testable with these tools' in the report.
3. Final report if nothing shows life: no key found; excluded families with limits (A1, A3, A4b, A5, A7); what was not testable (Currier B for A4b; lists or reordered text; code with no system); what would be needed next. Update README.md, REPORT.md, RESULTS.md, REGISTRY.md, QUEUE.md; final push.
4. Anything that shows life: red-team (high effort) + replicator, split-half key agreement, token-Markov null. If a key survives: keys/<id>.json, translate.py, decoded text of every page.
5. Usage reading at each wave boundary; stop at 42 percent all-models / 30 Fable / Modal 100 USD and wait for the user.
