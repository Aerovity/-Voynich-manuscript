# P-hard: do A5 and A4b keep power on Naibbe-type plants as hard as the manuscript?

Planted ciphers only (no manuscript page was loaded). 13 plants on the skeleton of plant_naibbe_latin.pages.json,
seed 408. Plant builder: build.py; plant list (frozen before any run): plantlist.py; drivers: run.py (A5 and A4b
pipelines imported unchanged; classes.py / robust.py hash-checked), table.py. One JSON per run in runs/a5,
runs/a4b, runs/build; collected.json. Modal cost 0.21 USD (5 jobs, 184 inputs).

Knobs: t12/t24 = 12/24 tables per role (skewed deck); flat = uniform deck; n01/n02/n05 = 1/2/5% copying noise;
tail = 25% of unigrams from a 200-string-per-letter rare pool; m1 = 48 tables, Zipf deck s=1.8; m2 = 48 tables,
Zipf s=2.0 + 5% noise (m1/m2 are the manuscript-matched settings). Round trip with the true key before noise = 1.0
and EVA re-parse identical for every plant, 0 fallbacks.

Rules: A5 passes if D_cls < -0.70 (fold 0 and 1). A4b passes if the upper 95% bound of D < -0.15 AND
nativeness <= 1.15 (both folds). acc = held-out letter accuracy of the chosen run (best training objective of seeds 408/409),
scored against the intended plaintext (noisy tokens included).

Manuscript targets: hapax_15k 0.716, types_15k 4293. A matched plant has hapax within 0.03 and types within 10%:
latin_m1 (0.704, 4521, +5.3%), latin_m2 (0.706, 4422), italian_m1 (0.694, 4451), italian_m2 (0.702, 4302).

| plant | hapax15k | types15k | dist | worst 3 z | A5 D_cls f0/f1 (K) | purity f0/f1 | A5 pass | A4b D [95% CI] f0 ; f1 | nativeness f0/f1 | acc f0/f1 | A4b pass |
|---|---|---|---|---|---|---|---|---|---|---|---|
| latin_t12 | 0.731 | 5869 | 9.8 | len_mean +21.4, types_15k +13.7, edge_coupling -11.7 | -1.21 (15) / -1.17 (15) | 0.85 / 0.86 | P/P | -0.50 [-0.56, -0.44] ; -0.45 [-0.51, -0.40] | 1.16 / 1.18 | 0.92 / 0.92 | F/F |
| latin_t24 | 0.832 | 7144 | 16.8 | len_mean +33.2, types_15k +24.7, hapax_15k +23.9 | -1.10 (15) / -0.99 (15) | 0.68 / 0.50 | P/P | -0.11 [-0.19, -0.05] ; -0.01 [-0.07, 0.04] | 1.28 / 1.30 | 0.78 / 0.74 | F/F |
| latin_flat | 0.495 | 3968 | 14.7 | hapax_15k -45.5, edge_coupling -11.6, repeat3 -7.9 | -0.86 (20) / -0.93 (20) | 0.96 / 0.98 | P/P | -0.42 [-0.48, -0.35] ; -0.40 [-0.46, -0.35] | 1.12 / 1.12 | 0.97 / 0.98 | P/P |
| latin_n01 | 0.539 | 3910 | 12.0 | hapax_15k -36.5, edge_coupling -11.5, len_sd -7.3 | -0.85 (20) / -0.87 (20) | 0.93 / 0.96 | P/P | -0.37 [-0.43, -0.31] ; -0.35 [-0.42, -0.30] | 1.14 / 1.14 | 0.94 / 0.95 | P/P |
| latin_n02 | 0.553 | 3999 | 11.2 | hapax_15k -33.7, edge_coupling -11.5, len_sd -7.2 | -0.83 (20) / -0.81 (20) | 0.92 / 0.95 | P/P | -0.31 [-0.38, -0.24] ; -0.27 [-0.33, -0.21] | 1.16 / 1.16 | 0.94 / 0.94 | F/F |
| latin_n05 | 0.587 | 4297 | 9.4 | hapax_15k -26.6, edge_coupling -11.6, len_sd -6.9 | -0.81 (15) / -0.80 (20) | 0.88 / 0.93 | P/P | -0.30 [-0.37, -0.22] ; -0.22 [-0.31, -0.15] | 1.17 / 1.18 | 0.93 / 0.93 | F/F |
| latin_tail | 0.582 | 5109 | 11.1 | hapax_15k -27.7, len_mean +13.9, edge_coupling -11.6 | -0.68 (15) / -0.70 (20) | 0.73 / 0.88 | F/F | 0.09 [0.03, 0.14] ; 0.17 [0.09, 0.24] | 1.24 / 1.25 | 0.87 / 0.86 | F/F |
| latin_m1 | 0.704 | 4521 | 5.9 | len_mean +12.1, edge_coupling -11.6, len_sd +7.1 | -0.43 (15) / -0.45 (15) | 0.60 / 0.69 | F/F | 0.39 [0.31, 0.47] ; 0.44 [0.39, 0.50] | 1.29 / 1.30 | 0.77 / 0.74 | F/F |
| latin_m2 | 0.706 | 4422 | 5.0 | edge_coupling -11.6, len_mean +9.6, repeat3 -4.8 | -0.33 (15) / -0.40 (15) | 0.62 / 0.57 | F/F | 0.61 [0.53, 0.67] ; 0.49 [0.43, 0.54] | 1.31 / 1.30 | 0.50 / 0.72 | F/F |
| italian_t12 | 0.714 | 5907 | 9.7 | len_mean +20.1, types_15k +14.0, len_sd +12.1 | -1.38 (20) / -1.39 (20) | 0.93 / 0.95 | P/P | -0.61 [-0.69, -0.51] ; -0.65 [-0.71, -0.59] | 1.16 / 1.16 | 0.94 / 0.94 | F/F |
| italian_n05 | 0.551 | 4076 | 11.2 | hapax_15k -34.1, edge_coupling -11.6, repeat3 -6.2 | -0.90 (20) / -0.90 (20) | 0.95 / 0.96 | P/P | -0.28 [-0.35, -0.20] ; -0.27 [-0.35, -0.20] | 1.18 / 1.18 | 0.94 / 0.93 | F/F |
| italian_m1 | 0.694 | 4451 | 6.0 | edge_coupling -11.6, len_mean +10.8, len_sd +9.1 | -0.50 (15) / -0.51 (20) | 0.82 / 0.83 | F/F | 0.45 [0.39, 0.51] ; 0.34 [0.27, 0.41] | 1.33 / 1.32 | 0.80 / 0.81 | F/F |
| italian_m2 | 0.702 | 4302 | 4.9 | edge_coupling -11.5, len_mean +7.7, len_sd +6.0 | -0.41 (15) / -0.37 (15) | 0.70 / 0.67 | F/F | 0.47 [0.39, 0.56] ; 0.62 [0.54, 0.71] | 1.34 / 1.36 | 0.77 / 0.77 | F/F |

