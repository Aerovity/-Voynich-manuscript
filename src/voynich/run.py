"""Score one leaf: ``uv run python -m voynich.run <h_id> --split validation``.

Stub until the harness exists (W3). The only writer of experiments/<h_id>/result.json.
"""

from __future__ import annotations

import argparse
import sys

from voynich.data import FORBIDDEN_SPLITS

DEFAULT_SEED = 408


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m voynich.run", description=__doc__)
    p.add_argument("h_id", help="hypothesis id; leaf module voynich.leaves.<h_id>")
    p.add_argument("--split", choices=("fit", "validation"), default="fit")
    p.add_argument("--seed", type=int, default=DEFAULT_SEED)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    assert args.split not in FORBIDDEN_SPLITS
    # ---- W3 SEAM: load_leaf(args.h_id), check prereg, run harness, write_result(...) ----
    print(
        f"voynich.run: harness not built yet (W3); nothing run for {args.h_id!r} "
        f"split={args.split} seed={args.seed}",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
