# W1-b reference profile notes (read-only study of vendored code; nothing executed)

Sources: `vendor/voynich-units` @ 956a7c4fc39981f4d116fa3f4edfccce6d065571 (MIT), paper arXiv 2608.17096v1
(Rozanova & Temerev, "A Glyph Is Not a Letter, a Token Is Not a Word, a Space Is Not a Space").
Abbreviations: `VU` = `vendor/voynich-units/`, `BND` = `VU/voynich_decipherment_repro_bundle/`,
`HL` = `VU/analysis/reproduce_headlines.py`, `PC` = `BND/decipherment_attack/plant_crib_attack.py`,
`UP` = `BND/decipherment_attack_v5/unit_probe.py`, `SS` = `VU/analysis/reproduce_space_sensitivity.py`,
`ST` = `VU/analysis/reproduce_scale_transition.py`, `EO` = `VU/analysis/reproduce_edge_order.py`,
`US` = `VU/analysis/reproduce_unit_scale.py`. Paper line refs are to a pdftotext dump (sections/tables named).

## 0. Input transliteration

- They ship `VU/data/voynich-units/ZL3b.txt` (identical copy at `BND/voynich_calibration_sources/ZL3b.txt`),
  sha256 d14802562ccfb7c54dadbd20d5e92663d388b42a337a9a20ec30c4b315b451c6, CRLF.
  Versus our `data/raw/ZL3b-n.txt` (bf5b6d4a...): after stripping CR, the only differences are 25 `#` comment
  lines (a Roe/Newbold comment block near file line 2949, replaced by one blank line) and a final `# end of file`
  line. **No locus text differs** -> results computed on our ZL3b-n.txt should be identical.
- v101 copy `VU/data/v101/voyn_101.txt` is byte-identical to our `data/raw/voyn_101.txt` (f278a451...).

## 1. Composite-collapsed EVA (exact mapping)

Two copies of the same table, applied as *sequential* `str.replace` in this order:

```
cth->T  ckh->K  cph->P  cfh->F  ch->C  sh->S  iin->N  in->I  ee->E
```
- `HL:38-42` (SUBSTITUTIONS) + `HL:55-58` `collapse()` — no lower-casing.
- `PC:29-32` (SUBS) + `PC:43-47` `collapse()` — lower-cases and strips first, then same order.
Consequences of sequential replace (implement exactly, not as a tokenizer):
- `str.replace` matches left to right without overlap: `"iiin".find("iin") == 1`, so `iiin` -> `iN`;
  `iiiin` -> `iiN`; `aiin`->`aN`, `ain`->`aI`, `aiiin`->`aiN`; `iiir` stays `iiir` (no `n`).
- `eee` -> `Ee`, `eeee` -> `EE`. `ch` inside `cth`/`ckh` is protected because the trigraphs go first; `cheh` -> `Ceh`.
- `ckh` in "c'kh" style is not touched (the apostrophe is removed by `PC:39` only in the PC path, so in the PC
  path `c'h` -> `ch` -> `C`; in the HL path `'` survives and blocks the composite — see §2).
- Collapsed symbols are UPPER-CASE letters T K P F C S N I E; ordinary EVA stays lower-case. Rare ZL capitals
  (ZL3b uses some upper-case EVA, ~75 occurrences file-wide, mostly in `<!..>` comments) would collide with
  these in the HL path (no lower()).
- Paper wording (§2.1, Table 2): "cth, ckh, cph, cfh, ch, sh, iin, in, and ee are collapsed to single symbols". It
  does not state the order or the overlapping-match behaviour; the code does.
- Composite-collapsed is used for: entropy h1/h2 (primary), boundary internality index, token order/hapax
  (ST tokens are collapsed, `ST:70`), edge-glyph MI (`EO:100`). BPE trough uses **decomposed** EVA (raw),
  with a collapsed sensitivity run (`US:371-382`).

## 2. Tokenisation conventions (THREE different cleaners — this is the main reproduction trap)

Common: only loci whose IVTFF locus type starts with `P` are used (`P0`, `P1`, `Pb`, `Pc`, `Pr`, `Pt`... all
included; labels `L*`, circular `C*`, radial `R*` excluded). No page filter beyond that (all pages incl.
foldouts/rosettes that have `P` loci; paper: "the two zodiac-foldout quires contain no qualifying paragraph lines").
Separators: `.` certain, `,` uncertain. Line = one IVTFF locus.

