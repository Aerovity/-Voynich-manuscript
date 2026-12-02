# A2-order worklog (screens S3 lag structure, S4 space reliability)

Prereg: prereg/A2.yaml (commit d76f551). git HEAD at run time: d76f551eed8d2647b5fd14a01e19e52a692663ab. Seed 408.
Data: load_pages("fit") only (111 pages, 2136 paragraph loci, 17532 tokens; seps: "." 13718, "," 1263, "-" 415).

## Implementation decisions (made before looking at any manuscript S3/S4 number)
- Paragraph loci = locus_type starting with "P". Empty-glyph tokens dropped. Line = locus. "-" (drawing break)
  keeps the line stream contiguous for S3.
- MI = plug-in, bits, pairs within a line only; null = 1000 within-line shuffles (argsort of line_id + U(0,1)),
  lag pair positions are shuffle invariant. Excess = MI - mean null MI. Token MI computed once per scope
  (glyph view does not change token identity), reported under the composite view.
- Non-monotone flag: for d >= 2, D(d) = excess(d) - excess(d-1); p = (1 + #null D >= obs D)/(n+1), null D from
  the shuffled profiles centred on the null mean.
- Comb: residual r(d) = excess(d) - PAVA non-increasing fit (so plain monotone decay is not a comb);
  C(p) = max over residues of mean r on that class - mean r, p = 2..12; standardised by null mean/sd;
  max-over-p statistic null gives one adjusted p per period.
- BH q = 0.10 over all S3 tests of one scope/view: glyph non-monotone (39) + glyph comb (11) + token
  non-monotone (19) + token comb (11) = 80 tests (composite); atomic = 50 (no token tests).
- Effect floor: non-monotone flag -> excess at the flagged lag; comb -> mean excess over the elevated residue
  class at lags >= 2. Floors 0.01 bits glyph, 0.05 bits token.
- Screen "PASS" on manuscript = scope all, composite, at least one BH flag above floor, AND every plant type
  (columnar, interleave) flagged, AND plain mono not flagged above floor. Plant missed -> NO POWER.
- S4: across-space pairs counted for "." and "," only; "-" drawing breaks excluded. Log-odds = log odds ratio
  (ln, +0.5) of the pair's share among within-token bigrams vs its share among across-space bigrams; 0 = same
  relative frequency. Classes need >= 50 across-space occurrences (per sep table: >= 50 of that sep).
  Glyph "?" (unreadable) kept as an opaque glyph. Bifolio bootstrap 200, seed 408: per-class 95% CI, Spearman of
  ranks, Jaccard of option class sets (percentile rule re-applied in each bootstrap).
- Plants: latin and italian norm.txt words from the start of the file cut to the fit paragraph token counts per
  line; mono (default 26 -> 30 glyph inventory), transpose_columnar n_cols 5 and 7; interleave = latin (ceil n/2)
  + italian (floor n/2) tokens, separate mono keys, alternated token by token; glyph variant alternates glyphs
  then re-cuts to the token-interleave token lengths. Plant rng seed 408.

## Commands
- `uv run pytest -q tests/test_screens_order.py` -> 8 passed.
- smoke (20 perms): manuscript 11 s, plants 32 s. Glyph MI loop moved to a numba kernel (20 ms/perm), checked equal
  to the numpy path in tests.
- Full runs launched in parallel (3 processes, 1 core each, numba single-threaded): `run.py --part manuscript`,
  `--part plants --only mono_latin,mono_italian,interleave_token,interleave_glyph --tag _1`,
  `--part plants --only columnar5_latin,columnar7_latin,columnar5_italian,columnar7_italian --tag _2`.
  DEVIATION from the 5-minute local rule: under contention each run took ~6-12 min (all composite alone 178 s).
  Light CPU (<= 4 cores total), no Modal; noted for the PI.
- `run.py --part s4` 36 s. all/composite: 50 classes, 14981 spaces ("." 13718, "," 1263); rank Spearman vs
  bifolio bootstrap 0.987 [0.973, 0.995]. Options p90/p75/p50 remove 337 (2.2%) / 1442 (9.6%) / 4531 (30.2%).
  Only 4 classes have positive log-odds (left glyph o; right k, l, r, d). Few classes reach 50 "," occurrences, so
  the "," column of the table is mostly empty (by construction of the >= 50 rule).
- Run times (1000 perms, 3 parallel processes): manuscript 6 scope/views 112-190 s each (~15 min total),
  plants 90-196 s each. All result_*.json carry seed, git commit, data_hashes. `run.py --part merge` ->
  result.json, summary.md, space_classes.csv. (The first background wrapper reported exit 1 only because of a
  `tail -3` syntax error after `wait`; all runs wrote their outputs.)

## Results
- Plants: interleave_token and interleave_glyph flagged far above floor (token non-monotone @2 excess 0.28 bits;
  glyph non-monotone @2 excess 0.49 bits). mono_latin, mono_italian: 0 flags. Columnar: 3 of 4 BH-flagged
  (c5 latin glyph nonmonotone@29, c7 latin comb p=8, c5 italian nonmonotone@8/10, comb 12) but every flagged
  excess <= 0.007 bits < 0.01 floor; c7 italian no flag. => columnar plant MISSED at the floor => S3 NO POWER.
  No tuning done.
- Manuscript all/composite: glyph stream no BH flags (excess 1.27, 0.50, 0.20, 0.10, 0.05 bits at d=1..5,
  monotone; all/atomic and A/B also no glyph flags). Token stream: excess NEGATIVE at d=1..5 (-0.18, -0.21,
  -0.14, -0.09, -0.06) rising to +0.09..+0.38 at d=7..11 (pairs 4317..535); BH flags non-monotone @3,4,6,7,9 and
  comb p=11,12 (above floor: @7, @9, comb 11, 12). Same pattern in currier_B; none in currier_A. The profile
  is a smooth rise with lag (pairs at long lags come only from long lines; consistent with line-edge/positional
  dependence), not a lag-2 interleave signature. Not used for a decision (NO POWER).
- By-product (descriptive): token lag-1 excess / token entropy with within-line null: manuscript -1.74%
  (A -1.97%, B -1.87%), mono latin 0.99%, mono italian 4.97%. Published contrast 0.8% vs 2-10% uses a different
  null (whole-text shuffle); variant with a global shuffle logged in result_variant_globalshuffle.json.
- Variant (descriptive, the only variant tried): global token shuffle null, 100 shuffles, seed 408, lag 1,
  all/composite: excess -0.178 bits, share -1.76% (same as within-line null). So the gap to the published 0.8% is
  NOT the null convention; remaining suspects (not tested): estimator (plug-in vs bias-corrected / conditional
  entropy on larger text), tokenisation ("," as separator, paragraph-only, fit-only 17.5k tokens). Unresolved.
