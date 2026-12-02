# A2-line worklog

Task: screens S1_line_key, S5_line_edges, S6_vertical of prereg/A2.yaml (commit d76f551), fit split only.
Seed 408. Data access only via voynich.data.load_pages("fit"), filter_pages, voynich.glyphs.to_glyphs.

## Line / paragraph rule (decided before any statistic was computed)
- Paragraph loci = locus_type starting with "P" (P0, P1, Pb, Pc, Pr, Pt).
- Unit flags in fit do NOT mark paragraph starts ("@" = first on page, "+" below, "=" same line, "*" left margin).
  Paragraph membership therefore uses the IVTFF paragraph markers kept in Locus.raw: a new paragraph starts at the
  first paragraph locus of a page, at a locus whose raw text contains "<%>", and after a locus whose raw text
  contains "<$>" (388 "<%>" and 388 "<$>" in fit paragraph loci).
- A "=" locus (same physical line, separated by white space; 37 in fit) is merged into the preceding line.
- Tokens with zero glyphs and lines with zero tokens are dropped.

## Fixed conventions (not tuned; documented in src/voynich/screens/line.py docstring)
- S1: page model add-0.5, class model Dirichlet prior weight 50 glyphs centred on the LOO page model. Class pooling
  (<20 lines -> other) uses counts on scope "all" of the same view, reused for A/B. Line-index labels: 1, 2, 3+, last
  (a one-line paragraph is "1"). One-sided p; effect = observed - null mean.
- S5: order 3 = three preceding glyphs, add-k 0.1, end symbol scored, bpg = bits / glyphs; lines with >= 3 tokens;
  model trained on medial tokens of other bifolios and held fixed under label permutation. Two-sided p.
- S6: offsets -1, 0, +1; similarity 1 - lev/max len over glyphs; null partner excludes the lower line itself and
  its two neighbours; pairs without any candidate are dropped. One-sided p.
- BH q = 0.10 within each screen and view across scopes x tests; plants BH within each screen across plant tests.
- Plant/control texts: first N words of data/corpora/<lang>/norm.txt (N = fit token count), cut to fit line token
  counts; mono key rng(408); two-key plant: per-line key i.i.d. Bernoulli(0.5), indicator token "!" or "?" prepended;
  positional plant: inner mono, 6 line-initial variants, 0 final variants. Glyph = character for plant texts.

## Log
- pytest tests/test_screens_line.py: 6 passed.
- Smoke run 10 perms: all ran; crash in decide() (plant S1 block shape) -> fixed.
- Timing: S1 0.02-0.04 s/perm, S5 0.01 s/perm, S6 0.2-0.86 s/perm (edit distance per permutation) -> too slow for 1000.
  Rewrote S6 to precompute similarity for all same-page line pairs once (exact, same statistic); edit distance
  computed once per distinct type pair, bucketed by length; MI fast path with bincount. S1 class sums via reduceat.
- Re-profile (composite, all): S1 ~0.10 s/perm/variant, S5 0.016, S6 0.12; fixed ~12 s. 1000 permutations x 3 S1
  variants would exceed the 5-minute local limit per run (CLAUDE.md rule 7).
- DEVIATION: split into 8 runs (view:scope x6, latin, italian), each < 5 min, 4 in parallel with single-threaded
  numpy; permutations reduced to 500 (manuscript parts, min p 0.002) and 300 (plant parts, min p 0.0033) instead of
  the pre-registered 1000. Command:
  `uv run python experiments/A2-line/run.py <part> <n_perm>` then `run.py merge`, then `make_summary.py`.
  Per-part logs: log_<part>.txt; per-part outputs part_<part>.json; merged result.json.
- All 8 parts ran (exit 0). Runtimes: composite:all 305 s (slightly over the 5-min limit), atomic:all 284 s, others 68-197 s.
- Merged result.json; git HEAD at run time 6577b25 (prereg commit d76f551).
- Finding: S6 token MI excess (~0.2 bits) is also present in plain/mono Latin and Italian (unplanted controls flagged),
  so the MI arm is confounded by local vocabulary repetition between adjacent lines; verdict rule amended after seeing
  this (logged here): a screen whose unplanted mono control is flagged is reported "CONTROL FAILED", not PASS.
  S6 similarity arm: significant but excess 0.010-0.012 < 0.02 floor.
- S1 passes only through the line_index variant (excess 0.0225 vs floor 0.02); the first-glyph key variant is
  significant but 0.009 < floor. The plant tests only the first-glyph variant; no plain-language control was run
  for line_index.
- mono and plain results are identical (bijective substitution leaves these statistics unchanged), as expected.
