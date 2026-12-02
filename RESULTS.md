# RESULTS — lab notebook

Append-only, dated. Negative results get the same prominence as positive ones. Every entry names the pre-registration, the split, the controls, the data hash and the commit. How each result was produced is in `log.md`.

---

## 2026-12-02 · Launch

No results yet. Baseline usage: weekly all-models 13%, Fable 1%. Modal spend $0.00.

Expectation recorded before any data was touched: a verified decipherment is unlikely (PI estimate under 1%); a new reproducible constraint or a surviving hypothesis family about 30%; a clean negative-results atlas plus reusable harness about 85%.

## 2026-12-02 · W1 (data) — first verified facts

- **Parser** (W1-a, verified by PI recount): ZL3b-n.txt parses with zero warnings and a byte-exact round trip. Literal reading: 227 pages, 5,385 loci (4,130 paragraph, 1,029 label, 84 circular, 142 radial), 39,026 tokens, 8,373 types, 52 bifolios. Joining uncertain spaces gives 36,278 tokens. Pages by Currier language and section: A-herbal 95, B-herbal 32, B-stars 23, B-balneo 19, A-pharma 16; zodiac 12, astro 8 and cosmo 7 carry no language label. Hands: 1 = 113 pages, 2 = 46, 3 = 33, 4 = 27, 5 = 7.
- **Reference conventions** (W1-b, read from `vendor/voynich-units`, not yet reproduced by us): the published profile uses paragraph loci only, joins tokens across drawing intrusions, deletes ligature groups, and its drivers use four slightly different cleaning rules (32,747 to 34,175 tokens). Published values to check against: h1 3.98, h2 2.69, token-order share 0.79%, edge-glyph coupling 0.197 bits (within lines), hapax 69.7%, separator internality 0.494 for the uncertain space against 0.029 for the certain one.
- **Licence**: voynich.nu states the transliterations are CC0 (roadmap page), alongside a general copyright footer.
- **Tokenisation and split frozen** in `prereg/TOKENISATION.yaml` before any statistic or decoding attempt was computed.
- No decoding attempt has been made yet.

## 2026-12-02 · W2 (tools) and A2 (structural screens) — verified, no decoding yet

All numbers are on the FIT split (111 pages, 19,432 tokens, 25 bifolios), ZL3b sha256 bf5b6d4a…, seed 408. No validation or locked page was used.

- **Profile gate passed** (W2-a, commit ea22cae; PI recount agrees). Published conventions, published value in brackets: h1 3.976 (3.98), h2 2.705 (2.69), edge coupling 0.187 bits (0.197), hapax share 70.6% (69.7%), separator internality 0.480 / 0.044 (0.494 / 0.029). Order share 0.48–0.53% (0.79%): lower, explained by the half-size sample, and inside the jackknife interval [−0.19, 1.24]. Method note: resampling bifolios with replacement is badly biased for hapax and order statistics; use leave-one-bifolio-out.
- **Solver has power on plain plants** (W2-s, commit 9a21d43): 53 of 56 planted homophonic ciphers of Latin and Italian recovered (Wilson 95% 0.85–0.98), inventories of 30–240 units, 10k–100k symbols, with nulls, with two keys, seconds per solve. These plants do not yet have the manuscript's statistics; matched plants are in progress.
- **Unit schemes** (W2-u, commit bccad17): 50 ways of cutting the glyph stream into units; none looks like Latin, Italian or German by unit statistics (88+ unit types against 21–25 letters; excess adjacent information 0.73–1.79 bits against 0.49–0.84). Descriptive only.
- **A2 screens** (`prereg/A2.yaml`, committed d76f551 before the runs):
  - S1 per-line key: the first glyph of a line predicts the rest of the line by 0.009 bits per glyph beyond the page (floor 0.02). A planted line-key cipher was detected. **No per-line key indicator.**
  - S5 line edges: line-first tokens cost 0.63 and line-last tokens 0.79 bits per glyph more than mid-line tokens under a model of mid-line tokens (null 0.06, p 0.002); nothing similar in Latin or Italian cut to the same lines. **Passes: line-edge tokens are different material.** A3 gets the option "drop the first and last token of each line".
  - S6 dependence on the line above: confounded (the same signal appears in plain language); similarity excess 0.010–0.012, under the floor.
  - S3 order: a two-stream interleave would have been detected and is not there. Periodic (columnar) transposition is **not tested**: the screen missed its plant.
  - S4 spaces: only four boundary classes behave like joins inside a token (o before k, l, r, d); 2.2% of spaces.
  - S2 nulls: **no power**. The screen found the planted null glyphs in all four plants but also raised one false flag on plain Italian, so by the pre-registered rule its manuscript result is not used (unused observation: deleting the leftover single glyph i raises lag information by 0.02 bits). Deviation: sequential stopping instead of a fixed 1,000 draws.
  - Deviations from the pre-registration: S1/S5/S6 used 500 permutations (plants 300) instead of 1,000; some local runs exceeded 5 minutes.
