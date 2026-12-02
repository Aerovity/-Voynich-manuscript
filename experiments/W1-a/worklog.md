# W1-a worklog: IVTFF 2.0 parser and configurable tokeniser

Date: 2026-12-02. Git HEAD at the time of the run: 02cd5996157186b58eb40e83f9e1fe60e9a40bc3. No git commands run except
`git rev-parse HEAD`. Seed 408 (recorded; nothing here is random). Modal cost: $0. Compute: all local, each run under 10 s.

## Inputs (sha256, already recorded in data/MANIFEST.json by W1-b; licence CC0 per voynich.nu)
- ZL3b-n.txt  bf5b6d4ac1e3a51b1847a9c388318d609020441ccd56984c901c32b09beccafc
- IT2a-n.txt  7f27a8b0feed8f6de0a99900df6bf912dd1d295c38e5f830bac8b41c3f536fb5
- RF1b-e.txt  e7d3238e35743e06c63367a933909ec37b1e2de7ada3a1b449447eafa1918782
- voyn_101.txt f278a451... (not IVTFF, not parsed)
- IVTFF_format.pdf 7ac9c4a8... (format 2.0.1, document issue 2.0.2, 08/07/2025)

## Steps
1. Read CLAUDE.md and docs/INTERFACES.md.
2. The Read tool could not render the PDF (no pdftoppm). Extracted the text instead with
   `pdftotext -layout` (mingw64) into the session scratchpad. Table 9 was garbled in layout
   mode, so I re-extracted pages 22-23 without `-layout`. Read sections 1-8 and Annex 1.
3. Surveyed the raw files with grep/sed: first characters (only `#` and `<`), in-line constructs, the
   shapes of locus ids, locator × type, page variables, character inventory, 3-way and empty
   alternatives, `'` outside braces. None of the files has continuation lines or transcriber
   IDs, so I tested those features on hand-made input only.
4. Wrote `src/voynich/ivtff/parser.py` (a lossless lexer into Element objects, page and locus
   structures, warnings list, `strict` mode, alternative ids `<AA001;Z>`, text tags with
   effective variables per locus) and `src/voynich/ivtff/tokenise.py` (`TokeniseConfig`,
   `to_pages`, `TokeniseStats`). Updated `src/voynich/ivtff/__init__.py` with re-exports.
5. Parsed all three IVTFF files: **0 warnings, 0 UNKNOWN elements, 0 round-trip mismatches**.
   voyn_101.txt raises IvtffError, as intended.
6. Checked bifolios: `Q-B` gives 52 groups. Each group holds exactly the folios of one sheet
   (e.g. A-1 = f1,f8). B-4 = f13 alone (f12 missing) and L-1 = f73 alone (f74 missing), the 2
   incomplete bifolios the spec mentions. N-1 = the whole of quire 14 (the Rosettes sheet).
7. Tests: `tests/test_ivtff_parser.py`, `tests/test_ivtff_tokenise.py` (29 tests).
   `uv run pytest -q` gives 99 passed overall.
8. `uv run python experiments/W1-a/make_reports.py` wrote summary.json,
   charset_report.json and option_sweep.json. Then I wrote tokenisation_options.md by hand from
   option_sweep.json.

## Decisions
- `Locus.raw` = the full untouched source line(s), including the locus identifier. This
  matches the scaffold test. Continuation lines are joined with "\n".
- Separators between tokens: if one is dropped (empty or tainted token), the one *after* the
  dropped token goes with it. Leading and trailing separators are removed. ZL3b has 0 empty
  tokens under the default.
- With `breaks="line_break"`, loci get the ids `<id>#1`, `<id>#2`, …
- `$H=@` is kept verbatim as `Page.hand`. Effective per-locus values are in `IvtffLocus.tags`.
- Missing `$L` gives `Page.currier = None` (30 pages in ZL3b). Missing `$Q`/`$B` would give `"?"` in the
  bifolio id (does not happen).
- Blank lines are counted (`IvtffFile.blank_lines`) without a warning (there are none in the files).

## Corrections to the scout
- $Q/$P/$I = 227, not 228. The scout counted the commented-out `# <f101r2> {$I=P $Q=S $P=F}`. All other
  counts confirmed: $B 227, $H 227, $F 226 (missing on fRos), $L 197, $C 160, $X 24.

## Not done / out of scope
- Not wired into src/voynich/data.py. No split built (later task).
