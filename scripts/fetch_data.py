"""Re-create data/raw/ from data/MANIFEST.json (standard library only).

Usage:
    uv run python scripts/fetch_data.py            # fetch missing files, verify all hashes
    uv run python scripts/fetch_data.py --verify   # verify only, never download
    uv run python scripts/fetch_data.py --only data/raw/ZL3b-n.txt   # restrict to some paths

Behaviour:
  * a file whose SHA-256 already matches the manifest is skipped;
  * a missing file is downloaded to a temporary name, hashed, and moved into
    place only if size and SHA-256 match;
  * any mismatch (existing file or fresh download) is reported and the script
    exits with status 1. Existing files are never overwritten.

Exit status: 0 all good, 1 at least one mismatch / failure.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "data" / "MANIFEST.json"
USER_AGENT = "Mozilla/5.0 (compatible; research-data-fetcher)"
CHUNK = 1 << 16


class ManifestMismatch(RuntimeError):
    pass


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def load_manifest(path: Path = MANIFEST) -> list[dict]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        doc = json.load(fh)
    files = doc["files"]
    for entry in files:
        for key in ("url", "path", "bytes", "sha256"):
            if key not in entry:
                raise ValueError(f"manifest entry missing {key!r}: {entry}")
        p = Path(entry["path"])
        if p.is_absolute() or ".." in p.parts or p.parts[:2] != ("data", "raw"):
            raise ValueError(f"manifest path must be relative and under data/raw/: {entry['path']}")
    return files


def download(url: str, dest: Path, timeout: float = 120.0) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp, dest.open("wb") as out:
        while True:
            block = resp.read(CHUNK)
            if not block:
                break
            out.write(block)


def process(entry: dict, verify_only: bool) -> str:
    """Return a status word; raise ManifestMismatch on any mismatch."""
    target = ROOT / Path(entry["path"])
    want_sha, want_bytes = entry["sha256"].lower(), int(entry["bytes"])
    if target.exists():
        got = sha256_of(target)
        size = target.stat().st_size
        if got != want_sha or size != want_bytes:
            raise ManifestMismatch(
                f"{entry['path']}: on disk sha256={got} bytes={size}, "
                f"manifest sha256={want_sha} bytes={want_bytes} (file left untouched)"
            )
        return "ok"
    if verify_only:
        raise ManifestMismatch(f"{entry['path']}: missing (verify-only mode)")
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".part")
    try:
        download(entry["url"], tmp)
        got = sha256_of(tmp)
        size = tmp.stat().st_size
        if got != want_sha or size != want_bytes:
            raise ManifestMismatch(
                f"{entry['path']}: downloaded sha256={got} bytes={size}, "
                f"manifest sha256={want_sha} bytes={want_bytes} from {entry['url']} "
                "(upstream file has changed; not installed)"
            )
        tmp.replace(target)
    finally:
        if tmp.exists():
            tmp.unlink()
    return "fetched"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--verify", action="store_true", help="verify only; do not download")
    ap.add_argument("--only", nargs="*", default=None, help="manifest paths to restrict to")
    ap.add_argument("--manifest", type=Path, default=MANIFEST)
    args = ap.parse_args(argv)

    entries = load_manifest(args.manifest)
    if args.only:
        wanted = {Path(p).as_posix() for p in args.only}
        entries = [e for e in entries if Path(e["path"]).as_posix() in wanted]
    failures = 0
    counts: dict[str, int] = {}
    for entry in entries:
        try:
            status = process(entry, args.verify)
        except (ManifestMismatch, OSError) as exc:  # OSError covers URLError/HTTPError
            status = "FAIL"
            failures += 1
            print(f"FAIL  {entry['path']}: {exc}", file=sys.stderr)
        else:
            print(f"{status:<8} {entry['path']}")
        counts[status] = counts.get(status, 0) + 1
    print("summary:", json.dumps(counts, sort_keys=True))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
