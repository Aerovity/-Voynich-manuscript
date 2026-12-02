# W2-h2 matched plants and nulls

| set | family | tokens | key bits | distance (RMS z) | worst three components (z) |
|---|---|---|---|---|---|
| plant_homophonic_italian | homophonic | 19432 | 84 | 17.70 | len_sd +40.5, hapax_15k -29.3, order_share +20.7 |
| plant_homophonic_latin | homophonic | 19432 | 83 | 15.69 | len_sd +34.3, len_mean +26.0, hapax_15k -21.2 |
| plant_nomenclator_italian | nomenclator | 19432 | 252 | 16.52 | len_sd +30.9, hapax_15k -29.3, order_share +20.7 |
| plant_nomenclator_latin | nomenclator | 19432 | 754 | 16.26 | len_mean +36.0, len_sd +23.9, hapax_15k -21.1 |
| null_glyph_markov | null | 19432 | - | 4.67 | edge_coupling -11.9, len_sd +8.2, repeat3 -4.8 |
| null_line_shuffle | null | 19432 | - | 3.74 | edge_coupling -12.1, order_share -2.5, h2 +1.2 |
| null_token_bag | null | 19432 | - | 16.01 | hapax_15k -50.6, edge_coupling -11.9, types_15k -8.3 |
| plant_slotted_italian | numeral | 19431 | 56206 | 22.36 | hapax_15k -48.0, order_share +39.6, len_mean +23.1 |
| plant_slotted_latin | numeral | 21817 | 375 | 26.46 | hapax_15k -49.8, order_share +43.3, h1 -32.2 |
| plant_verbose_italian | verbose | 18429 | 1208 | 8.66 | h1 -20.0, len_sd +13.0, hapax_15k -8.1 |
| plant_verbose_latin | verbose | 19793 | 969 | 10.13 | types_15k +19.0, h1 -17.2, types_10k +12.1 |

Distances are RMS z over 11 components against experiments/W2-a/fit_fingerprint.json (z scale = bifolio-bootstrap
SD of FIT); one realisation per set, no CI on the distance. Final fingerprints use shuffles=50.

Notes
- Homophonic and nomenclator best draws collapsed to (near) monoalphabetic word-preserving keys: token = plaintext
  word, so they inherit the language's word-length (len_sd +24..+41, len_mean +12..+36) and type structure
  (hapax_15k -21..-29). No draw in the search beat that; adding homophones/nulls made distance worse.
- Verbose (respaced) is the closest family (8.7 / 10.1) but still fails on h1 (-17..-20) and types_15k / order_share.
- Slotted (numeral won over fractionation) fails on hapax_15k (about -50) and order_share (+40).
- Every set, nulls included, sits at edge_coupling about -9..-12: no generator here reproduces the manuscript's
  cross-token edge coupling. The line-shuffle null shows this component is destroyed by within-line shuffling.
- EVA collisions (greedy composite re-parse e+e->E, i+n->I, i+I->N): homophonic plants 6.5% / 11% of tokens,
  true-key line recovery from the written EVA 0.65 / 0.52. Other plants: collisions <= 0.5%, recovery >= 0.98
  except nomenclator_italian (5.3%, 0.70). See manifest.json (collision_share, true_key_line_recovery).
- Search used an 8k-token prefix where types_10k/15k and hapax_15k are undefined; the top draws were re-ranked
  at full size (top 3; top 25 for slotted, top 10 for verbose after the top-3 rerank showed large search/full gaps).
