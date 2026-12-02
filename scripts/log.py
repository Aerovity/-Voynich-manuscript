"""Append one entry to log.md with a real UTC timestamp. PI use only.

Usage:  python scripts/log.py TYPE "title" < body.txt   (body on stdin, may be empty)
"""
import sys
from datetime import datetime, timezone
from pathlib import Path

LOG = Path(__file__).resolve().parent.parent / "log.md"


def main() -> None:
    kind, title = sys.argv[1], sys.argv[2]
    body = sys.stdin.read().strip()
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%MZ")
    entry = f"\n**{stamp} · {kind} · {title}**" + (f" {body}" if body else "") + "\n"
    with LOG.open("a", encoding="utf-8", newline="") as fh:
        fh.write(entry)
    print(stamp, kind, title)


if __name__ == "__main__":
    main()
