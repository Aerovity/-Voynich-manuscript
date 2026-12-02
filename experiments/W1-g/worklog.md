# W1-g worklog — data API, glyph views, bifolio split, locked pages

Spec: `prereg/TOKENISATION.yaml` (frozen; not edited). Seed 408.
Raw: raw `ZL3b-n.txt` (data-raw dir) sha256 `bf5b6d4ac1e3a51b1847a9c388318d609020441ccd56984c901c32b09beccafc` (checked with sha256sum: match).

## Steps
1. Read CLAUDE.md, docs/INTERFACES.md, the YAML, `voynich.ivtff.tokenise`.
2. Metadata check with the canonical config (break_sep=raw, include_nonexistent=False,
   drop_empty_loci/pages=True): 227 pages, 39,026 tokens, 52 bifolios; seps `.` 30,129, `,` 2,748,
   `-` 758, `~` 6. No page text printed.
3. Wrote `scripts/build_split.py`, `src/voynich/data.py` (serialisation + loaders + helpers).
   `uv run python scripts/build_split.py` (twice; outputs byte-identical, hashes compared with sha256sum).
4. **Decision: reading of "furthest below its target token share".** The YAML does not say whether
   the gap is absolute (target - share) or relative ((target - share)/target), nor whether the rng
   is one stream or reseeded per stratum. Literal first try (one stream, absolute) gave overall
   token shares fit/val/locked = 46.3 / 33.8 / 19.9 % -> fails the PI's +-5-point check (task item 6).
   All four readings (scratch script, numbers only):
   - one stream, absolute: 46.3 / 33.8 / 19.9
   - one stream, relative: 49.8 / 21.9 / 28.3   <- adopted (only reading inside +-5)
   - per-stratum rng, absolute: 45.0 / 33.3 / 21.7
   - per-stratum rng, relative: 43.4 / 25.8 / 30.8
   Choice made by the PI's pre-stated acceptance criterion, not by any outcome statistic. The
   absolute reading stays available as `--gap absolute`. Flagged for PI ruling. Split balance is
   lumpy because of a few large bifolios (N-1 Rosettes 2,395 tokens = 37% of its merged stratum).
5. Merges (rule: smallest first; into the largest stratum with the same section, else same
   language, else largest): A/S -> B/S (H-2), none/A -> none/Z (I-1), none/C -> none/Z (J-1),
   B/T -> B/H (H-1, N-1). Final strata: A/H 24, A/P 3, B/B 5, B/H 9, B/S 7, none/Z 4 bifolios.
6. Result: assignment_sha256 474d5a353bbdae26ace0af4d00da86029e010f98b1c5d3b8e78d03fa6b9a2423;
   manifest sha256 33807c08b20503d81c1061e6d6e4a69b76fc4c73bdff43ab2d886240c36b27f7.
   Key at ~/.voynich-lab/locked.key (created on first run, reused since). Key never printed.
7. Added per-split covariate counts (Currier/section/hand; metadata only) to the manifest so the
   report needs no access to locked text. Rebuilt; assignment hash unchanged.
   Final manifest sha256 c3cc38518a8218df1b014c1f54e465523c1988fa58581f4f1d25f1cd4a8896b0.
   fit / validation / locked: 25 / 12 / 15 bifolios, 111 / 50 / 66 pages, 2,761 / 1,178 / 1,446 loci,
   19,432 / 8,563 / 11,031 tokens (49.8 / 21.9 / 28.3 %).
8. `src/voynich/locked.py` (caller under reviews/, prereg file, cap 8 uses from the YAML;
   refusals are not logged), `src/voynich/glyphs.py`, verify `locked_audit_clean`.
   Locked blob: Fernet tokens have a random IV, so the builder rewrites the blob only when its
   decrypted content would change -> reruns are byte-identical. Plaintext sha256 is in the manifest.
9. Tests: `uv run pytest -q tests/test_data_split.py tests/test_glyphs.py` -> 28 passed.
   Full suite: 161 passed, 3 failed — all 3 are tests/test_scaffold.py::test_load_pages_not_built_yet
   (PI-owned; asserts the W1 seam still raises NotImplementedError, now obsolete). Not edited.
10. `locked_audit_clean` (literal text scan as specified) currently returns false on 8 pre-existing
    W1 documents in experiments/ (W1-a make_reports.py + tokenisation_options.md, W1-b x2, W1-d, W1-e,
    W1-f x2) that mention the raw dir, the parser or the locked dir. Not mine to edit; flagged for PI.
11. Coverage oddities from the split (consequences of the rule, not changed): section A (astro,
    one bifolio I-1) only in fit; section Z only in validation/locked; section C has no locked page;
    hand 5 only in fit; stratum B/H is 67/16/17 because N-1 (Rosettes, 2,395 tokens) went to fit.
    Report: experiments/W1-g/split_report.md (generator make_report.py, reads only the manifest).
Cost: Modal $0 (all local, < 1 min per run).
12. PI rulings applied: split rule stays "relative gap, one rng stream" (build_split not re-run);
    locked_audit_clean now scans *.py only under leaves/solvers/stats/harness/units/experiments,
    exempting experiments/W1-*; test updated. test_scaffold.py: test_load_pages_not_built_yet ->
    test_load_pages_built (as authorised), plus one-line change in test_verify_emits_one_json_line
    (it asserted the old "not implementable" audit error). Suite and verify re-run.
