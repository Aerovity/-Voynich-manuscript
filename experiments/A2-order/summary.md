# A2-order summary (fit split, paragraph loci, seed 408, 1000 permutations)

git 6577b25b4d6a72852e132facd087b5669c31f3a6; data {'ZL3b-n.txt': 'bf5b6d4ac1e3a51b1847a9c388318d609020441ccd56984c901c32b09beccafc', 'split_manifest.assignment': '474d5a353bbdae26ace0af4d00da86029e010f98b1c5d3b8e78d03fa6b9a2423'}

## S3 lag structure

| scope/view | glyph excess d=1..5 (bits) | token excess d=1..3 | BH flags (q=0.10) |
|---|---|---|---|
| all/composite | 1.2703, 0.5007, 0.1996, 0.0975, 0.0507 | -0.1767, -0.2122, -0.1388 | token nonmonotone@3 p=0.001 eff=-0.1388 (below floor); token nonmonotone@7 p=0.001 eff=0.0881; token comb@11 p=0.001 eff=0.3780; token nonmonotone@4 p=0.004 eff=-0.0903 (below floor); token nonmonotone@9 p=0.004 eff=0.2964; token comb@12 p=0.005 eff=0.3780 (+1 more) |
| all/atomic | 1.5566, 0.6979, 0.3327, 0.1508, 0.0847 | - | none |
| currier_A/composite | 1.1317, 0.4118, 0.1335, 0.0442, 0.0213 | -0.1890, -0.1319, -0.0877 | none |
| currier_A/atomic | 1.4908, 0.6332, 0.2815, 0.1350, 0.0596 | - | none |
| currier_B/composite | 1.4385, 0.6415, 0.2894, 0.1511, 0.0786 | -0.1808, -0.2424, -0.1642 | token nonmonotone@3 p=0.001 eff=-0.1642 (below floor); token nonmonotone@4 p=0.001 eff=-0.1038 (below floor); token nonmonotone@7 p=0.001 eff=0.0787; token comb@11 p=0.001 eff=0.3908; token nonmonotone@9 p=0.003 eff=0.2738; token comb@12 p=0.005 eff=0.3908 |
| currier_B/atomic | 1.6731, 0.8157, 0.4197, 0.1967, 0.1179 | - | none |

Plants (scope all-sized, composite = single cipher glyphs):

| plant | glyph excess d=1..5 | token excess d=1..3 | BH flags |
|---|---|---|---|
| mono_latin | 0.4742, 0.1468, 0.0431, 0.0162, 0.0065 | 0.1118, 0.0281, 0.0112 | none |
| mono_italian | 0.5822, 0.1749, 0.0749, 0.0380, 0.0234 | 0.4558, 0.2301, 0.0524 | none |
| interleave_token | 0.5784, 0.1895, 0.0750, 0.0399, 0.0272 | -0.0747, 0.2842, -0.0908 | token nonmonotone@2 p=0.001 eff=0.2842; token nonmonotone@4 p=0.001 eff=0.2270; token nonmonotone@6 p=0.001 eff=0.2259; token nonmonotone@8 p=0.001 eff=0.2305; token nonmonotone@10 p=0.001 eff=0.2005; token comb@2 p=0.001 eff=0.1113 (+6 more) |
| interleave_glyph | 0.1300, 0.4907, 0.0985, 0.2730, 0.1025 | -0.0150, 0.0183, -0.0856 | glyph nonmonotone@2 p=0.001 eff=0.4907; glyph nonmonotone@4 p=0.001 eff=0.2730; glyph nonmonotone@6 p=0.001 eff=0.2036; glyph nonmonotone@8 p=0.001 eff=0.1709; glyph nonmonotone@10 p=0.001 eff=0.1568; glyph nonmonotone@12 p=0.001 eff=0.1402 (+42 more) |
| columnar5_latin | 0.0054, -0.0007, -0.0004, -0.0004, -0.0003 | 0.0081, 0.0041, 0.0005 | glyph nonmonotone@29 p=0.001 eff=0.0034 (below floor) |
| columnar7_latin | 0.0006, -0.0005, -0.0007, -0.0004, 0.0001 | 0.0103, 0.0078, -0.0001 | glyph comb@8 p=0.001 eff=0.0013 (below floor) |
| columnar5_italian | 0.0188, 0.0001, -0.0011, -0.0004, 0.0004 | -0.0024, 0.0048, -0.0056 | glyph nonmonotone@8 p=0.001 eff=0.0042 (below floor); glyph nonmonotone@10 p=0.001 eff=0.0069 (below floor); glyph comb@12 p=0.001 eff=0.0031 (below floor); glyph nonmonotone@7 p=0.002 eff=0.0015 (below floor) |
| columnar7_italian | 0.0044, -0.0003, -0.0015, -0.0009, -0.0004 | -0.0002, 0.0036, 0.0003 | none |

