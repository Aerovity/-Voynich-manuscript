# A4d-dev results (plants and nulls only)

Pinned A4c pipeline (hard2 config o4, robust, classes hashes checked); K = foldpair.key_kappa; job A4d-dev-110227, 448/448 ok + 1 probe; cost 1.04 USD measured (upper bound 1.26).

## Page counts (metadata only; paragraph loci)
fit A 56 pages / 5693 tokens; fit B 41 / 11426; dev A 82 / 8552 (nA); dev B 57 / 15919 (nB).
Sizes run: 57 (nB), 70, 82 (nA), 90 (80 skipped: within 5 of nA). Plant pages carry about 167 tokens each (fit skeleton): 57 pages = 9,349 tokens (dev B has 15,919), 82 pages = 13,107 tokens (dev A has 8,552). Page count is therefore not token count: dev A is closer in tokens to the 57-page cut.

## Q1 size (random page subsets, rng [408, n]; segmentation fitted on the subset's training pages)
| plant | size | model | kind | K | shared units | acc f0/f1 |
|---|---|---|---|---|---|---|
| german_m1 | 57 | german | true | +0.325 | 257 | 0.45/0.71 |
| german_m1 | 57 | latin | wrong | +0.156 | 257 | 0.05/0.05 |
| german_m1 | 70 | german | true | +0.746 | 272 | 0.72/0.70 |
| german_m1 | 70 | latin | wrong | +0.291 | 272 | 0.13/0.13 |
| german_m1 | 82 | german | true | +0.728 | 292 | 0.73/0.72 |
| german_m1 | 82 | latin | wrong | +0.264 | 292 | 0.12/0.14 |
| german_m1 | 90 | german | true | +0.763 | 336 | 0.72/0.72 |
| german_m1 | 90 | latin | wrong | -0.063 | 336 | 0.16/0.05 |
| german_m1_s410 | 57 | german | true | +0.601 | 265 | 0.65/0.63 |
| german_m1_s410 | 57 | latin | wrong | +0.114 | 265 | 0.15/0.12 |
| german_m1_s410 | 70 | german | true | +0.216 | 291 | 0.14/0.13 |
| german_m1_s410 | 70 | latin | wrong | +0.182 | 291 | 0.12/0.08 |
| german_m1_s410 | 82 | german | true | +0.700 | 327 | 0.71/0.72 |
| german_m1_s410 | 82 | latin | wrong | -0.073 | 327 | 0.15/0.12 |
| german_m1_s410 | 90 | german | true | +0.752 | 349 | 0.73/0.72 |
| german_m1_s410 | 90 | latin | wrong | +0.249 | 349 | 0.12/0.14 |
| italian_m1 | 57 | german | wrong | +0.230 | 253 | 0.07/0.06 |
| italian_m1 | 57 | italian | true | +0.007 | 253 | 0.72/0.13 |
| italian_m1 | 70 | german | wrong | -0.077 | 260 | 0.07/0.07 |
| italian_m1 | 70 | italian | true | +0.810 | 260 | 0.78/0.76 |
| italian_m1 | 82 | german | wrong | +0.246 | 282 | 0.08/0.07 |
| italian_m1 | 82 | italian | true | +0.859 | 282 | 0.80/0.75 |
| italian_m1 | 90 | german | wrong | +0.338 | 305 | 0.17/0.16 |
| italian_m1 | 90 | italian | true | +0.866 | 305 | 0.80/0.79 |
| italian_m1_s410 | 57 | german | wrong | +0.194 | 244 | 0.08/0.08 |
| italian_m1_s410 | 57 | italian | true | +0.810 | 244 | 0.75/0.75 |
| italian_m1_s410 | 70 | german | wrong | +0.040 | 265 | 0.19/0.07 |
| italian_m1_s410 | 70 | italian | true | +0.812 | 265 | 0.75/0.75 |
| italian_m1_s410 | 82 | german | wrong | +0.276 | 295 | 0.19/0.17 |
| italian_m1_s410 | 82 | italian | true | +0.803 | 295 | 0.76/0.78 |
| italian_m1_s410 | 90 | german | wrong | +0.307 | 319 | 0.16/0.18 |
| italian_m1_s410 | 90 | italian | true | +0.855 | 319 | 0.77/0.76 |
| latin_m1 | 57 | german | wrong | -0.068 | 251 | 0.08/0.06 |
| latin_m1 | 57 | latin | true | +0.136 | 251 | 0.09/0.11 |
| latin_m1 | 70 | german | wrong | +0.207 | 247 | 0.07/0.09 |
| latin_m1 | 70 | latin | true | -0.085 | 247 | 0.05/0.06 |
| latin_m1 | 82 | german | wrong | +0.242 | 287 | 0.07/0.07 |
| latin_m1 | 82 | latin | true | +0.050 | 287 | 0.60/0.15 |
| latin_m1 | 90 | german | wrong | +0.256 | 330 | 0.09/0.07 |
| latin_m1 | 90 | latin | true | +0.766 | 330 | 0.78/0.79 |
| latin_m1_s410 | 57 | german | wrong | +0.248 | 241 | 0.10/0.09 |
| latin_m1_s410 | 57 | latin | true | +0.808 | 241 | 0.77/0.75 |
| latin_m1_s410 | 70 | german | wrong | +0.063 | 264 | 0.11/0.14 |
| latin_m1_s410 | 70 | latin | true | +0.767 | 264 | 0.75/0.75 |
| latin_m1_s410 | 82 | german | wrong | +0.365 | 305 | 0.10/0.09 |
| latin_m1_s410 | 82 | latin | true | +0.823 | 305 | 0.77/0.77 |
| latin_m1_s410 | 90 | german | wrong | +0.236 | 325 | 0.10/0.06 |
| latin_m1_s410 | 90 | latin | true | +0.848 | 325 | 0.77/0.77 |