- **A1 killed** (`prereg/A1.yaml` committed ab31214 before the run; commit d14dcdc; fit pages for the key, validation pages for the score, 2 of 3 validation calls used, the first crashed before computing anything). Question: is Currier B the Currier A system under a one-to-one glyph relabelling? Held-out B pages cost 2.829 bits per glyph under a model of A, 2.830 after the best relabelling, 2.093 under a model of B itself: the relabelling closes −0.1% of the gap [−0.5%, 0.0%]. The best key is the identity apart from 11 rare glyphs (0.17% of occurrences). Controls: a planted relabelling of A was recovered 10 times out of 10 (closure at least 0.993); keys fitted to shuffled text make things far worse (−4.0); Italian read against Latin closes 0.9%. **Both dialects use the same glyph values; their difference is not a substitution.** Deviations: rare glyphs pooled; atomic view not run; two local runs over the 5-minute rule.
- **Held-out scorer built** (W2-h1): a key is scored by how many bits per manuscript unit it needs to predict pages it was not fitted on, so merging or deleting units cannot fake a gain. Smoke test only (one seed, fit pages): plain glyph-to-letter readings against Latin and Italian do not beat their token-bag control.

## A4 — two-part token cipher (Naibbe type): no power at the pre-registered settings (2026-12-02)

Pre-registration `prereg/A4.yaml` (79d42be). Development on plants (`experiments/A4-dev/results.md`): the pipeline (unsupervised split of tokens into one or two units, homophonic solve against a language model without spaces, lines joined per page) reads Naibbe plants without the key, 0.95 to 0.97 of held-out letters right; true readings have D = J - J_ngram of -0.45 to -0.59 bits per unit, everything else +0.09 to +1.63.

Controls at the manuscript settings (paragraph text only; `experiments/A4/summary.md`): 6 of 8 full-size plant runs pass (0.95 to 0.98 of letters right), 0 of 8 wrong-language runs pass, 0 of 65 null runs pass, 0 of 8 plant runs cut to Currier A or B size pass. The pre-registered power condition (7 of 8) is not met, so the verdict is **no_power** and the manuscript was not run. Cause: the annealing search, not the model. With 10 percent more text (all loci) the same code passes 8 of 8.

What this means: the decision rule is safe (no false pass in 73 control runs) but a true key could be missed. Next step: a more robust search, developed on plants only (A4-search), then a new pre-registration before any manuscript page is run. Cost 0.16 USD.

## A4b — two-part token cipher with a robust search: killed for the whole text and for Currier A (2026-12-02)

Pre-registration `prereg/A4b.yaml` (66f89b8), amending A4. The search now starts from a language-free grouping of units into 30 classes (`voynich.solvers.classes`), maps classes to letters, then refines (`voynich.solvers.robust`; developed on plants only, `experiments/A4-search/results.md`).

Controls, run before the manuscript (`experiments/A4b/summary.md`): full-size Naibbe plants 8 of 8 read (0.93 to 0.98 of held-out letters right, D = J - J_ngram -0.60 to -0.42); plants cut to Currier A size 4 of 4; Currier B size 1 of 4; wrong language 0 of 8 pass; meaningless texts 0 of 65 pass (D -0.04 to +0.51).

Manuscript (78 cells: 13 language models x all pages / Currier A / Currier B x line edges kept / dropped; fit folds 0 and 1): no cell passes on either fold. D ranges from +0.18 to +0.77 bits per unit; the best cell is +0.183 [+0.104, +0.260] (Currier A, vowel-less Old French). Every value lies inside the range of the meaningless texts and 0.6 bits or more from a true reading.