Markup handling (identical in both cleaners):
- `<...>` removed entirely (`HL:63`, `PC:36`): this removes `<%>`, `<$>`, inline comments `<!...>`, **and the
  drawing-interruption marker `<->`**. Because `<->` is usually written between two glyphs without a `.`
  (`dar<->shol`), **the two tokens on either side are fused into one token** (`darshol`). In ZL3b
  there are 758 `<->`, of which 711 sit directly between letters. Not mentioned in the paper. FLAG.
- `[a:b]` / `[a:b:c]` alternative readings -> first alternative (`HL:64`, `PC:37`, regex `\[([^:\]]*):[^\]]*\]`).
  817 bracket groups in ZL3b.
- `{...}` removed **with its content** (`HL:65`, `PC:38`). In ZL3b IVTFF 2.0 braces mark ligatures / special
  glyph groups (`{cto}`, `{ct}`, `{ck}`, `{c'y}`, `{@209;h}`) — 446 occurrences; these glyphs are silently
  deleted from the middle of tokens (`dlo{ct}o` -> `dloo`). `[{cto}:@194;]` -> `{cto}` -> ``. FLAG.
- `'` (ZL "ligature/apostrophe" mark, 106 occurrences) removed in PC path (`PC:39`) but **kept** in HL path.
- `@nnn;` rare-glyph codes (182 in ZL3b) are NOT removed by markup stripping.

(A) Boundary / internality corpus — `HL:72-138` `parse_boundary_corpus`:
 split body on `[.,]`; collapse each piece; a token is "valid" if it contains none of `?*<>{}[]()|@;:.,0-9'`
 (`HL:43`). Line kept if >=4 valid tokens (`HL:90`). Invalid tokens stay in the line as placeholders; a
 separator is scored only if both neighbours are valid (`HL:113`). Paper: 3,880 lines / 206 pages / 50 bifolios /
 16 quires; 29,482 intra-line separators (2,409 `,` + 27,073 `.`); 3,634 continuation line breaks; 34 glyph types.
(B) Entropy corpus — `HL:751-772` `entropy_word_corpora`: split on `[.,]`, drop tokens containing any of
 `?*<>{}[]()|` (`HL:44`). **`@`, `;`, digits and `'` are not excluded**, so `@192;chy` enters the glyph stream
 as `@`,`1`,`9`,`2`,`;`,... This explains the paper's "47 observed types (25 with >=100 occurrences)" for the
 collapsed entropy stream. No line-length minimum. Paper: 34,175 tokens, 141,310 collapsed symbols, 173,572
 decomposed symbols. FLAG: rare-glyph codes are counted as several "glyphs".
(C) Strict-line corpus (token order, hapax, edge MI, space erasure) — `SS:47-91` `parse_lines` with
 `PC` `strip_markup`; lower-cased; split on `[.,\s]+`; **a whole line is skipped** if any token is not `[a-z]+`
 (so any `?`, `@nnn;`, `*` etc. kills the line) or the line has <2 tokens. Separator "u" if the run contains `,`
 else "c". Paper: 3,950 lines, 32,747 tokens, 28,797 intra-line separators, 166,280 glyphs.
 "Weak spaces merged" variant = concatenate across every `u` separator (`ST:72-79`): 30,395 tokens, 2,352 merges.
(D) BPE corpus — `UP:22-36` `voynich_lines` / `US:59-82`: `PC.clean_tokens` (`PC:50-60`) drops individual
 tokens that are not `[a-z]+` (token-level, line kept); decomposed EVA. Paper: 173,076 symbols.

Metadata: page header `$Q`, `$L` (Currier), `$B` (bifolio) parsed by regex `\$([A-Z])=([^ $>]+)` (`SS:50`) or
`[A-Za-z0-9]+` (`HL:80`). Lines on pages without `$L` are Currier "?" and excluded from A/B strata (60 lines).

## 3. Statistics: formula, code path, reported values

