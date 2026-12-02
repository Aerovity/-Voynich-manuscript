# W2-h3 worklog — Naibbe-cipher plants

Date 2026-12-02. Seeds 408 (default), 409; seed-spread 410-419. git HEAD e59bf24b (worker does not commit).
Data: ZL3b-n.txt sha256 bf5b6d4a...beccafc; split assignment 474d5a35...6b9a2423;
naibbe_tables.csv sha256 4e7cfd54...07dcec. Only `load_pages("fit")` used. All runs local, < 1 min each, 1 core.

## Steps
1. Read vendor README, naibbe.py, naibbe_v2.py (diff vs v1), decrypt_naibbe.py, tables CSV -> naibbe_notes.md.
2. Wrote src/voynich/harness/naibbe.py: re-implementation, tables read from vendored CSV at run time,
   random draws in the vendored order on a `random.Random`.
3. `uv run python experiments/W2-h3/build.py vendor_check` -> vendor_check.json. Vendored modules loaded by
   path with cwd = vendor dir (they read the CSV relatively; needs pandas, present). For naibbe.py (52 cards)
   and naibbe_v2.py (78 cards + cross-bigram check), on 400 lines each of the two vendored inputs
   (divina_commedia.txt, nathist_book16.txt), seeds 408 and 409: 400/400 lines byte-identical ciphertext in
   all 8 cases. Vendored decrypt_naibbe_token on our v2 output: 100% exact (7282-12964 tokens per case);
   on v1 output 99.2-99.3% (v1 permits cross-bigram ambiguity). First run had clean_text != clean_line on the
   vendored inputs (diacritics); fixed clean_text to copy the vendored NFD/ligature logic; rerun all True.
4. `build.py build` -> 4 plants (v2 settings, no space removal). Plaintext: norm.txt ranges given by PI,
   read at run time; seed 408 starts at the first line of the range, seed 409 at the middle of the range
   (offset len/2) so the two seeds use different plaintext. Clean map j->i, k->c, w->uu (k: 25 latin,
   1 italian; w: 2 italian). Lines encrypted one by one (fresh deck per line, as vendored), token stream
   poured into the FIT skeleton with harness.plants.fill_skeleton (read-only import), last line truncated.
5. Checks per plant: round trip from the written pages.json via pages_from_json + to_glyphs(composite)
   lookup; fingerprint shuffles=50 vs experiments/W2-a/fit_fingerprint.json; key stats.
6. `space_variant` (vendored 3% space removal; fingerprint only, nothing written) and `seed_spread`
   (seeds 410-419, fingerprint only) -> space_variant_*.json, seed_spread.json.
7. tests/test_harness_naibbe.py: 7 tests pass (6.5 s), including byte equality with vendored naibbe_v2
   on synthetic random-letter lines.

## Results
See summary.md. All 4 plants: line recovery 1.000, 0 unparsed, 0 ambiguous, 0 composite re-parse collisions,
0 retry fallbacks. Distance 12.8-15.2; the dominant miss is hapax_15k (z -39 to -48), then edge_coupling
(z ~ -11.5), len_sd, repeat3, types_15k, len_mean.

## Decisions / doubts
- Used v2 settings (the version in the paper's final repo; guarantees unique decoding). v1 is supported via
  constructor flags and is also checked against the vendored code.
- No space-removal in the written plants, so the round trip is exact; the 3% variant lowers distance
  (9.7 latin / 11.3 italian) but makes decoding heuristic.
- No parameter tuning against the fingerprint was done (the cipher is used as published).
