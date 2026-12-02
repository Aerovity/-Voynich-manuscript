# log.md — audit trail

Append-only. The PI (main session) is the only writer. One entry per action, in order, UTC times. Nothing is edited or deleted afterwards; a correction is a new entry that points at the old one. `RESULTS.md` says what was found; this file says what was done. Worker detail lives in `experiments/<task-id>/worklog.md`, linked from the entry.

Entry types: `DECISION` · `DISPATCH` (worker sent) · `RETURN` (worker summary) · `VERIFY` (PI check) · `REJECT` · `COMMIT` · `PUSH` · `USAGE` · `MODAL` · `ERROR` · `NOTE`.

---

## 2026-12-02

**01:20Z · PLAN · pre-launch scouting (read-only).** Four read-only subagents: machine audit; GitHub repo and citation check; data-URL / Claude Code / Modal-pricing check; independent design review. Findings recorded in the approved plan and in the entries below. No files changed.

**01:38Z · DECISION · user decisions recorded.** (1) Fully autonomous: no stop-and-wait checkpoints; stop only at the Claude cap or the Modal cap. (2) Weekly reset 2026-12-06T16:59Z: no pause, budget counted cumulatively. (3) Push to GitHub after each verified wave. (4) Modal for anything heavy (over 5 min, over 4 cores, or any GPU). (5) Keep a full trace in `log.md` (this file).

**01:39Z · DECISION · deviations from `prompt.md`, with reasons.**
- Usage is read with the app's usage tool, not a statusline hook: the tool reports both bars (the statusline JSON has no Fable field) and the hook is undocumented in the desktop app.
- Modal rates corrected from modal.com/pricing: T4 0.000150, L4 0.000206, A10 0.000275, L40S 0.000553, A100-40 0.000608, A100-80 0.000747, H100 0.001192 USD/s; CPU 0.0000131/core-s and memory 0.00000222/GiB-s unchanged.
- `RF1a-n.txt` has moved; the current reference transliteration is `data/RF1b-e.txt`.
- voynich.nu shows a copyright line and no licence, so raw transliterations are not committed; a fetch script and SHA-256 manifest are.
- Repos with no licence (`danielgaskell/voynich`, `labyrinthinesecurity/currier-signatures`, `incrediblecrab/voynich-manuscript`) are compare-only. MIT repos may be vendored.
- Split stratified by Currier × section, hand as covariate (about 57 bifolios cannot fill finer strata).
- Added guardrails from the design review: rationed validation (3 calls per leaf, rounded scores), matched plants, BH/Holm corrections, at most 8 locked-test uses, frozen hashed harness, PI-committed pre-registrations, frozen tokenisation.
- Repo root is the working folder itself, not a nested `voynich-lab/`.
- The Zenodo self-citation generator is credited to Timm alone.
- The Schwartz PDF (bootloops.ai/voynich.pdf) exists but its title and author could not be machine-verified; its numbers are treated as claims to reproduce, not ground truth.

**01:41Z · USAGE · baseline.** Weekly all-models 13%, weekly Fable 1%. Reset 2026-12-06T16:59Z. Cap: 42% all-models (cumulative across reset), wind-down at 38%; Fable cap 30%. Row written to `.lab/ledger/claude_usage.csv`.

**01:41Z · NOTE · session effort.** The plan said to set this session to high effort. The app refuses a session changing its own effort, so the level stays as the user configured it (global setting `xhigh`). Workers are pinned to medium per spawn.

**01:41Z · NOTE · repo initialised.** `git init -b main`; remote `origin` = https://github.com/Aerovity/-Voynich-manuscript.git (public, no commits). Git identity already configured. Global `core.autocrlf=true`, so `.gitattributes` will force LF and mark `data/**` as binary-safe.

**01:42Z · NOTE · keep-awake granted** until the session has been idle for about 5 minutes.

**01:43Z · NOTE · spec saved.** `prompt.md` extracted verbatim from the research report (264 lines, citation markers stripped), SHA-256 `f1158272087d2b79abc874edf7fc7242d34fc62c6c68e7e4be4ce683c6408227`.

**01:45Z · NOTE · governance files written by PI.** `CLAUDE.md` (rules for every agent), `docs/INTERFACES.md` (types, data access, leaf protocol, result schema, commands, directory ownership).

