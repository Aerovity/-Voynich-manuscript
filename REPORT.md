# Report — Voynich Decipherment Lab, run of 2026-12-02

Written by the principal investigator (PI) session. Sources: `RESULTS.md` (numbers), `REGISTRY.md` (status per hypothesis), `log.md` (what was done, in order), `prereg/` (rules fixed before each run). Transliteration: ZL3b-n.txt, SHA-256 `bf5b6d4ac1e3a51b1847a9c388318d609020441ccd56984c901c32b09beccafc`. Seed 408.

## 1. Summary

**No key was found. The manuscript is not read.** Nothing in this repository turns Voynich text into text of a real language, and no such text is shown anywhere.

What the run produced instead:

1. **A series of attacks (section 2), each with its controls run first.** Every attack had to recover a planted cipher before its result on the manuscript counted. Where it could not, the manuscript result is marked "no power" or "not testable" and is not used.
2. **Four cipher families are excluded within stated limits** (section 3): a one-to-one relabelling between the two "dialects"; a per-line key; ciphers with fixed units (homophonic, nomenclator, verbose); and a two-part token cipher of the Naibbe type, at the manuscript's own difficulty, for six language models, for the whole text and for Currier B alone.
3. **One positive measurement:** the order of the tokens carries real information, 0.126 bits per token against at most 0.030 in meaningless control texts. This is far less than Italian, Occitan, German or Hebrew word order carries (0.275 or more), so "one token = one word of running text" is excluded for those languages. It is inside the range of Latin (0.100 to 0.386).
4. **One hypothesis stays open and is the most plausible one left inside what we looked at:** each token is one word, most plausibly Latin, written with a cipher that works inside the word. We could read such plants but could not build a test that tells a true reading from a false one (section 4).
5. **A test statistic that works where compression scores fail:** agreement between keys fitted on two overlapping page sets (section 5).

The locked test pages were never opened (0 of 8 uses). Budget used: 9 of 29 points of the weekly Claude limit, 20.71 of 100 USD on Modal.

The PI's estimate of success before the run was about 1 to 2 percent. That estimate was honest and the outcome is the likely one.

## 2. Every attack

Split: by bifolio. Fit 111 pages (19,432 tokens), validation 50 pages, locked 66 pages. Paragraph text only. "Plant" = a real Latin, Italian or other text enciphered by us with the family under test, then given to the solver without its key. "Null" = meaningless text built to resemble the manuscript.

| ID | Question | Power shown on plants | Manuscript | Verdict | Main limit |
|---|---|---|---|---|---|
| A1 | Is Currier B the Currier A system under a one-to-one relabelling of glyphs? | planted relabelling recovered 10 of 10 | closes -0.1% of the A–B gap [-0.5%, 0.0%]; best key is the identity | **killed** | glyph level only |
| A2-S1 | Does the first glyph of a line act as a key for the line? | planted line key detected | 0.009 bits per glyph (floor 0.02) | **no per-line key** | this indicator only |
| A2-S5 | Are line-first and line-last tokens ordinary tokens? | nothing similar in Latin or Italian | cost 0.63 and 0.79 bits per glyph more than mid-line tokens (null 0.06) | **line edges are different material** | descriptive |
| A2-S3 | Two interleaved streams? Periodic transposition? | interleave plant detected; columnar plant missed | no interleave | interleave absent; **columnar not tested** | |
| A2-S2, S6 | Null glyphs; dependence on the line above | S2 raised a false flag on plain Italian; S6 confounded | not used | **no power** | |
| A3 | 72 unit schemes x 15 language models: homophonic, nomenclator, verbose ciphers with fixed units | plants read at 0.85 to 1.00 of letters | 3 schemes met the rule by the letter; red team showed them to be artefacts (gain vanishes against a null that keeps token order; half-keys agree at 0.62 to 0.66 against 0.96 to 0.99 for real readings) | **killed** | fixed units; 13 to 15 models |
| A4 | Two-part token cipher (Naibbe type), first search | 6 of 8 plants (rule needed 7) | not run | **no power** | |
| A4b | Same, robust search | 8 of 8 easy plants | 0 of 78 cells | killed **for easy plants only** (see P-hard) | plants easier than the manuscript |
| A5 | Language-free test: do token parts fall into letter-like classes? | 12 of 12 easy plants | inside the null range | killed **for easy plants only** | same |
| P-hard | Would A4b and A5 see a Naibbe-type cipher as hard as the manuscript? | **no**: 0 of 4 matched plants pass either rule | not run | A4b and A5 narrowed | |
| A7 | Token order: is each token one word of running text? | references in 9 languages, 10 nulls, plants | 0.126 bits per token | **excluded** for Italian, Occitan, German, Hebrew (English); indeterminate for Old French, Arabic, Greek; **Latin not testable** | running text in normal word order |
| A4c | Naibbe type at manuscript difficulty, whole text as one system, new statistic K | fresh plants 0.721 to 0.831; 130 fresh nulls at most 0.286; threshold 0.575 | 26 cells, -0.074 to 0.225 | **killed** for Latin, Italian, German, Greek, Old French, vowel-less Italian | one system for the whole text |
| A4d-dev | Is A4c blind to a text written with two keys? Power by size? | two-key plant not read (K 0.18, 0.26); all plants pass from about 15,000 tokens | not run | limit of A4c found | |
| A4d | Naibbe type, each Currier dialect alone | B: 6 of 6 plants (0.747 to 0.858), nulls at most 0.325. A: 3 of 6 plants | B: -0.081 to 0.263. A: at most 0.278 | **B killed; A not testable** (too little text) | |
| A6-dev, A6c-dev | One token = one word, cipher inside the word | plants read (0.72 to 1.00 for the simpler variants) but nulls and wrong languages score as high as true readings (K 0.86 to 0.98) | not run | **not testable with our tools** | |

