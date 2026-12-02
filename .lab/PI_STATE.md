# PI state — read this first after any context compaction or restart

Last updated: 2026-12-02 10:35Z. Overwritten by the PI at each wave boundary; history is in `log.md`.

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
| A4d-run: prereg/A4d.yaml (f3aa350). Each Currier dialect as its own system on load_pages("dev") pages (B 57 pages / 15,919 tokens; A 82 / 8,552). Fresh controls per scope on the scope skeleton, power.json, then 52 manuscript cells; K > 0.575 passes. Validation call 1 of 3 for leaf A4d. Modal up to 6 USD | ae2cb47a85c621ca9 | `experiments/A4d/{power.json,verdict.json,summary.md,table.jsonl}` |

A4d-dev is DONE (4f0804b): a plant written with TWO keys is NOT read as one text (K 0.18 / 0.26) -> A4c is blind if Currier A and B have different keys; power by size: 6/6 plants at 90 plant pages (15k tokens), 5/6 at 82, 4/6 at 70, 3/6 at 57.

A6c-dev is DONE (e171c30): NO POWER (glyph-Markov nulls reach K 0.86-0.95, wrong language 0.91-0.98; true 0.39-1.00); no manuscript run; one-token-one-word under a word-internal cipher stays open, A8 not started for the same reason.

A4c is DONE (5b83575): killed. Fresh plants K 0.721-0.831, fresh nulls <= 0.286, manuscript 26 cells -0.074 to 0.225, threshold 0.575. Within reach: latin, italian, german, greek, old_french, vowel-less italian; whole text only.

## Verdicts so far (origin/main ecc8df4)

- A1 killed: Currier B is not Currier A under a glyph relabelling.
- A2: no per-line key; line-edge tokens differ (option used in later attacks); no interleave.
- A3 killed (homophonic / nomenclator / verbose with fixed units; 1,080 cells). Three schemes met the validation rule by the letter; red-team (`reviews/A3.md`) showed artefacts of the null set (no excess over a token-Markov null; split-half key agreement 0.62-0.66 against 0.96-0.99 for real readings). Locked pages unopened (0 of 8 uses).
- A4 no_power (search too weak) -> A4b killed: two-part token cipher (Naibbe type), 13 language models, all fit pages and Currier A; Currier B not tested. Plants 8 of 8 read.
- A5 killed: language-free class test (plants 12 of 12 detected incl. German and English); manuscript inside the null range. Token order is worth only 0.04-0.11 bits per unit to the class model (Naibbe plants 0.6): weak, not zero (corrected 06:48Z).
- P-hard (0bc50d5): A4b and A5 have NO power on Naibbe-type plants matched to the manuscript (hapax 0.70, types 4.3-4.5k): their verdicts hold only for the easier regime. Naibbe type at manuscript difficulty is OPEN.
- A7 (1f3f933): token-order statistic T = 0.126 bits per token (nulls <= 0.030). One token per word of running text excluded for Italian, Occitan, German, Hebrew; indeterminate Old French, Arabic, Greek; Latin not testable (manuscript inside the Latin range 0.100-0.386). Naibbe plants 0.08-0.09.
- A6: solver validated on plants only, manuscript not run. A8 (lexicon-and-channel decoder for Latin) deferred: only if budget remains after A4c.
- A4c (5b83575): Naibbe type at manuscript difficulty KILLED for the whole text, 6 language models (see Running now).
- Method lessons now standard: token-order-preserving null in every decoder prereg; split-half key agreement on any candidate; power stated by decode accuracy; controls run before the manuscript.
- Tools built: `voynich.solvers.classes` (language-free class induction), `voynich.solvers.robust` (class-start search), `voynich.solvers.twopart`, `voynich.units.split2`.

Budget: usage 09:58Z all-models 21, Fable 9 (cap 42 / 30). Modal 16.8 USD of 100 (ledger `.lab/ledger/modal.csv`).

Workers often hit the 40-turn cap without reporting: check what is on disk, then resume the same agent with SendMessage and a narrowed, write-first instruction.

## Next steps, in order

1. A4d-run returns: check power.json per scope was written before the manuscript batch; recompute K for the manuscript cells from stored keys with foldpair.key_kappa (as done for A4c); log, RESULTS.md, REGISTRY.md (H1-VH), QUEUE.md, ledger, commit, push. Log the validation call (1 of 3, leaf A4d).
   - A cell passes: red-team (high effort) first, then one locked use by the red-team evaluator as the prereg says, then replicator. No decoded text before review.
   - Nothing passes: killed_for_scope where testable; otherwise not_testable.
2. Then the final report: README.md, REPORT.md (what was tested with power; excluded; open; what would be needed next), RESULTS.md, REGISTRY.md, QUEUE.md, docs/ATTACK_PLAN.md; final push. Tell the user plainly: no key found (unless A4d passes).
   Open list for the report: one-token-one-Latin-word (A6c no power, A7 not testable); Naibbe type for hebrew, arabic, occitan, other vowel-less models; a dialect that is not testable in A4d; ciphers harder than the matched plants; lists or reordered text; fixed-unit families only within the A3 grid.
3. Usage reading at each wave boundary; stop at 42 percent all-models / 30 Fable / Modal 100 USD and wait for the user.