**01:47Z · DISPATCH · W0-S1 scaffold.** Worker: general-purpose, Opus, medium effort (custom agent types not yet written at dispatch). Task: `pyproject.toml`, `uv sync`, `.gitignore`, `.gitattributes`, directory tree, stubs for `types/data/leaf/results/paths/run/verify`, `tests/test_scaffold.py`, Modal profile check and a sub-cent hello job. Owns: `pyproject.toml`, `uv.lock`, `.gitignore`, `.gitattributes`, `src/`, `tests/`, `experiments/W0-S1/`. Worklog: `experiments/W0-S1/worklog.md`.

**01:48Z · NOTE · agent definitions written by PI.** Nine files in `.claude/agents/`: data-engineer, statistician, cryptanalyst, generator-modeler, linguist, vision-analyst, modal-runner, replicator (all `claude-opus-5-5`, medium, `maxTurns: 40`; replicator `isolation: worktree`), red-team (high). Ledgers created: `.lab/ledger/claude_usage.csv`, `.lab/ledger/modal.csv`.

**01:50Z · NOTE · custom agent types loaded.** The app now offers all nine as spawnable agent types without a restart.

**01:51Z · ERROR · PI file writes interrupted.** Writes of `log.md`, `REGISTRY.md`, `QUEUE.md`, `RESULTS.md` were stopped by the user mid-batch. The user then said: "i want you to solve it so do you best to solve it with what you have". Writes repeated unchanged; plan and budget unchanged.

**01:53Z · NOTE · PI files written.** `log.md`, `REGISTRY.md`, `QUEUE.md`, `RESULTS.md`, `README.md`.

**01:56Z · DECISION · user clarified the goal.** User: "by real solution i mean solving the book and what it says". This is tier A of `prompt.md` (a fixed key decoding held-out pages to readable text). Consequence: within the priority-hypothesis budget, decoding families go first — H2-NOM (nomenclator + second key), H1-VH (respaced verbose-homophonic), H10 (A/B key-switch), H9 (label and illustration cribs), then calibrated solvers (H11) on whatever survives. H6-NEW (new meaningless generators) is reduced to one test, kept because it bears on whether there is text to read. Unchanged: profile gate, harness, held-out split, matched plants, red team. The PI told the user its estimate of tier A remains under 1% and that no untested "translation" will be produced.

**02:02Z · RETURN · W0-S1 scaffold.** Worker reported: Python 3.13.3 pinned; `uv sync` clean (numpy 2.5.5, scipy 1.18.1, pandas 3.1.2, scikit-learn 1.9.1, pyyaml 6.0.4, tokenizers 0.23.3, cryptography 51.0.0, modal 1.7.0, pytest 9.2.0; no torch); 26 tests passed; stubs for `types/paths/data/leaf/results/run/verify`; Modal profile authenticated; hello job (0.25 CPU, 256 MB, no GPU, no region) returned 4, under 60 s. It also created `.python-version` (not on its list; accepted, needed to pin Python). Gap it flagged: `voynich.modal_jobs.runner` does not exist yet (queued as W1-f). Cost: 113,568 subagent tokens, 22 tool uses, 4.3 min. Worklog: `experiments/W0-S1/worklog.md`.

**02:04Z · VERIFY · W0-S1 accepted.** PI ran `uv run python -m voynich.verify W0-S1`: `tests_pass: true`; the other checks are `null` with stated reasons (harness not frozen, no result, no prereg, locked audit format not defined yet). 54 files staged; credential scan of the tree found nothing.

**02:04Z · MODAL · W0-hello.** 0.25 CPU, 256 MB, under 60 s, one container. Upper-bound cost (60 s × (0.25 × 0.0000131 + 0.25 × 0.00000222)) = $0.0002. Ledger row written. Cumulative Modal: $0.0002.

**02:05Z · NOTE · `.gitignore` extended by PI:** `vendor/*` is not committed; `vendor/MANIFEST.json` records each third-party repo's URL, commit and licence.

**02:06Z · DECISION · user message.** User: "lets aim for that one percent solution you can do it". No change of plan: decoding families already hold priority 1.

**02:06Z · NOTE · PI fetches core raw files itself** (deterministic, removes a dependency between W1 workers): ZL3b-n.txt, IT2a-n.txt, RF1b-e.txt, voyn_101.txt from voynich.nu/data, and IVTFF_format.pdf. Hashes in the next entry.

