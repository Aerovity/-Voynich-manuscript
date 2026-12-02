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
