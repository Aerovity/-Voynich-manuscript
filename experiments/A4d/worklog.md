# A4d worklog
Task A4d-run (PI): execute prereg/A4d.yaml (f3aa350). Started 2026-12-02T10:20:49Z. Validation call 1 for leaf A4d.
- build_controls.py: scope skeletons (dev paragraph loci): B 57 pages / 15,919 tokens / 1,686 loci / 14 bifolios
  (types 3,817, hapax .687); A 82 / 8,552 / 1,188 / 20 bifolios (types 2,718, hapax .710).
  12 plants plant_naibbe_hard_{latin,italian,german}_m1_s41{2,3}_{B,A}: round trip 1.0 and decoded == plaintext
  asserted before pouring; reparse and bifolio ids identical. Plant types/hapax: B 4,536-4,938 / .684-.707;
  A 2,904-3,120 / .716-.729 (setting m1 gives more types than B's own 3,817). Plaintext starts at 0.15/0.30 (B)
  and 0.40/0.80 (A) of each corpus; no overlap with earlier starts (asserted).
  10 nulls a4d_{B,A}_tokmarkov_r0..2 rng [408,420+s,r], glyphmarkov_r0..1 rng [408,422+s,r] (s=0 B, 1 A).
- run.py: controls 1,136 runs; ms 208 runs. Batch 1 launched (log run_controls.log).
- Batch 1 job A4d-controls-112926: 1,136 ok + probe; 2.28 USD measured (upper 2.51), wall 1787 s.
- power.json: B TESTABLE (6/6 plants pass, K .747-.858; wrong max .253; 130 nulls max .325; 0 undefined).
  A NOT TESTABLE (3/6 pass: italian .764/.789, latin_413 .824; german .162/-.067 and latin_412 .053 fail with
  accuracy .09-.45; wrong max .364; nulls max .359).
- Batch 2 (manuscript, both scopes, 208 runs) launched after power.json (log run_ms.log).
- Batch 2 job A4d-ms-120111: 208 ok + probe; 0.43 USD (upper 0.58). analyze -> table.jsonl, verdict.json, summary.md.
  B: max K .263 (italian_nv/keep) -> killed_for_scope. A: max K .278 (occitan_nv/keep) -> not_testable.
  Total cost 2.71 USD. No confirmation run; no decoded text printed.