### h1 / h2 (glyph entropy) — `HL:699-714`, rows `HL:775-791`
- Stream = concatenation of all tokens' glyphs (spaces and line breaks deleted, so bigrams cross token and line
  boundaries; the paper says this explicitly, §2.7). Plug-in estimators, log2.
- h1 = H(X) over symbols; h2 = H(X_{t+1}|X_t) = -sum p(a,b) log2 p(b|a) with p(b|a) = c(a,b)/c(a,.) from the
  bigram table (`HL:705-714`). Also within-token-only h2 (`HL:717-726`) and h2 on first `character_sample` symbols.
- Controls truncated to the Voynich **token** count (34,175 words), not symbol count (`HL:781`).
- Reported (Table 6): Voynich collapsed 3.98 / 2.69 (perplexity 6.45); decomposed 3.89 / 2.32 (4.98);
  Pliny 4.01/3.51; Celsus+Caesar 3.99/3.47; Culpeper 4.16/3.52; Italian 4.01/3.45. Within-token h2: Voynich 2.43,
  controls 3.10-3.21. 300 contiguous 141,310-symbol windows per control: min 3.379.
  Naibbe(Caesar) 3.98/2.71 collapsed, 3.86/2.34 decomposed; Naibbe(Pliny sample) 3.99/2.71, 3.87/2.34;
  self-citation 3 seeds h2 2.64/2.57/2.70 collapsed (2.22/2.10/2.22 decomposed). Latin narrative h2 3.44 (Table 7).
- Note: Table 7 "h2" for Naibbe uses `reproduce_naibbe_control.py:242-270` (`voynich_entropy_tokens`,
  `entropy_row`) which reuses HL estimators.

### Adjacent token-identity order share — `ST:152-205`
- Corpus (C), collapsed tokens. Keep 2,000 most frequent types, others -> `<other>`; lines with <2 tokens dropped.
- MI = H(prev) + H(next) - H(pair), where H(prev), H(next) use the marginals **over pair positions**
  (`ST:152-174`); bigrams only within a line.
- Null: within-line random permutation, `random.Random(20260810)`, 100 shuffles (`ST:188-194`).
- share = (MI_obs - mean MI_null) / H(T), where **H(T) is the unigram entropy of the capped/recoded token stream**
  (`ST:164`, `ST:203`) — "capped token entropy" (paper §2.2), not raw token entropy.
- Reported (Table 3): Voynich 0.0661 bits, 0.79%; weak-spaces-merged 0.0438, 0.54%; Latin narrative 4.00%,
  English 9.18, French 9.72, German 4.81, Italian 6.18, Latin medical 3.59, Latin botanical 2.02, English herbal
  9.55, Species Plantarum 15.81%. Caps 250/500/1000/2000/4000: 2.35/1.89/1.45/0.79/-0.08% (lowest control
  3.03/2.77/2.51/2.02/1.65%). LOQO 0.48-0.83%. Currier A -0.49%, B +0.37% (30 shuffles).
  Naibbe(Caesar) 1.25%, Naibbe(Pliny) 1.06%; self-citation 0.47/0.59/0.49%.
- FLAG: `EO` recomputes the same statistic with a numpy shuffle (`EO:394-407`, seed 20260816) and gets
  0.067 bits / 0.81% (Table 4/11) vs 0.0661 / 0.79% (Table 3) — the RNG path matters at the 2nd decimal.
- A third implementation `UP:289-319` (`order_info`, seed 7, 60 shuffles, `<unk>`) is used for E2/syllabic
  tables (Table 12: Currier A -0.53%, B +0.41%).
- Controls are wrapped to the exact Voynich line-length sequence (`ST:127-136`); catalogue keeps records.

### Edge-glyph coupling — `EO:180-237`, `EO:354-431`
- Last glyph of token t -> first glyph of token t+1, **within lines only** (`same_line`, `EO:211`); collapsed glyphs
  (raw EVA as sensitivity). Plug-in MI with marginals over pair positions (`EO:232-237`).
- Excess = MI_obs - mean of 100 within-line shuffles (`np.random.default_rng(20260816)`, `EO:394-400`); share =
  excess / H(first glyph) where H is the **marginal over all tokens** (`EO:365-368`), not over pair positions.
