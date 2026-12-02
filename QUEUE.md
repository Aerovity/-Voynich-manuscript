# QUEUE — task queue

Status: `todo / running / done / rejected / cut`. Estimates are revised after W1 measures the cost of a worker run.

| Task | Wave | Agent | What | Depends on | Est. Modal $ | Status |
|---|---|---|---|---|---|---|
| W0-S1 | W0 | general-purpose (Opus) | Python scaffold, stubs, tests, Modal check | — | <0.01 | running |
| W1-a | W1 | data-engineer | Full IVTFF 2.0 parser + tests (`src/voynich/ivtff/`) | W0-S1 | 0 | todo |
| W1-b | W1 | data-engineer | Fetch ZL3b, IT2a, RF1b-e, v101, legacy files, IVTFF spec; `data/MANIFEST.json` | W0-S1 | 0 | todo |
| W1-c | W1 | linguist | Comparison corpora, licence check, period normalisation | W0-S1 | 0 | todo |
| W1-d | W1 | linguist | Character n-gram language models per language | W1-c | 0 | todo |
| W1-e | W1 | cryptanalyst | Cipher-family library for plants, round-trip tests | W0-S1 | 0 | todo |
| W1-f | W1 | modal-runner | Modal wrapper with cost guard and per-job JSON | W0-S1 | <0.05 | todo |
| W1-g | W1 | data-engineer | Bifolio split (seed 408), locked file encrypted, split hash | W1-a, W1-b | 0 | todo |
| W2-* | W2 | statistician ×5 + 1 | Profile gate modules + reference driver | W1-g | <2 | todo |
| W3-* | W3 | statistician, cryptanalyst, generator-modeler | Harness: nulls, MDL, fingerprint, matched plants, power; freeze | W2 | <5 | todo |
