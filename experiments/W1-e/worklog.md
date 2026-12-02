# W1-e worklog — cipher-family library

Owner: cryptanalyst. Scope: `src/voynich/ciphers/`, `tests/test_ciphers*.py`, `experiments/W1-e/`.
Written blind to the manuscript: no file under `data/raw/` was read and no Voynich text was loaded.
Test plaintext = hard-coded public-domain Latin (`ciphers/corpus.py`) + synthetic Zipfian pseudo-language.

## 2026-12-02

- Read `CLAUDE.md`, `docs/INTERFACES.md`. Cipher dir was empty (only `__init__.py`).
- Design decisions (see `families.md` for the full table):
  - One generic frozen `Key(family, params, data)` dataclass; `params` = the canonicalised (JSON-native)
    hyper/shaping parameters the key was built from, `data` = key material. Canonicalisation through
    `json.loads(json.dumps(...))` at construction makes `Key.from_json(k.to_json()) == k` exact.
  - Each family is a singleton `CipherFamily` object in `REGISTRY` (name -> family) with
    `random_key / encode / decode / key_bits / n_free_params`, flags `DECODABLE`, `LOSSY`, text `RECOVERABLE`,
    `KEY_BITS_FORMULA`, tuple `SHAPING`.
  - Glyph inventory = caller-supplied list of glyph strings. Multi-character glyphs are allowed; tokens are
    parsed by greedy longest match and the inventory is checked to be greedy-safe on all 2- and 3-glyph
    concatenations at key creation (e.g. {"c","h","ch"} is rejected).
  - Decoders never raise on unexpected glyph strings: they emit `?` (needed for the miscopy channel).
  - Page/section switching needs to know which page/section a line belongs to: `encode/decode` take an
    optional keyword `units=` (one label per line). That label is observable side information, not key.
  - No set iteration anywhere (PYTHONHASHSEED would break determinism); all choices go through the numpy rng.

## 2026-12-02 (second attempt, after the first worker was cut off)

- Kept `base.py` (Key, GlyphSet, codes, miscopy, CipherFamily). Changes: `random_prefix_code` rewritten
  (canonical code + random per-node relabelling; the old free-list version was O(n^2) and too slow for the
  ~2300-code syllabary); `random_distinct_codes` lengthens a code when its length is exhausted instead of raising;
  added `recoverable()`, `lossy()`, `glyphs()` to the base class; default letter frequencies now come from
  `synth.latin_letter_freqs()` (a table of numbers).
- Dropped the planned `corpus.py` with real text. All test plaintext is now `synth.py`: seeded pseudo-language
  (CV/CVC/V syllables from 14 consonants + 5 vowels, Zipfian lexicon, lines of 6-12 words). No real text anywhere.
- One module per family: substitution, verbose, nomenclator, codebook (codebook + wordclass), wrappers
  (keyswitch + positional), transposition (reverse/sort/columnar/route), abbreviation, syllabic, fractionation,
  numeral; `switching.py` holds the line/unit switch rules.
- Fixes found by tests: bifid needs equal dims (mixed coordinates share slot tables) -> CipherError otherwise;
  numeral letter entries in word mode were keyed by the bare letter (clashed with one-letter words) -> internal
  `\x1bL` prefix; escape speller needs unit length u with q^u >= |A| (20-glyph inventory) -> automatic.
- Tests: `tests/test_ciphers.py`, `tests/test_ciphers_wrappers.py` -> 228 passed (~10 s). Whole suite:
  `uv run pytest -q` -> 388 passed, 4 failed, all 4 in other workers' tests (test_scaffold load_pages/verify;
  earlier run: test_ngram, test_normalise); they changed between runs, i.e. those modules are in flux. Not mine.
- Experiment: `uv run python experiments/W1-e/miscopy_degradation.py` (seed 408, 20 seeds x 30 lines x 7 rates,
  ~21 s local) -> `miscopy_degradation.json`. No manuscript data read; transliteration hash recorded as n/a;
  git commit recorded: c07bf7cf9cdf4b6918f429e8d819fdbaac0b2a01 (library files uncommitted at run time).
- Not done: no solver calibration (out of scope for W1-e); no fingerprint steering of plants yet.