Verdict: **killed** for the whole fit text and for Currier A; Currier B **not tested** (too short for the method). Limits: this covers a cipher of the Naibbe type (one or two letters per token) in the 13 language models; the plants are easier to search than the manuscript (hapax share 0.43 to 0.48 against 0.72). Cost 0.41 USD.

## A3 — unit scheme x language grid: screening and power (2026-12-02, validation step pending)

Pre-registration `prereg/A3.yaml`. 1,080 cells x 23 texts on fold 0 (24,840 solves, 2.01 USD), top-20 schemes on folds 1 to 4 (13,200 solves, 1.38 USD).

Screen: 6 of 72 manuscript schemes pass fold 0; 3 are stable on at least 4 of 5 folds (BPE with 16, 32, 64 merges, token boundaries dropped, some units standing for the space, line edges kept; best models vowel-less Latin and Old French). Meaningless texts: 0 schemes, one text 1.

Power by decode accuracy (`experiments/A3-acc/summary.md`): passing keys recover the plaintext for homophonic (1.00), nomenclator (0.85) and verbose (0.89 to 0.95) plants. Naibbe and slotted plants also pass (77 and 93 cells) but their keys recover nothing above chance (0.22 against 0.20; 0.38 against 0.36). So a pass of this screen is not by itself a reading. The manuscript's passing cells have the profile of those empty passes: the key plus language model predicts held-out text worse than the unit unigram in the three stable schemes (G -0.19 to -0.42) and 1.1 to 1.3 bits per unit worse than the unit n-gram.

## A3 — closed: validation and red-team review (2026-12-02)

Validation (one call per scheme, `experiments/A3/validation/summary.md`): the three stable schemes meet the pre-registered rule by the letter (excess over the 10 meaningless texts 0.165 [0.036, 0.204], 0.162 [0.032, 0.194], 0.117 [0.025, 0.147]; language specificity 0.51 to 0.65).

Red-team review (`reviews/A3.md`, high effort, no locked pages): **artefacts of the rule**, all three.
- Against a meaningless text that keeps token order (token-level Markov copy, 3 seeds) the manuscript's excess is -0.040, +0.075, +0.017: none reaches the 0.10 threshold. Real readings beat their own Markov copies by 0.38 and 0.58.
- Keys fitted on disjoint halves of the pages agree at 0.62 to 0.66 on the manuscript; 0.96 to 0.99 for plants that were really read; 0.41 to 0.89 (median 0.69) for plants that passed without a reading.
- The audit found no leak and no coding error; the weakness was in the design: none of the 10 pre-registered nulls keeps token order, and the passing schemes are exactly those that drop token boundaries.

Verdict: **killed**. No reading in the 1,080 cells for homophonic, nomenclator and verbose ciphers with fixed units (the families this grid can read). Locked pages not opened. Total A3 cost 3.69 USD.

Method notes kept from this: decoder pre-registrations now include a token-order-preserving null; candidates are checked by key agreement between disjoint halves; power is stated by decode accuracy.

## A5 — language-free test for a small-alphabet homophonic cipher: killed (2026-12-02)

Pre-registration `prereg/A5.yaml` (8c05d12). Method (new in this lab, `voynich.solvers.classes`): group the two-part units into K classes so that a class model predicts held-out text; no language model. On Naibbe plants it recovers the letters (purity 0.96 to 1.00), also for German and English plaintext.

Controls: 12 of 12 Naibbe plants detected (D_cls -1.12 to -0.92); 0 of 9 other plants; 80 runs on meaningless texts -0.40 to -0.08.

Manuscript (4 cells x 2 folds): D_cls -0.29 to -0.11, inside the null range in every cell; no dip of the curve near an alphabet size (best K = 15, the smallest tried). **Killed** for Naibbe-type ciphers in any language.

Token order (corrected 2026-12-02 06:40Z; an earlier wording said "adds nothing"): in the manuscript, token order is worth 0.04 to 0.11 bits per unit to the class model (0.12 to 0.18 to the plain unit bigram). In Naibbe plants it is worth about 0.6 bits to the class model. So the dependence across token boundaries is weak, not absent, and is carried by specific unit pairs more than by letter-like classes; a letter stream running through the tokens would show 6 to 15 times more. A meaningful text would more plausibly have self-contained tokens (a word enciphered inside its own boundaries, or a code group). Cost 0.51 USD.

