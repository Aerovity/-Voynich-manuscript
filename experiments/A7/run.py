"""A7 driver (prereg/A7.yaml). Inputs come from make_inputs.py (cache/).
  uv run python experiments/A7/run.py smoke
  uv run python experiments/A7/run.py run controls|manuscript [pool]     (pool 5 default; 2 = secondary)
  uv run python experiments/A7/run.py collect                            -> table.jsonl
One input = (text, cell, fold, pool, version, K); one JSON per run in runs/.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CACHE, RUNS = HERE / "cache", HERE / "runs"
SEED = 408
KS = (10, 20, 40)
VERSIONS = ("orig", "shuf408", "shuf409")
FN = "voynich.modal_jobs.a7_order:run_one"


def texts(group):
    names = sorted({p.name.split("__")[0] for p in CACHE.glob("*.json")})
    if group == "manuscript":
        return ["ms"]
    return [n for n in names if n != "ms"]


def pid(text, cell, fold, pool):
    return f"{text}__{cell}__f{fold}__p{pool}"


def make_input(text, cell, fold, pool, version, K, time_limit=600.0, restarts=4):
    from voynich.modal_jobs.a4_twopart import encode_blob
    P = json.loads((CACHE / f"{text}__{cell}__f{fold}.json").read_text(encoding="utf-8"))
    return {"run_id": f"{pid(text, cell, fold, pool)}__{version}__K{K}", "version": version, "pool_min": pool,
            "K_list": [K], "restarts": restarts, "time_limit_s": time_limit,
            "blob": encode_blob({"train": P["train"], "dev": P["dev"]}),
            "tag": {"text": text, "cell": cell, "fold": fold, "pool": pool, "version": version, "K": K}}


def git_head():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(ROOT), capture_output=True, text=True).stdout.strip()
    except Exception:
        return None


def meta():
    from voynich.data import data_hashes
    h = data_hashes()
    return {"git_commit": git_head(), "seed": SEED,
            "transliteration_sha256": next((v for k, v in h.items() if k.endswith(".txt")), None)}


def main():
    cmd = sys.argv[1]
    RUNS.mkdir(exist_ok=True)
    from voynich.modal_jobs import runner
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    M = meta()
    if cmd in ("smoke", "run"):
        if cmd == "smoke":
            inputs = [make_input("ref_latin_s0", "drop", 0, 5, "orig", 10, time_limit=60, restarts=1),
                      make_input("null_token_bag", "drop", 1, 5, "shuf408", 10, time_limit=60, restarts=1)]
            for x in inputs:
                x["run_id"] += "__SMOKE"
            job, timeout, spi, smoke_n = "A7-smoke-" + time.strftime("%H%M%S"), 300, 120, 2
        else:
            group, pool = sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 5
            cells = ("drop", "keep") if pool == 5 else ("drop",)
            done = {p.stem for p in RUNS.glob("*.json")}
            inputs = []
            for t in texts(group):
                for c in cells:
                    for f in (0, 1):
                        for v in VERSIONS:
                            for K in KS:
                                rid = f"{pid(t, c, f, pool)}__{v}__K{K}"
                                if rid not in done:
                                    inputs.append(make_input(t, c, f, pool, v, K))
            job, timeout, spi, smoke_n = f"A7-{group}-p{pool}-" + time.strftime("%H%M%S"), 1500, float(os.environ.get("A7_SPI", 150)), 1
        print(json.dumps({"job": job, "n": len(inputs)}), flush=True)
        if not inputs:
            return
        res = runner.run_map(job, "A7", FN, inputs, cores=1.0, mem_gib=2.0, timeout_s=timeout,
                             max_containers=min(100, len(inputs)), est_seconds_per_input=spi, smoke_inputs=smoke_n,
                             extra_pip=("numba==0.68.1", "llvmlite==0.50.0"), allow_failures=True,
                             approved_by="PI", justification="A7, prereg/A7.yaml, PI pre-approval up to 8 USD (task brief)",
                             meta={"task": "A7", **M})
        st = Counter()
        for r in res:
            if r is None:
                st["failed"] += 1
                continue
            st["ok"] += 1
            if cmd == "run":
                r.update({"job_id": job, **M})
                with open(RUNS / f"{r['run_id']}.json", "w", encoding="utf-8", newline="") as fh:
                    json.dump(r, fh)
            else:
                print(json.dumps({k: r.get(k) for k in ("run_id", "bits", "seconds_wall")}))
        print(dict(st))
    elif cmd == "collect":
        from voynich.modal_jobs.a7_order import combine
        acc = defaultdict(lambda: defaultdict(dict))
        info = {}
        for p in RUNS.glob("*.json"):
            r = json.loads(p.read_text(encoding="utf-8"))
            tg = r["tag"]
            key = (tg["text"], tg["cell"], tg["fold"], tg["pool"])
            acc[key][tg["version"]].update(r["bits"])
            if tg["version"] == "orig":
                info[key] = {k: r[k] for k in ("types_train", "hapax_share_train", "hapax_token_share_train",
                                               "rare_share_train", "rare_share_dev", "V_pooled", "n_train_tokens",
                                               "n_dev_tokens")}
        rows = []
        for key in sorted(acc):
            bv = acc[key]
            ok = all(v in bv and "bigram" in bv[v] and all(f"cls{K}" in bv[v] for K in KS) for v in VERSIONS)
            row = {"text": key[0], "cell": key[1], "fold": key[2], "pool_min": key[3], "complete": ok,
                   "bits": bv, **info.get(key, {}), **M}
            if ok:
                row.update(combine({v: bv[v] for v in VERSIONS}, KS))
                row["T_bigram_only"] = (bv["shuf408"]["bigram"] + bv["shuf409"]["bigram"]) / 2 - bv["orig"]["bigram"]
            rows.append(row)
        with open(HERE / "table.jsonl", "w", encoding="utf-8", newline="") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")
        print(len(rows), "rows;", sum(r["complete"] for r in rows), "complete")


if __name__ == "__main__":
    main()
