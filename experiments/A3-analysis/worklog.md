# A3-analysis worklog (blind screening-rule script)

- Read CLAUDE.md, prereg/A3.yaml (05aef27), experiments/W2-h1/README.md, cells.json keys,
  inputs_index.json keys (texts list: ms_fit, 10 nulls = glyph_markov x4, line_shuffle x4, token_bag x2; 12 plants).
- Did NOT read experiments/A3/results/ or experiments/A3/modal/ (blind).
- cells.json: `cells[]` with cell_id, a3_scheme, model, group, eligible; `models[]` (15, english + english-novowel ineligible).
- Plan: pure functions in src/voynich/harness/screen_rule.py, CLI experiments/A3/analyze.py,
  tests tests/test_screen_rule.py (synthetic tables only), demo under experiments/A3/analysis/synthetic_demo/.

## Work
- Wrote src/voynich/harness/screen_rule.py (pure functions + `synthetic_rows` generator, readings R1-R9 in READINGS),
  experiments/A3/analyze.py (CLI; `--table k=path`, `--results`, `--plant-accuracy` STUB, `--plant-accuracy-json`,
  `--make-synthetic-demo`), tests/test_screen_rule.py.
- `uv run pytest tests/test_screen_rule.py -q`: 12 passed (~1 s).
- `uv run python experiments/A3/analyze.py --make-synthetic-demo`: real cells.json design, fake gains (seed 408+fold),
  planted cases recovered (1 ms scheme stable on folds 0-3, non-specific scheme rejected, null r2 LOO pass,
  plant wrong-group rejected, naibbe accuracy 0.3 -> not within reach). Synthetic tables (35 MB) deleted after the run;
  sha256 kept in synthetic_demo/summary.json. Refusal path checked on full design (10% ms missing -> refused).
- Blind: experiments/A3/results/ and experiments/A3/modal/ never read. No Modal, $0.
