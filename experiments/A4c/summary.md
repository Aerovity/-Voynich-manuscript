# A4c (prereg/A4c.yaml) summary

Prereg followed: pinned hashes checked before each batch; fresh controls run and power.json written before the manuscript batch; no confirmation step run; no decoded text printed or inspected (only K and companion numbers).

## Power gate (power.json): condition HOLDS
Fresh plants (true model, keep): german_m1_s410 K=0.721, italian_m1_s410 K=0.831, latin_m1_s410 K=0.808 (3/3 > 0.575).
Wrong language: max K 0.300 (0/6 pass). Fresh nulls: 130 pairs, max K 0.286, 0 pass, 0 undefined.

## Manuscript fit pages (26 cells, table.jsonl)
All 26 K defined (shared units 234-320); max K 0.225; none > 0.575.
Reported only: split-half kappa per fold range -0.15..+0.46; seed-pair kappa -0.08..+0.30.

| model | cell | K | shared | within reach |
|---|---|---|---|---|
| occitan_nv | keep | +0.225 | 320 | no |
| occitan | drop | +0.211 | 234 | no |
| old_french_nv | keep | +0.207 | 320 | no |
| old_french | keep | +0.173 | 320 | yes |
| latin | drop | +0.168 | 234 | yes |
| hebrew | drop | +0.160 | 234 | no |
| greek | keep | +0.159 | 320 | yes |
| german | keep | +0.158 | 320 | yes |
| occitan | keep | +0.150 | 320 | no |
| arabic | keep | +0.145 | 320 | no |
| latin | keep | +0.137 | 320 | yes |
| italian | drop | +0.130 | 234 | yes |
| old_french_nv | drop | +0.104 | 234 | no |
| italian | keep | +0.103 | 320 | yes |
| latin_nv | drop | +0.101 | 234 | no |
| italian_nv | drop | +0.073 | 234 | yes |
| italian_nv | keep | +0.066 | 320 | yes |
| latin_nv | keep | +0.066 | 320 | no |
| greek | drop | +0.051 | 234 | yes |
| arabic | drop | +0.046 | 234 | no |
| occitan_nv | drop | +0.034 | 234 | no |
| german_nv | keep | -0.037 | 320 | no |
| hebrew | keep | -0.043 | 320 | no |
| german_nv | drop | -0.048 | 234 | no |
| old_french | drop | -0.067 | 234 | yes |
| german | drop | -0.074 | 234 | yes |

## Verdict: killed
Limited to the languages within reach (latin, italian, german, greek, old_french, vowel-less italian), the whole fit text as one system (not Currier A/B alone), and two-part ciphers no harder than the matched plants. Other cells were run and reported, not judged.

Cost: batch 1 A4c-controls-102522 1.40 USD (upper 1.57); batch 2 A4c-ms-104531 0.27 USD (upper 0.47); total 1.67 USD.
