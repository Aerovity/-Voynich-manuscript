# A6-dev worklog (word-internal position-table cipher; plants and nulls only)

No manuscript page loaded at any point (no call to voynich.data.load_pages). Seed 408 throughout.

## 1. Reading (turns 1-8)
robust.py, homophonic.py (_Problem, spaces="fixed"), classes.py (roles 0/1/2 only, BOS=3), cell.py
(cell_job, inner_split), plants.py (fill_skeleton, collision-free inventory), A5-dev results, W2-h2 summary,
reviews/A3/keyagree.py (halves(): bifolios permuted with seed 408; agree(): frequency-weighted, chance, kappa).

## 2. Cipher family (new file src/voynich/ciphers/wordint.py)
Design decision: the 23-glyph collision-free inventory (glyphs of plant_homophonic_latin, verified with
reparse_failures order 3) cannot host 4 disjoint tables of 17-24 letters with single glyphs, so every code is
exactly 2 composite glyphs; the FIRST glyph belongs to the table's own glyph group (4 disjoint groups of 5-6
glyphs), the second is any glyph. Codes unique across tables. Variant a: 1 code/letter/table; b: 2-4;
c: b on vowel-stripped plaintext (VOWELS = aeiouy as voynich.lm.normalise; empty words dropped).
Consequence: token length = 2 x word length -> fingerprint far from the manuscript (see results).

## 3. Plants (experiments/A6-dev/make_plants.py -> plants/)
Skeleton: data/processed/plants/plant_naibbe_latin.pages.json (111 fit-skeleton pages, 19,432 tokens).
Plaintext data/corpora/<lang>/norm.txt, words restricted to the LM alphabet (spaced or spaced-novowel o3),
seed 1 starts at line 0, seed 2 at the corpus middle. All 12 plants: round trip through EVA re-parse 1.000.
Fingerprint distances 22-63 (plants/fingerprints.json).

## 4. Solver (src/voynich/solvers/wordint.py), tests/test_wordint.py
Pilot on wordint_a_latin_s1 fold 0 (spaces fixed, page-joined, chunk 2, start tags, 88 units):
- annealer 2 restarts: acc 0.548; true-key training objective 95,605 > found 91,018 -> SEARCH failure.
- annealer 16 restarts: all restarts converge to 91,018 or below (same degenerate optimum: tags 1-3 collapse onto
  a few letters, the 4+ table mostly right). t0 in {3, 1, 0.3, 0.1}: no improvement.
- class-start (K = letters+1+3): 91,018 again.
- polish from the true key: 97,181 (92% of units unchanged) -> optimum is near the truth; landscape is the problem.
- Added method "em": batched Baum-Welch with the fixed bigram marginal of the spaced o3 model (power 2), space
  state clamped, then polish. Pure numpy -> slow (pilot running in background).
Toy test with a random Markov 7-letter language was not identifiable (found key beat true key on the LM term);
replaced with text sampled from the Latin dense model.
- EM (6-12 starts, rows cut at 120 units): same optimum 91,012 (acc 0.548). Diagnosis (dbg on fit side of the plant):
  found key LM term -309,098 vs true -312,046 (found BETTER), channel term 400,116 vs 407,565 (true better). The
  order-3 spaced model cannot see past two letters, so the first 3 position tables are re-mapped onto frequent word
  beginnings ("con", "per", "cor"); the 4+ table is solved. This is a property of the o3 objective (an LM-term
  identifiability problem rescued only by the channel term), and the search cannot climb out.
- FIX: spaced ORDER-4 model (latin.spaced.o4): plant a latin s1 fold 0 annealer 4 restarts -> acc 1.000
  (1/4 restarts reach the true-key objective 140,440). o3 + max_homophones 4 -> 0.703; plant b, o3 + max_hom 16 -> 0.602.
  Decision: main runs use the spaced o4 model; vowel-less o4 models are not in data/processed/lm_dense, so
  run_batch.py builds them (same split_lines seed 408 / 10% held out, alphabet of the o3 novowel model) into
  experiments/A6-dev/lm/ (latin, italian, german).
- Batch: run_batch.py (74 jobs, 4 processes, 10 annealer restarts, harness controls on main / cut56 / tokmarkov runs).
