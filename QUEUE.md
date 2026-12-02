# QUEUE — task queue

Status: `todo / running / done / rejected / cut`. Focus since 2026-12-02: decoding only.

| Task | Wave | Agent | What | Status |
|---|---|---|---|---|
| W0-S1 | W0 | general-purpose | Python scaffold, stubs, tests, Modal check | done |
| W1-a | W1 | data-engineer | IVTFF 2.0 parser + configurable tokeniser | done |
| W1-b | W1 | data-engineer | Manifest, remaining transliterations, vendor clones, reference notes | done |
| W1-c1 | W1 | linguist | Latin, Italian, Occitan, Old French, English-control corpora (Catalan skipped) | done |
| W1-c2 | W1 | linguist | German, Hebrew, Arabic, Greek corpora (Czech skipped) | done |
| W1-d | W1 | linguist | Character and word n-gram language models, all nine corpora | done |
| W1-e | W1 | cryptanalyst | Cipher-family library, 16 registered families, 228 tests | done (accepted from disk) |
| W1-f | W1 | modal-runner | Modal gateway with cost guard | done |
| W1-g | W1 | data-engineer | `data.py`, glyph views, bifolio split, encrypted locked pages | done |
| W2-a | W2 | statistician | Core statistics, check against published numbers, fit fingerprint | done |
| W2-u | W2 | cryptanalyst | Unit schemes + scheme table on FIT | done |
| W2-s | W2 | cryptanalyst | Homophonic solver + power curve on plants | done (accepted from disk) |
| A2-line | A2 | statistician | Screens S1 line key, S5 line edges, S6 vertical (`prereg/A2.yaml`) | done: S1 no key, S5 passes, S6 confounded |
| A2-null | A2 | statistician | Screen S2 nulls | done: no power (false flag on a control) |
| A2-order | A2 | statistician | Screens S3 lag structure, S4 space reliability | done: no interleave; columnar untested |
| A1 | A1 | cryptanalyst | Currier B as Currier A under a one-to-one glyph key (`prereg/A1.yaml`) | done: killed at glyph level |
| W2-h1 | W2 | cryptanalyst | Held-out scorer (bits per cipher unit), controls, grid entry | done |
| W2-h2 | W2 | cryptanalyst | Matched plants (4 families x 2 languages) and nulls | done: no family reaches the fingerprint |
| W2-h3 | W2 | cryptanalyst | Naibbe-cipher plants + cipher description | done |
| A3-prep | A3 | cryptanalyst | Scheme options, vowel-less models, grid inputs, cell list (`prereg/A3.yaml`) | done: 1,080 cells, 23 texts |
| A3-analysis | A3 | statistician | Blind rule script for the grid (`experiments/A3/analyze.py`) | done |
| A3-run | A3 | modal-runner | Unit scheme x language grid on Modal | done: 24,840 solves, 2.01 USD; fold 0: 6 of 72 manuscript schemes pass the screen (PI: not readings) |
| A3-stability | A3 | modal-runner | Top-20 schemes on folds 1-4 (pre-registered stability rule) | done: 3 schemes stable |
| A3-val | A3 | modal-runner | Validation step for the 3 stable schemes (call 1 of at most 3) | done: all 3 meet the rule by the letter (null_excess 0.12 to 0.17), G negative |
| R-A3 | A3 | red-team | Adversarial review of the 3 A3 candidates (no locked pages) | done: artefacts of the rule; A3 killed |
| A3-acc | A3 | cryptanalyst | Plant decode accuracy of passing schemes (power statement) | done: homophonic, nomenclator, verbose within reach; Naibbe and slotted passes decode nothing |
| A4-dev | A4 | cryptanalyst | Two-part token solver, developed on plants and nulls only | done: reads Naibbe plants blind, 0.95 to 0.97 of letters |
| A4-run | A4 | modal-runner | Two-part token cipher (`prereg/A4.yaml`): controls first | done: no_power (6 of 8 plants; search misses shorter texts); manuscript NOT run |
| A4-search | A4 | cryptanalyst | Robust search for the two-part solver, plants and nulls only | done: class-start search, 8 of 8 full-size plants, A size 4 of 4, B size 1 of 4 |
| A4b-run | A4 | modal-runner | Two-part token cipher with the robust search (`prereg/A4b.yaml`): controls, then the manuscript | done: killed for all pages and Currier A (0 of 78 cells; controls 8 of 8); Currier B not tested |
| A5-dev | A5 | cryptanalyst | Language-free homophone merging (class induction, dialect-tied), plants and nulls only | done: classes recovered at purity 0.96 to 1.00, also on German and English plants |
| A5-run | A5 | cryptanalyst | Class-structure test on the manuscript (`prereg/A5.yaml`, step 1), controls first | done: killed (controls 12 of 12; manuscript inside the null range; token order adds nothing) |
| A6-dev | A6 | cryptanalyst | Word-internal cipher (position tables), solver developed on plants and nulls only | done (partial): spaced order-4 model reads 10 of 12 plants, order-3 is not identifiable; plants far from the manuscript; manuscript NOT run (see log.md 06:58Z) |
| P-hard | A4b, A5 | cryptanalyst | Power of A4b and A5 on Naibbe-type plants as hard as the manuscript, plants only | done: NO power on matched plants; A4b and A5 verdicts narrowed to the easier regime |
| A7 | A7 | statistician | Token-order test (`prereg/A7.yaml`) | done: one token per word of running text excluded for Italian, Occitan, German, Hebrew; indeterminate for Old French, Arabic, Greek; Latin not testable |
| A4c-dev | A4c | cryptanalyst | Solver and decision rule for Naibbe-type plants matched to the manuscript, plants and nulls only | done: fold-pair key agreement K separates true partial keys (0.758 to 0.886) from nulls and wrong language (at most 0.392) |
| A4c-run | A4c | cryptanalyst | Manuscript test (`prereg/A4c.yaml`): fresh controls, then 26 cells | done: killed (fresh plants 0.721 to 0.831, fresh nulls at most 0.286, manuscript at most 0.225) |
| A6c-dev | A6 | cryptanalyst | Word-internal cipher with manuscript-like tokens, decision by key agreement, plants and nulls only | done: no power (nulls reach K 0.86 to 0.95); manuscript not run |
| A4d-dev | A4d | cryptanalyst | Power of the A4c pipeline at dialect size and for texts written with two keys, plants and nulls only | done: two-key text not read as one system; full power from about 15,000 tokens |
| A4d-run | A4d | cryptanalyst | Each Currier dialect as its own system (`prereg/A4d.yaml`), fit + validation pages | done: Currier B killed (plants 6 of 6, manuscript at most 0.263); Currier A not testable |
| A8 | A8 | cryptanalyst | Lexicon-and-channel decoder for Latin (unit-free, position-dependent, with deletions) | not started: needs a decision statistic for self-contained tokens, which A6c-dev showed we do not have |
| A9 | A9 | cryptanalyst | Cribs (labels) as a consistency check on survivors; refinement of any cell with a held-out gain | not run: no survivors |
| W4 | W4 | red-team, replicator | Review and replication of anything that shows life; locked test | done for A3 (`reviews/A3.md`: artefacts); nothing passed a rule afterwards; locked pages 0 of 8 uses |
| W5 | W5 | PI | Short report; if a key survives: key file, `translate.py`, decoded book | done: `REPORT.md`; no key, so no key file and no decoded text |

Cut on 2026-12-02 (decoding-only focus): H0 published-claims sweep, generator research, H7, H8, H4, H5, wide profile replication, atlas, claims checklist.