- Reported (Tables 4/11): Voynich 0.197 bits / 5.7% (obs 0.218 before correction; y->q contributes 0.097);
  weak-merged 0.162/4.8%; raw EVA 0.188/5.9%; Currier A 0.137/3.9%, B 0.248/7.4%; controls 0.018-0.120 bits
  (0.4-2.9%); Species Plantarum 0.322/7.9%; Naibbe 0.006/0.2%; self-citation 0.006-0.009. Interior-only pairs:
  0.226 bits. Edit-1 ratio (adjacent tokens within Levenshtein 1, obs/shuffled): Voynich 1.12, prose 0.28-0.56,
  catalogue 2.57, Naibbe 0.82, self-citation 1.06-1.23. Also (b) last2->first2 0.243/4.3%, (c) id->first 0.199/5.8%,
  (d) last->id 0.167/2.0%.

### Hapax share — `ST:223-236`
- hapax_types / types on corpus (C) collapsed tokens (no cap). Voynich 69.7% (7,022 types, top-50 coverage 33.2%);
  merged 73.0%; controls 46.8-67.7%; Naibbe 40.5% (Pliny 41.7%); self-citation 58.9-60.4%.
- Note collapse does not change type identity counts (it is injective on [a-z]+ strings? — not guaranteed in
  general, but `T,K,...` are upper-case so no collisions with lower-case strings).

### BPE dependence trough — `UP:137-206`, driver `US`
- Corpus (D), decomposed EVA, 173,076 glyphs; controls truncated to the same glyph count (`UP:127-134`).
- BPE on word types weighted by frequency, merges never cross a token; tie-break `max(count, pair)`
  lexicographic (`UP:153`); stop if best count <2.
- Unit stream per line = concatenated units of the line's tokens; bigrams within lines **across tokens**
  (`UP:184-193`). D_k = H1(units) - H2 where H2 = H(pair) - H(prev marginal of the bigram table) (`UP:195-203`).
- Checkpoints 0,4,8,16,32,64,128,256,512,1024.
- Reported: D0 1.595, D64 1.045 (minimum; 88 types, 72,512 units, span 2.39), D128 1.119, D256 1.475,
  D1024 3.044. Currier A/B D64 1.058/1.137. Held-out-quire cross-fit 1.686/1.423/1.379/1.490 at 0/16/32/64.
  Collapsed-first: 1.311 (k0), 1.049 (k32), 1.046 (k64), 1.163 (k128). Latin 0.524 -> 1.235 at k64; verbose-2
  D64 1.095, verbose-1-3 1.124, homophonic 0.811. Naibbe min 1.040 at k64 (82 units, span 2.43); self-citation
  D64 0.649/0.856/0.675. Space-erased (corpus C, `SS`): D32/64/128/256 = 1.115/1.072/1.181/1.581 vs
  observed-token 1.102/1.049/1.139/1.500. Crossing at k64: certain 2.5% (661/26,447), uncertain 20.3%
  (477/2,350), all positions 60.0%.

### Separator "internality" (`,` vs `.`) — `HL:141-197`, `HL:225-235`
- PMI score s(a,c) = log2 p_int(a,c) / (p_int(a) p_int(c)), within-token bigrams on corpus (A), add-0.5 smoothing
  on every cell of the V x V table (V=34), marginals = within-token unigram distribution (position independent).
- I(b) = (mean s over pairs (last glyph left, first glyph right) at class b - s_random) / (s_internal - s_random);
  s_internal = mean over observed within-token bigrams; s_random = sum p(a)p(c) s(a,c).
- 95% CI: resample 16 quires with replacement, recompute everything, 1,500 draws, seed 20260808 (`HL:200-222`).
- Reported (Table 5): uncertain 0.494 [0.464, 0.524] n=2,409; first-of-line 0.099 [0.052, 0.145] n=3,834;
  mid-line 0.064 [0.002, 0.146] n=21,836; certain 0.029 [-0.032, 0.111] n=27,073; line break -0.036
  [-0.072, -0.002] n=3,634. Edge-composition null: uncertain 0.177 (residual 0.317). Raw units: within-token
  +1.72 bits, random -2.80. Currier A/B uncertain 0.494/0.503.
