# W1-c1 worklog — western Latin-script comparison corpora (linguist)

Seed: not applicable (no sampling; deterministic fetch + normalisation). Times UTC, 2026-12-02.

## Decisions
- Normaliser `src/voynich/lm/normalise.py` (stdlib only): NFC, special letters folded (ae/oe, long s, thorn, eth...),
  NFKD diacritic strip, lower-case, apostrophes deleted with no space (`l'amore` -> `lamore`, scribal practice),
  v->u and j->i for every language (English control included), everything not a-z -> space.
  `vowels=False` deletes a e i o u y after the merges (so consonantal u/i go too); words left empty are dropped.
  `&` and Tironian et are dropped as non-letters (not expanded); suspensions are not expanded (`dñs` -> `dns`).
- Units: split on newline and . ! ? ; : (abbreviation periods split sentences too; accepted).
- Latin `ae`/`e` spelling variation (classical vs medieval editions) is NOT normalised: only u/v, i/j as specified.
- Wikisource fetched through the MediaWiki parse API (rendered HTML, because some pages transclude); HTML
  extractor drops headings, tables, <sup> notes, navigation/header templates, page-number spans and link-only
  list items (indexes). Editorial subpages (Index, Note, Introduzione, Appendice, Taula, ...) skipped by title.
  Uppercase-roman-numeral-only lines and "(p. N)" page refs removed. Line-break hyphenation re-joined.
- Gutenberg main site was down for maintenance (HTTP 503); used the official PGLAF mirror gutenberg.pglaf.org.
- Perseus canonical-latinLit checked (CC BY-SA 4.0; Pliny phi0978, Celsus phi0836) but the same works on Latin
  Wikisource are split per book, which makes selecting Pliny XII-XXXII simple; Wikisource used instead.
- UD_Latin-LLCT (8th-9th c. charters) not used: wrong period/register. thelatinlibrary.com and corpuscorporum.uzh.ch
  unreachable from this machine (connection failure, curl code 000) — not pursued.
- Occitan: oc.wikisource does not exist; multilingual wikisource.org search returned nothing usable. Only source found:
  Chanson de la croisade albigeoise (Meyer 1875, Occitan text) on fr.wikisource. Shortfall reported.
- Italian Lombard sample (Bonvesin) goes to `italian/norm_lombard.txt`, not `norm.txt`. No Venetian source found
  (Wikisource search throttled; two attempts).
- Culpeper cut at the transcriber's notes appendix; the book's own herb index at the end is kept (period text).
- Medical flag = medical/herbal/pharmaceutical/astrological register. Brunetto Latini's Tesoro (astronomy, natural
  philosophy) and Albertus De animalibus are flagged false (natural philosophy, not medicine).

## Commands
- `uv run pytest -q tests/test_normalise.py`
- `uv run python scripts/fetch_corpora_west.py --lang english old_french` (smoke, foreground)
- background, one process per wiki: `uv run python scripts/fetch_corpora_west.py --lang {latin,italian,catalan,occitan}`
  logs in `experiments/W1-c1/fetch_<lang>.log`
- after patches: `uv run python scripts/fetch_corpora_west.py --offline` (rebuild norm files from raw/)

## Errors / issues
- System Python 3.11 urllib failed on HTTPS (certificates); project Python 3.13 (uv) fine.
- Wikimedia API answered with Retry-After ~35 s when three wikis were fetched in parallel (limit is per IP);
  the script honours Retry-After.
- First patch attempt via heredoc failed on escaping (no file change); redone with Edit.

## Second phase (after coordinator re-prioritisation: Latin, then Italian, Catalan only if cheap)
- Wikisource throttling (429, Retry-After 19-56 s, also on the REST endpoint) stalled the serial fetch at Pliny;
  stalled processes killed, the partial `.part` file deleted. (One kill attempt matched its own shell; harmless.)
- Every Latin/Italian/Catalan Wikisource source is now optional (`--all`). The default run uses Perseus (GitHub raw),
  UD (GitHub raw) and the Gutenberg PGLAF mirror. Raw files are written as `.part` and renamed when complete.
- Latin: Pliny NH books 12-32 (Perseus phi0978.phi001 lat2) and Celsus books 1-8 (Perseus phi0836.phi002 lat4/5/6,
  deduplicated by book) = medical subset; UD ITTB and UDante = general. TEI note/head/bibl/app etc. dropped.
- Italian: Matteo Villani, Cronica vols 1-5 (Gutenberg 69898-69902), cut to body (first LIBRO/CAPITOLO .. Nota del
  Trascrittore), LIBRO/CAPITOLO header lines dropped. No Lombard/Venetian sample (Bonvesin is Wikisource-only, optional).
- Catalan: SKIPPED (all sources Wikisource-only); catalan/SOURCE.json lists them as not_fetched.
- test_no_vowels: the test's expected value was wrong ("iuuenis" with vowels removed is "ns"); test fixed, 11 passed.
- Sanity check: char-trigram add-k (k=0.1) held-out perplexity, 90/10 line split, seed 408, 200 bootstrap resamples:
  experiments/W1-c1/char3_sanity.json (script in session scratchpad; a sanity check only, not the W1-d LM).
- Final: `uv run python scripts/fetch_corpora_west.py --offline` rebuilt every norm file and SOURCE.json.
