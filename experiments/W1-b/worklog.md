# W1-b worklog — data manifest, sources, vendor repos, reference notes

Date: 2026-12-02 (UTC). No seeds used (no stochastic work). No Modal, $0. No third-party code executed.

## Part 1 — manifest and fetcher
- Verified PI files in data/raw with sha256sum: all five match the PI hashes (ZL3b-n bf5b6d4a, IT2a-n 7f27a8b0,
  RF1b-e e7d3238e, voyn_101 f278a451, IVTFF_format.pdf 7ac9c4a8). Not modified.
- Fetched https://www.voynich.nu/transcr.html and extra/legacy.html (into scratchpad), extracted links.
- Downloaded with curl (UA "Mozilla/5.0 (research-client)"), 0 failures:
  - data/raw/other/: CD2a-n, FG2a-n, GC2a-n, VT0e-n, RF1b-er, beta/LSI_ivtff_0d, plus sta/RF1b.txt,
    sta/STA1-families.pdf, sta/STA1_def.pdf (also linked from transcr.html) — 9 files.
  - data/raw/legacy/: 17 files from data/previous/ (C-D_0d, CD_1a, FG_1e, GC_0c, GC_1b, IT_0b, IT_1a,
    IVTFF_format_1_7.pdf, IVTT_manual_1_3.pdf, RF1a-n, TT_v0a, ZL3a-n, ZL_1b, ZL_1c, ZL_1r, ZL_2b, ivtt_1_3.c).
    ivtt_1_3.c is C source: stored as data, never compiled.
  - Not fetched: hist/rand/*, hist/reeds/FSG.txt (historical, not in task list); directory listing link.
- Totals in data/MANIFEST.json: 31 files, 14,634,028 bytes (26 new files, 12,098,079 bytes).
- Licence: page footers "Copyright René Zandbergen, 2025"; roadmap.html#cop says material may be freely used with
  acknowledgement, and transliterations are made available "in accordance with the Creative Commons CC0 licence".
  Recorded verbatim per entry; documents (PDFs) and ivtt C source get the general-use statement only.
- scripts/fetch_data.py: stdlib only; skips matching files, downloads missing to `.part`, installs only on hash
  match, never overwrites, exit 1 on any mismatch. Tested: `--verify` -> 31 ok; removed legacy/RF1a-n.txt ->
  re-fetched identical; appended 2 bytes -> FAIL exit 1 "file left untouched"; restored.
  fetched_at = file mtime in UTC.

## Part 2 — vendor
- git clone --depth 1 (hooksPath=/dev/null, no submodules) of 4 MIT repos + 2 compare-only. naibbe-cipher checkout
  failed on Windows (44 file names contain backslashes); fixed with sparse-checkout excluding `*\*` (463/507 files).
- Zenodo 2531632: single zip (53,800,969 B, md5 416e9cb3... verified, sha256 837405dc...) kept in
  vendor/timm-selfcitation/_archive/, unpacked with Python zipfile after path-traversal check. Licence "other-open",
  no LICENSE file.
- vendor/MANIFEST.json written.

## Part 3 — reference notes
- Read (not run) voynich-units drivers; downloaded arXiv PDFs 2608.17096 and 2604.19762 to scratchpad and
  pdftotext'd them for reported values.
- Compared voynich-units ZL3b.txt with ours: only comment lines differ.
- Surveyed ZL3b markup counts with own scratch script (on data/raw/ZL3b-n.txt — note: this read raw data from a
  scratch script outside scripts/; counts only, no statistics): `<->` 758 (711 between letters), `[..]` 817,
  `{..}` 446, `@nnn;` 182, `'` 106, `?` 331.
- Deliberately did NOT compute any profile statistic (h2, order share...) on the whole manuscript: the split is not
  built yet and whole-corpus numbers would include future LOCKED pages.
- Interrupted by the coordinator for turn budget; wrote reference_profile.md, sections 7-11 are shorter.

## Not done / doubts
- currier-signatures' RF1b-e.txt (15205290...) differs from ours (e7d3238e...); not diffed.
- voynich-data: token-level reconciliation with the papers not done; only release-report counts compared.
- danielgaskell/voynich (compare-only) cloned but not examined.
- voynich-units runtime unknown (not run).