Reference rows (same pipelines, existing files): base Naibbe Latin A5 D_cls -0.94/-0.92 (purity 0.96/0.94),
Italian -1.05/-1.02; A4b base Latin D -0.48 [-0.55,-0.39] / -0.42 [-0.47,-0.37], nativeness 1.09/1.10, acc 0.96/0.93;
Italian D -0.59 / -0.52, nativeness 1.08/1.10, acc 0.97/0.97. Base distance 12.8 (Latin).
**Manuscript:** A5 D_cls -0.29 to -0.11 (A5 nulls -0.40 to -0.08); A4b best D +0.18.

## Where each rule stops
- A5 (D_cls < -0.70): passes every single-knob plant except the rare tail (-0.68/-0.70, just at the line).
  More tables do not hurt it (t12 -1.2, t24 -1.0). Noise erodes it slowly (-0.92 base -> -0.81 at 5%).
  It fails on all four manuscript-matched plants: D_cls -0.33 to -0.51, purity 0.57 to 0.83. Those values fall
  inside or just below the A5 null range (-0.40 to -0.08) and are not far from the manuscript (-0.29 to -0.11).
- A4b: the nativeness <= 1.15 part fails first: at 2% noise (1.16) and at 12 tables (1.16-1.18), although D stays
  clearly negative and letter accuracy is still 0.92-0.94. The D part fails at 24 tables (D -0.11/-0.01,
  acc 0.74-0.78) and on the tail plant (D +0.09/+0.17, acc 0.86). On the matched plants D is +0.34 to +0.62
  (above the manuscript's +0.18), nativeness 1.29-1.36, but held-out letter accuracy is still 0.50-0.81.

## Answer
No. At the manuscript's hapax share and type count, a Naibbe-type cipher would not have been detected by A5 and
not have been read by A4b as their rules are set: all four matched plants (Latin and Italian, with and without
5% noise) fail both rules on both folds, and their statistics sit near the manuscript's own values (A5 D_cls
-0.33 to -0.51 vs manuscript -0.29 to -0.11; A4b D +0.34 to +0.62 vs +0.18). So the "killed" verdicts of A4b and
A5 do not extend to Naibbe-type ciphers at manuscript-level difficulty; they cover only the easier regime
(hapax about 0.50-0.59 at 15k tokens). A4b's solver still recovers 50-81% of held-out letters on matched plants,
so the solver keeps some power that the D/nativeness rule cannot see; a rule based on D alone would also fail.
Limits: one plaintext stretch and one encryption seed per plant, two folds; no seed-to-seed spread of D_cls was
measured here; the hard plants were reached with one specific generator (48 tables, Zipf deck), other ways of
reaching the same hapax/types (for example a larger rare-word pool) were not tested; fingerprint distance of
the matched plants is still 4.9-6.0 (edge_coupling -11.6, len_mean +8 to +12 not matched).
