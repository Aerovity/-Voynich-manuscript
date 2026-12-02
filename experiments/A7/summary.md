# A7 summary (prereg/A7.yaml)

git 5a71ac501054887ade0167ffb97053aad382669e, seed 408, transliteration SHA-256 bf5b6d4ac1e3a51b1847a9c388318d609020441ccd56984c901c32b09beccafc

## cell drop_p2

T(manuscript) = 0.1046 bits/token; overall: **killed_for_L**; power (nomenclator plants): True; max |T| over nulls = 0.0550

| language | n | min T | median T | max T | T homophone | r_L | testable | verdict |
|---|---|---|---|---|---|---|---|---|
| latin | 5 | 0.1326 | 0.2232 | 0.5316 | 0.1097 | 0.7889 | False | not_testable |
| italian | 5 | 0.5388 | 0.6881 | 0.7226 | 0.6964 | 0.1942 | True | excluded |
| occitan | 4 | 0.4656 | 0.5054 | 0.6400 | 0.4495 | 0.2248 | True | excluded |
| old_french | 5 | 0.2680 | 0.5374 | 0.6635 | 0.4215 | 0.3905 | False | not_testable |
| german | 5 | 0.3110 | 0.3823 | 0.5026 | 0.4093 | 0.3365 | True | excluded |
| hebrew | 5 | 0.4817 | 0.5282 | 0.8685 | 0.3619 | 0.2172 | True | excluded |
| arabic | 5 | 0.2987 | 0.3969 | 0.6241 | 0.2320 | 0.3504 | True | excluded |
| greek | 5 | 0.3535 | 0.4087 | 0.5067 | 0.3672 | 0.2961 | True | excluded |
| english | 5 | 0.6754 | 0.9283 | 1.3145 | 0.5689 | 0.1549 | True | excluded |
| catalan | 0 | | | | | | no | not_testable |

Plants: plant_nomenclator_latin T=0.2653 (need >= 0.0663: True); plant_nomenclator_italian T=0.6983 (need >= 0.2694: True); plant_naibbe_latin T=0.1484; plant_naibbe_italian T=0.0907

| text | types (train) | hapax share of types | RARE share (dev) | B orig | T bigram only |
|---|---|---|---|---|---|
| ms | 2694 | 0.672 | 0.228 | 7.869 | 0.1342 |
| plant_naibbe_italian | 2909 | 0.553 | 0.277 | 7.926 | 0.0706 |
| plant_naibbe_latin | 2980 | 0.590 | 0.294 | 7.602 | 0.0789 |
| plant_nomenclator_italian | 2343 | 0.600 | 0.232 | 6.931 | 0.8188 |
| plant_nomenclator_latin | 3334 | 0.637 | 0.341 | 7.269 | 0.4055 |
| ref_arabic_s0 | 3639 | 0.659 | 0.413 | 6.706 | 0.4231 |
| ref_english_s0 | 1920 | 0.531 | 0.188 | 7.103 | 0.8882 |
| ref_german_s0 | 2386 | 0.655 | 0.263 | 6.974 | 0.5115 |
| ref_greek_s0 | 3461 | 0.705 | 0.327 | 6.266 | 0.6438 |
| ref_hebrew_s0 | 3024 | 0.608 | 0.300 | 7.374 | 0.8903 |
| ref_italian_s0 | 2390 | 0.617 | 0.233 | 6.848 | 0.8805 |
| ref_latin_s0 | 4703 | 0.740 | 0.462 | 6.475 | 0.1970 |
| ref_occitan_s0 | 2714 | 0.649 | 0.263 | 6.957 | 0.6972 |
| ref_old_french_s0 | 2446 | 0.605 | 0.240 | 7.326 | 0.7394 |
| null_token_bag | 2670 | 0.540 | 0.257 | 8.301 | -0.0070 |
| null_line_shuffle | 3084 | 0.703 | 0.265 | 7.901 | 0.0280 |

## cell drop_p5 (DECISIVE)

T(manuscript) = 0.1258 bits/token; overall: **killed_for_L**; power (nomenclator plants): True; max |T| over nulls = 0.0295

| language | n | min T | median T | max T | T homophone | r_L | testable | verdict |
|---|---|---|---|---|---|---|---|---|
| latin | 5 | 0.1002 | 0.1841 | 0.3858 | 0.0849 | 1.2563 | False | not_testable |
| italian | 5 | 0.4619 | 0.5658 | 0.6069 | 0.5246 | 0.2724 | True | excluded |
| occitan | 4 | 0.3249 | 0.3772 | 0.5085 | 0.3220 | 0.3873 | True | excluded |
| old_french | 5 | 0.2478 | 0.3973 | 0.5692 | 0.2805 | 0.5078 | True | indeterminate |
| german | 5 | 0.2753 | 0.3223 | 0.4113 | 0.3164 | 0.4571 | True | excluded |
| hebrew | 5 | 0.3440 | 0.3628 | 0.7134 | 0.2436 | 0.3658 | True | excluded |
| arabic | 5 | 0.2221 | 0.2585 | 0.4926 | 0.1654 | 0.5666 | True | indeterminate |
| greek | 5 | 0.2412 | 0.3012 | 0.3724 | 0.2587 | 0.5218 | True | indeterminate |
| english | 5 | 0.5518 | 0.7786 | 1.2102 | 0.4358 | 0.2281 | True | excluded |
| catalan | 0 | | | | | | no | not_testable |

