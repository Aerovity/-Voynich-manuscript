# A3 confirmation step (validation call 1 of at most 3 for each scheme)

prereg/A3.yaml confirmation_rule. Train = all fit pages; scored on the validation split; nulls regenerated on the validation skeleton (data/processed/nulls_validation/). L* fixed from fold 0. 15 models x 3 seeds (408/409/410) x 8 restarts; the seed with the best fit objective is kept. Bootstrap: 1000 resamples of validation bifolios, the same resamples for every text, key not refitted.

## Pre-registered rule
| scheme | L* | G | null_excess [95% CI] | specificity | shows life |
|---|---|---|---|---|---|
| bpe64__drop-lm-spaced__edges-keep__as_written | latin-novowel | -0.393 | 0.165 [0.036, 0.204] | 0.654 | yes |
| bpe16__drop-lm-spaced__edges-keep__as_written | old_french-novowel | -0.213 | 0.162 [0.032, 0.194] | 0.569 | yes |
| bpe32__drop-lm-spaced__edges-keep__as_written | old_french-novowel | -0.361 | 0.117 [0.025, 0.147] | 0.514 | yes |

## NOT part of the pre-registered rule (PI note): at L*, validation
| scheme | text | G | gap_to_ngram | nativeness |
|---|---|---|---|---|
| bpe64 | manuscript | -0.393 (negative) | 1.100 | 1.305 |
| bpe64 | best null (glyph_markov_r2) | -0.558 | 2.307 | 1.349 |
| bpe16 | manuscript | -0.213 (negative) | 1.454 | 1.281 |
| bpe16 | best null (glyph_markov) | -0.375 | 1.690 | 1.343 |
| bpe32 | manuscript | -0.361 (negative) | 1.369 | 1.329 |
| bpe32 | best null (glyph_markov_r3) | -0.478 | 1.900 | 1.389 |

Under every key, the held-out code length is longer than under the unit unigram (G < 0). It is also 1.1 to 1.5 bits per unit longer than under the unit n-gram. For the manuscript at L*, 1 of 8 restarts reached the best score within 1 bit.

Step 0 (fit fold 4 as validation, bpe16): null_excess 0.070 [-0.203, 0.137] vs the fold-4 value 0.0985. The gap comes from 3-seed selection and regenerated nulls. Seed 408 reproduces the fold-4 G exactly.
Cost 0.300 USD (step 0 0.050, validation 0.251). Details: worklog.md, result.json, result_step0.json.
