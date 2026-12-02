"""Train character (orders 3, 5) and word-bigram LMs for every data/corpora/<lang>/norm*.txt.

Outputs
  data/processed/lm/<lang>.<variant>.c3.lm / .c5.lm / .w2.lm   (gzip JSON, see voynich.lm.ngram)
  data/processed/lm/state.json      input/code hashes per (lang, variant) for skip-if-unchanged
  experiments/W1-d/lm_report.json   per (lang, variant) statistics (whole table, rewritten each run)

Split: deterministic 90/10 *line* split, numpy default_rng(408).permutation over non-empty lines.
Bits are log2. Character statistics (h1, h2, bits per char) count the word boundary as a symbol;
h1/h2 are plug-in estimates on the normalised text with lines joined by a single space.

Usage:  uv run python scripts/train_lms.py [--force] [--lang LANG ...] [--max-chars N]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from voynich.lm.ngram import CharNgramLM, WordNgramLM  # noqa: E402

SEED = 408
CORPORA = REPO / "data" / "corpora"
OUT = REPO / "data" / "processed" / "lm"
EXP = REPO / "experiments" / "W1-d"
REPORT = EXP / "lm_report.json"
STATE = OUT / "state.json"
CODE_FILES = [REPO / "src" / "voynich" / "lm" / "ngram.py", Path(__file__).resolve()]
META_NAMES = ("SOURCE.json", "source.json", "MANIFEST.json", "manifest.json", "meta.json",
              "SOURCES.md", "README.md", "LICENSE.txt")
TTR_TOKENS = 38_000
DEFAULT_MAX_CHARS = 30_000_000  # beyond this the 5-minute laptop budget is at risk


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def code_hash() -> str:
    h = hashlib.sha256()
    for p in CODE_FILES:
        h.update(p.read_bytes())
    return h.hexdigest()


def git_commit() -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True,
                           text=True, timeout=20)
        return r.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def read_lines(path: Path) -> list[str]:
    with open(path, encoding="utf-8", newline="") as fh:
        text = fh.read()
    return [" ".join(ln.split()) for ln in text.splitlines() if ln.split()]


def split(lines: list[str]) -> tuple[list[str], list[str]]:
    perm = np.random.default_rng(SEED).permutation(len(lines))
    n_test = max(1, int(round(0.1 * len(lines))))
    test_idx = set(perm[:n_test].tolist())
    train = [ln for i, ln in enumerate(lines) if i not in test_idx]
    test = [ln for i, ln in enumerate(lines) if i in test_idx]
    return train, test


def entropies(lines: list[str]) -> tuple[float, float]:
    s = " ".join(lines)
    uni = Counter(s)
    bi = Counter(s[i:i + 2] for i in range(len(s) - 1))
    n1, n2 = sum(uni.values()), sum(bi.values())
    h1 = -sum(c / n1 * math.log2(c / n1) for c in uni.values())
    h12 = -sum(c / n2 * math.log2(c / n2) for c in bi.values())
    # H(X2|X1) = H(X1,X2) - H(X1), with H(X1) from the first members of the bigrams
    first = Counter(s[:-1])
    hf = -sum(c / n2 * math.log2(c / n2) for c in first.values())
    return h1, h12 - hf


def lexical(lines: list[str]) -> dict:
    toks: list[str] = []
    for ln in lines:
        toks.extend(ln.split())
        if len(toks) >= TTR_TOKENS:
            break
    toks = toks[:TTR_TOKENS]
    c = Counter(toks)
    hapax = sum(1 for v in c.values() if v == 1)
    return {"n_tokens_used": len(toks), "complete_38k": len(toks) == TTR_TOKENS,
            "types": len(c), "type_token_ratio": len(c) / len(toks) if toks else None,
            "hapax_share_of_types": hapax / len(c) if c else None}


def find_meta(lang_dir: Path) -> dict:
    meta = {}
    for name in META_NAMES:
        p = lang_dir / name
        if p.is_file():
            txt = p.read_text(encoding="utf-8", errors="replace")
            if p.suffix == ".json":
                try:
                    meta[name] = json.loads(txt)
                    continue
                except json.JSONDecodeError:
                    pass
            meta[name] = txt[:2000]
    return meta


def process(lang: str, path: Path, max_chars: int) -> dict:
    variant = path.stem
    t0 = time.perf_counter()
    lines = read_lines(path)
    n_chars = sum(len(ln) for ln in lines)
    rec: dict = {"lang": lang, "variant": variant, "input": str(path.relative_to(REPO)),
                 "input_sha256": sha256(path), "input_bytes": path.stat().st_size,
                 "n_lines": len(lines), "seed": SEED}
    if n_chars > max_chars:
        rec["status"] = f"skipped: {n_chars} chars > max_chars {max_chars} (5-minute budget)"
        return rec
    if len(lines) < 20:
        rec["status"] = "skipped: fewer than 20 non-empty lines"
        return rec
    train, test = split(lines)
    rec["n_train_lines"], rec["n_test_lines"] = len(train), len(test)
    rec["train_chars"] = sum(len(ln) for ln in train)
    rec["train_tokens"] = sum(len(ln.split()) for ln in train)
    rec["test_chars"] = sum(len(ln) for ln in test)
    rec["test_tokens"] = sum(len(ln.split()) for ln in test)
    train_set = set(train)
    rec["test_lines_also_in_train_share"] = sum(1 for ln in test if ln in train_set) / len(test)
    stem = OUT / f"{lang}.{variant}"
    for order in (3, 5):
        t = time.perf_counter()
        m = CharNgramLM(order=order).fit(train)
        rec["alphabet_size"] = len(m.alphabet)
        rec["alphabet"] = "".join(m.alphabet)
        bits = np.array([-m.logprob(ln) for ln in test])
        nsym = np.array([len(ln) + 1 for ln in test], dtype=float)  # chars + WBs + EOL
        rec[f"heldout_bpc_c{order}"] = float(bits.sum() / nsym.sum())
        rng = np.random.default_rng(SEED)
        boots = []
        for _ in range(1000):
            idx = rng.integers(len(test), size=len(test))
            boots.append(bits[idx].sum() / nsym[idx].sum())
        rec[f"heldout_bpc_c{order}_ci95_line_bootstrap"] = [
            float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
        m.save(stem.with_name(stem.name + f".c{order}.lm"))
        rec[f"seconds_c{order}"] = round(time.perf_counter() - t, 2)
    t = time.perf_counter()
    w = WordNgramLM(order=2).fit(train)
    bpt, n_pred = w.bits_per_token(test)
    test_toks = [x for ln in test for x in ln.split()]
    vocab = set(w.vocab)
    rec["heldout_word_bigram_bits_per_token"] = bpt
    rec["heldout_word_bigram_perplexity"] = 2.0 ** bpt
    rec["heldout_word_predictions_incl_eol"] = n_pred
    rec["heldout_oov_rate"] = sum(1 for x in test_toks if x not in vocab) / max(1, len(test_toks))
    rec["train_vocab"] = len(w.vocab)
    w.save(stem.with_name(stem.name + ".w2.lm"))
    rec["seconds_w2"] = round(time.perf_counter() - t, 2)
    h1, h2 = entropies(lines)
    rec["h1_bits"], rec["h2_bits"] = h1, h2
    rec["lexical_first_38k"] = lexical(lines)
    rec["status"] = "ok"
    rec["seconds_total"] = round(time.perf_counter() - t0, 2)
    return rec


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true", help="retrain even if unchanged")
    ap.add_argument("--lang", nargs="*", help="restrict to these languages")
    ap.add_argument("--max-chars", type=int, default=DEFAULT_MAX_CHARS)
    args = ap.parse_args(argv)

    OUT.mkdir(parents=True, exist_ok=True)
    EXP.mkdir(parents=True, exist_ok=True)
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.is_file() else {}
    old_report = json.loads(REPORT.read_text(encoding="utf-8")) if REPORT.is_file() else {}
    old_entries = old_report.get("entries", {})
    chash = code_hash()
    entries: dict = {}
    langs_seen = []
    if CORPORA.is_dir():
        for lang_dir in sorted(p for p in CORPORA.iterdir() if p.is_dir()):
            lang = lang_dir.name
            if args.lang and lang not in args.lang:
                if lang in {e["lang"] for e in old_entries.values()}:
                    entries.update({k: v for k, v in old_entries.items() if v["lang"] == lang})
                continue
            files = sorted(lang_dir.glob("norm*.txt"))
            langs_seen.append({"lang": lang, "files": [f.name for f in files],
                               "meta": find_meta(lang_dir)})
            for path in files:
                key = f"{lang}.{path.stem}"
                outs = [OUT / f"{key}.{s}.lm" for s in ("c3", "c5", "w2")]
                ihash = sha256(path)
                st = state.get(key, {})
                if (not args.force and st.get("input_sha256") == ihash
                        and st.get("code_sha256") == chash and key in old_entries
                        and all(o.is_file() and sha256(o) == st.get("outputs", {}).get(o.name)
                                for o in outs)):
                    print(f"[skip] {key} unchanged", flush=True)
                    entries[key] = old_entries[key]
                    continue
                print(f"[train] {key} ...", flush=True)
                rec = process(lang, path, args.max_chars)
                if sha256(path) != ihash:
                    rec["status"] = "warning: input changed during training; rerun"
                entries[key] = rec
                print(f"   {rec.get('status')}  {rec.get('seconds_total')} s", flush=True)
                if rec.get("status") == "ok":
                    state[key] = {"input_sha256": ihash, "code_sha256": chash,
                                  "outputs": {o.name: sha256(o) for o in outs}}
                else:
                    state.pop(key, None)
    report = {
        "task": "W1-d", "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_commit": git_commit(), "seed": SEED, "code_sha256": chash,
        "transliteration_sha256": None,
        "notes": ("No Voynich text used. bits = log2. Held-out bpc counts chars + word "
                  "boundaries + EOL per line. Word model: interpolated modified KN bigram, open "
                  "vocabulary with char-4gram spelling back-off (unknown words are scored by "
                  "spelling, so perplexity is open-vocabulary, not comparable to closed-vocab "
                  "figures). h1/h2: plug-in on normalised text, lines joined by single spaces, "
                  "space counted as a symbol. Lexical stats on the first 38,000 tokens in file order."),
        "languages_seen": langs_seen,
        "entries": dict(sorted(entries.items())),
    }
    REPORT.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    STATE.write_text(json.dumps(state, indent=1, sort_keys=True), encoding="utf-8")
    print(f"{'key':32s} {'bpc3':>6s} {'bpc5':>6s} {'h1':>6s} {'h2':>6s} {'hapax38k':>8s} {'s':>6s}")
    for k, e in report["entries"].items():
        if e.get("status") != "ok":
            print(f"{k:32s} {e.get('status')}")
            continue
        print(f"{k:32s} {e['heldout_bpc_c3']:6.3f} {e['heldout_bpc_c5']:6.3f} {e['h1_bits']:6.3f} "
              f"{e['h2_bits']:6.3f} {e['lexical_first_38k']['hapax_share_of_types']:8.3f} "
              f"{e['seconds_total']:6.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