**2026-12-02 01:49Z · ERROR · PI timestamps before this entry are estimates.** Entries stamped 01:42Z to 02:06Z above were written with times the PI estimated, and they run ahead of the real clock: the real time was 01:41:53Z at `git init` and 01:49Z when the raw-file download finished. Their order is correct; their minutes are not. From this entry on, every stamp comes from the system clock via `scripts/log.py`.

**2026-12-02 01:49Z · NOTE · Core raw files fetched by PI into data/raw (not committed).** SHA-256 and size: `ZL3b-n.txt` bf5b6d4ac1e3a51b1847a9c388318d609020441ccd56984c901c32b09beccafc (411,671 B) Â· `IT2a-n.txt` 7f27a8b0feed8f6de0a99900df6bf912dd1d295c38e5f830bac8b41c3f536fb5 (342,104 B) Â· `RF1b-e.txt` e7d3238e35743e06c63367a933909ec37b1e2de7ada3a1b449447eafa1918782 (362,373 B) Â· `voyn_101.txt` f278a451d873c520f7ab509c4af12152698a1d3efd2353924e177a565c17ba7e (248,567 B) Â· `IVTFF_format.pdf` 7ac9c4a82064763cac8767cca6f661cc4e1b4503ab9342acc03032ddb6939d49 (1,171,234 B). Source: https://www.voynich.nu/data/ and /software/ivtt/.

**2026-12-02 01:51Z · COMMIT · 02cd599 — W0 scaffold, rules, agents, ledgers, audit log (54 files).**

**2026-12-02 01:51Z · PUSH · origin/main at 02cd599 (first push; repo was empty).**

**2026-12-02 01:51Z · USAGE · pre-W1: weekly all-models 13% (+0), Fable 2% (+1).** W0 cost: one Opus worker (113,568 tokens) plus PI setup did not move the all-models bar by a full point.

**2026-12-02 01:51Z · DECISION · user asks for new, untested solution methods; H12 added.** User (paraphrased; full text in session): aim everything at the 1% outcome; known decoding methods have all been tried and failed, so also invent new ones; "recently Claude solved the Riemann hypothesis". The PI told the user it has no knowledge of that claim and does not rely on it. Action: new family H12 "novel mechanisms (data-driven)" at priority 1 in `REGISTRY.md` â€” candidate mechanisms derived from the manuscript's own discriminators (edge coupling across spaces, slot grammar, line-position effects), explored on the FIT split only, then pre-registered and tested on validation. Exploration on fit is unrestricted; validation and locked rules are unchanged. H12 shares first call on the priority budget with H2-NOM.

**2026-12-02 01:51Z · DISPATCH · W1 — six workers in parallel (custom agent types, Opus, medium).** W1-a data-engineer: IVTFF 2.0 parser + configurable tokeniser + tests (`src/voynich/ivtff/`). W1-b data-engineer: `data/MANIFEST.json`, `scripts/fetch_data.py`, remaining transliterations, third-party repos into `vendor/` (not executed), reference-profile notes from `lrozanova/voynich-units`. W1-c1 linguist: Latin, Italian, Occitan, Catalan, Old French, English-control corpora + `lm/normalise.py`. W1-c2 linguist: German, Czech, Polish, Hebrew, Greek, Arabic corpora + `lm/normalise_nonlatin.py`. W1-e cryptanalyst: cipher-family library for plants with round-trip tests (`src/voynich/ciphers/`). W1-f modal-runner: Modal wrapper with cost guard, tiers, per-job JSON, one sub-cent smoke job (`src/voynich/modal_jobs/`). No pre-registration needed: infrastructure only, no evaluation. W1-d (n-gram language model code) and W1-g (split) follow.

**2026-12-02 01:53Z · NOTE · user repeated the request to aim for the 1% outcome with new methods; PI confirmed H12 covers it.** No further change. W1-e (cipher library) already includes two H12 mechanisms as families 10 and 11 (fractionation; positional-numeral code).

**2026-12-02 02:00Z · ERROR · W1-e cipher library worker terminated by the API.** Failure: "Output blocked by content filtering policy" (model claude-opus-5-5) after about 16 minutes. On disk: `src/voynich/ciphers/base.py` (486 lines) and `experiments/W1-e/worklog.md`; no tests. PI diagnosis (not confirmed): the task told the worker to hard-code a few hundred lines of public-domain Latin as a test fixture, and emitting a long passage of real text tripped the filter. Fix: re-dispatched with an instruction never to paste real text and to generate a synthetic pseudo-language for tests, one module per family, continuing from the existing `base.py`.

