# W1-e cipher families (`src/voynich/ciphers/`)

Contract (`base.py`): plaintext/ciphertext `list[list[str]]`; frozen JSON-serialisable `Key(family, params, data)`;
`fam.random_key(rng, **params)`, `fam.encode(lines, key, rng, *, units=None)`, `fam.decode(lines, key, *, units=None)`,
`fam.key_bits(key)`, `fam.n_free_params(**params)`, `fam.recoverable(lines, key)` (what decode(encode(x)) returns),
per-key `decodable(key)` / `lossy(key)`, class flags `DECODABLE`, `LOSSY`, `RECOVERABLE`, `KEY_BITS_FORMULA`, `SHAPING`.
Every family takes `glyphs` (caller's inventory, multi-character glyphs allowed, checked greedy-parseable) and
`plain_alphabet`. `units=` = one page/section label per line (observable side info, used by switch rules only).
`miscopy(lines, rate, rng, glyphs)` in `base.py`. Notation: q = #glyphs, |A| = plaintext letters, u = unit length,
code-table bits = sum over codes of [log2 Lmax + len*log2 q].

| # | family (registry name) | key parameters | decodable? | lossy? | key_bits | shaping parameters |
|---|---|---|---|---|---|---|
| 1 | `mono` | letter -> u-glyph unit | yes | no | log2((q^u)!/(q^u-\|A\|)!) | glyphs, unit_len |
| 2 | `homophonic` | H homophones apportioned by letter_freqs (>=1 each), N null units | yes | no | log2(Q!/(Q-H-N)!) - Σ log2 h_a! - log2 N!, Q=q^u | glyphs, unit_len, n_homophones, letter_freqs, n_nulls, null_rate (in-token), null_token_rate, null_token_len_probs, homophone_choice (uniform/cycle) |
| 3 | `verbose` | T tables, each symbol (letters + SPACE) -> 1-3 glyphs; union of tables is one prefix code | yes | only space_mode=drop (word breaks lost) | code-table bits of T·\|S\| codes (+ (\|S\|+1)·log2 T for table_rule=previous) | glyphs, n_tables, code_len_probs, table_rule (cycle/random/previous), respace (word/pattern/symbols/glyphs), group_pattern, symbols_per_token, token_len_probs, space_mode |
| 4 | `nomenclator` | codebook for vocab[:N] + letter cipher (any family, default mono) for the rest; K keys; reserved code glyphs | yes with code_marking=reserved; not exact with none | iff letter cipher lossy | log2 C(q,r) + Σ_keys [code-table bits + letter key_bits] (+ marker code, + 32 for hash switch) | glyphs, n_codewords, code_len_probs, letter_family, letter_params, n_keys, switch (line_cycle/line_hash/unit_cycle/unit_hash/marker), switch_rate, code_marking, n_code_glyphs |
| 5a | `codebook` | one code group per vocab word; ESC + spelled token or UNK for unseen | yes | unseen=unk | code-table bits (\|V\|+2 groups) + speller mono bits | glyphs, code_len_probs, length_by_rank, unseen |
| 5b | `wordclass` | token = class prefix (prefix code) + fixed-width base-b index | yes | unseen=unk | prefix bits + \|V\| log2 C + Σ log2 n_c! + log2 b! (+ speller) | glyphs, n_classes, class_assign/classes, prefix_len_probs, index_glyphs, unseen |
| 6a | `keyswitch` | K independent keys of any family | as inner | as inner | Σ inner key_bits (+32 for hash rules) | inner_params, n_keys, switch |
| 6b | `positional` | inner key + cyclic glyph permutations for line-initial tokens and token-final glyphs | as inner | as inner | inner + Σ [log2 C(\|U\|-e, n-e) + log2 (n-1)!] | inner_params, n_initial_variants, n_final_variants, extra_glyphs (variant-only forms) |
| 7a | `transpose_reverse` | reversal + mono layer | yes | no | mono bits | glyphs |
| 7b | `transpose_sort` | letters sorted + mono layer | **no** | yes (letter multiset only) | mono bits | glyphs |
| 7c | `transpose_columnar` | keyed column order, line letter stream, original word lengths kept | yes | no | log2 W! + mono bits | glyphs, n_cols |
| 7d | `transpose_route` | route spiral/snake/diagonal (keyed unless given) | yes | no | log2 3 + mono bits | glyphs, n_cols, route |
| 8 | `abbreviation` | suspension signs for given endings + internal vowel dropping, mono layer | **no** | yes (vowels lost) | log2(q!/(q-\|A\|-\|E\|)!) | glyphs, vowels, drop_vowels, vowel_drop_rate, endings, min_stem |
| 9 | `syllabic` | every V/C/CV/CVC chunk -> prefix-code group, length by type | yes | no | code-table bits over all chunks | glyphs, type_len, vowels |
| 10 | `fractionation` | symbol -> cell of keyed grid dims (2-D/3-D); per-slot prefix tables; m letters per group; optional bifid mixing (equal dims) | yes | no | log2(cells!/(cells-\|S\|)!) + Σ slot code-table bits | glyphs, dims, letters_per_token, mix, slot_len_probs, slot_glyphs, word_breaks (word/space) |
| 11 | `numeral` | mixed-radix slots (optional empty-zero slots on disjoint glyph subsets) index a word or letter table | yes | unseen=unk (word target) | slot code bits + glyph partition + table assignment (random: log2((N-1)!/(N-1-n)!); rank/alpha: 0; homophonic letters: log2 (N-1)! - Σ log2 h!) | glyphs, radices, slot_len_probs, zero_empty, slot_split, target, order, unseen, homophonic |

n_free_params formulas are in each class's `N_FREE_PARAMS_FORMULA`.

## Rules the PI should know

- **Respacing (verbose).** Word breaks become a SPACE plaintext symbol encoded with the letters; the line's glyph
  stream is re-cut by `respace`: `pattern` (e.g. [1,2] = alternating 1-symbol and 2-symbol tokens), `symbols`
  (i.i.d. symbol counts), `glyphs` (i.i.d. glyph lengths, cuts may split a code string). Line breaks are kept.
  Decoding = concatenate the line, parse with the union prefix code, split on SPACE.
- **Second key (nomenclator).** K independent (codebook + letter key) pairs. `switch`: line_cycle / line_hash
  (keyed per line), unit_cycle / unit_hash (per page or section via `units=`), or `marker`: before each word, with
  probability `switch_rate`, emit a marker code group and advance to the next key; state persists across lines.
  A miscopied marker desynchronises the rest of the text (see results below).
- **Code vs letter tokens (nomenclator).** Default: r reserved glyphs open every code group and are never used by
  the letter cipher. This is a strong surface signature (some glyphs only token-initially); `code_marking=none`
  removes it at the cost of rare collisions.
- Code-group drawing lengthens a code by one glyph when its length is exhausted; `kraft_repair` lengthens the
  shortest codes until the Kraft inequality holds. Actual lengths can therefore exceed the requested distribution.

## Miscopy degradation (synthetic plaintext, 20 seeds x 30 lines, 95% bootstrap CI over seeds)

Word accuracy at per-token miscopy rate 0.01 / 0.05 / 0.10 (`miscopy_degradation.json`):
mono 0.990 [0.987,0.993] / 0.948 [0.942,0.953] / 0.902 [0.895,0.909];
nomenclator (mono letters) 0.989 / 0.950 / 0.905; codebook 0.990 / 0.949 / 0.891; fractionation 0.989 / 0.950 / 0.904;
verbose pattern-respaced 0.960 [0.954,0.966] / 0.817 / 0.656 (one error derails the parse until the next line);
nomenclator verbose + 2-key marker 0.829 [0.687,0.952] / 0.710 [0.578,0.831] / 0.634 [0.520,0.732]
(wide CIs: one corrupted marker flips the key for the rest of the text).
