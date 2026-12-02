# W1-a: tokenisation conventions and their effect (ZL3b-n.txt)

Input: `data/raw/ZL3b-n.txt`, sha256 `bf5b6d4ac1e3a51b1847a9c388318d609020441ccd56984c901c32b09beccafc`.
Generator: `uv run python experiments/W1-a/make_reports.py` (numbers in `option_sweep.json`).
These are exact counts over the whole file, not estimates, so they have no CIs.
Every option is a field of `voynich.ivtff.tokenise.TokeniseConfig`. This file lists the
choices and their effect. It does not pick conventions. The PI freezes them in `prereg/TOKENISATION.yaml`.

**Default (`TokeniseConfig()`, the most literal reading): 39,026 tokens, 8,373 types**, 227 pages,
5,385 loci. Separators: 30,893 `.` and 2,748 `,` (a `<->`/`<~>` break counts as `.`).

One option changed at a time from the default:

| Option | Value | Tokens | Δ tokens | Types | Δ types | Notes |
|---|---|---:|---:|---:|---:|---|
| `uncertain_space` (2,748 `,`) | **separator** (default) | 39,026 | 0 | 8,373 | 0 | `seps` records `,` |
| | join | 36,278 | −2,748 | 9,446 | +1,073 | `or,y` → `ory` |
| | marker | 36,278 | −2,748 | 10,023 | +1,650 | `or,y` stays one token with the comma |
| `alternative` (817 `[..]`, 3 with 3 options, 6 with an empty option `[?:]`) | **first** (default) | 39,026 | 0 | 8,373 | 0 | spec 6.6: first = most likely |
| | second | 39,026 | 0 | 8,386 | +13 | |
| | drop_token | 38,217 | −809 | 7,982 | −391 | |
| | keep | 39,026 | 0 | 8,738 | +365 | bracket text kept verbatim |
| `ligature` (446 `{..}`) | **keep** (default) | 39,026 | 0 | 8,373 | 0 | |
| | strip | 39,026 | 0 | 8,363 | −10 | |
| `rare_glyph` (178 `@nnn;` in text) | **code** (default) | 39,026 | 0 | 8,373 | 0 | `@221;` kept as 5 chars |
| | placeholder | 39,026 | 0 | 8,348 | −25 | all codes → `*` |
| | char | 39,026 | 0 | 8,373 | 0 | one Latin-1 char per code (a bijection; changes only character-level stats) |
| | drop_token | 38,868 | −158 | 8,237 | −136 | |
| `unreadable` (230 `?`, 26 `???`) | **keep** (default) | 39,026 | 0 | 8,373 | 0 | |
| | drop_token | 38,876 | −150 | 8,235 | −138 | |
| `breaks` (764 `<->`/`<~>`) | **separator** (default) | 39,026 | 0 | 8,373 | 0 | spec: "implies a word space" |
| | line_break | 39,026 | 0 | 8,373 | 0 | splits loci into `id#1`, `id#2`, … (affects line-position stats only) |
| | ignore | 38,262 | −764 | 8,750 | +377 | glues the two sides together |
| `break_sep` | "." (default) / "raw" | same | 0 | same | 0 | only changes what `seps` records (`-`, `~`) |
| `kinds` | paragraph only | 35,075 | −3,951 | 7,269 | −1,104 | 4,130 loci |
| | label only | 1,199 | −37,827 | 870 | −7,503 | 1,029 loci |
| | circular + radial | 2,752 | −36,274 | 1,313 | −7,060 | 84 + 142 loci |
| `include_nonexistent` (`!` locator) | False | 39,026 | 0 | 8,373 | 0 | ZL3b has no `!` loci; IT2a has 1 |

Reference combination (shown for scale, not a recommendation): ligature=strip, rare=drop_token,
unreadable=drop_token, alternative=first, kinds={paragraph} gives 34,863 tokens and 7,059 types.

## What matters most
1. **Uncertain spaces** change the type count the most: up to +1,650 types (+20%) and −2,748
   tokens (−7%). Any word-level statistic (Zipf, type-token ratio, word-length distribution,
   vocabulary overlap) depends on this choice. Character-level statistics do not, except for
   word-boundary features.
2. **Locus kinds**: labels and circular/radial text make up 10% of tokens and 13% of types. Their
   word statistics differ from paragraph text (short labels, many hapaxes).
3. **Breaks `<->`**: ignoring them changes 764 token boundaries (+377 types).
4. **Alternatives / rare glyphs / unreadables** each move fewer than 1,000 tokens. drop_token
   removes about 2% of tokens. Keeping them leaves codes like `@221;`, `?` and `{` in the
   character inventory (see `charset_report.json`), and those inflate character-entropy and
   alphabet-size statistics unless they are stripped or mapped to one character each.

## Things the IVTFF spec does not explain (seen in the files)
- The header has a trailing field after position 18 (`#=IVTFF Eva- 2.0 M 5`, `EvaT … M 3`,
  `… D 9`). It is kept as `FileHeader.extra` but its meaning is not given.
- The apostrophe `'` is used inside ligatures (`{c'y}`) and also bare in words (24 loci in ZL3b,
  27 in RF1b, e.g. `qo'ky`, `e'a'iin`). The spec treats it as an alphabet character. It is kept
  as a glyph.
- One upper-case `I` in ZL3b, at f57v.3. It is kept as a glyph.
- 6 alternatives have an empty option (`[?:]`, `[?:a]` …). The lexer accepts this; `second` then
  gives nothing.
- 12 loci in ZL3b put a comment before `<%>` (f85r2: `<!N><%>…`), against spec Table 11 ("shall
  appear at the start of the line"). This is harmless.
- `@nnn;` also appears inside comments (`<!@254;>`), where it marks non-Voynich symbols. These
  are never tokenised.
- f101r2's page header is commented out (`# <f101r2> {$I=P …}`). The W0 scout counted it, which
  is why it reported 228 for $Q/$P/$I. The true count is 227.
- `$H=@` on f115r: the hand is set by the text tags `<@H=2>`/`<@H=3>`. `Page.hand` is `"@"`, and
  the value for each locus is in `IvtffLocus.tags`.
- RF1b-e uses 4,125 `@nnn;` codes (extended EVA). Under `rare_glyph=code` its character inventory
  is dominated by `@ ; 1 2 5`.
- `voyn_101.txt` is not IVTFF (no header, `<1r.1>` ids, CRLF, v101 alphabet). `parse_ivtff`
  raises `IvtffError` on it.