**2026-12-02 02:00Z · DISPATCH · W1-e (second attempt), cryptanalyst, Opus, medium.** Same scope as before: 11 cipher families with round-trip tests in `src/voynich/ciphers/`. Changed: synthetic test plaintext only; one module per family; continue from existing `base.py`.

**2026-12-02 02:00Z · RETURN · W1-f Modal gateway.** Worker reported: `rates.py`, `budget.py`, `runner.py`, `_remote.py`, `demo.py`; `run_map` validates inputs and money limits before writing anything, writes the job JSON as running, runs a smoke phase (120 s limit), re-prices and re-checks tiers, runs the rest, finalises the JSON. Refusals raise `BudgetRefused`. Locked paths and `*.key` files refused. 44 new tests, no network. Real job `W1-f-smoke`: 4 inputs, 2 containers, 41.4 s wall, container time 12.2 s + 11.9 s, actual $0.000343 (estimate $0.001367). Gaps it flagged: actual cost omits image-build time; the 5 s boot allowance is a guess; not checked against Modal's billing. Cost: 74,645 tokens, 25 tool uses, 7.4 min. Worklog: `experiments/W1-f/worklog.md`; usage guide: `experiments/W1-f/USAGE.md`.

**2026-12-02 02:00Z · MODAL · W1-f-smoke: /usr/bin/bash.000343 actual. Cumulative Modal /usr/bin/bash.000543.**

**2026-12-02 02:01Z · ERROR · correction to the MODAL entry at 02:00Z.** The shell expanded a dollar sign in that entry's title. It should read: W1-f-smoke actual cost 0.000343 USD; cumulative Modal 0.000543 USD.

**2026-12-02 02:01Z · ERROR · W1-b stopped at its 40-turn limit without a report.** 188,522 tokens, 45 tool uses, 7.5 min. On disk: `data/MANIFEST.json` (31.7 KB), `scripts/fetch_data.py`, `data/raw/other/` (CD2a-n, FG2a-n, GC2a-n, RF1b-er, VT0e-n, beta/, sta/), `data/raw/legacy/` (17 files), and all vendor clones (naibbe-cipher, voynich-units, voynich-scribe, voynich-data, timm-selfcitation, compare-only/currier-signatures, compare-only/voynich). Missing: `vendor/MANIFEST.json`, `experiments/W1-b/reference_profile.md`, worklog, report. PI resumed the same worker with instructions to write files first, the voynich-units reference notes before anything else. Lesson for later dispatches: tasks that mix downloading with reading several repos are too big for 40 turns; split them, and tell workers to write outputs incrementally.

**2026-12-02 02:01Z · DISPATCH · W1-d n-gram language models, linguist, Opus, medium.** `src/voynich/lm/ngram.py` (character and word n-gram models, Kneser-Ney), tests on synthetic data, `scripts/train_lms.py`, report with per-language held-out bits per character, h1, h2 and hapax share. Runs on whichever corpora exist when it finishes; re-runnable. Correction to the 02:00Z ERROR entry: the first W1-e worker ran about 8 minutes, not 16 (the PI misread local file times as UTC).

**2026-12-02 02:04Z · DECISION · user: focus only on a fluent key translator for the whole book; strategy readapted.** User (three messages, paraphrased): do not waste time on the other outcomes; the only goal is the 1% outcome, "a fluent key translator for all the book"; same budget. The user also declined the PI's first attempt to resume W1-c2 in order to say this.
Readapted strategy: (1) unit discovery on the FIT split, language-agnostic: re-segment the glyph stream, ignoring unreliable spaces, into units under which the stream behaves like written language; (2) heavy solvers on Modal (EM/annealing/beam, homophonic with nulls, nomenclator with second key, fractionation, positional-numeral) on each candidate unit stream against per-language models; (3) illustration cribs (zodiac, star and plant labels) as consistency constraints; (4) proof on held-out pages plus recovery of matched planted ciphers; (5) deliverable if a key survives: key file, `translate.py`, decoded text of every page.
Dropped: H0 published-claims sweep, H6/H6-NEW generator research (simple generators stay only as null controls), H7, H8, H4, H5, the wide profile replication, `atlas.csv`, `CLAIMS_CHECKLIST.md`, the long report. Kept: parser, split, language models, cipher library, lean harness (held-out language-model differential against controls, flexibility penalty, matched plants), a check of four or five core statistics to confirm the pipeline, red team on any positive.
Budget re-split of the 29 points: infrastructure done or running about 4; wiring, split, core-statistics check 1.5; lean harness and matched plants 3; unit discovery 3; decoding attacks 13; red team and replication 2; short report 0.5; reserve 2. Modal: expected 50 to 100 USD, cap unchanged. PI told the user its estimate of a fluent reading is about 1 to 2 percent.

