# A3-acc worklog

Task: plaintext recovery of A3 keys on the 12 planted texts (power statement of prereg/A3.yaml).
Plants only: no manuscript text read, `load_pages` not called. Seed 408. Local compute only, $0 Modal.

## Inputs
- keys: experiments/A3/results/keys/<plant>.jsonl (cell_id = `<a3_scheme>__<model>`, key.maps has one group "0": unit int (str) -> letter, " " = space unit)
- unit streams: data/processed/a3_inputs/fold0/<plant>/<scheme_id>.json.gz (git_commit 95dca6de, transliteration sha bf5b6d4a... recorded in the inputs)
- truth: data/processed/plants/<plant>.key.json; library plants `plain_lines` (one word per cipher token, one row per locus in reading order); Naibbe `truth_lines` ([token, letters, tables] per token). Both checked token-for-token against the plant pages.
- vowel rule: voynich.lm.normalise.VOWELS = "aeiouy" (strip_vowels; same rule that built norm_novowel.txt)

## Method (script experiments/A3-acc/accuracy.py)
- Locus of each dev line: refit the unit scheme on the plant's own fold-0 train pages (all positions not in dev_page_positions), apply to dev pages, integer-code with the training vocabulary exactly as make_inputs.py; script aborts unless train_lines and dev_lines equal the stored ones. (Avoids load_pages entirely: plants copy the fit skeleton, dev positions come from the input file.)
- Truth line: the plaintext letters of the locus' tokens, with the scheme's token transforms applied (line_edges drops first/last token; reverse_tokens reverses letters inside each token -- the scheme reverses glyphs inside each token), spaces dropped, vowels stripped for -novowel models.
- Accuracy: 1 - sum Levenshtein / sum max(len) over dev lines (numba DP).
- Baseline: letter values permuted among the key's non-space units (space units kept fixed, so the decoded length is unchanged), 20 permutations, mean; rng seed 408 shared over the whole run (one stream).
- Exact check: homophonic plants, grouping none: decoded letter per non-space unit vs plain letter at the same position (lines whose unit count != letter count skipped).
- Cells: every passing scheme (with its L_star) + the best non-passing scheme by G.

## Runs
- Run 1 (single process, `uv run python experiments/A3-acc/accuracy.py`): homophonic x2 + naibbe_italian done before the 280 s in-script limit; ~7 s per cell (refit of the unit scheme dominates). Results agree with the parallel rerun. Superseded.
- Added `--texts`, `--part`, `--shard i/n`, `--merge`; per-plant rng stream `default_rng([408, sum(ord(c) for c in plant)])` so parts are order-independent.
- Waves of <=4 processes (logs/ *.log, parts/*.json). Re-encoding check (train_lines and dev_lines identical to the stored A3 inputs) passed for every cell that ran.
- ERROR: verbose and slotted plants have no one-word-per-token truth (cipher tokens are re-spaced; plain_lines has fewer entries than cipher tokens). Assertion stopped those parts.
- Fix (deviation, flagged per cell as `truth_mode`): for verbose/slotted the truth line is the whole plaintext line (no spaces). Edges-drop cells: semi-global Levenshtein (free deletion of truth prefix/suffix), denominator max(len(dec), len(truth) x share of the line's cipher glyphs kept). reverse_tokens cells: no transform possible, truth left in written order -> accuracy is a lower bound for those cells.
- Note on the measure: the denominator max(len) caps accuracy at len(truth)/len(dec) when the key over-generates letters. Naibbe keys decode ~3x more letters than the plaintext has (1-2 letters per token), so Naibbe accuracies are capped near 0.3-0.45 whatever the key; the permutation baseline is capped the same way, so acc - baseline is the informative number there.
- Prereg wording says "share of tokens decoded correctly"; this task's measure is letter-level alignment accuracy (PI's specification). Not token accuracy.
- Final: parts si0 si1 sl0 sl1 vv (line-level truth for slotted/verbose), hv (homophonic only; crashed at verbose before the fix, homophonic results kept), ni ns nl nls. All runs < 280 s each, <= 4 processes at a time.
- `uv run python experiments/A3-acc/accuracy.py --merge` -> accuracy.json, details.json (285 cells: 273 passing + 12 best non-passing).
- `uv run python experiments/A3-acc/summarise.py` -> summary.md.
- `uv run python experiments/A3/analyze.py --plant-accuracy-json experiments/A3-acc/accuracy.json --out experiments/A3-acc/analysis` ran without error; family within reach: homophonic yes, nomenclator yes, verbose yes, naibbe no, slotted no.
- Caveat: semi-global truth matching (verbose/slotted edges-drop cells) raises the permutation baseline (0.27-0.28 for verbose edges-drop vs 0.10-0.12 edges-keep).
- Exact per-unit check equals the alignment accuracy to 4 decimals on all 12 homophonic grouping-none cells.
- Modal: $0. No manuscript text read; load_pages never called.
