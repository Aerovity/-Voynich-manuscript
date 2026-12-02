# W2-u worklog — unit schemes

Owner dirs: src/voynich/units/, tests/test_units*.py, experiments/W2-u/. Data: load_pages("fit") only (111 pages, 19,432 tokens). Seed 408.

## 2026-12-02 reading
- Read CLAUDE.md, docs/INTERFACES.md, docs/ATTACK_PLAN.md, prereg/TOKENISATION.yaml, src/voynich/glyphs.py, data.py.
- Fit: seps counts "." 14,885, "," 1,361, "-" 425 (drawing breaks). Paragraph-start loci identified by "<%>" in Locus.raw (388 in fit; equal to "<$>" count).
- Non-lowercase chars in fit tokens: braces/ligatures, @nnn; codes, "?", "'", and ONE uppercase "I" token char (collides with composite "I"=in; negligible, logged).

## Decisions
- Separator "-" (drawing break) is treated as a certain space in every spaces mode (as glyph_stream merge_breaks).
- spaces=unit: "_" between tokens; mark: "." and "-" -> "_", "," -> "~"; drop_uncertain: "," joins tokens, others "_"; drop: whole line runs together.
- Grouping is learned within "words" = maximal glyph runs between space units after the spaces rule (so with drop, merges may cross token boundaries; with unit/mark they never do).
- Pipeline order: glyphs(view) -> glyph-level nulls -> reverse_tokens -> spaces join -> grouping -> unit-set nulls -> reverse_lines. fit() runs the same preprocessing on the scoped fit pages.
- Unit strings = concatenation of the glyph strings they cover (untagged; slot labels not attached).
- MDL: all single glyphs always in the lexicon; `mdl:n` caps multi-glyph entries at n. Candidates = top 2,000 substrings (len 2-8, count >= 3) by count*(len-1); Viterbi-EM with pruning by approximate DL gain (usage * code-length saving - lexicon bits), dropping at most 20% per iteration until <= cap.
- BPE ties: highest pair count, then lexicographically smallest pair; stops early if best pair count < 2.

## Slot grammar (thresholds fixed in code before the run; not tuned, one setting only)
- Classes learned on fit (paragraph scope, composite groups, tokens of >= 2 groups, groups with >= 30 occurrences): prefix = token-initial share >= 0.20; final = token-final share >= 0.30; vowel = medial share >= 0.30; core fixed a priori = gallows + benches.
- Result: prefix {?, d, o, q, s}; core {k t p f K T P F C S}; vowel {?, E, a, d, e, i, l, o}; final {?, I, N, g, l, m, n, r, s, y}.
- Clean parse (exactly one cycle PREFIX* CORE* VOWEL* FINAL*) 13,695 / 17,532 paragraph tokens = 78.1%; 2 cycles 3,507; 3: 302; 4: 27; 5: 1. Currier A 79.9%, B 76.3%; reverse_tokens 30.5% (grammar re-learned on reversed tokens fits badly).
- "?" (unreadable) passes the count threshold and lands in three classes; left as is, logged.
- Atomic and composite slot schemes give identical unit streams by construction (parse runs on composite groups; unit = joined atoms). Degenerate duplicate.

## Runs
- `uv run pytest -q tests/test_units_scheme.py` -> 54 passed. Whole suite `uv run pytest -q` -> 462 passed (45.8 s).
- `uv run python -m voynich.units.describe` (seed 408, 20 within-line shuffles, 50 schemes + 6 language rows) -> 149 s local, 1 process. Git 434438b1; ZL3b-n.txt sha256 bf5b6d4a...; split assignment 474d5a35....
- First markdown render had an operator-precedence bug (language rows truncated); fixed `_write_md`, re-rendered with `--md-only` from the JSON (numbers unchanged).
- Language rows: latin, italian, german norm.txt, first 100,000 letters, lines = text lines, with "_" between words and without.

## Findings (descriptive only, not evidence)
- No scheme is near the language rows: minimum z-distance 2.62 (features log2 M, h1, h2, excess MI at 1/2/5). Languages: M 21-25, h1 3.9-4.1, h2 3.1-3.5, excess MI1 0.49-0.84, MI2 0.15-0.38, MI5 0.006-0.043.
- Every manuscript stream has M >= 88 (rare glyph codes, ligatures and "?" give ~50% hapax types even at glyph level) and excess MI1 0.73-1.79 bits, above every language row.
- Nearest five: composite bpe32 Currier-A (2.62), bpe32 Currier-B (2.66), composite none Currier-A (2.67), bpe32 line_initial (2.82), bpe32 reverse_tokens (2.83). The sub-scope rows are smaller (fewer types), so part of their nearness is a sample-size effect. Nearest full-scope as-written: composite bpe16 unit (2.85), bpe32 unit (2.87).
- reverse_lines leaves M, h1 and all MI values unchanged (they are symmetric under reversal); only h2 moves (<0.02). drop_uncertain differs little from unit (1,361 "," in fit, fewer in paragraphs).
- Possible next option (not built): map rare glyphs ({..}, @nnn;, ?) to one RARE unit to cut M and hapax.
