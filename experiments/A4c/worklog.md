# A4c worklog
Task A4c-run (PI): execute prereg/A4c.yaml. Started 2026-12-02T09:19:01Z.
- build_controls.py: occitan/old_french nospace-novowel o4 built (A3 rule); fresh plants latin/italian/german
  m1_s410 (glyph+encryption seed 410, plaintext from line 2*len//3): round trip 1.0, decoded == plaintext, reparse
  identical, 0 fallbacks; italian hapax .693/4417, german .708/4625 (german q dropped, 0.007%).
  5 fresh nulls from fit paragraph loci (105 pages, 17,532 tokens): a4c_tokmarkov_r0..2 rng [408,410,r]
  (reviews/A3 fit_chain/sample), a4c_glyphmarkov_r0..1 rng [408,411,r]. Manifest controls_manifest.json.
- run.py: prereg hash check (hard2/robust/classes match prereg), 13 models, config o4 (lm3 = o3, lm = o4),
  specs controls = 556 runs (3 plants x {true + 2 wrong} keep + 5 nulls x 13 models x {keep, drop}; x 2 folds x 2
  seeds), ms = 104 runs. First input = small PROBE (30 pages, short config) for the runner's 120 s smoke, discarded.
  Wrong models: latin -> german, italian; italian -> german, latin; german -> latin, hebrew (as round 2).
- Batch 1 launched (log run_controls.log).
- Batch 1 job A4c-controls-102522: probe 1 + 556 ok, 0 failed; actual 1.40 USD (upper bound 1.57), wall 1120 s.
- power.json: fresh plants K latin 0.808, italian 0.831, german 0.721 (3/3 pass); wrong max 0.300 (0/6);
  130 null pairs max 0.286 (tokmarkov_r1 x old_french_nv keep), 0 undefined, 0 pass. CONDITION HOLDS.
- Batch 2 (manuscript fit pages, 104 runs) launched after power.json was written (log run_ms.log).
- Batch 2 job A4c-ms-104531: probe 1 + 104 ok; 0.27 USD (upper 0.47). analyze -> table.jsonl, verdict.json.
  26 K all defined, max 0.225 (occitan_nv/keep); none > 0.575 -> verdict killed (within-reach languages).
  No decoded text or key printed. summary.md written. No confirmation step run.
