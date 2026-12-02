# Attack plan — finding a key that reads the book

Written by the PI on 2026-12-02 before any decoding attempt. Updated as attacks are run; changes are logged in `log.md`. The run is finished: see the outcome table below.

## What a solution must explain

Any key has to be compatible with facts already measured on the text:

| Fact | Consequence for a key |
|---|---|
| Conditional glyph entropy about 2.7 bits (languages: about 3.5) | Single glyphs are not letters. Letters, if present, are spelled by glyph *groups*, or much of each token is predictable padding. |
| Rigid slot structure inside tokens | Tokens are built from a small set of positional parts; the parts, not the glyphs, are the candidates for units. |
| Last glyph of a token predicts the first glyph of the next (0.2 bits) | Spaces are not reliable word boundaries; some units may span them. |
| Uncertain spaces behave like token-internal joins | Same: the stream should also be read with those spaces ignored. |
| Adjacent tokens carry almost no information about each other (0.8% vs 2–10%) | Tokens are probably not plaintext words in natural order. A token is more likely a letter or two (verbose cipher), or the order is disturbed (nulls, transposition, key changes). |
| 8,373 token types, 70% seen once | A small closed table cannot produce the tokens. Either units combine freely, or copying noise is high. |
| Two "dialects" (Currier A and B) written by different hands | Possibly two keys for one system. If so, B should map onto A. |
| Strong line-start and paragraph-start effects | Possible per-line or per-paragraph key indicators or nulls. |

## The pipeline (one shared machine for every attack)

```
canonical pages (fit) -> UNIT SCHEME -> unit stream -> SOLVER x LANGUAGE MODEL -> key
                                                                  |
              validation pages -> same scheme + key -> decoded text -> held-out score vs controls
```

1. **Unit scheme** (`src/voynich/units/`): a deterministic rule that rewrites the glyph stream as a stream of units.
   - Glyph view: atomic, composite.
   - Grouping: none; BPE with k merges (k = 8 … 128) learned on fit; slot chunks (prefix / gallows-core / vowel tail / final); minimum-description-length segmentation.
   - Spaces: kept as a unit; dropped; only uncertain ones dropped; kept but one unit may map to "word space".
   - Nulls: none; drop a named unit class (for example line-initial gallows, or the most frequent final).
   - Order: as written; tokens reversed; line reversed (cheap transposition screens).
   - Scope: all text; Currier A only; Currier B only; one section.
2. **Solver** (`src/voynich/solvers/`): finds the many-to-one map units -> letters (+ null, + space) that maximises the likelihood of the decoded fit text under a character n-gram model of a target language. Simulated annealing with fast count-table scoring, many restarts, run on Modal. Variants: homophonic; homophonic with a second key switched per dialect or per page; nomenclator (frequent whole tokens map to words, the rest is spelled).
3. **Held-out score** (`src/voynich/harness/`): the key found on fit decodes validation pages. Score = bits per letter under the language model, compared with the same pipeline run on controls: unit streams shuffled within lines, an order-3 surrogate of the unit stream, and a wrong-language model. A real key makes held-out text far more predictable than controls; a fitted illusion does not. Flexibility (units x letters, number of schemes tried) is charged against the gain.
4. **Calibration**: the same pipeline must recover planted ciphers — a period Latin or Italian text enciphered with the family under test, shaped until its ciphertext matches the manuscript's core statistics. No recovery on plants = the attack has no power and its failure on the manuscript means nothing.

## Attacks, in order