Not started: A8 (lexicon-and-channel decoder for Latin), because it needs the same kind of decision statistic that A6c showed we do not have. A9 (labels as cribs) was reserved for survivors; there were none.

## 3. What is excluded, and how far

Each statement holds only inside the limits given.

- **The two dialects do not differ by a substitution.** Currier A and B use the same glyph values (A1).
- **No key indicator at line start** of the kind tested (A2-S1). No two-stream interleave (A2-S3).
- **No homophonic, nomenclator or verbose cipher with fixed units** in the 1,080 scheme-by-language cells of A3. These are the families the grid reads on plants.
- **No two-part token cipher of the Naibbe type** at the manuscript's hapax share and type count, for Latin, Italian, German, Greek, Old French and vowel-less Italian: not for the whole text as one system (A4c), not for Currier B as its own system (A4d).
- **No one-token-one-word encoding of running Italian, Occitan, German or Hebrew** (A7). This covers code books, nomenclators and word-internal ciphers at once, because it uses token order only.

## 4. What is open, and why we could not test it

| Open | Why not tested |
|---|---|
| **One token = one Latin word, cipher inside the word** (abbreviation, position-dependent letter shapes) | Latin word order carries too little to separate it from nulls at this text size (A7). The solver reads such plants, but a meaningless text gets equally stable keys, because frequent tokens are pushed to the same frequent words every time (A6c-dev). A valid test needs a statistic a meaningless but consistent solution cannot reach. |
| Naibbe type for Currier A alone | 8,552 tokens; half of the plants at that size are not read (A4d). |
| Naibbe type in Hebrew, Arabic, Occitan, vowel-less Latin, Old French, German, Occitan | plants in these models are not read at manuscript difficulty, or no plant exists. |
| A key that changes more often than once per dialect (per section or quire) | each piece is far below the roughly 15,000 tokens the test needs. |
| Ciphers harder than our matched plants | the plants match hapax share and type count, not edge coupling or token length (fingerprint distance 4.9 to 6.0). |
| Old French, Arabic, Greek as one token per word | A7 ratio 0.51 to 0.57 against a rule of 0.50: indeterminate. |
| Periodic (columnar) transposition; null glyphs | screens had no power. |
| Lists, recipes with disturbed order, non-running text | A7 assumes running text. |
| Meaningless text (generators) | out of scope since the decoding-only decision; not tested here. Nothing in this run argues for or against it beyond the token-order signal, which the meaningless control texts of A7 do not show. |
| Anything outside these families | not looked at: constructed languages, steganography, page re-ordering, the published claims. |

## 5. Method results that outlast this run