Plants: plant_nomenclator_latin T=0.1702 (need >= 0.0501: True); plant_nomenclator_italian T=0.5458 (need >= 0.2310: True); plant_naibbe_latin T=0.0899; plant_naibbe_italian T=0.0836

| text | types (train) | hapax share of types | RARE share (dev) | B orig | T bigram only |
|---|---|---|---|---|---|
| ms | 2694 | 0.672 | 0.325 | 6.583 | 0.1350 |
| plant_naibbe_italian | 2909 | 0.553 | 0.462 | 5.362 | 0.0463 |
| plant_naibbe_latin | 2980 | 0.590 | 0.447 | 5.451 | 0.0885 |
| plant_nomenclator_italian | 2343 | 0.600 | 0.349 | 5.501 | 0.6891 |
| plant_nomenclator_latin | 3334 | 0.637 | 0.486 | 5.338 | 0.2912 |
| ref_arabic_s0 | 3639 | 0.659 | 0.543 | 4.885 | 0.3001 |
| ref_english_s0 | 1920 | 0.531 | 0.302 | 5.748 | 0.7415 |
| ref_german_s0 | 2386 | 0.655 | 0.357 | 5.739 | 0.4498 |
| ref_greek_s0 | 3461 | 0.705 | 0.454 | 4.647 | 0.4827 |
| ref_hebrew_s0 | 3024 | 0.608 | 0.440 | 5.708 | 0.6111 |
| ref_italian_s0 | 2390 | 0.617 | 0.328 | 5.626 | 0.7658 |
| ref_latin_s0 | 4703 | 0.740 | 0.613 | 4.332 | 0.1632 |
| ref_occitan_s0 | 2714 | 0.649 | 0.367 | 5.626 | 0.5621 |
| ref_old_french_s0 | 2446 | 0.605 | 0.356 | 5.901 | 0.5774 |
| null_token_bag | 2670 | 0.540 | 0.391 | 6.388 | 0.0013 |
| null_line_shuffle | 3084 | 0.703 | 0.366 | 6.494 | 0.0252 |

## cell keep_p5

T(manuscript) = 0.1835 bits/token; overall: **killed_for_L**; power (nomenclator plants): True; max |T| over nulls = 0.0291

| language | n | min T | median T | max T | T homophone | r_L | testable | verdict |
|---|---|---|---|---|---|---|---|---|
| latin | 5 | 0.1220 | 0.1958 | 0.4559 | 0.1003 | 1.5038 | False | not_testable |
| italian | 5 | 0.5437 | 0.6504 | 0.6897 | 0.6266 | 0.3375 | True | excluded |
| occitan | 4 | 0.3629 | 0.4306 | 0.5747 | 0.3560 | 0.5056 | True | indeterminate |
| old_french | 5 | 0.2762 | 0.5336 | 0.6453 | 0.3978 | 0.6644 | True | indeterminate |
| german | 5 | 0.3583 | 0.3935 | 0.5005 | 0.3780 | 0.5121 | True | indeterminate |
| hebrew | 5 | 0.3848 | 0.4443 | 0.9081 | 0.2912 | 0.4768 | True | excluded |
| arabic | 5 | 0.2178 | 0.3260 | 0.5636 | 0.1738 | 0.8423 | True | indeterminate |
| greek | 5 | 0.3081 | 0.3601 | 0.4140 | 0.3155 | 0.5956 | True | indeterminate |
| english | 5 | 0.6299 | 0.8749 | 1.3494 | 0.5229 | 0.2913 | True | excluded |
| catalan | 0 | | | | | | no | not_testable |

Plants: plant_nomenclator_latin T=0.1939 (need >= 0.0610: True); plant_nomenclator_italian T=0.6133 (need >= 0.2718: True); plant_naibbe_latin T=0.1331; plant_naibbe_italian T=0.1339

| text | types (train) | hapax share of types | RARE share (dev) | B orig | T bigram only |
|---|---|---|---|---|---|
| ms | 3824 | 0.701 | 0.343 | 6.504 | 0.2204 |
| plant_naibbe_italian | 3416 | 0.516 | 0.421 | 5.731 | 0.0824 |
| plant_naibbe_latin | 3517 | 0.549 | 0.410 | 5.774 | 0.1033 |
| plant_nomenclator_italian | 2792 | 0.589 | 0.310 | 5.750 | 0.7832 |
| plant_nomenclator_latin | 3974 | 0.615 | 0.450 | 5.645 | 0.3621 |
| ref_arabic_s0 | 4355 | 0.641 | 0.508 | 5.205 | 0.3384 |
| ref_english_s0 | 2272 | 0.521 | 0.269 | 5.951 | 0.8545 |
| ref_german_s0 | 2868 | 0.641 | 0.325 | 5.941 | 0.5412 |
| ref_greek_s0 | 4194 | 0.689 | 0.422 | 4.892 | 0.5465 |
| ref_hebrew_s0 | 3646 | 0.586 | 0.406 | 5.901 | 0.7720 |
| ref_italian_s0 | 2862 | 0.597 | 0.313 | 5.680 | 0.8576 |
| ref_latin_s0 | 5762 | 0.722 | 0.570 | 4.734 | 0.1969 |
| ref_occitan_s0 | 3271 | 0.638 | 0.343 | 5.746 | 0.6346 |
| ref_old_french_s0 | 2880 | 0.586 | 0.312 | 6.164 | 0.7507 |
| null_token_bag | 3117 | 0.499 | 0.353 | 6.730 | 0.0192 |
| null_line_shuffle | 3824 | 0.701 | 0.343 | 6.659 | 0.0078 |