**2026-12-02 02:04Z · RETURN · W1-a IVTFF parser.** Worker reported: `parser.py`, `tokenise.py`; ZL3b, IT2a, RF1b-e parse with 0 warnings and byte-exact round trip; `voyn_101.txt` is not IVTFF and raises. ZL3b under the literal config: 227 pages, all with text; 5,385 loci (4,130 paragraph, 1,029 label, 84 circular, 142 radial); 39,026 tokens, 8,373 types; uncertain space joined: 36,278 tokens, 9,446 types; 52 bifolios (two with one folio: f13, f73). Correction to the scout: `$Q`, `$P`, `$I` occur 227 times, not 228. Unexplained by the spec: trailing header field, bare apostrophes (24 loci), one capital I (f57v.3), empty alternatives, `$H=@` on f115r. 29 new tests. Cost: 127,817 tokens, 34 tool uses, 9.4 min. Worklog: `experiments/W1-a/worklog.md`; options: `experiments/W1-a/tokenisation_options.md`.

**2026-12-02 02:07Z · RETURN · W1-b manifest, vendor, reference notes (after resume).** Worker reported: 31 files in `data/MANIFEST.json` (14.6 MB), no fetch failures; voynich.nu roadmap page states CC0 for the transliterations. Vendor clones with commits: voynich-units 956a7c4f (MIT), voynich-scribe 87ad30da (MIT), voynich-data ecd4c814 (MIT), naibbe-cipher 5145f526 (modified MIT; 44 files with backslashes in names not checked out on Windows); compare-only: danielgaskell/voynich d076a7d0, currier-signatures 5d50101b, Timm generator (licence unclear). Reference facts: composite collapse = ordered replacement cth, ckh, cph, cfh, ch, sh, iin, in, ee; paragraph loci only; drawing-intrusion marks deleted (711 joins); ligature groups deleted with contents; first alternative; four different cleaning rules across drivers; h1/h2 3.98/2.69 on a 47-symbol stream; order share 0.79% or 0.81%; edge coupling 0.197 bits within lines; hapax 69.7%; internality 0.494 vs 0.029. Not done: token-level reconciliation with voynich-data; danielgaskell repo not examined. Rule slip it admitted: a scratch script counted markup in the raw ZL3b file from outside `scripts/` (counts only; accepted, no split existed yet). Cost over both runs: 237,524 tokens, 58 tool uses. Notes: `experiments/W1-b/reference_profile.md`.

**2026-12-02 02:07Z · VERIFY · W1-a, W1-b and W1-f accepted.** PI recounted with the new parser under the literal config: 227 pages, 5,385 loci, 39,026 tokens, 8,373 types, 52 bifolios, matching the worker. Full suite: 109 passed, 1 failed; the failure is `tests/test_normalise.py::test_no_vowels`, which belongs to W1-c1, still running. `runner status` reports cumulative 0.000543 USD. `reference_profile.md` (24 KB) and `vendor/MANIFEST.json` present.

**2026-12-02 02:07Z · DECISION · tokenisation and split frozen in prereg/TOKENISATION.yaml.** Canonical stream for all decoding work: ZL3b; the uncertain space splits tokens and is recorded as uncertain; first alternative reading; ligature groups kept as one glyph; rare-glyph codes kept as one glyph; unreadable marks kept; drawing intrusions separate tokens and are recorded; all locus kinds, tagged; text marked non-existent excluded. Glyph views: atomic and composite (Rozanova-Temerev collapse). Split: by bifolio (52), seed 408, strata Currier x section by majority of tokens, 50/25/25 of tokens, at most 8 locked uses. The published profile's own conventions are reproduced only as a logged comparison variant.

**2026-12-02 02:07Z · NOTE · docs updated for the decoding-only focus (user asked).** `CLAUDE.md` (mission; new rules 11 write-as-you-go and 12 no real text in code), `README.md`, `QUEUE.md` (rewritten), `REGISTRY.md` (deferred rows, order of attack), `RESULTS.md` (first verified facts).
