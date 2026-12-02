# A4d (prereg/A4d.yaml) summary: validation call 1 for leaf A4d

Transliteration SHA-256 bf5b6d4ac1e3a51b1847a9c388318d609020441ccd56984c901c32b09beccafc; git 9e508502b030fc160d3c5b7b3e11e131f9ca95e5; seed 408. Pinned hashes checked before each batch. power.json was written before the manuscript batch. No confirmation step was run, and no decoded text or key was printed.

## Power (power.json)
- Scope B: testable = True; plants passing 6/6 (K german_m1_s412_B 0.816, german_m1_s413_B 0.754, italian_m1_s412_B 0.848, italian_m1_s413_B 0.858, latin_m1_s412_B 0.806, latin_m1_s413_B 0.747); wrong-language max 0.253; nulls max 0.325 (130 pairs, 0 pass).
- Scope A: testable = False; plants passing 3/6 (K german_m1_s412_A 0.162, german_m1_s413_A -0.067, italian_m1_s412_A 0.764, italian_m1_s413_A 0.789, latin_m1_s412_A 0.053, latin_m1_s413_A 0.824); wrong-language max 0.364; nulls max 0.359 (130 pairs, 0 pass).

## Manuscript K (dev pages of one Currier label; threshold 0.575)
### Scope B (testable)
| model | cell | K | shared units | within reach |
|---|---|---|---|---|
| italian_nv | keep | +0.263 | 303 | yes |
| greek | drop | +0.244 | 235 | yes |
| arabic | drop | +0.221 | 235 | no |
| occitan_nv | keep | +0.216 | 303 | no |
| greek | keep | +0.191 | 303 | yes |
| italian | keep | +0.173 | 303 | yes |
| old_french_nv | drop | +0.167 | 235 | no |
| occitan | keep | +0.150 | 303 | no |
| german | keep | +0.148 | 303 | yes |
| arabic | keep | +0.144 | 303 | no |
| old_french_nv | keep | +0.126 | 303 | no |
| old_french | keep | +0.116 | 303 | yes |
| latin | drop | +0.109 | 235 | yes |
| latin_nv | drop | +0.108 | 235 | no |
| hebrew | keep | +0.105 | 303 | no |
| italian | drop | +0.105 | 235 | yes |
| latin_nv | keep | +0.096 | 303 | no |
| occitan_nv | drop | +0.093 | 235 | no |
| hebrew | drop | +0.054 | 235 | no |
| italian_nv | drop | +0.024 | 235 | yes |
| german_nv | drop | -0.018 | 235 | no |
| german_nv | keep | -0.039 | 303 | no |
| old_french | drop | -0.046 | 235 | yes |
| occitan | drop | -0.053 | 235 | no |
| german | drop | -0.056 | 235 | yes |
| latin | keep | -0.081 | 303 | yes |
### Scope A (NOT testable)
| model | cell | K | shared units | within reach |
|---|---|---|---|---|
| occitan_nv | keep | +0.278 | 221 | no |
| old_french | keep | +0.257 | 221 | yes |
| greek | keep | +0.254 | 221 | yes |
| old_french_nv | drop | +0.232 | 159 | no |
| greek | drop | +0.231 | 159 | yes |
| old_french_nv | keep | +0.225 | 221 | no |
| occitan_nv | drop | +0.209 | 159 | no |
| german | drop | +0.194 | 159 | yes |
| german | keep | +0.159 | 221 | yes |
| german_nv | keep | +0.151 | 221 | no |
| italian_nv | drop | +0.149 | 159 | yes |
| arabic | drop | +0.144 | 159 | no |
| latin_nv | keep | +0.140 | 221 | no |
| old_french | drop | +0.138 | 159 | yes |
| latin_nv | drop | +0.137 | 159 | no |
| italian | keep | +0.111 | 221 | yes |
| italian | drop | +0.107 | 159 | yes |
| latin | keep | +0.104 | 221 | yes |
| arabic | keep | +0.090 | 221 | no |
| italian_nv | keep | +0.052 | 221 | yes |
| german_nv | drop | -0.004 | 159 | no |
| hebrew | keep | -0.027 | 221 | no |
| occitan | drop | -0.052 | 159 | no |
| latin | drop | -0.059 | 159 | yes |
| hebrew | drop | -0.060 | 159 | no |
| occitan | keep | -0.083 | 221 | no |

## Verdict
- B: **killed_for_scope**. Testable; no cell passes (max K 0.263). This applies only to the languages within reach (latin, italian and german from these controls; greek, old_french and vowel-less italian from the A4c development plants) and to ciphers no harder than the matched plants.
- A: **not_testable**. The controls fail (3/6 plants; the A skeleton has only 8,552 tokens). No cell passes (max K 0.278). The cells are reported, not interpreted.

Cost: batch 1 A4d-controls-112926 2.28 USD (upper bound 2.51); batch 2 A4d-ms-120111 0.43 USD (upper bound 0.58); total 2.71 USD.
