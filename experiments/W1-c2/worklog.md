# W1-c2 worklog — comparison corpora (Germanic, Slavic, Semitic, Greek, + Persian/Turkish)

Owner: linguist (W1-c2). Started 2026-12-02. Seed 408 where relevant (no randomness used in corpus building).
No Voynich data touched in this task.

## Log
- Read CLAUDE.md, docs/INTERFACES.md. Network check: GitHub raw OK; gutenberg.org HEAD -> 503 (retry-after 21600), so Gutenberg not used.
- Probed sources: Sefaria-Export (books.json index on GitHub, texts on public GCS bucket, per-version licence in JSON) OK;
  OpenITI 0450AH (GitHub) OK, Qanun 'completed' version (yml says 703,674 tokens); First1KGreek (GitHub) has Dioscorides
  tlg0656 and Galen tlg0057, CC BY-SA 4.0; ReF v1.0.2 (Zenodo 5793616) and ReM v2.1 TEI (Zenodo 13982324) downloaded.
- HistCorp (cl./stp.lingfil.uu.se) unreachable (HTTP 000, connection failed). cs.wikisource API search: only 19th-c.
  material surfaced, then HTTP 429 rate limit. Abandoned Czech.
- PI course correction mid-task: scope narrowed to German, Hebrew, Arabic, Greek. Czech, Polish, Persian, Turkish and
  the Nahuatl/Manchu/pinyin availability notes DROPPED (not written).
- Wrote src/voynich/lm/normalise_nonlatin.py + tests/test_normalise_nonlatin.py (12 tests pass; one test expectation
  of mine was wrong at first: w is not merged with u; fixed the test, not the code).
- Wrote scripts/fetch_corpora_other.py (stdlib only; `uv run python scripts/fetch_corpora_other.py [de he ar grc]`).
- Greek first run: TEI source newlines split sentences and a hyphenated word; fixed (collapse whitespace, join `-<lb/>`),
  and added Galen tlg076 to pass 300k. Results:
  - he: 644,092 tokens, 3,278,524 chars, 7 works, medical share 0.0094 (only MT Human Dispositions flagged; only its
    ch. 4 is actually medical, so the true share is lower), astronomical: MT Sanctification of the New Month, Gersonides.
  - ar: 703,654 tokens, 3,806,326 chars, Ibn Sina Qanun only, medical share 1.0.
  - grc: 371,975 tokens, 2,312,501 chars, Dioscorides x2 + Galen x2, medical share 1.0 (1st-2nd c. CE, not medieval).
- Decisions: Hebrew/Arabic get no norm_novowel.txt (consonantal scripts). Greek alphabet = Beta Code letters (24).
  OpenITI licence recorded as CC BY-NC-SA 4.0 per OpenITI release practice but NOT re-verified (no LICENSE file in repo).
  Orchot Tzadikim version is CC-BY-NC.
- No randomness used; no Voynich data or LOCKED pages touched. Modal cost $0.
- German first full run was very slow: sorted access into a .tar.gz re-decompresses on every backward seek. Killed it;
  now streams members in archive order (51 s). Result de: 1,169,709 tokens, 6,208,702 chars, 79 texts (ReF 70 + ReM 9),
  medical share 0.092 (Iatromath. Hausbuch 1443, Hortus sanitatis 1485, Buch der Cirurgia 1497, Ulmer Wundarznei,
  ReM Arzneibuecher + Bartholomaeus), astrological: Hausbuch, Mondbuch, Practica 1496, Tegernseer Prognostica.
  Centuries: ReF 14th c. 22 texts, 15th c. 48; ReM 11th-13th c. 9 (medical only). Not trimmed to 300k (not chased; it is
  simply what the 14th-15th c. prose selection gives).
- Alphabets: de 24 (novowel 18), he 22, ar 30, grc 24 (novowel 17). Observed alphabets equal the declared ones.
- Full suite: tests/test_normalise_nonlatin.py 12/12 pass; tests/test_scaffold.py has 3 failures
  (test_load_pages_not_built_yet[...]) unrelated to this task (data built by another worker). First full-suite run showed 16
  failures, second run 3 -- other workers are editing concurrently; not investigated.
- Final hashes are in each SOURCE.json (norm_sha256, per-file sha256).