## P-hard — the A4b and A5 verdicts do not reach manuscript difficulty (2026-12-02)

Question: would A4b (two-part solver) and A5 (class test) have seen a Naibbe-type cipher that is as hard as the manuscript? Planted ciphers only; no manuscript page was loaded. Files: `experiments/P-hard/`.

- The plants used so far were easier than the manuscript: hapax share at 15,000 tokens 0.43 to 0.53 against 0.716, types 3,716 against 4,293.
- 13 harder plants were built (Latin and Italian). One knob at a time: more tables, flat table use, copying noise of 1, 2 and 5 percent, a rare whole-word tail. Then two matched settings: 48 tables used unevenly (m1), and the same with 5 percent noise (m2). Matched plants: hapax 0.694 to 0.706, types 4,302 to 4,521, fingerprint distance 4.9 to 6.0 (base plant 12.8).
- A5 (pass if D_cls < -0.70): passes every single-knob plant except the tail plant (-0.68 / -0.70). Fails on all 4 matched plants: D_cls -0.33 to -0.51, class purity 0.57 to 0.83. The manuscript had -0.29 to -0.11 and the nulls -0.40 to -0.08.
- A4b (pass if the upper end of the interval of D < -0.15 and nativeness <= 1.15): the nativeness part already fails at 2 percent noise and at 12 tables (1.16 to 1.18) although 0.92 to 0.94 of held-out letters are right. On the matched plants D is +0.34 to +0.62 and nativeness 1.29 to 1.36; the best manuscript cell had D +0.18. The solver still gets 0.50 to 0.81 of held-out letters right on the matched plants.

**Consequence.** "Killed" for A4b and A5 holds only for the easier regime (hapax share about 0.50 to 0.59). For a Naibbe-type cipher at manuscript difficulty both tests have no power, so that family is open again. The solver keeps real decoding power there (half to four fifths of letters) which the rule cannot see; the next step (A4c) is a rule and a search that work on the matched plants.

Limits: one plaintext stretch and one cipher seed per plant, two folds, no spread across seeds; one way of reaching the matched numbers; edge coupling and token length are still not matched (z about -11.6 and +8 to +12). Modal 0.21 USD.

## A7 — token-order test: one-token-one-word of running text excluded for Italian, Occitan, German and Hebrew; Latin open (2026-12-02)

Pre-registration `prereg/A7.yaml` (commit 3d51a00). Files: `experiments/A7/`. Statistic T = bits per token that token ORDER contributes to prediction (best of token bigram and class models with 10, 20, 40 classes, against within-line shuffles), on the fit pages; real texts of each language poured into the same pages and lines (17,532 tokens). References, nulls and plants were run and the power conditions written before the manuscript was run.

Decisive cell (line-edge tokens dropped, types under 5 occurrences pooled):

| text | T (bits per token) |
|---|---|
| manuscript | 0.126 (fold 0: 0.134, fold 1: 0.118) |
| 10 meaningless texts | -0.016 to 0.030 |
| Latin, 5 samples | 0.100 to 0.386 |
| Italian | 0.462 to 0.607 |
| Occitan (4 samples) | 0.325 to 0.508 |
| Old French | 0.248 to 0.569 |
| German | 0.275 to 0.411 |
| Hebrew | 0.344 to 0.713 |
| Arabic | 0.222 to 0.493 |
| Greek | 0.241 to 0.372 |
| English (reference) | 0.552 to 1.210 |
| nomenclator plants (one token per word), Latin / Italian | 0.170 / 0.546 |
| Naibbe plants (tokens are letters), Latin / Italian | 0.090 / 0.084 |

- Token order in the manuscript carries real information: 0.126 against at most 0.030 for meaningless texts.
- By the pre-registered rule (manuscript below half of the lowest sample of the language): **excluded** as one token per word of running text for Italian, Occitan, German, Hebrew (and English). **Indeterminate** for Old French, Arabic and Greek (ratio 0.51 to 0.57; with the pooling threshold at 2, reported only, Arabic and Greek are excluded too).
- **Latin is not testable** with this statistic: Latin word order carries so little at this size (lowest sample 0.100) that the power condition fails. The manuscript's value lies inside the range of the Latin samples. So "one token = one Latin word" is not excluded by word order.
- The manuscript's value is also close to that of Naibbe-type plants (0.08 to 0.09), where tokens are letters and the order signal is the letter stream.
- With line-edge tokens kept (reported), the manuscript has 0.183: only Italian, Hebrew and English are excluded.