| size | max null (15 pairs) | max wrong (6) | true plants K > 0.575 | true > max(null, wrong) | midpoint threshold / margin |
|---|---|---|---|---|---|
| 57 | 0.179 | 0.248 | 3/6 | 4/6 | no power at this size: not every true plant separates (partial: 4/6 true plants above max null/wrong) |
| 70 | 0.289 | 0.291 | 4/6 | 4/6 | no power at this size: not every true plant separates (partial: 4/6 true plants above max null/wrong) |
| 82 | 0.342 | 0.365 | 5/6 | 5/6 | no power at this size: not every true plant separates (partial: 5/6 true plants above max null/wrong) |
| 90 | 0.267 | 0.338 | 6/6 | 6/6 | 0.545 / 0.207 |

No null or wrong-language pair exceeds 0.575 at any size (max 0.365). True plants that fail have accuracy 0.05-0.15 on at least one fold (search failure); plants that pass have accuracy 0.63-0.80. Only at 90 pages do all 6 plants pass. At 57-82 pages, 3-5 of 6 pass: a negative result at dialect size has partial power only (about 50-80% per text).

## Q2 two keys (105 pages; 55 pages key B; 59% of key-B strings also used by key A with other letters)
| plant | model | kind | K | shared | acc f0/f1 |
|---|---|---|---|---|---|
| italian_m1_2key | german | wrong | +0.192 | 383 | 0.12/0.09 |
| italian_m1_2key | italian | true | +0.261 | 383 | 0.10/0.14 |
| latin_m1_2key | german | wrong | +0.224 | 389 | 0.08/0.10 |
| latin_m1_2key | latin | true | +0.176 | 389 | 0.12/0.10 |

Two keys mixed in one text: K 0.18 (latin) and 0.26 (italian), accuracy 0.10-0.14: the pipeline does NOT read the text and K does not pass 0.575. A text written with two keys is outside the power of A4c when it is run as one system.

Files: run.py, make_plants.py, analysis.json, page_counts.json, plants_manifest.json, runs/ (one JSON per run with key_units and split-half keys), worklog.md.
