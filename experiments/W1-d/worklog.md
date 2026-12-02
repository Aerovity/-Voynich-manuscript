# W1-d worklog — character / word n-gram LMs

Seed 408. No Voynich text loaded; nothing under data/raw/ read. Git HEAD at run: 02cd5996157186b58eb40e83f9e1fe60e9a40bc3 (files uncommitted).

## Built
- `src/voynich/lm/ngram.py`: `CharNgramLM(order=5)`, `WordNgramLM(order=2)`; interpolated modified Kneser-Ney
  (Chen & Goodman, 3 discounts per order, continuation counts at lower orders, discounts clamped to [0.1, i]).
  Units: bits (log2). Char symbols: alphabet + WB(' ') + EOL + UNK; BOS padding (never predicted).
  bits_per_char = total bits / (chars + word boundaries + EOL).
  Word model: open vocabulary; base distribution P0(EOS)=q=1/(types+1), P0(w)=(1-q)*P_spell(w), P_spell a char
  4-gram MKN trained on word types. Normalised over all strings (tested via identity
  sum_vocab P + P(EOS) + Gamma(h)(1-q)(1-sum_vocab P_spell) = 1).
  Save format: gzip JSON of highest-order counts only, mtime=0, sorted keys -> byte-identical files.
- `tests/test_ngram.py`: 14 tests, synthetic seeded Markov sources only.
- `scripts/train_lms.py`: 90/10 random line split (default_rng(408).permutation), c3/c5/w2 models, report,
  skip-if-unchanged via `data/processed/lm/state.json` (input sha256 + code sha256 + output sha256).
  Adds 95% bootstrap CIs over held-out lines (1000 resamples, seed 408), OOV rate, and share of held-out
  lines that occur verbatim in training.

## Decisions
- MKN rather than Witten-Bell (no WB comparison was run).
- Order check (synthetic): on a true order-3 source, order 5 is +0.06 bits worse than order 3 at 77k training chars,
  +0.017 at 270k, -0.005 at 810k: mild overfitting of surplus orders on small data, vanishes with size. On a true
  order-5 source, order 5 beats order 3 by >1.5 bits. Test asserts "higher order helps" on the order-5 source and
  "surplus orders cost <= 0.1 bit" on the order-3 source (first version of the test with 0.02 tolerance failed).
- h1/h2: plug-in on the normalised text, lines joined with one space, space counted as a symbol.

## Commands
- `uv run pytest -q` -> 136 passed (14 new).
- `uv run python scripts/train_lms.py` (42 s for 8 files); rerun -> all 8 skipped (1.8 s).
  A rerun piped into `head` crashed with OSError on stdout (broken pipe, Windows); harmless, not a code bug.

## Corpora present at run time (input sha256)
english/norm.txt 083a0993... (= norm_medical.txt, identical file); english/norm_novowel.txt 4b2d5c74... (= norm_medical_novowel);
occitan/norm.txt 852f92b5...; occitan/norm_novowel.txt ded7f867...; old_french/norm.txt 6b623e55...; old_french/norm_novowel.txt 746a13e0...
Third run picked up arabic/norm.txt a5ec71f0... (3.43M train chars, 28 s) and hebrew/norm.txt dd7a051c... (2.96M, 17 s);
the other 8 were skipped as unchanged. These may still be growing (owner is still writing); rerun the script later.
Missing at final run (dir with raw/ only, or absent): latin, german, catalan, italian; arabic/hebrew have no novowel variant.

## Caveats
- English held-out lines: 19-23% occur verbatim in training (short layout lines); held-out bpc5 = 1.68 is optimistic.
  Occitan/Old French 5-9%.
- Word perplexity is open-vocabulary (OOV words pay their spelling cost); not comparable to closed-vocab figures.
- Bootstrap CIs cover held-out sampling only, not split choice.
