# W2-h2 matched plants and nulls

| set | family | tokens | key bits | distance (RMS z) | before fix | collision share | true-key line recovery | worst three components (z) |
|---|---|---|---|---|---|---|---|---|
| plant_homophonic_italian | homophonic | 19432 | 84 | 18.08 | 17.70 | 0.000 | 1.000 | len_sd +42.0, hapax_15k -29.3, order_share +20.7 |
| plant_homophonic_latin | homophonic | 19432 | 83 | 16.26 | 15.69 | 0.000 | 1.000 | len_sd +35.6, len_mean +28.1, hapax_15k -21.1 |
| plant_nomenclator_italian | nomenclator | 19432 | 252 | 16.59 | 16.52 | 0.000 | 1.000 | len_sd +30.5, hapax_15k -29.3, order_share +20.7 |
| plant_nomenclator_latin | nomenclator | 19432 | 754 | 16.28 | 16.26 | 0.000 | 1.000 | len_mean +36.1, len_sd +24.0, hapax_15k -21.1 |
| null_glyph_markov | null | 19432 | - | 4.67 | - | - | - | edge_coupling -11.9, len_sd +8.2, repeat3 -4.8 |
| null_line_shuffle | null | 19432 | - | 3.74 | - | - | - | edge_coupling -12.1, order_share -2.5, h2 +1.2 |
| null_token_bag | null | 19432 | - | 16.01 | - | - | - | hapax_15k -50.6, edge_coupling -11.9, types_15k -8.3 |
| plant_slotted_italian | numeral | 19431 | 56206 | 22.36 | 22.36 | 0.000 | 1.000 | hapax_15k -48.0, order_share +39.6, len_mean +23.1 |
| plant_slotted_latin | numeral | 21817 | 367 | 31.03 | 26.46 | 0.000 | 1.000 | h1 -56.4, hapax_15k -49.8, order_share +43.3 |
| plant_verbose_italian | verbose | 18429 | 1184 | 9.67 | 8.66 | 0.000 | 1.000 | h1 -24.4, len_sd +13.0, hapax_15k -8.1 |
| plant_verbose_latin | verbose | 19793 | 969 | 10.14 | 10.13 | 0.000 | 1.000 | types_15k +19.1, h1 -17.2, types_10k +12.1 |

Distances are RMS z over 11 components against experiments/W2-a/fit_fingerprint.json; one realisation per set, no CI.
"before fix" = the first build with the 27-glyph inventory, whose EVA re-parse merged glyphs (homophonic plants
lost 35-48% of lines even with the true key). Current plants use the collision-free inventory (25 glyphs: e and i
dropped; every pair and triple verified to re-parse identically), same draws and shaping parameters, no new search;
collision share 0 and true-key line recovery 1.000 for all eight. Nomenclator keys use code_marking=none, so the
library flags them not strictly decodable (letter tokens could collide with code groups); none did here.
Failing components: homophonic/nomenclator inherit plaintext word length and hapax; verbose fails on h1;
numeral on hapax and order share; every set including nulls fails edge_coupling (-7..-12).