Limits: running text in normal word order; encodings that keep word identity; 5 samples per language (4 for Occitan); no interval (two folds averaged, as pre-registered). Deviations: no Catalan corpus; pooling threshold 2 only in the decisive cell; the power condition was applied before the "compatible" label, so Latin gets no verdict although its ratio is 1.26 (PI confirms this reading: a language that cannot be told from the nulls cannot be called compatible either). Modal 5.48 USD.

## A4c — Naibbe-type cipher at manuscript difficulty: killed for the whole text and six language models (2026-12-02)

Pre-registration `prereg/A4c.yaml` (commit 16c4042). Development on plants and nulls only: `experiments/A4c-dev/` (rounds 1 and 2, `foldpair.py`). Run: `experiments/A4c/`.

**Why a new statistic.** On plants matched to the manuscript (P-hard) the solver finds most of the key (0.73 to 0.86 of held-out letters) but every compression-based score fails: meaningless texts built from the plants score better than the true readings. What a true partial key has is that independent fits agree. Statistic K: the key fitted on the training pages of fold 0 against the key fitted on those of fold 1 (about 60 percent of pages shared), compared on the glyph strings present in both, as a chance-corrected agreement (kappa). Search: order-3 solve followed by a polish under an order-4 model.

| text | K |
|---|---|
| development: 98 pairs of meaningless text and language model | at most 0.354 |
| development: 38 pairs of plant and wrong language | at most 0.392 |
| development: plants with their true model, Latin (4) / Italian (4) | 0.768 to 0.812 / 0.777 to 0.886 |
| development: German, Greek, Old French, vowel-less Italian plants | 0.828, 0.825, 0.839, 0.758 |
| threshold fixed in the pre-registration | 0.575 |
| fresh plants (new cipher seed and plaintext): Latin, Italian, German | 0.808, 0.831, 0.721 |
| fresh plants with a wrong language (6 pairs) | at most 0.300 |
| fresh meaningless texts from the fit pages (130 pairs, incl. token-order-preserving ones) | at most 0.286 |
| **manuscript, 26 cells (13 models x line edges kept or dropped)** | **-0.074 to 0.225** |

- The fresh controls were run and judged before the manuscript batch. The PI recomputed K for all 165 pairs from the stored keys: same numbers.
- No manuscript cell comes near the threshold; the manuscript's values lie inside the range of the meaningless texts. Highest: vowel-less Occitan 0.225, Occitan 0.211, vowel-less Old French 0.207, Old French 0.173, Latin 0.168.
- **Verdict: killed** for a two-part token cipher of the Naibbe type, at the manuscript's hapax share and type count, with the whole text as one system, for Latin, Italian, German, Greek, Old French and vowel-less Italian.

Limits. Not within reach (plant not read, or no plant): Hebrew, Arabic, Occitan, vowel-less Latin, Occitan, Old French and German. Currier A or B alone is not tested: plants cut to 56 or 40 pages are not read. The plants reach the manuscript's hapax share and types but not its edge coupling and token length (fingerprint distance 4.9 to 6.0). A text written with two different keys (one per dialect) has not been used as a plant. The statistic K was chosen on development data; the fresh controls are its only out-of-sample test (3 plants, 130 null pairs). Modal 1.67 USD for the run, 4.63 USD for development.

## A6c-dev — one token per word with a word-internal cipher: not testable with these tools (2026-12-02)

Plants and nulls only; no manuscript page was loaded. Files: `experiments/A6c-dev/`, `src/voynich/ciphers/wordint2.py`.

