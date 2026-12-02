# A2-line summary (prereg/A2.yaml, fit split, seed 408)

git 6577b25b4d6a72852e132facd087b5669c31f3a6; data {'ZL3b-n.txt': 'bf5b6d4ac1e3a51b1847a9c388318d609020441ccd56984c901c32b09beccafc', 'split_manifest.assignment': '474d5a353bbdae26ace0af4d00da86029e010f98b1c5d3b8e78d03fa6b9a2423'}; permutations per part {'composite:all': 500, 'composite:currier_A': 500, 'composite:currier_B': 500, 'atomic:all': 500, 'atomic:currier_A': 500, 'atomic:currier_B': 500, 'latin': 300, 'italian': 300}

| screen | scope | view | test | statistic | null mean [95%] | excess | p | BH q=.10 | >= floor | status |
|---|---|---|---|---|---|---|---|---|---|---|
| S1 | all | composite | line_first_glyph | 0.0032 | -0.0062 [-0.0103, -0.0020] | 0.0094 | 0.002 | True | False | present, too small to act on |
| S1 | all | composite | para_first_glyph | 0.0535 | 0.0461 [0.0434, 0.0488] | 0.0074 | 0.002 | True | False | present, too small to act on |
| S1 | all | composite | line_index | 0.0425 | 0.0200 [0.0160, 0.0241] | 0.0225 | 0.002 | True | True | flagged |
| S1 | currier_A | composite | line_first_glyph | -0.0069 | -0.0043 [-0.0114, 0.0025] | -0.0026 | 0.756 | False | False | not significant |
| S1 | currier_A | composite | para_first_glyph | 0.0568 | 0.0518 [0.0469, 0.0568] | 0.0050 | 0.028 | True | False | present, too small to act on |
| S1 | currier_A | composite | line_index | 0.0329 | 0.0208 [0.0138, 0.0274] | 0.0121 | 0.002 | True | False | present, too small to act on |
| S1 | currier_B | composite | line_first_glyph | -0.0157 | -0.0313 [-0.0366, -0.0263] | 0.0156 | 0.002 | True | False | present, too small to act on |
| S1 | currier_B | composite | para_first_glyph | 0.0039 | -0.0034 [-0.0066, -0.0001] | 0.0073 | 0.002 | True | False | present, too small to act on |
| S1 | currier_B | composite | line_index | 0.0124 | -0.0154 [-0.0195, -0.0113] | 0.0278 | 0.002 | True | True | flagged |
| S5 | all | composite | first_minus_medial | 0.6912 | 0.0636 [-0.0118, 0.1466] | 0.6277 | 0.002 | True | True | flagged |
| S5 | all | composite | last_minus_medial | 0.8471 | 0.0602 [-0.0168, 0.1345] | 0.7869 | 0.002 | True | True | flagged |
| S5 | currier_A | composite | first_minus_medial | 0.4566 | -0.0088 [-0.1308, 0.1134] | 0.4654 | 0.002 | True | True | flagged |
| S5 | currier_A | composite | last_minus_medial | 0.5972 | -0.0073 [-0.1435, 0.1211] | 0.6045 | 0.002 | True | True | flagged |
| S5 | currier_B | composite | first_minus_medial | 0.8074 | -0.0064 [-0.0915, 0.0773] | 0.8139 | 0.002 | True | True | flagged |
| S5 | currier_B | composite | last_minus_medial | 0.9819 | -0.0082 [-0.1105, 0.0916] | 0.9901 | 0.002 | True | True | flagged |
| S6 | all | composite | offset_-1.mi | 6.2007 | 6.1076 [6.0579, 6.1608] | 0.0931 | 0.002 | True | True | flagged |
| S6 | all | composite | offset_-1.sim | 0.2196 | 0.2094 [0.2055, 0.2136] | 0.0102 | 0.002 | True | False | present, too small to act on |
| S6 | all | composite | offset_+0.mi | 6.3087 | 6.2192 [6.1708, 6.2694] | 0.0895 | 0.004 | True | True | flagged |
| S6 | all | composite | offset_+0.sim | 0.2245 | 0.2127 [0.2088, 0.2167] | 0.0117 | 0.002 | True | False | present, too small to act on |
| S6 | all | composite | offset_+1.mi | 6.1562 | 6.0762 [6.0283, 6.1341] | 0.0800 | 0.004 | True | True | flagged |
| S6 | all | composite | offset_+1.sim | 0.2203 | 0.2091 [0.2053, 0.2131] | 0.0112 | 0.002 | True | False | present, too small to act on |
| S6 | currier_A | composite | offset_-1.mi | 6.7181 | 6.5205 [6.4399, 6.6040] | 0.1976 | 0.002 | True | True | flagged |
| S6 | currier_A | composite | offset_-1.sim | 0.2119 | 0.2058 [0.1998, 0.2119] | 0.0060 | 0.028 | True | False | present, too small to act on |
| S6 | currier_A | composite | offset_+0.mi | 6.8318 | 6.6421 [6.5635, 6.7201] | 0.1896 | 0.002 | True | True | flagged |
| S6 | currier_A | composite | offset_+0.sim | 0.2195 | 0.2096 [0.2036, 0.2161] | 0.0099 | 0.002 | True | False | present, too small to act on |
| S6 | currier_A | composite | offset_+1.mi | 6.6936 | 6.4892 [6.4066, 6.5774] | 0.2044 | 0.002 | True | True | flagged |
| S6 | currier_A | composite | offset_+1.sim | 0.2179 | 0.2048 [0.1982, 0.2111] | 0.0131 | 0.002 | True | False | present, too small to act on |
| S6 | currier_B | composite | offset_-1.mi | 5.8618 | 5.7843 [5.7184, 5.8483] | 0.0775 | 0.006 | True | True | flagged |
| S6 | currier_B | composite | offset_-1.sim | 0.2242 | 0.2121 [0.2074, 0.2172] | 0.0120 | 0.002 | True | False | present, too small to act on |
| S6 | currier_B | composite | offset_+0.mi | 5.9509 | 5.8791 [5.8072, 5.9405] | 0.0718 | 0.004 | True | True | flagged |
| S6 | currier_B | composite | offset_+0.sim | 0.2279 | 0.2153 [0.2106, 0.2200] | 0.0126 | 0.002 | True | False | present, too small to act on |
| S6 | currier_B | composite | offset_+1.mi | 5.8068 | 5.7551 [5.6828, 5.8206] | 0.0516 | 0.064 | True | True | flagged |
| S6 | currier_B | composite | offset_+1.sim | 0.2221 | 0.2121 [0.2069, 0.2171] | 0.0100 | 0.002 | True | False | present, too small to act on |
| S1 | all | atomic | line_first_glyph | 0.0090 | 0.0010 [-0.0027, 0.0052] | 0.0080 | 0.002 | True | False | present, too small to act on |
| S1 | all | atomic | para_first_glyph | 0.0530 | 0.0459 [0.0437, 0.0482] | 0.0070 | 0.002 | True | False | present, too small to act on |
| S1 | all | atomic | line_index | 0.0415 | 0.0232 [0.0200, 0.0266] | 0.0183 | 0.002 | True | False | present, too small to act on |
| S1 | currier_A | atomic | line_first_glyph | -0.0031 | -0.0000 [-0.0070, 0.0072] | -0.0031 | 0.822 | False | False | not significant |
| S1 | currier_A | atomic | para_first_glyph | 0.0571 | 0.0529 [0.0491, 0.0570] | 0.0042 | 0.026 | True | False | present, too small to act on |
| S1 | currier_A | atomic | line_index | 0.0346 | 0.0236 [0.0171, 0.0292] | 0.0110 | 0.002 | True | False | present, too small to act on |
| S1 | currier_B | atomic | line_first_glyph | -0.0080 | -0.0215 [-0.0261, -0.0171] | 0.0135 | 0.002 | True | False | present, too small to act on |
| S1 | currier_B | atomic | para_first_glyph | 0.0084 | 0.0009 [-0.0019, 0.0038] | 0.0075 | 0.002 | True | False | present, too small to act on |
| S1 | currier_B | atomic | line_index | 0.0137 | -0.0084 [-0.0118, -0.0047] | 0.0221 | 0.002 | True | True | flagged |
| S5 | all | atomic | first_minus_medial | 0.5350 | 0.0258 [-0.0356, 0.0873] | 0.5092 | 0.002 | True | True | flagged |
| S5 | all | atomic | last_minus_medial | 0.8350 | 0.0225 [-0.0350, 0.0823] | 0.8125 | 0.002 | True | True | flagged |
| S5 | currier_A | atomic | first_minus_medial | 0.4093 | -0.0498 [-0.1469, 0.0624] | 0.4592 | 0.002 | True | True | flagged |
| S5 | currier_A | atomic | last_minus_medial | 0.5482 | -0.0524 [-0.1525, 0.0525] | 0.6006 | 0.002 | True | True | flagged |
| S5 | currier_B | atomic | first_minus_medial | 0.6101 | -0.0115 [-0.0799, 0.0597] | 0.6217 | 0.002 | True | True | flagged |
| S5 | currier_B | atomic | last_minus_medial | 1.0257 | -0.0134 [-0.0916, 0.0578] | 1.0391 | 0.002 | True | True | flagged |
| S6 | all | atomic | offset_-1.mi | 6.2007 | 6.1076 [6.0579, 6.1608] | 0.0931 | 0.002 | True | True | flagged |
| S6 | all | atomic | offset_-1.sim | 0.2329 | 0.2230 [0.2191, 0.2270] | 0.0099 | 0.002 | True | False | present, too small to act on |
| S6 | all | atomic | offset_+0.mi | 6.3087 | 6.2192 [6.1708, 6.2694] | 0.0895 | 0.004 | True | True | flagged |
| S6 | all | atomic | offset_+0.sim | 0.2373 | 0.2277 [0.2240, 0.2317] | 0.0096 | 0.002 | True | False | present, too small to act on |
| S6 | all | atomic | offset_+1.mi | 6.1562 | 6.0762 [6.0283, 6.1341] | 0.0800 | 0.004 | True | True | flagged |
| S6 | all | atomic | offset_+1.sim | 0.2339 | 0.2231 [0.2193, 0.2271] | 0.0108 | 0.002 | True | False | present, too small to act on |
| S6 | currier_A | atomic | offset_-1.mi | 6.7181 | 6.5205 [6.4399, 6.6040] | 0.1976 | 0.002 | True | True | flagged |
| S6 | currier_A | atomic | offset_-1.sim | 0.2322 | 0.2248 [0.2187, 0.2309] | 0.0075 | 0.014 | True | False | present, too small to act on |
| S6 | currier_A | atomic | offset_+0.mi | 6.8318 | 6.6421 [6.5635, 6.7201] | 0.1896 | 0.002 | True | True | flagged |
| S6 | currier_A | atomic | offset_+0.sim | 0.2387 | 0.2311 [0.2247, 0.2371] | 0.0076 | 0.006 | True | False | present, too small to act on |
| S6 | currier_A | atomic | offset_+1.mi | 6.6936 | 6.4892 [6.4066, 6.5774] | 0.2044 | 0.002 | True | True | flagged |
| S6 | currier_A | atomic | offset_+1.sim | 0.2374 | 0.2246 [0.2184, 0.2310] | 0.0128 | 0.002 | True | False | present, too small to act on |
| S6 | currier_B | atomic | offset_-1.mi | 5.8618 | 5.7843 [5.7184, 5.8483] | 0.0775 | 0.006 | True | True | flagged |
| S6 | currier_B | atomic | offset_-1.sim | 0.2336 | 0.2228 [0.2175, 0.2277] | 0.0108 | 0.002 | True | False | present, too small to act on |
| S6 | currier_B | atomic | offset_+0.mi | 5.9509 | 5.8791 [5.8072, 5.9405] | 0.0718 | 0.004 | True | True | flagged |
| S6 | currier_B | atomic | offset_+0.sim | 0.2371 | 0.2267 [0.2218, 0.2318] | 0.0104 | 0.002 | True | False | present, too small to act on |
| S6 | currier_B | atomic | offset_+1.mi | 5.8068 | 5.7551 [5.6828, 5.8206] | 0.0516 | 0.064 | True | True | flagged |
| S6 | currier_B | atomic | offset_+1.sim | 0.2325 | 0.2231 [0.2176, 0.2283] | 0.0094 | 0.002 | True | False | present, too small to act on |

