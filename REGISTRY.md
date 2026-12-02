# REGISTRY — hypothesis tree

Statuses: `untested / running / killed / weakened / indeterminate / surviving / candidate`. Priority 1 = highest. Leaves are added as they are pre-registered; a row here without a `prereg/<id>.yaml` has not been tested.

| ID | Family | Leaf | Priority | Status | Owner | Result |
|---|---|---|---|---|---|---|
| H0 | Published claims | Feely, Brumbaugh, Stojko, Bax labels, Tucker–Talbert, Hauer–Kondrak, Ardıç, Cheshire, Naibbe, 2026 Zenodo claims; Newbold/Strong/Levitov/Gibbs if any fixed key exists | 2 | deferred (decoding-only focus) | — | — |
| H1 | Language + substitution | 19 languages × {simple, homophonic+nulls, verbose 1→n respaced, key-switching, positional, abbreviation, syllabic}; run as one grid | 3 | untested | — | — |
| H1-VH | Language + substitution | Respaced verbose-homophonic beyond Naibbe | 1 | killed (within tested families) | `prereg/A3.yaml`, `prereg/A4.yaml`, `prereg/A4b.yaml` | A3 grid (72 unit schemes x 15 language models): no reading; 3 schemes met the validation rule by the letter and were shown to be artefacts of the null set (`reviews/A3.md`). Power by decode accuracy: homophonic, nomenclator, verbose plants read at 0.85 to 1.00. A4b two-part token cipher (Naibbe type): 0 of 78 cells, plants 8 of 8 read; killed for all fit pages and Currier A, Currier B not tested (`experiments/A4b/summary.md`). Limits: 13 language models; plants easier than the manuscript. A5 (`prereg/A5.yaml`): language-free class test, plants 12 of 12 detected, manuscript inside the null range: Naibbe type killed for any language; token order adds nothing to the class structure of token parts. |
| H2-NOM | Codes | Nomenclator + second key + miscopy-rate parameter | 1 | weakened | `prereg/A3.yaml` | The library nomenclator plants (letter-level homophonic plus code words) are read by the A3 grid at 0.85; no such reading on the manuscript. Second key and miscopying not yet tested. |
| H2 | Codes | Word-level codebook, word-class code, number code | 3 | untested | — | — |
| H3 | Transposition / state | Within-line, column/route, autokey-like, periodic disk, line-as-record | 3 | untested | — | — |
| H4 | Fixed-rule anagram | Alphagram sort, reversal | 4 | deferred (decoding-only focus) | — | — |
| H5 | Constructed language | Slot grammar = category + modifiers; slots vs illustration class | 4 | deferred (decoding-only focus) | — | — |
| H6-NEW | Meaningless generators | New generators aimed at edge coupling + 70% hapax + two separator regimes (one test) | 2 | deferred (decoding-only focus) | — | — |
| H6 | Meaningless generators | Self-citation, grille, slot-grammar sampler, reuse/copy/coin, human-gibberish model | 2 | deferred (decoding-only focus) | — | — |
| H7 | Mixed / steganographic | Meaningful labels + generated text; line/paragraph-initial content; carriers | 5 | deferred (decoding-only focus) | — | — |
| H8 | Codicology | Bifolio re-ordering vs permutation null | 2 | deferred (decoding-only focus) | — | — |
| H9 | Illustration anchors | Label words predict illustration class (held-out); plant/zodiac/star cribs | 1 | untested | — | — |
| H10 | Scribe / dialect | B = transform(A)? per-scribe models | 1 | killed (glyph level) | `prereg/A1.yaml` | `experiments/A1/summary.md`: closure -0.001 [-0.005, -0.000] on validation B pages, fitted key = identity, plant 10/10. Chunk-level follow-up not triggered. |
| H11 | Neural / Bayesian | LM-guided MCMC, EM restarts, min-cost flow, phonetic prior | 5 | untested | — | — |
| H12 | Novel mechanisms (data-driven) | Derived from the discriminators on the FIT split only, then pre-registered: (a) re-segmentation — spaces are not word boundaries, units span them; (b) fractionation — slot values are coordinates of letters; (c) positional-numeral words indexing a table; (d) per-line key signalled by the line-initial glyph; (e) latent-stream search scored on language-universal statistics with matched nulls | 1 | running | `prereg/A2.yaml` | (d) per-line key signalled by the line-initial glyph: killed (0.009 bits, floor 0.02, plant detected; `experiments/A2-line/summary.md`). Two-stream interleave: not present (`experiments/A2-order/summary.md`). Line-edge tokens are different material (S5 passes). (a), (b), (c), (e): pending A3 to A5. |

**Focus since 2026-12-02 (user decision): decoding only.** Order of attack: H12 (unit discovery and new mechanisms) -> H1-VH / H2-NOM solvers on candidate unit streams -> H9 cribs as consistency checks -> H10 key-switch -> H11 heavy solvers on Modal. Rows marked deferred are not run unless a decoding attack needs them.

Earlier cut order (superseded): H11 → H7 → H8 → H9 image work → H1 beyond analytic screens → H0 to the 6 strongest → H5, H10. Never cut: profile gate, harness, matched plants, red team, atlas.