| ID | Attack | Why it could work | Cost |
|---|---|---|---|
| A1 | **A-to-B alignment** (`prereg/A1.yaml`): find the one-to-one glyph relabelling of Currier B that best fits a model of Currier A, then score it on held-out B pages as the share of the A-B gap it closes | If the two dialects are one system under two keys, this finds the correspondence with no language assumption at all. A hit would also reveal which features are key and which are message. One-to-one only: a many-to-one map lowers entropy by merging glyphs and proves nothing. | low |
| A2 | **Screens on fit** (`prereg/A2.yaml`): S1 per-line key (does the line-initial glyph predict the rest of the line beyond the page?), S2 null candidates (does deleting a unit class raise order more than deleting random material?), S3 lag structure (periodic or interleaved order), S4 space reliability per boundary class, S5 line-edge tokens, S6 dependence on the line above. Reversal is not screened here: n-gram entropy does not change under reversal, so it stays an A3 option. | Each is one cheap statistic with a permutation null and a planted positive control; survivors become unit-scheme options (at most one per screen). | low |
| A3 | **Unit scheme x language grid**: every scheme from step 1 against Latin, Italian, German, Occitan, Catalan, Old French, Hebrew, Arabic, Greek (with and without vowels, with and without word spaces) | The direct search for a verbose or homophonic cipher with unknown units and unknown spacing. | Modal, main spend |
| A4 | **Two-part token cipher** (`prereg/A4.yaml`): each token is one glyph string for one letter, or a prefix string plus a suffix string for two letters (the Naibbe type). Segmentation learned without supervision (`voynich.units.split2`), then the homophonic solver, page-joined lines, 32 restarts. | The only published cipher that imitates the manuscript's token structure. On plants the pipeline reads the plaintext blind (0.95 to 0.97 of letters) and separates true readings from nulls by 0.54 bits per unit. | Modal, about 3 USD |
| A5 | **Language-free homophone merging**: find the partition of units into about 23 classes under which a class model predicts held-out text as well as the unit n-gram; class transitions shared between Currier A and B, emissions per dialect. The class sequence is then a simple substitution. | New. Needs no language model, so it also covers languages outside our 13 models; uses the A/B difference as evidence for homophones. | low |
| A6 | **Word-internal cipher**: each token is one word; letters written with position-dependent tables; token boundaries are real spaces (`voynich.solvers.wordint`). | Developed on plants only: a spaced order-4 model reads 10 of 12 plants, an order-3 model cannot identify position tables. Not run on the manuscript: the plants are far from it, and A7 tests the whole family at once. | low |
| A7 | **Token-order test** (`prereg/A7.yaml`): if each token is one word of a running text, whatever happens inside the token, the token sequence is a word sequence. Measure the bits per token that token order contributes (token bigram and class models against within-line shuffles) in the manuscript and in real texts of 10 languages poured into the same page and line skeleton. | One statistic, no solver, no language model; excludes or keeps every one-token-one-word cipher (word-internal ciphers, code books, nomenclators) per language. Replaces the earlier code-group idea, which had too much freedom to test. | low, Modal |
| A8 | **Lexicon-and-channel decoder**: token = word of language L sent through a channel in which each letter, by position in the word, writes a glyph string of length 0 to 2; fitted by EM against the lexicon of L, scored on held-out pages against glyph-Markov pseudo-word inventories and wrong languages. | New. Needs no fixed units and allows abbreviation. Only for languages that A7 leaves compatible. | Modal |
| A9 | **Cribs and refinement**: zodiac signs, star and plant labels, never used to fit; larger models and joint search on any cell with a held-out gain. | Only on survivors. | low |

## Outcome (2026-12-02, run finished; details in `REPORT.md` and `RESULTS.md`)

| ID | Outcome |
|---|---|
| A1 | killed: Currier B is not Currier A under a glyph relabelling (closure -0.1%, plant 10 of 10) |
| A2 | no per-line key; no two-stream interleave; line-edge tokens are different material; null-glyph and columnar screens had no power |
| A3 | killed: 3 candidate schemes shown to be artefacts by the red team (`reviews/A3.md`) |
| A4 | no power at the registered settings; manuscript not run |
| A4b, A5 | killed for easy plants only; no power on plants matched to the manuscript (P-hard) |
| A4c | killed: Naibbe type at manuscript difficulty, whole text, 6 language models (K at most 0.225, threshold 0.575) |
| A4d | Currier B alone killed (K at most 0.263); Currier A alone not testable (too little text) |
| A6, A6c | plants are read, but no statistic separates true readings from meaningless ones; manuscript not run; **open** |
| A7 | one token per word of running text excluded for Italian, Occitan, German, Hebrew; indeterminate for Old French, Arabic, Greek; Latin not testable |
| A8 | not started (needs the statistic A6c lacks) |
| A9 | not run (no survivors) |

No key was found. The locked pages were not opened.

A cell "shows life" when its held-out gain over the best control exceeds what the matched-plant calibration says chance produces, after correction for the number of cells tried. Anything that shows life goes to the red team and a replicator before it is believed. If a key survives: `keys/<id>.json`, `translate.py`, and the decoded text of every page.

## What is not being done

Published-claim reviews, generator research, page re-ordering, steganography, the results atlas. See `log.md`, 2026-12-02.