- Plants: each word is one token; each letter is written with a glyph string from a table that depends on its position class (first, last, other). Variant d: one glyph per letter. Variant e: vowel-less plaintext, one or two glyphs per consonant, token length matched to the manuscript (about 4.0). Fingerprint distance 10 to 18 (variant d has far too high glyph entropy, z about +18 to +20; variant e too few hapaxes).
- Reading: variant d is read exactly with position-tagged glyphs as units (accuracy 1.00). Variant e, the manuscript-like one, is read at 0.72 to 0.82 for Italian with 16 BPE merges and at 0.26 to 0.40 for Latin.
- Decision statistic: the fold-pair key agreement K that worked for the Naibbe type does NOT work here. Meaningless glyph-Markov texts reach K 0.86 to 0.95 and wrong-language runs 0.91 to 0.98, the same range as true readings (0.39 to 1.00). Reason: tokens are self-contained, so the same frequent tokens occur in both page sets and the language model pushes them to the same frequent words whether or not there is a text behind them.
- **Verdict of the round: no power.** No manuscript test was pre-registered or run. "One token = one Latin word under a word-internal cipher" stays open; it is not excluded by word order either (A7). What would be needed: a statistic that a meaningless but token-consistent solution cannot reach, for example agreement on held-out token types never seen in fitting, with a lexicon instead of a letter model.

Modal 0.14 USD.

## A4d-dev — the whole-text test is blind to a text written with two keys; power at dialect size (2026-12-02)

Plants and nulls only. Files: `experiments/A4d-dev/`. Same pinned pipeline and statistic as A4c.

- **Two keys.** A matched plant whose pages are split between two different keys is NOT read when treated as one text: K 0.18 (Latin) and 0.26 (Italian), accuracy 0.10 to 0.14. **This narrows A4c:** if Currier A and B were written with different keys, the A4c result says nothing about either. (The second key was built harshly: all tables new, 59 percent of its glyph strings also occur in the first key with other letters.)
- **Size.** Random page subsets, segmentation fitted on the subset alone: 6 of 6 plants pass at 90 pages (about 15,000 tokens), 5 of 6 at 82, 4 of 6 at 70, 3 of 6 at 57 (about 9,300 tokens). Plants that fail are not read at all on at least one fold (accuracy 0.05 to 0.15). No null or wrong-language pair exceeds 0.365 at any size.
- **Manuscript sizes** (page metadata only): Currier B has 57 pages and 15,919 tokens in fit + validation; Currier A has 82 pages and 8,552 tokens. So B alone is about as large, in tokens, as the size where all plants pass; A alone is at the size where about half pass.

Consequence: the per-dialect test is pre-registered as `prereg/A4d.yaml` (fit + validation pages of one dialect, controls on the dialect's own skeleton first). Modal 1.04 USD.

## A4d — Naibbe-type cipher, each Currier dialect as its own system: killed for Currier B; Currier A not testable (2026-12-02)

Pre-registration `prereg/A4d.yaml` (commit f3aa350). Files: `experiments/A4d/`. Same pinned pipeline, statistic K and threshold 0.575 as A4c. Pages: fit + validation pages of one dialect (validation pages used as training text; validation call 1 of 3 for this leaf). Controls were built on each dialect's own page and line skeleton and judged before the manuscript batch.

| | Currier B (57 pages, 15,919 tokens) | Currier A (82 pages, 8,552 tokens) |
|---|---|---|
| 6 fresh plants, true language | 0.747 to 0.858, 6 of 6 pass | 3 of 6 pass (0.764, 0.789, 0.824); the others -0.067 to 0.162 |
| fresh plants, wrong language | at most 0.253 | at most 0.364 |
| 130 fresh meaningless pairs | at most 0.325 | at most 0.359 |
| scope testable (pre-registered condition) | yes | no |
| **manuscript, 26 cells** | **-0.081 to 0.263** | -0.083 to 0.278 (reported, not interpreted) |

- Currier B: **killed** as its own Naibbe-type system for Latin, Italian, German (these controls) and Greek, Old French, vowel-less Italian (power shown at full size in A4c development). Highest cells: vowel-less Italian 0.263, Greek 0.244, Arabic 0.221.
- Currier A: **not testable**: too little text, half of the plants are not read. Its cells (at most 0.278) lie inside the range of the meaningless texts, but that is not a verdict.
- The PI recomputed K for all 330 text-model-cell pairs from the stored keys: same numbers.

With A4c this closes the Naibbe type, at the manuscript's hapax share and type count, for the whole text as one system and for Currier B alone. Open: Currier A alone; a system that changes key more often than once per dialect (by section or quire); the languages out of reach. Modal 2.71 USD.