- Line breaks: last valid token of line -> first valid token of the next line on the same page, skipped when the
  next line has unit marker `@` (paragraph start) (`HL:125-137`).

## 4. Control corpora shipped in VU

`VU/data/voynich-units/latin/` (Caesar BG parts 1-3, Celsus De medicina parts 1-5, Tesserae `.tess`),
`herbal/` (Pliny NH books 16-30 `.tess`, Culpeper `culpeper_en.txt` PG 49513), `italian/` (PG 26166, 27608);
`BND/decipherment_attack_v5/latin_controls/` (caesar_la, caesar_la2, Species Plantarum species1/2);
`BND/decipherment_attack_v6/lm_corpora/` (caesar_la, caesar_la2, lm_english, lm_french, lm_german, lm_hebrew,
lm_italian); `BND/decipherment_attack_v10/zh_corpora/` (zh_bencao, zh_sanguo); `VU/data/controls/naibbe/`
(Greshko tables, Pliny ciphertext + respaced plaintext, modified-MIT licence); `VU/data/controls/selfcitation/`
(selfcite_seed1-3.txt). Plus voynichese.com token boxes (`morphometry_voynichese/voynichese_boxes/*.js`, 223 folios)
and direct-pixel CSVs.

## 5. Running the drivers (from README; not executed here)

Python 3 (no version pin; uses `X | None` typing so >=3.10), `numpy>=1.26 matplotlib>=3.8 pandas>=2.0 pypinyin`;
opencv only for raw ink re-measurement. Run from `VU/`:
- Fig 1 / order + hapax: `python3 analysis/reproduce_scale_transition.py voynich_decipherment_repro_bundle --public-data-root data/voynich-units [--shuffles 10]`
- internality + entropy: `python3 analysis/reproduce_headlines.py data/voynich-units --v101 data/v101/voyn_101.txt --output figures [--bootstrap 100]`
- BPE: `python3 analysis/reproduce_unit_scale.py voynich_decipherment_repro_bundle --output figures [--partitions 10]`
- edge: `python3 analysis/reproduce_edge_order.py voynich_decipherment_repro_bundle --public-data-root data/voynich-units`
- space erasure: `python3 analysis/reproduce_space_sensitivity.py voynich_decipherment_repro_bundle [--randomizations 50]`
- also `reproduce_naibbe_control.py`, `reproduce_selfcitation_control.py`, `reproduce_dialect_linestart.py`,
  `reproduce_unit_inventory.py`, `reproduce_cipher_calibration.py`.
All accept `--json-output`. Runtime not stated; BPE drivers are pure-Python O(merges x types) and the edge
driver builds per-line Levenshtein tables — expect minutes, not seconds (estimate; unmeasured). WARNING: drivers
do `sys.path.insert` into bundle folders and import modules from there — run only with `-I`-style isolation or
reimplement; per task rules nothing was executed.

## 6. Paper vs code disagreements / ambiguities (voynich-units)

1. `<->` fusion of tokens (§2) — not described in the paper.
2. `{...}` ligature content deleted — not described.
3. Entropy stream keeps `@nnn;` digits/semicolons and `'` as glyphs (47 types) — paper only says "clean tokens".
4. "Primary paragraph loci" in the paper = any locus type starting with `P` in code (P0/P1/Pt/Pc/Pr...).
5. Three different cleaners (A-D above) give 3,880 / 34,175-token / 3,950 / 173,076-glyph corpora; the paper's
   Table 2 acknowledges different counts but not that one drops tokens and another drops whole lines.
6. Order share at 2,000 cap: 0.79% (ST, python `random`) vs 0.81% (EO, numpy) for the same statistic.
7. Share denominators differ: order share / capped token entropy (H over all tokens incl. `<other>`), edge share /
   marginal entropy of first glyph over all tokens, MI marginals over pair positions.
8. Paper says Timm's Java generator is "MIT"; the Zenodo record lists licence `other-open` and the archive has
   no LICENSE file.
9. "Glyph" in h2 crosses token and line boundaries; BPE stream bigrams cross tokens but not lines; edge MI is
   within lines; internality line-break pool crosses lines within a page.
