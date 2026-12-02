# W2-h2 worklog: matched plants and matched nulls

Seed 408 throughout (per-draw RNGs: `default_rng([408, group_idx, lang_idx, draw, stream])`, streams 0 params,
1 key, 2 search encode, 3 full-size encode; nulls `[408, 100+i]`). Git commit at build: see manifest.json
(prep: 8af0f26464952825a43f92bc1cbeced6995dab74). Transliteration hashes: manifest.json `data_hashes`.

## Decisions
- Manuscript side: `load_pages("fit")` only (111 pages, 19,432 tokens, 2,761 loci). Never validation/locked.
- Glyph inventory: composite glyphs with >= 20 FIT occurrences, `?` (illegible mark) excluded -> 27 glyphs
  (o y a d C e l k r t q S E N s i p I m K T f P g n F x). All are single characters, so a cipher token is a string
  of composite characters; written to pages in EVA (C->ch, N->iin, ...).
- EVA collisions: composite re-parse is greedy (e+e -> E, i+n -> I, i+I -> N), so a few emitted tokens are read
  back differently. Not suppressed; measured per plant (`collision_share`) and the true-key line recovery on the
  written EVA is reported (`true_key_line_recovery`). Key files store emitted cipher tokens.
- Plaintext: second half of each norm.txt only. Latin lines 41616-83230 (of 83230), Italian 7471-14941 (of
  14941), 1-based inclusive. Words consumed from the start of the second half (word range in each key file).
- Skeleton filling: per locus with n tokens take round(n/r) words (error diffusion, >= 1), r = cipher tokens per
  word from a 400-word pilot with the same key. One output locus = one plaintext line.
- Search: 8,010-token prefix of FIT (first 75 pages), fingerprint shuffles=10. At 8k tokens types_10k/15k and
  hapax_15k are NaN, so the search distance uses 8 of 11 components; the top 3 draws are re-ranked at full size
  (shuffles=10) and the best is re-scored with shuffles=50. This is a known weakness: hapax is not searched on.
- Families: homophonic, verbose, nomenclator, and "slotted" = numeral or fractionation drawn per draw.
- Nomenclator: code-group lengths restricted to >= 2 and n_codewords <= 600 because
  `ciphers.base.random_distinct_codes` took 7-23 s per call with length-1 groups (profiled); not changed (not my file).
- verbose space_mode=drop not used (lossy, word breaks lost).

## Commands
- `uv run python experiments/W2-h2/build.py prep` (10 s)
- smoke: `search <g> latin 3 60` for each group: 3 s/draw, nomenclator 27 s/draw before the restriction, 5 s after.
- `uv run pytest -q tests/test_harness_plants.py` -> 9 passed in 6 s.
- searches: `search <g> <lang> 300 270` four in parallel (one core each), logs `log_search_<g>_<lang>.txt`.
- Latin search results (best search distance on 8k prefix, 8 comps): homophonic 16.8 (91 draws), verbose 8.5
  (130), nomenclator 17.4 (107), slotted 13.4 (217 draws, 58 errors).
- BUG found in slotted latin v1: numeral target=word was given the full vocab (34,682 types), every word-target
  draw failed ("table entries need more than prod(radices)-1"). Fixed in plants.make_key (vocab truncated to the
  most frequent words that fit the number space; radices up to 20 for word target). v1 kept as
  `search_slotted_latin_v1_buggy_vocab.json` / log; slotted latin re-searched with the fix (same seeds, so draws
  that did not touch the fixed branch repeat). Italian slotted search ran with the fixed code.
- Then: italian searches (4 parallel), slotted-latin rerun, nulls, finals (top-3 rerank at full size).
- Finals top-3: verbose search 6.6-8.5 became 10-17 at full size; slotted search 13.4/9.9 became 44.5/46.9
  (hapax_15k -137/-147: letter-target numeral, not visible at 8k). Re-ran finals with wider full-size rerank:
  `final slotted <lang> 25`, `final verbose <lang> 10` (build.py final now takes an optional top-n). These
  overwrite the plant files; the top-3 logs are kept (log_final_<g>_<lang>.txt).
- Final distances: verbose it 8.66 / la 10.13; homophonic la 15.69 / it 17.70; nomenclator la 16.26 / it 16.52;
  slotted (numeral) it 22.36 / la 26.46; nulls line_shuffle 3.74, glyph_markov 4.67, token_bag 16.01.
- Not done: no draw-level CI; search does not see hapax/types_10k+ (should search at full size or add a
  hapax-at-8k proxy); EVA collisions not suppressed (fix: forbid e->e/E and i->n/I emissions, or a collision-free
  inventory). Search budgets: 91-300 draws per family x language, ~270 s each, local, 1 core each. Modal $0.
- Follow-up (collision fix): plants.collision_free_inventory drops e, i (brute-force pairs+triples clean).
  `build.py refix <g> <lang>` re-draws the same params (asserted identical), key from same seed over the 25-glyph
  inventory (n_glyphs clamped), full-size encode, shuffles=50. Old final records kept as before_fix_<g>_<lang>.json.
  All eight: collision_share 0, true-key line recovery 1.0. Test added (10 tests pass).