## Plants and controls (scope all, glyph = character)

| screen | lang | text | test | statistic | null mean [95%] | excess | p | flagged |
|---|---|---|---|---|---|---|---|---|
| S1 | latin | two_key | line_first_glyph | 0.3891 | -0.0430 [-0.0499, -0.0357] | 0.4321 | 0.003 | True |
| S1 | latin | mono | line_first_glyph | -0.0350 | -0.0361 [-0.0392, -0.0336] | 0.0011 | 0.216 | False |
| S1 | latin | plain | line_first_glyph | -0.0350 | -0.0361 [-0.0392, -0.0336] | 0.0011 | 0.216 | False |
| S1 | italian | two_key | line_first_glyph | 0.4203 | -0.0457 [-0.0521, -0.0373] | 0.4660 | 0.003 | True |
| S1 | italian | mono | line_first_glyph | -0.0384 | -0.0390 [-0.0426, -0.0360] | 0.0006 | 0.412 | False |
| S1 | italian | plain | line_first_glyph | -0.0384 | -0.0390 [-0.0426, -0.0360] | 0.0006 | 0.412 | False |
| S5 | latin | positional | first_minus_medial | 2.3163 | 0.0617 [-0.0018, 0.1228] | 2.2546 | 0.003 | True |
| S5 | latin | positional | last_minus_medial | -0.0338 | 0.0590 [-0.0051, 0.1122] | -0.0929 | 0.791 | False |
| S5 | latin | mono | first_minus_medial | -0.0107 | -0.0045 [-0.0465, 0.0401] | -0.0062 | 0.618 | False |
| S5 | latin | mono | last_minus_medial | -0.0337 | -0.0049 [-0.0500, 0.0424] | -0.0288 | 0.163 | False |
| S5 | latin | plain | first_minus_medial | -0.0107 | -0.0045 [-0.0465, 0.0401] | -0.0062 | 0.618 | False |
| S5 | latin | plain | last_minus_medial | -0.0337 | -0.0049 [-0.0500, 0.0424] | -0.0288 | 0.163 | False |
| S5 | italian | positional | first_minus_medial | 2.3202 | 0.0871 [0.0242, 0.1479] | 2.2330 | 0.003 | True |
| S5 | italian | positional | last_minus_medial | 0.0548 | 0.0828 [0.0137, 0.1469] | -0.0280 | 0.781 | False |
| S5 | italian | mono | first_minus_medial | 0.0345 | 0.0233 [-0.0216, 0.0651] | 0.0112 | 0.346 | False |
| S5 | italian | mono | last_minus_medial | 0.0545 | 0.0222 [-0.0266, 0.0712] | 0.0323 | 0.100 | False |
| S5 | italian | plain | first_minus_medial | 0.0345 | 0.0233 [-0.0216, 0.0651] | 0.0112 | 0.346 | False |
| S5 | italian | plain | last_minus_medial | 0.0545 | 0.0222 [-0.0266, 0.0712] | 0.0323 | 0.100 | False |
| S6 | latin | mono | offset_-1.mi | 8.6235 | 8.4143 [8.3640, 8.4671] | 0.2091 | 0.003 | True |
| S6 | latin | mono | offset_-1.sim | 0.1410 | 0.1403 [0.1378, 0.1429] | 0.0006 | 0.319 | False |
| S6 | latin | mono | offset_+0.mi | 8.5951 | 8.3893 [8.3409, 8.4347] | 0.2058 | 0.003 | True |
| S6 | latin | mono | offset_+0.sim | 0.1414 | 0.1399 [0.1376, 0.1423] | 0.0014 | 0.106 | False |
| S6 | latin | mono | offset_+1.mi | 8.6122 | 8.4006 [8.3522, 8.4475] | 0.2116 | 0.003 | True |
| S6 | latin | mono | offset_+1.sim | 0.1407 | 0.1400 [0.1376, 0.1424] | 0.0008 | 0.266 | False |
| S6 | latin | plain | offset_-1.mi | 8.6235 | 8.4143 [8.3640, 8.4671] | 0.2091 | 0.003 | True |
| S6 | latin | plain | offset_-1.sim | 0.1410 | 0.1403 [0.1378, 0.1429] | 0.0006 | 0.319 | False |
| S6 | latin | plain | offset_+0.mi | 8.5951 | 8.3893 [8.3409, 8.4347] | 0.2058 | 0.003 | True |
| S6 | latin | plain | offset_+0.sim | 0.1414 | 0.1399 [0.1376, 0.1423] | 0.0014 | 0.106 | False |
| S6 | latin | plain | offset_+1.mi | 8.6122 | 8.4006 [8.3522, 8.4475] | 0.2116 | 0.003 | True |
| S6 | latin | plain | offset_+1.sim | 0.1407 | 0.1400 [0.1376, 0.1424] | 0.0008 | 0.266 | False |
| S6 | italian | mono | offset_-1.mi | 5.0721 | 5.0227 [4.9787, 5.0662] | 0.0494 | 0.020 | False |
| S6 | italian | mono | offset_-1.sim | 0.1373 | 0.1388 [0.1359, 0.1419] | -0.0016 | 0.831 | False |
| S6 | italian | mono | offset_+0.mi | 5.0224 | 4.9683 [4.9285, 5.0102] | 0.0541 | 0.013 | True |
| S6 | italian | mono | offset_+0.sim | 0.1395 | 0.1388 [0.1357, 0.1420] | 0.0007 | 0.306 | False |
| S6 | italian | mono | offset_+1.mi | 5.0655 | 5.0073 [4.9604, 5.0531] | 0.0582 | 0.010 | True |
| S6 | italian | mono | offset_+1.sim | 0.1397 | 0.1386 [0.1353, 0.1416] | 0.0011 | 0.266 | False |
| S6 | italian | plain | offset_-1.mi | 5.0721 | 5.0227 [4.9787, 5.0662] | 0.0494 | 0.020 | False |
| S6 | italian | plain | offset_-1.sim | 0.1373 | 0.1388 [0.1359, 0.1419] | -0.0016 | 0.831 | False |
| S6 | italian | plain | offset_+0.mi | 5.0224 | 4.9683 [4.9285, 5.0102] | 0.0541 | 0.013 | True |
| S6 | italian | plain | offset_+0.sim | 0.1395 | 0.1388 [0.1357, 0.1420] | 0.0007 | 0.306 | False |
| S6 | italian | plain | offset_+1.mi | 5.0655 | 5.0073 [4.9604, 5.0531] | 0.0582 | 0.010 | True |
| S6 | italian | plain | offset_+1.sim | 0.1397 | 0.1386 [0.1353, 0.1416] | 0.0011 | 0.266 | False |

## Verdicts (decision rule of prereg/A2.yaml; composite view, scope all)

- S1: **PASS** (plant detected in both languages: True; mono control flagged: False; manuscript flagged: True)
- S5: **PASS** (plant detected in both languages: True; mono control flagged: False; manuscript flagged: True)
- S6: **CONTROL FAILED (unplanted mono flagged)** (plant detected in both languages: None; mono control flagged: True; manuscript flagged: True)

Notes: permutations 500 (manuscript) / 300 (plants), not 1000 (runtime). S1 passes only via line_index (excess 0.0225,
floor 0.02); first-glyph key variant present, too small (0.0094). S6 MI arm flagged in unplanted plain/mono Latin and
Italian, so it is not specific to vertical dependence; S6 similarity excess 0.010-0.012 is below the 0.02 floor.
