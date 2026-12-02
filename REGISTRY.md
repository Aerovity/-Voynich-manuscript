# REGISTRY — hypothesis tree

Statuses: `untested / running / killed / weakened / indeterminate / surviving / candidate`. Priority 1 = highest. Leaves are added as they are pre-registered; a row here without a `prereg/<id>.yaml` has not been tested.

| ID | Family | Leaf | Priority | Status | Owner | Result |
|---|---|---|---|---|---|---|
| H0 | Published claims | Feely, Brumbaugh, Stojko, Bax labels, Tucker–Talbert, Hauer–Kondrak, Ardıç, Cheshire, Naibbe, 2026 Zenodo claims; Newbold/Strong/Levitov/Gibbs if any fixed key exists | 2 | untested | — | — |
| H1 | Language + substitution | 19 languages × {simple, homophonic+nulls, verbose 1→n respaced, key-switching, positional, abbreviation, syllabic}; run as one grid | 3 | untested | — | — |
| H1-VH | Language + substitution | Respaced verbose-homophonic beyond Naibbe | 1 | untested | — | — |
| H2-NOM | Codes | Nomenclator + second key + miscopy-rate parameter | 1 | untested | — | — |
| H2 | Codes | Word-level codebook, word-class code, number code | 3 | untested | — | — |
| H3 | Transposition / state | Within-line, column/route, autokey-like, periodic disk, line-as-record | 3 | untested | — | — |
| H4 | Fixed-rule anagram | Alphagram sort, reversal | 4 | untested | — | — |
| H5 | Constructed language | Slot grammar = category + modifiers; slots vs illustration class | 4 | untested | — | — |
| H6-NEW | Meaningless generators | New generators aimed at edge coupling + 70% hapax + two separator regimes (one test) | 2 | untested | — | — |
| H6 | Meaningless generators | Self-citation, grille, slot-grammar sampler, reuse/copy/coin, human-gibberish model | 2 | untested | — | — |
| H7 | Mixed / steganographic | Meaningful labels + generated text; line/paragraph-initial content; carriers | 5 | untested | — | — |
| H8 | Codicology | Bifolio re-ordering vs permutation null | 2 | untested | — | — |
| H9 | Illustration anchors | Label words predict illustration class (held-out); plant/zodiac/star cribs | 1 | untested | — | — |
| H10 | Scribe / dialect | B = transform(A)? per-scribe models | 1 | untested | — | — |
| H11 | Neural / Bayesian | LM-guided MCMC, EM restarts, min-cost flow, phonetic prior | 5 | untested | — | — |

Cut order if budget is short: H11 → H7 → H8 → H9 image work → H1 beyond analytic screens → H0 to the 6 strongest → H5, H10. Never cut: profile gate, harness, matched plants, red team, atlas.