Token MI lag-1 excess as share of token entropy (descriptive): manuscript_all -1.74%, manuscript_currier_A -1.97%, manuscript_currier_B -1.87%, mono_latin 0.99%, mono_italian 4.97%

**S3_lag_structure: NO POWER** (columnar detected: False; interleave detected: True; mono not flagged: True; manuscript all/composite BH flags: 7, above floor: True)

## S4 space reliability (descriptive)

### all/composite: 50 classes with >= 50 across-space occurrences; spaces counted {'.': 13718, ',': 1263}; rank Spearman (bifolio bootstrap) 0.9867202881152461

| rank | class (left last, right first) | n across | n inside | log-odds [95% CI] |
|---|---|---|---|---|
| 1 | o / k | 66 | 2663 | 2.46 [1.92, 3.15] |
| 2 | o / l | 84 | 2463 | 2.14 [1.59, 2.85] |
| 3 | o / r | 50 | 1238 | 1.94 [1.62, 2.58] |
| 4 | o / d | 70 | 1104 | 1.49 [1.05, 1.81] |
| 5 | l / y | 67 | 226 | -0.07 [-0.61, 0.37] |
| 6 | l / k | 159 | 442 | -0.26 [-0.57, -0.01] |
| 7 | l / a | 83 | 187 | -0.47 [-0.85, -0.11] |
| 8 | s / a | 158 | 269 | -0.75 [-1.21, -0.27] |
| 9 | y / t | 184 | 311 | -0.76 [-1.07, -0.44] |
| 10 | s / o | 139 | 173 | -1.06 [-1.58, -0.61] |
| 11 | y / k | 255 | 312 | -1.09 [-1.42, -0.75] |
| 12 | o / C | 63 | 76 | -1.09 [-1.40, -0.65] |
| 13 | l / s | 64 | 68 | -1.22 [-1.52, -0.85] |
| 14 | y / p | 51 | 52 | -1.26 [-1.95, -0.69] |
| 15 | r / y | 109 | 109 | -1.28 [-1.70, -0.89] |

- option p90: drop spaces at 5 classes with log-odds > -0.24: removes 337 of 14981 spaces (2.2%; by sep {'.': 206, ',': 131}); bootstrap Jaccard 0.89 [0.67, 1.00]
- option p75: drop spaces at 13 classes with log-odds > -1.23: removes 1442 of 14981 spaces (9.6%; by sep {'.': 1048, ',': 394}); bootstrap Jaccard 0.86 [0.73, 1.00]
- option p50: drop spaces at 25 classes with log-odds > -3.12: removes 4531 of 14981 spaces (30.2%; by sep {'.': 3725, ',': 806}); bootstrap Jaccard 0.93 [0.85, 1.00]

### all/atomic: 44 classes with >= 50 across-space occurrences; spaces counted {'.': 13718, ',': 1263}; rank Spearman (bifolio bootstrap) 0.9911282593375617

| rank | class (left last, right first) | n across | n inside | log-odds [95% CI] |
|---|---|---|---|---|
| 1 | o / k | 66 | 2663 | 2.19 [1.63, 2.88] |
| 2 | o / l | 84 | 2463 | 1.86 [1.31, 2.57] |
| 3 | o / r | 50 | 1238 | 1.68 [1.33, 2.33] |
| 4 | o / d | 70 | 1104 | 1.22 [0.76, 1.54] |
| 5 | l / y | 67 | 226 | -0.33 [-0.88, 0.10] |
| 6 | o / c | 89 | 248 | -0.52 [-0.98, -0.02] |
| 7 | l / k | 159 | 442 | -0.52 [-0.85, -0.28] |
| 8 | l / a | 83 | 187 | -0.73 [-1.11, -0.38] |
| 9 | s / a | 158 | 269 | -1.01 [-1.48, -0.53] |
| 10 | y / t | 184 | 311 | -1.02 [-1.33, -0.71] |
| 11 | s / o | 139 | 173 | -1.33 [-1.85, -0.89] |
| 12 | y / k | 255 | 312 | -1.35 [-1.70, -1.00] |
| 13 | y / p | 51 | 52 | -1.52 [-2.20, -0.96] |
| 14 | r / y | 109 | 109 | -1.54 [-1.96, -1.17] |
| 15 | l / d | 273 | 220 | -1.77 [-2.01, -1.56] |

- option p90: drop spaces at 5 classes with log-odds > -0.39: removes 337 of 14981 spaces (2.2%; by sep {'.': 206, ',': 131}); bootstrap Jaccard 0.84 [0.67, 1.00]
- option p75: drop spaces at 11 classes with log-odds > -1.34: removes 1149 of 14981 spaces (7.7%; by sep {'.': 800, ',': 349}); bootstrap Jaccard 0.87 [0.69, 1.00]
- option p50: drop spaces at 22 classes with log-odds > -3.07: removes 4470 of 14981 spaces (29.8%; by sep {'.': 3667, ',': 803}); bootstrap Jaccard 0.97 [0.91, 1.00]

