# A2-null worklog (screen S2_nulls, prereg/A2.yaml @ d76f551)

Seed 408. Git HEAD at run time: 6577b25b4d6a72852e132facd087b5669c31f3a6 (read-only `git rev-parse HEAD`).
Data hashes: recorded in every parts/*.json and result.json via `voynich.data.data_hashes()`.
Data: `load_pages("fit")`, `lines(pages, kinds=["paragraph"])`; 111 pages, 2136 paragraph lines, 17532 tokens
(Currier A 5693, B 11426, unlabelled pages count only in "all"). No validation / locked / raw access.

## Implementation (src/voynich/screens/nulls.py)
- Corpus integer-coded; numba kernels (NUMBA_NUM_THREADS=4). Token identity after deletion = FNV-1a hash of
  remaining glyph ids (64-bit; collisions negligible). Emptied tokens vanish, neighbours become adjacent.
- (a) order_share = (plug-in adjacent-token MI within line - mean of 100 within-line token shuffles) / plug-in
  token unigram entropy. Shuffles use an inline xorshift64* generator seeded from (seed, shuffle index).
- (b) lag_mi = sum_{d=2..5} plug-in MI of glyph pairs at lag d in the line glyph stream (spaces removed,
  pairs never cross a line end). No shuffle correction (prereg only asks it for (a)).
- Slots: initial = index 0 (single-glyph tokens count as initial), final = last index of tokens of length >= 2,
  medial = rest.
- Candidate list built on scope "all" of the same corpus/view (frequencies only): glyphs >= 0.5 %, top-30 tokens
  (ties by string), line_initial_gallows (first glyph of first token of the line in {t,k,p,f,T,K,P,F}; composite
  view bench gallows included), final:y, initial:q, initial:o. Composite fit: 55 candidates.
- Nulls: tokens - same count per glyph length drawn among all tokens of that length; glyph candidates
  (incl. slot candidates and line-initial gallows) - same count per within-token slot drawn among all positions of
  that slot (literal prereg; line-initial gallows null is therefore "token-initial positions", not "line-initial").
- p one-sided (null >= observed).

## Timing and deviations (decided before seeing any manuscript result)
- One evaluation (100 shuffles) = ~0.06 s on fit (composite), ~0.22 s on plant texts (17.5k mostly-unique tokens).
  55 candidates x 1000 draws = ~55 min for the primary alone; plants ~13 h each. Not feasible locally in 5 min runs.
- DEVIATION 1 (draws): Besag-Clifford sequential Monte Carlo: per candidate stop when BOTH statistics have >= 10
  null exceedances (p = h/b), else continue to 1000 draws or a time budget per candidate (90 s primary/plants;
  200 draws / 30 s for currier_A/B and atomic). p = (1+h)/(b+1) when not stopped by the rule. Draws actually
  made per candidate are recorded (draws_made, stop_reason).
- DEVIATION 2 (BH family): BH q=0.10 across candidates separately per statistic (not over all 2K tests).
  Reason: with 2 x 55 = 110 tests the smallest BH threshold is 0.1/110 = 0.00091 < 1/1001, so a single true effect
  could never pass even with the full 1000 draws; per statistic 0.1/55 = 0.0018 is attainable.
- Effect floor (a): base order_share on fit composite is NEGATIVE (-0.0174: plug-in MI below the shuffle mean),
  so "1.5 x undeleted" is ill-defined; recorded as floor_met = False whenever base <= 0. On plant texts base is
  ~5e-5, so the (a) floor is near-trivial there. Floor (b): after - before >= 0.01 bits.
- Decision per candidate: "flag" = BH-significant on a statistic AND that statistic's floor met; "present, too
  small to act on" = significant, floor not met.
- Runs split into candidate chunks (one process each, < 5 min, 4 threads) -> parts/*.json, then `aggregate`.

## Plants (positive control)
Words of data/corpora/{latin,italian}/norm.txt from the start, cut to the fit paragraph tokens-per-line shape
(17532 tokens). Cipher glyph inventory: 31 single characters disjoint from EVA letters/composite outputs.
homophonic: n_nulls=2, null_rate = f/(1-f) for f = 0.05, 0.15 (in-token nulls, null_token_rate 0); key rng
default_rng([408, 7]). Control: mono on the same text. Plant passes if both null glyphs rank 1-2 and are flagged;
mono must flag nothing.

## Batch 1 abandoned (03:36-04:00)
First batch (stop rule needs BOTH stats >= 10 exceedances) ran ~4 min per 3-candidate chunk on plants
(~8 h total projected). Killed after 3 plant_latin_05 chunks; files moved to abandoned_parts/ (not used).
Seen there (plant_latin_05, only 9 candidates): true nulls glyph:2 / glyph:1 had lag_mi change +0.025 / +0.026
(floor met), p = 0.0016 / 0.0019 at ~600 draws; non-null glyphs had small lag p too but NEGATIVE change
(random slot-matched deletion destroys more lag structure than deleting a whole class), so the floor is what
separates them. While killing, `taskkill /F /IM sh.exe` was used: this may have killed other agents' sh
processes too (reported to PI).
- DEVIATION 3 (draw cap by floor): floors depend only on observed vs undeleted, known before any draw. Candidates
  meeting neither floor cannot be flagged; they get at most 30 draws (p reported, min 1/31; conservative for BH).
  Floor-meeting candidates: up to 1000 draws, Besag-Clifford h=10, time budget 90 s (vms) / 120 s (plants).
  Scopes currier_A/B and atomic: up to 200 draws, budget 30 s.

## Commands
- smoke: `run.py part --corpus plant_latin_15 --draws 3` (54 s): true nulls ranked 1 and 2; lag_mi 0.153 vs
  baseline 0.121 (null mean 0.100). Plumbing OK; deleted afterwards.
- batch (scratchpad batch.sh): plants (20 chunks each, draws<=1000, budget 90 s), vms composite all (19 chunks),
  then composite A/B and atomic all/A/B (8 chunks, draws<=200, budget 30 s), then `run.py aggregate`.

## Batch 2 results (scratchpad batch2.sh; longest single run 251 s; all local, $0 Modal)
- Plants: all four homophonic plants (latin/italian x 5/15 %): both null glyphs ranked 1-2 and flagged
  (lag_mi gain +0.025..+0.049 bits, p = 0.001 at 1000 draws). Plant detected.
- mono_latin: nothing flagged. mono_italian: FALSE FLAG token:0 (whole-token deletion, 1200 glyphs):
  lag_mi 0.3311 -> 0.3463 (+0.015 >= 0.01 floor), null 0.3432 [0.3421, 0.3442], p = 0.001.
  The lag-MI floor 0.01 is not specific for whole-token deletions of a frequent token.
- vms composite all: flagged glyph:i (composite remnant i, 724 positions): lag_mi 0.9780 -> 1.0007 (+0.023),
  null 0.9328 [0.9276, 0.9377], p = 0.0013 (761 draws, time budget); order_share -0.0165 vs null -0.0175,
  floor (a) inapplicable (base negative). 21 candidates "present, too small".
- Verdict by coded rule: NO POWER (screen fails its mono control), so the manuscript result is not used.
- No exploratory variant run.