- **Compression-style scores fail in the hard regime.** On plants as hard as the manuscript the solver recovers 0.50 to 0.86 of the letters, yet every score of the form "decoded text is more predictable than a control" ranks meaningless texts above true readings (P-hard). Earlier "killed" verdicts based on such scores were withdrawn by us and re-tested.
- **Key agreement works for multi-token ciphers.** K = chance-corrected agreement between the key fitted on the training pages of fold 0 and the key fitted on those of fold 1. Across more than 700 null and wrong-language pairs nothing exceeded 0.40; true partial keys score 0.72 to 0.89. It fails for self-contained tokens (section 4, first row).
- **A text written with two keys is invisible to a one-key test** (A4d-dev). Any whole-text verdict must be repeated per dialect.
- **A null that keeps token order is mandatory.** The three A3 candidates passed ten nulls and failed the eleventh (`reviews/A3.md`).
- **Resampling bifolios with replacement is biased** for hapax and order statistics; leave-one-bifolio-out is not.
- Reproduced published statistics within tolerance on the fit pages: h1 3.976, h2 2.705, edge coupling 0.187 bits, hapax share 70.6%, separator internality 0.480 / 0.044.

## 6. What it would take next

In order of expected value, as the PI sees it:

1. **A decision statistic for word-internal ciphers.** Fit on a set of token types, then predict token types never seen in fitting, against a period Latin lexicon instead of a letter model. A meaningless solution cannot generalise to unseen types; a true one must. This is the one experiment that addresses the leading open hypothesis. It must first separate plants from nulls; if it does not, stop.
2. **Labels as an independent check.** Zodiac, star and plant labels were never used. For any future candidate they give a test that does not depend on language-model scores.
3. **More text per system.** Currier A cannot be tested at 8,552 tokens. Adding the locked pages would raise it, at the cost of the locked test; this needs the user's decision and was not done.
4. **Meaningless-generator research** (cut by the decoding-only decision). After this run it is the main alternative that was not examined at all.

Honest expectation: step 1 has perhaps a one-in-three chance of yielding a test with power, and a far smaller chance of a positive result on the manuscript.

## 7. Budget

| | Used | Limit |
|---|---|---|
| Claude weekly, all models | 13% -> 22% (9 points) | 42% |
| Claude weekly, Fable | 1% -> 10% | 30% |
| Modal | 20.71 USD | 100 USD |

Modal by attack (USD): A3 3.69, A4 0.21, A4b 0.41, A5 0.51, P-hard 0.21, A7 5.48, A4c with development 6.30, A6c 0.14, A4d with development 3.75. Ledgers: `.lab/ledger/`.

The run stopped below its limits because no further test with power could be designed inside the tested families, not because the budget ran out (decision in `log.md`, 2026-12-02 11:09Z).

## 8. Rules kept, and deviations

- Pre-registration was committed before every manuscript evaluation (`prereg/`, 9 files plus the tokenisation). Controls were run and judged before the manuscript in every decoder run.
- Validation pages: A1 used 2 of 3 calls, A3 one call per scheme, A4d call 1 of 3. Locked pages: 0 of 8 uses.
- No manuscript text was glossed or judged by eye at any stage.
- Deviations, all recorded in `RESULTS.md`: fewer permutations than registered in A2 (500 instead of 1,000); some local runs over five minutes; A7 without a Catalan corpus and with its power condition applied before the "compatible" label; A7's `power.json` was regenerated after the manuscript run when extra cells were added, so the order of events rests on the work log; the statistic K was chosen on development plants and its only out-of-sample check is the fresh controls of A4c and A4d (15 plants, of which the 3 failures are all at Currier A size; 390 null pairs, none passing).
- The red team reviewed A3. After A3 nothing passed a pre-registered rule, so no further review or replication was triggered. The negative verdicts of A4c and A4d were checked by the PI (K recomputed from the stored keys for all 495 pairs) but not by an independent replicator.

## 9. Reproduce

```
uv sync
uv run python scripts/fetch_data.py
uv run pytest -q
```

Each `experiments/<id>/` holds a work log, the run script, one JSON per run and a summary. Heavy runs go through `voynich.modal_jobs.runner`. The locked pages are encrypted; their key is not in the repository.
