# A4d-dev worklog (plants and nulls only)
Task A4d-dev (PI): size power and two-key power of the pinned A4c pipeline (hard2 config o4; K = foldpair.key_kappa).
- Page METADATA only (paragraph_only of load_pages, counts; no text used): fit A 56 pages / 5,693 tokens,
  fit B 41 / 11,426; dev A 82 / 8,552 (nA = 82), dev B 57 / 15,919 (nB = 57). page_counts.json.
  Sizes: 57, 82 (nB, nA), 70, 90 (80 dropped: within 5 of 82). Plants have about 167 tokens/page (fit skeleton),
  so a 57-page plant cut has about 9.5k tokens vs dev B's 15.9k, and an 82-page cut has about 13.7k vs dev A's 8.6k.
- make_plants.py: two-key plants latin/italian (key A = seed-408 m1 tables; key B = all 48 tables generated with
  seed 411; seed-411 build_glyph_map would share the 6 vendored tables, about 84% of deck use). First run was too slow
  (readings() recomputed per page); fixed to once per key.
- Two-key plants built: round trip per key 1.0, reparse identical, 0 fallbacks; 55 of 105 pages under key B;
  hapax/types 15k latin .713/5158, italian .717/5060; 59% of key-B strings also occur in key A (with other
  letters); about 5% of token types have two readings.
- run.py: 448 runs (plants 6 x sizes 57/70/82/90 x {true, wrong}; nulls 3 x 4 sizes x 5 models; two-key 2 x 2
  models at 105 pages; x 2 folds x 2 seeds). Random subsets rng [408, n] (a 57-page subset is not nested in larger
  ones). Pinned hashes are checked by A4c run.check_hashes. Probe input first. Launched (log run.log).
- Job A4d-dev-110227: 448 ok + probe; 1.04 USD (upper 1.26), wall 895 s. analyze -> analysis.json, results.md.
  Size: true plants passing 0.575: 57p 3/6, 70p 4/6, 82p 5/6, 90p 6/6 (midpoint 0.545, margin 0.207). Null max per
  size .179/.289/.342/.267, wrong max .248/.291/.365/.338. Two-key: K latin .176, italian .261; acc .10-.14.
