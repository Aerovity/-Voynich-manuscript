# RESULTS — lab notebook

Append-only, dated. Negative results get the same prominence as positive ones. Every entry names the pre-registration, the split, the controls, the data hash and the commit. How each result was produced is in `log.md`.

---

## 2026-12-02 · Launch

No results yet. Baseline usage: weekly all-models 13%, Fable 1%. Modal spend $0.00.

Expectation recorded before any data was touched: a verified decipherment is unlikely (PI estimate under 1%); a new reproducible constraint or a surviving hypothesis family about 30%; a clean negative-results atlas plus reusable harness about 85%.

## 2026-12-02 · W1 (data) — first verified facts

- **Parser** (W1-a, verified by PI recount): ZL3b-n.txt parses with zero warnings and a byte-exact round trip. Literal reading: 227 pages, 5,385 loci (4,130 paragraph, 1,029 label, 84 circular, 142 radial), 39,026 tokens, 8,373 types, 52 bifolios. Joining uncertain spaces gives 36,278 tokens. Pages by Currier language and section: A-herbal 95, B-herbal 32, B-stars 23, B-balneo 19, A-pharma 16; zodiac 12, astro 8 and cosmo 7 carry no language label. Hands: 1 = 113 pages, 2 = 46, 3 = 33, 4 = 27, 5 = 7.
- **Reference conventions** (W1-b, read from `vendor/voynich-units`, not yet reproduced by us): the published profile uses paragraph loci only, joins tokens across drawing intrusions, deletes ligature groups, and its drivers use four slightly different cleaning rules (32,747 to 34,175 tokens). Published values to check against: h1 3.98, h2 2.69, token-order share 0.79%, edge-glyph coupling 0.197 bits (within lines), hapax 69.7%, separator internality 0.494 for the uncertain space against 0.029 for the certain one.
- **Licence**: voynich.nu states the transliterations are CC0 (roadmap page), alongside a general copyright footer.
- **Tokenisation and split frozen** in `prereg/TOKENISATION.yaml` before any statistic or decoding attempt was computed.
- No decoding attempt has been made yet.