### currier_A/composite: 25 classes with >= 50 across-space occurrences; spaces counted {'.': 4172, ',': 435}; rank Spearman (bifolio bootstrap) 0.9624499999999999

- option p90: drop spaces at 3 classes with log-odds > -1.43: removes 246 of 4607 spaces (5.3%; by sep {'.': 213, ',': 33}); bootstrap Jaccard 0.81 [0.50, 1.00]
- option p75: drop spaces at 6 classes with log-odds > -2.83: removes 657 of 4607 spaces (14.3%; by sep {'.': 551, ',': 106}); bootstrap Jaccard 0.98 [0.71, 1.00]
- option p50: drop spaces at 12 classes with log-odds > -3.19: removes 1719 of 4607 spaces (37.3%; by sep {'.': 1548, ',': 171}); bootstrap Jaccard 0.85 [0.71, 1.00]

### currier_A/atomic: 26 classes with >= 50 across-space occurrences; spaces counted {'.': 4172, ',': 435}; rank Spearman (bifolio bootstrap) 0.9764068376068374

- option p90: drop spaces at 3 classes with log-odds > -1.40: removes 188 of 4607 spaces (4.1%; by sep {'.': 163, ',': 25}); bootstrap Jaccard 0.76 [0.50, 1.00]
- option p75: drop spaces at 7 classes with log-odds > -2.36: removes 720 of 4607 spaces (15.6%; by sep {'.': 607, ',': 113}); bootstrap Jaccard 0.88 [0.75, 1.00]
- option p50: drop spaces at 13 classes with log-odds > -3.45: removes 1925 of 4607 spaces (41.8%; by sep {'.': 1736, ',': 189}); bootstrap Jaccard 0.87 [0.73, 1.00]

### currier_B/composite: 37 classes with >= 50 across-space occurrences; spaces counted {'.': 9232, ',': 816}; rank Spearman (bifolio bootstrap) 0.96876600284495

- option p90: drop spaces at 4 classes with log-odds > -0.79: removes 381 of 10048 spaces (3.8%; by sep {'.': 232, ',': 149}); bootstrap Jaccard 0.66 [0.33, 1.00]
- option p75: drop spaces at 9 classes with log-odds > -1.28: removes 847 of 10048 spaces (8.4%; by sep {'.': 614, ',': 233}); bootstrap Jaccard 0.85 [0.80, 1.00]
- option p50: drop spaces at 18 classes with log-odds > -3.76: removes 3530 of 10048 spaces (35.1%; by sep {'.': 3021, ',': 509}); bootstrap Jaccard 0.94 [0.80, 1.00]

### currier_B/atomic: 34 classes with >= 50 across-space occurrences; spaces counted {'.': 9232, ',': 816}; rank Spearman (bifolio bootstrap) 0.9803804430863255

- option p90: drop spaces at 4 classes with log-odds > -1.03: removes 381 of 10048 spaces (3.8%; by sep {'.': 232, ',': 149}); bootstrap Jaccard 0.66 [0.33, 1.00]
- option p75: drop spaces at 9 classes with log-odds > -1.46: removes 847 of 10048 spaces (8.4%; by sep {'.': 614, ',': 233}); bootstrap Jaccard 0.85 [0.80, 1.00]
- option p50: drop spaces at 17 classes with log-odds > -3.78: removes 3310 of 10048 spaces (32.9%; by sep {'.': 2807, ',': 503}); bootstrap Jaccard 0.94 [0.79, 1.00]

**S4_space_reliability: DESCRIPTIVE** (options above; primary = all/composite)

## Notes
- S3 NO POWER because the columnar plant was missed at the pre-registered floor: 3 of 4 columnar plants were
  BH-flagged but with excess <= 0.007 bits (< 0.01). Interleave plants (token and glyph) were detected far above
  floor; plain mono (latin, italian) was not flagged. Manuscript S3 result is therefore not used for a decision.
- Manuscript token-lag profile (all, B) is negative at short lags and rises at lags 7-11 (few, long lines only);
  glyph-lag profile decays monotonically with no flags in any scope/view. No lag-2 interleave signature.
- Effect-floor operationalisation, comb statistic (PAVA-detrended) and plant construction: see worklog.md.
- By-product: token lag-1 excess share of token entropy: manuscript -1.74% (within-line null), -1.76% (global
  shuffle null); mono latin 0.99%, mono italian 4.97%. Published 0.8% vs 2-10%: sign differs; cause unresolved
  (not the null convention).
