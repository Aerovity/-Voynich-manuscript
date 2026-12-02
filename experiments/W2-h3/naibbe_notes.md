# How the Naibbe cipher works (vendored code, Greshko 2025)

Sources read: `vendor/naibbe-cipher/README.md`, `naibbe.py` (v1), `naibbe_v2.py` (v2), `decrypt_naibbe.py`,
`references/naibbe_tables.csv`. Re-implementation: `src/voynich/harness/naibbe.py`.

## 1. Plaintext alphabet and cleaning (`naibbe.clean_line`)
NFD-strip diacritics, expand ligatures (ae, oe, th, ss ...), keep letters only (spaces and punctuation are
deleted: word boundaries are NOT carried), upper-case, then W->UU, J->I, K->C, lower-case.
Result: a 23-letter alphabet `a b c d e f g h i l m n o p q r s t u v x y z` (u and v stay distinct).
Each input line is encrypted separately.

## 2. Respacing (`respace_plaintext`)
The letter string of one line is cut, left to right, into unigrams and bigrams: at each position, with
probability 17/36 (`RESPACING = 17`) take one letter, otherwise take two; the last letter is always a
unigram. (18/36 would be "simplified" 50/50 respacing.) Expected letters per ciphertext token =
2 - 17/36 = 1.53. The cut points are random and have nothing to do with plaintext word boundaries.

## 3. Tables (`references/naibbe_tables.csv`, 414 rows)
Code `{state}_{table}_{letter}` -> EVA string. 6 tables (`alpha, beta1, beta2, beta3, gamma1, gamma2`) x
3 states (`unigram`, `prefix`, `suffix`) x 23 letters = 414 entries, 1,585 EVA characters in total,
over the 20 EVA letters `a c d e f g h i k l m n o p q r s t x y`.
- `unigram` glyphs are whole word-like strings (e.g. alpha: a=ol, n=daiin, o=aiin, i=shedy).
- `prefix` glyphs are word-starts (o, ch, sh, qok, lch ...), `suffix` glyphs are word-ends (aiin, dy, edy, y ...).
A few duplicates exist inside a state (e.g. unigram beta2 e = beta3 e = `dar`), always for the same letter.

## 4. What one ciphertext token stands for
- unigram n-gram (1 letter) -> the `unigram` glyph of that letter in one table: one token = one letter.
- bigram n-gram (2 letters) -> `prefix` glyph of letter 1 (table T1) concatenated with `suffix` glyph of
  letter 2 (table T2), T1 and T2 drawn independently: one token = two letters.
Ciphertext tokens are joined with spaces; one output line per input line.

## 5. How the table is chosen (the only randomness besides respacing)
A deck of cards with table weights is shuffled (`random.shuffle`); each table choice draws the next card;
an exhausted deck is reshuffled; a fresh deck is shuffled at the start of every line.
- v1 (`naibbe.py`, 52 cards): alpha 20, beta1-3 8 each, gamma1-2 4 each (alpha 38%).
- v2 (`naibbe_v2.py`, 78 cards): alpha 28, beta1 14, beta2 11, beta3 11, gamma1 7, gamma2 7 (alpha 36%).
Sampling is without replacement within a deck, so consecutive choices are weakly anti-correlated.
Bigram rejection (`UNAMBIGUOUS = True`): if prefix+suffix equals any unigram glyph, both cards are discarded
and two new cards drawn (v1). v2 additionally rejects a combination if any OTHER (prefix code, suffix code)
pair spells the same string (cross-bigram collision), with a fuse of 10,000 retries (then emits anyway).
Order of random calls per line: all respacing `random()` calls, then one deck shuffle, then cards in token order.

Optional post-processing (`respace_line`, `SPACE_REMOVAL_RATE = 0.03`): each inter-token space is deleted
with probability 3%, merging two tokens (written to `*_respaced.txt`). Not used in our main plants.

## 6. Decryption (`decrypt_naibbe.py`)
Reverse maps unigram glyph -> letter, prefix glyph -> letter, suffix glyph -> letter (table identity is
discarded: decryption does not need to know which table was used). For a token: if it is a unigram glyph,
read that letter (BASIC mode prefers unigram); else try every split point, keep splits where left is a
prefix glyph and right a suffix glyph; one reading -> letters, several -> `(xy|zw)`. Otherwise try splitting
into two whole tokens (to undo the 3% merged spaces), preferring the most even split, marked `*`.
Output is the respaced letter string; word boundaries must then be restored by the reader.
With v2 rules every emitted token has exactly one reading (we enumerate 18,848 producible types, 0 ambiguous);
with v1 about 0.6-0.8% of tokens are ambiguous for the vendored decryptor (vendor_check.json).

## 7. What a solver for this family faces
- key = 414 (state, table, letter) -> glyph entries, but the plaintext-relevant map is many-to-one:
  137 distinct unigram glyph strings -> 23 letters (one duplicate, `dar` = e twice), 138 prefixes ->
  23 letters, 138 suffixes -> 23 letters (6 homophones per letter per state; no string maps to two letters).
- a token is either a whole unigram glyph or a prefix+suffix concatenation; the solver must segment
  tokens into prefix/suffix and learn three 138->23 homophone maps; table identity is irrelevant.
- ciphertext token boundaries are respacing boundaries, not plaintext word boundaries; plaintext word
  spaces are destroyed.
- per-token (type -> plaintext) dictionary on our 19,432-token plants: ~4,040-4,250 entries (each type
  has exactly one reading), most of them prefix+suffix bigram types; ~44-48% of types are hapax.
