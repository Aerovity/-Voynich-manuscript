# Interfaces and directory ownership

Fixed by the PI in W0. Workers implement against these; propose changes in your summary, do not change them unilaterally.

## Core types — `src/voynich/types.py`

```python
@dataclass(frozen=True)
class Locus:
    locus_id: str            # "f1r.1"
    locus_type: str          # IVTFF locus type, e.g. "P0", "Pt", "L0", "C", "R" (as in the file)
    unit_flag: str           # IVTFF unit marker: "@", "+", "*", "=", ...
    tokens: tuple[str, ...]  # tokens after the frozen tokenisation (see prereg/TOKENISATION.yaml)
    seps: tuple[str, ...]    # separator after each token but the last: "." certain, "," uncertain
    raw: str                 # the untouched IVTFF text of the locus

@dataclass(frozen=True)
class Page:
    folio: str               # "f1r", "f85v2" ...
    quire: str               # $Q
    bifolio: str             # quire + "-" + $B, unique per bifolio
    section: str             # $I illustration type
    currier: str | None      # $L
    hand: str | None         # $H
    loci: tuple[Locus, ...]
```

## Data access — `src/voynich/data.py`

```python
load_pages(split: Literal["fit", "validation", "dev"], translit: str = "ZL3b") -> list[Page]
split_manifest() -> dict     # folio -> split, plus seed and hashes
data_hashes() -> dict        # filename -> sha256 of every raw file used
```
`dev` = fit + validation. Asking for `locked`, `test` or `all` raises `LockedError`. Locked pages come only from `voynich.locked.load_locked(key_path)`, which appends to `.lab/locked_audit.jsonl`; only `reviews/` evaluators call it.

## Leaves — `src/voynich/leaf.py`

```python
class Decoder(Protocol):
    h_id: str; family: str; language: str
    def fit(self, pages: Sequence[Page], rng: np.random.Generator) -> Any: ...       # returns a key
    def decode(self, key: Any, pages: Sequence[Page]) -> list[list[str]]: ...        # plaintext tokens per page
    def key_bits(self, key: Any) -> float: ...                                       # description length of the key

class Generator(Protocol):
    h_id: str; family: str
    def fit(self, pages: Sequence[Page], rng: np.random.Generator) -> Any: ...       # returns params
    def generate(self, params: Any, like: Sequence[Page], rng: np.random.Generator) -> list[Page]: ...  # same page/line skeleton as `like`
    def param_bits(self, params: Any) -> float: ...
```
A leaf lives in `src/voynich/leaves/<h_id>.py` and exposes `LEAF = <instance>`. It exposes only these methods; the harness calls it on real pages, nulls, wrong-language text and plants. A leaf never computes its own controls or its own flexibility penalty.

## Results — `src/voynich/results.py`

`experiments/<h_id>/result.json`, written only by `python -m voynich.run`:

```json
{"h_id": "", "kind": "decoder|generator|statistic", "split": "fit|validation|locked",
 "git_commit": "", "prereg_commit": "", "harness_hash": "", "data_hashes": {}, "seed": 408,
 "metrics": {}, "controls": {}, "flexibility_bits": 0.0, "validation_calls_used": 0,
 "mde": {}, "verdict": "killed|weakened|indeterminate|surviving|candidate",
 "started": "", "finished": "", "modal_cost_usd": 0.0}
```

## Commands

- `uv run python -m voynich.run <h_id> --split validation` — score one leaf.
- `uv run python -m voynich.verify <h_id>` — prints ONE JSON line for the PI: tests pass, harness hash intact, key numbers from result.json, prereg commit precedes result, validation calls used, locked audit clean.
- `uv run pytest -q` — whole suite.

## Directory ownership

| Path | Owner |
|---|---|
| `src/voynich/ivtff/`, `scripts/fetch_*.py`, `data/raw/` | data-engineer |
| `src/voynich/stats/` | statistician (one module per task) |
| `src/voynich/harness/` | statistician / cryptanalyst in W3, then frozen (hash in `harness/MANIFEST.sha256`) |
| `src/voynich/ciphers/`, `src/voynich/solvers/` | cryptanalyst |
| `src/voynich/generators/` | generator-modeler |
| `src/voynich/lm/`, `data/corpora/` | linguist |
| `src/voynich/vision/`, `data/images/` | vision-analyst |
| `src/voynich/modal_jobs/` | modal-runner |
| `src/voynich/leaves/<h_id>.py`, `experiments/<h_id>/` | the worker assigned that leaf |
| `reviews/` | red-team |
| `tests/test_<your module>.py` | whoever owns the module |
| everything else | PI |

Raw transliterations, corpora and images are **not committed** (see `.gitignore`); `data/MANIFEST.json` records URL, size and SHA-256 so anyone can re-fetch them.

## Added 2026-12-02 (decoding-only focus)

- Frozen conventions: `prereg/TOKENISATION.yaml`. Glyph views: `voynich.glyphs.to_glyphs(token, view)`.
- Attack design: `docs/ATTACK_PLAN.md`.
- `src/voynich/units/` (owner: the worker assigned a unit-scheme task): a unit scheme is a frozen, JSON-serialisable config plus `fit(pages) -> scheme_state` (fit split only) and `apply(scheme_state, pages) -> list[list[str]]` (one list of units per locus).
- `src/voynich/solvers/` (owner: cryptanalyst): `solve(unit_lines, lm, config, rng) -> Key`; `decode(key, unit_lines) -> list[str]`.
- `keys/<id>.json` (PI-owned): any key that survives review.