10. Paper says weak-merge 2,352 separators vs strict-corpus uncertain total 2,350 in Table 8 (minor, different
    filters).

## 7. currier-signatures (Parisel, arXiv 2604.19762) — compare-only, no licence

`vendor/compare-only/currier-signatures` @ 5d50101b. Entry: `python3 verifier.py --calibrate-only --language A|B`,
`python3 verifier.py --words FILE --language A` (README). `verifier.py:30` imports `signatures_v27 as ev`
(the voynich-scribe README says older checkouts needed `sed s/signatures_v26/signatures_v27/`; this commit is fixed).
Input: its own `RF1b-e.txt` (sha256 15205290..., **differs from our data/raw/RF1b-e.txt e7d3238e...** — not diffed yet).
Tokenisation (`verifier.py:152-191`): `<->` -> `.` (a separator — opposite of voynich-units), split on `[.\s]+`,
**`,` is deleted so uncertain spaces are joined**, `{}$!?*%=` deleted from tokens, keep tokens with `len>1` and
`isalpha()`; "sentence" = one IVTFF line (all locus types, labels included). Graphemes: greedy longest match
against an STA1-derived inventory (`verifier.py:43-67`). Currier A/B from a hard-coded folio map
(`verifier.py:71`, `build_folio_language_map`), folio suffixes stripped (f85r1 -> f85r).
Four signatures (paper §3.5, Table 1; functions `signatures_v27.py:429` bilateral, `:461` MI, `:475` Zipf):
- Sig1 ES: share of word boundaries where the left word ends in an end-preferring grapheme and the right starts
  with a start-preferring one (classes from a 2:1 initial/final count ratio, §3.3). A 71.0% [56,86], B 64.3% [50,79]
  (paper text says 64.1% — internal inconsistency).
- Sig2 bilateral positional extremity: presence of both start- and end-extreme graphemes (A Se=3 Ee=3, B Se=3 Ee=7).
- Sig3 cross-boundary MI (last n graphemes -> first n of next word; MI = H(target) - H(target|cond)): A 0.5856
  (threshold >=0.29), B 0.4980 (>=0.25). Whole-corpus MI 0.230 bits (Table 3; class part 0.007, within 0.223,
  after shuffle 0.049). These "MI" values are on a different scale from voynich-units' 0.197/0.218 bits
  (graphemes STA1-greedy vs collapsed EVA, labels included, commas joined, no shuffle correction in Sig3 ref).
- Sig4 boundary-distribution shape: Zipf fit R2/CV of boundary-pair frequencies; A Zipfian (R2 0.863, CV 1.45),
  B Intermediate (R2 0.805, CV 1.53; text elsewhere 0.789/1.63). Pass = same shape or both non-Plateau.
- Corpus sizes 9,892 (A) / 19,640 (B) words; full 37,016 words / 5,820 sentences. Reference computed on 10 chunks.

## 8. voynich-scribe (Quadrada) — MIT

`vendor/voynich-scribe` @ 87ad30da. Python >=3.11, numpy/pandas/scipy. Battery: `scribe/measures.py`
`evaluate()` (`:72-297`) — 88 measures (README): repetition at several distances, same-page twins, line
start/end forms, paragraph forms, page/sheet habits, entropies, Zipf, word lengths, long-range page
similarity, bursts, gallows-initial words, first/last-line register, what follows p/f, line-end closure.
Pass = within 25% of real value, mean of 5 seeds (`compare()` `:310`). Real text loaded from its own
`df_lines_ZL3b_strokes.csv` (built by `build_df.py` from its ZL3b copy, CRLF, text-identical to ours):
paragraph loci only, `<->` -> boundary `#` (separator), `[a:b]` -> a, **`{..}` content kept** (third convention),
`,` deleted (uncertain spaces joined), tokens restricted to glyphs `abcdefghiklmnopqrstyj` (`measures.py:12-30`).
Generator: `cd scribe; python3 manuscript.py 1 2 3 4 5` (seeds as argv, writes `manuscript_out/`, 8 s/seed);
`python3 compare.py` (~10 min), `python3 holdout.py` (odd->even folios). Reports 81/88 measures; passes all four
Parisel signatures. Not executed.

## 9. Naibbe cipher (Greshko) — modified MIT (cite paper)

`vendor/naibbe-cipher` @ 5145f526 (44 files with backslashes in their names under
`figure_utils/gaskell_bowern_2022/data/cleaned/` could not be checked out on Windows; excluded via sparse checkout).
Encoder `naibbe.py` (Python + pandas): reads `references/naibbe_tables.csv` (`:62`; 23 letters x 6 tables x
unigram/prefix/suffix), constants `RESPACING=17` (unigram prob 17/36; 18 = 50/50), `USE_78_CARD_DECK=False`,
`SPACE_REMOVAL_RATE=0.03`, `UNAMBIGUOUS=True` (`:39-42`). Respacing (`:82-96`): delete spaces, then left to right
take 1 letter with prob 17/36 (always at line end) else 2. Deck dealt per draw (`:73-79`). Paths hard-coded in
`__main__` (`:215-218`): input `input/examples/divina_commedia.txt`, writes `encrypted/`, `respaced_plaintext/`.
No seed is set (unseeded `random`). Shipped plaintexts: `input/examples/divina_commedia.txt`, `nathist_book16.txt`
(Pliny NH XVI); shipped ciphertexts in `encrypted/`. Also `naibbe_v2.py` (stricter ambiguity rule),
`naibbe_cv_vc_reuse.py`, `voynichesque.py`, `decrypt_naibbe.py`. voynich-units re-implemented it
(`VU/analysis/reproduce_naibbe_control.py`, deviations listed there `:63-85`).

## 10. Timm self-citation generator — Zenodo 2531632 (licence "other-open"; no LICENSE file)

`vendor/timm-selfcitation/TorstenTimm-SelfCitationTextgenerator-9e98c91/`. Java 1.8 (Maven `source/pom.xml`,
main class `de.voynich.text.SelfCitationTextGenerator`, log4j 1.2.17 dependency). Invocation:
`cd executable; java -jar text-generator.jar` (`start.sh`), configured by `executable/conf.properties`
(lines_to_create 1200, max_line_length 55, lines_per_page 29, ...). Ships one sample output
`executable/generate/vms_generated.txt`. The jar is an untrusted binary; rebuild from `source/` if ever run.
voynich-units did not run it: Python port in `VU/analysis/reproduce_selfcitation_control.py`, outputs
`VU/data/controls/selfcitation/selfcite_seed{1,2,3}.txt`.

## 11. voynich-data (Chelednik) — MIT

`vendor/voynich-data` @ ecd4c814; its cached ZL3b-n.txt has the **same sha256 as ours** (bf5b6d4a...).
Release report (`output/eva_lines_build_report.json`, `output/eva_words_report.json`): 227 pages, 5,385 loci
(4,130 paragraph, 1,029 label, 84 circle, 142 radius), 740 paragraphs, 39,018 words of which 35,056 in paragraphs,
2,748 uncertain spaces, pages by language A 114 / B 83 / unknown 30. Agreement with the papers:
- voynich-units: 34,175 entropy tokens and 3,880/3,950-line corpora are subsets of the 4,130 paragraph loci /
  35,056 paragraph words after their dropping rules (§2); A/B page counts 114 (A) match the paper's A.7 "1,416 A lines
  on 114 pages"; B 82 pages in the paper vs 83 in voynich-data (one B page has no qualifying lines?) — not verified.
- Parisel: 37,016 words from RF1b-e incl. labels vs 39,018 ZL words — different transliteration and filters.
Not checked: whether voynich-data treats `<->` as a separator (it records `drawing_breaks`), and an exact
token-by-token reconciliation. Its parser code was not run.

## 12. Implications for our own tokeniser (for the PI / prereg/TOKENISATION.yaml)

Four repos, four conventions for the same markup: `<->` fused (VU) vs separator (Parisel, scribe); `{..}` deleted
(VU) vs kept (scribe) vs stripped braces only (Parisel); `,` kept as separator class (VU) vs joined (Parisel,
scribe); `@nnn;` kept as glyphs (VU entropy) vs token dropped (VU other) vs line dropped (VU strict). To
reproduce VU numbers exactly, implement VU's cleaners A-D verbatim as a *compatibility mode*, separate from our
frozen tokenisation.
